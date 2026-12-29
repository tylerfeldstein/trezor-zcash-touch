# This file is part of the Trezor project.
#
# Copyright (C) SatoshiLabs and contributors
#
# This library is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License version 3
# as published by the Free Software Foundation.
#
# This library is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the License along with this library.
# If not, see <https://www.gnu.org/licenses/lgpl-3.0.html>.
"""Vizor mode: the device takes the commands of a Ledger over USB."""

import json
import os
import struct
import subprocess
import threading
import time
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from ...common import COMMON_FIXTURES_DIR
from ...device_tests.zcash.redpallas import verify
from ..test_autolock import PIN4, set_autolock_delay
from .common import menu_idx, open_device_menu
from .ledger import LedgerClient, StatusError

if TYPE_CHECKING:
    from trezorlib.debuglink import DebugLink
    from trezorlib.testing.device_handler import BackgroundDeviceHandler

pytestmark = [
    pytest.mark.altcoin,
    pytest.mark.zcash,
    pytest.mark.models("t3w1"),
]

H = 0x8000_0000
FOREIGN = "u1qne4zajqqedjz599jp977y2rgecqtrygjxuj03c04r5q2v6qk5p7fnv9xwvzkqnau3067070smaan33ly70su6cry8lfxl4crgqxkt5r"

# What has to be on the screens, in this order. Nothing else may be confirmed.
EXPECTED = {
    "send": ["u1", "0.004 ZEC", "Thanks for the coffee", "0.00402 ZEC"],
    "send_nu6_3": ["u1", "0.004 ZEC", "0.0041 ZEC"],
    "send_nu7": ["u1", "0.004 ZEC", "0.0041 ZEC"],
    "send_unicode_memo": ["u1", "0.004 ZEC", "636166c3a9", "0.00402 ZEC"],
    "send_hidden": ["u1", "0.004 ZEC", "history", "0.00402 ZEC"],
    "migrate": ["0.00004 ZEC"],
    "deshield": ["t1", "0.003 ZEC", "0.00303 ZEC"],
    "shield": ["0.00004 ZEC"],
    "mixed": ["0.00004 ZEC"],
    "withdraw": ["Public address of this wallet", "0.003 ZEC", "0.00303 ZEC"],
    # An address which accepts only transparent coins is paid in two steps (ZIP 320).
    "tex_first": ["t1", "0.003 ZEC", "0.00303 ZEC"],
    "tex_second": ["t1", "0.00298 ZEC", "0.003 ZEC"],
}
# Commands which Vizor sends for some of them, recorded by `check-vizor.sh`.
FIXTURE = COMMON_FIXTURES_DIR / "zcash" / "vizor.json"
RECORDED = json.loads(FIXTURE.read_text()) if FIXTURE.exists() else {}

# Set by `check-vizor.sh`
VIZOR_PROGRAM = os.environ.get("SAFE7_VIZOR_PROGRAM")
VIZOR_DIR = Path(os.environ.get("SAFE7_VIZOR_DIR", ""))


def _compact(text: str) -> str:
    return "".join(text.split())


def _select(debug: "DebugLink", label: str) -> None:
    menu = debug.read_layout().vertical_menu_content()
    debug.button_actions.navigate_to_menu_item(menu_idx(label, menu))


def _switch(debug: "DebugLink") -> None:
    open_device_menu(debug)
    _select(debug, "Wallets")
    _select(debug, "Vizor mode")
    assert "Vizor" in debug.read_layout().json_str
    debug.press_yes()
    debug.synchronize_at("Homescreen")


def _port(device_handler: "BackgroundDeviceHandler") -> int:
    return int(device_handler.client.transport.get_path().split(":")[-1])


@pytest.fixture
def ledger(device_handler: "BackgroundDeviceHandler") -> Iterator[LedgerClient]:
    _switch(device_handler.debuglink())
    client = LedgerClient(_port(device_handler))
    yield client
    client.close()


class Background:
    """Runs the host in a thread, while the test looks at the screens."""

    def __init__(self, func: Callable[[], Any]) -> None:
        self.result: Any = None
        self.error: BaseException | None = None

        def run() -> None:
            try:
                self.result = func()
            except BaseException as e:
                self.error = e

        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()

    def wait(self) -> Any:
        self.thread.join(60)
        assert not self.thread.is_alive()
        if self.error is not None:
            raise self.error
        return self.result

    def wait_for(self, debug: "DebugLink", text: str) -> str:
        """Wait for a screen with the text."""
        deadline = time.monotonic() + 60
        content = ""
        while time.monotonic() < deadline:
            # Without waiting, because signing shows none of the usual layouts.
            layout = debug.read_layout(wait=False)
            content = layout.title() + layout.subtitle() + layout.text_content()
            if _compact(text) in _compact(content):
                return content
            if self.error is not None:
                raise self.error
            time.sleep(0.05)
        raise AssertionError(f"{text!r} is not shown, but: {content!r}")

    def approve(self, debug: "DebugLink", texts: list[str]) -> list[str]:
        screens = []
        for text in texts:
            screens.append(self.wait_for(debug, text))
            debug.press_yes(wait=False)
        return screens


def _path(*items: int) -> bytes:
    return bytes([len(items)]) + b"".join(struct.pack(">I", i) for i in items)


def _viewing_key_request(account: int = 0, transparent: "int | None" = None) -> bytes:
    if transparent is None:
        transparent = account
    return _path(32 | H, 133 | H, account | H) + _path(44 | H, 133 | H, transparent | H)


def _header(**changes: int) -> bytes:
    fields = {
        "version": 2,
        "tx_version": 6,
        "group": 0xD884_B698,
        "branch": 0x42E1_3092,
        **changes,
    }
    data = b"PCZT" + struct.pack("<IIII", *(fields[k] for k in list(fields)[:4]))
    return data + b"\0" + struct.pack("<II", 100, 133) + b"\0"


def test_switch(device_handler: "BackgroundDeviceHandler"):
    """The interface belongs to the security key, unless the mode is on."""
    debug = device_handler.debuglink()
    client = LedgerClient(_port(device_handler), timeout=1)
    get_app = bytes.fromhex("b0010000")
    client.send(get_app)
    with pytest.raises((TimeoutError, AssertionError)):
        client.receive()

    _switch(debug)
    client.close()
    client = LedgerClient(_port(device_handler))
    assert client.call_raw(get_app) == b"\x01\x05Zcash\x063.12.0"

    _switch(debug)
    client.close()
    client = LedgerClient(_port(device_handler), timeout=1)
    client.send(get_app)
    with pytest.raises((TimeoutError, AssertionError)):
        client.receive()
    client.close()


def test_refuse_switch(device_handler: "BackgroundDeviceHandler"):
    debug = device_handler.debuglink()
    open_device_menu(debug)
    _select(debug, "Wallets")
    _select(debug, "Vizor mode")
    debug.press_no()
    menu = debug.synchronize_at("VerticalMenu").vertical_menu_content()
    assert "Vizor mode" in " ".join(menu)
    client = LedgerClient(_port(device_handler), timeout=1)
    client.send(bytes.fromhex("b0010000"))
    with pytest.raises((TimeoutError, AssertionError)):
        client.receive()
    client.close()


def test_simple_commands(ledger: LedgerClient):
    assert ledger.call(0xC4) == b"80\x03\x0c\x00\x01\x00\x01"
    assert ledger.call(0xD8, data=b"Zcash") == b""
    assert ledger.call_raw(bytes.fromhex("b0a7000000")) == b""


@pytest.mark.parametrize(
    "command, status",
    [
        ("e0c4", 0x6700),
        ("e0c4000005", 0x6700),
        ("e0d80000074269", 0x6700),
        ("e0d8000003425443", 0x6A80),
        ("e0ff000000", 0x6D00),
        ("b0ff000000", 0x6D00),
        ("aa01000000", 0x6E00),
        ("e040010000", 0x6B00),
        ("e040000000", 0x6A80),
        ("e050000000", 0x6A80),
        ("e050000100", 0x6B00),
        ("e050800000", 0xB007),
        ("e053000000", 0xB007),
        ("e057000000", 0xB007),
        ("e059000000", 0xB007),
    ],
)
def test_invalid_command(ledger: LedgerClient, command: str, status: int):
    with pytest.raises(StatusError) as e:
        ledger.call_raw(bytes.fromhex(command))
    assert e.value.status == status
    # and it still works
    assert ledger.call(0xC4)


def test_public_key(ledger: LedgerClient):
    data = ledger.call(0x40, data=_path(44 | H, 133 | H, H, 0, 0))
    assert data[0] == 65 and data[1] == 4
    # the same address as in test_wallets
    assert data[66] == 35
    assert data[67:102].startswith(b"t1")
    # The host could derive all addresses from the chain code.
    assert data[102:] == bytes(32)

    for path in (
        _path(44 | H, 133 | H, H),
        _path(44 | H, 133 | H, H, 3, 0),
        _path(44 | H, 0 | H, H, 0, 0),
        _path(84 | H, 133 | H, H, 0, 0),
        _path(44 | H, 133 | H, 101 | H, 0, 0),
        _path(44 | H, 133 | H, H, 0, 0) + b"\0",
    ):
        with pytest.raises(StatusError) as e:
            ledger.call(0x40, data=path)
        assert e.value.status == 0x6A80


def test_viewing_key(device_handler: "BackgroundDeviceHandler", ledger: LedgerClient):
    debug = device_handler.debuglink()

    # refused
    host = Background(lambda: ledger.call(0x50, data=_viewing_key_request()))
    host.approve(debug, ["24-word"])
    host.wait_for(debug, "see all payments")
    debug.press_no(wait=False)
    with pytest.raises(StatusError) as e:
        host.wait()
    assert e.value.status == 0x6985
    with pytest.raises(StatusError) as e:
        ledger.call(0x50, 0x80)
    assert e.value.status == 0xB007

    # allowed
    host = Background(lambda: ledger.call(0x50, data=_viewing_key_request()))
    host.approve(debug, ["24-word", "see all payments"])
    data = host.wait()
    length = struct.unpack(">H", data[:2])[0]
    data = data[2:]
    while len(data) < length:
        data += ledger.call(0x50, 0x80)
    assert len(data) == length
    assert data.startswith(b"uview1")

    # it cannot be read twice
    with pytest.raises(StatusError) as e:
        ledger.call(0x50, 0x80)
    assert e.value.status == 0xB007


def test_viewing_key_of_two_accounts(ledger: LedgerClient):
    with pytest.raises(StatusError) as e:
        ledger.call(0x50, data=_viewing_key_request(0, 1))
    assert e.value.status == 0x6A80


def test_host_gives_up(device_handler: "BackgroundDeviceHandler", ledger: LedgerClient):
    """A new command closes the question which nobody waits for."""
    debug = device_handler.debuglink()
    command = bytes([0xE0, 0x50, 0, 0, 26]) + _viewing_key_request()
    ledger.send(command)
    debug.synchronize_at("24-word")
    assert ledger.call(0xC4).startswith(b"80")
    debug.synchronize_at("Homescreen")


@pytest.mark.setup_client(pin=PIN4)
def test_locked(device_handler: "BackgroundDeviceHandler"):
    set_autolock_delay(device_handler, 10_000)
    debug = device_handler.debuglink()
    _switch(debug)
    ledger = LedgerClient(_port(device_handler))
    assert ledger.call(0xC4)
    command = bytes([0xE0, 0x50, 0, 0, 26]) + _viewing_key_request()
    ledger.send(command)
    debug.synchronize_at("24-word")
    # Locking refuses what is on the screen.
    assert ledger.receive() == b"\x69\x85"
    with pytest.raises(StatusError) as e:
        ledger.call(0x40, data=_path(44 | H, 133 | H, H, 0, 0))
    assert e.value.status == 0x5515
    ledger.close()


@pytest.mark.parametrize(
    "changes",
    [
        {"version": 1},
        {"version": 3},
        {"tx_version": 5},
        {"group": 0x26A7_270A},
        {"branch": 0xC2D6_D0B4},
    ],
)
def test_unsupported_header(ledger: LedgerClient, changes: "dict[str, int]"):
    with pytest.raises(StatusError) as e:
        ledger.call(0x52, data=_header(**changes))
    assert e.value.status == 0x6A80


def test_wrong_order(ledger: LedgerClient):
    assert ledger.call(0x52, data=_header()) == b""
    with pytest.raises(StatusError) as e:
        ledger.call(0x54, data=b"\0")
    assert e.value.status == 0xB007

    # nothing to sign
    for ins in (0x52, 0x53, 0x54, 0x56):
        assert ledger.call(ins, data=_header() if ins == 0x52 else b"\0") == b""
    with pytest.raises(StatusError) as e:
        ledger.call(0x58, 0, 1, b"\0")
    assert e.value.status == 0x6A80


def _transaction(name: str) -> "tuple[list[bytes], list[bytes]]":
    """Commands which send a transaction, and which request its signatures."""
    commands = [bytes.fromhex(c) for c in RECORDED[name]["commands"]]
    is_request = [c[1] in (0x55, 0x57, 0x59) for c in commands]
    first = is_request.index(True)
    assert all(is_request[first:])
    return commands[:first], commands[first:]


def _send_all(ledger: LedgerClient, commands: "list[bytes]") -> None:
    for command in commands:
        assert ledger.call_raw(command) == b""


@pytest.mark.parametrize("name", RECORDED)
def test_sign(
    device_handler: "BackgroundDeviceHandler", ledger: LedgerClient, name: str
):
    debug = device_handler.debuglink()
    commands, requests = _transaction(name)
    # twice, because the event loop restarts in between
    for _ in range(2):
        host = Background(lambda: _send_all(ledger, commands))
        host.approve(debug, EXPECTED[name])
        host.wait()

        for request in requests:
            signature = ledger.call_raw(request)
            if request[1] == 0x55:
                assert signature[0] == 0x30 and signature[-1] == 1
                continue
            # the first packet of an action has 243 bytes
            pool = [c for c in commands if c[1] == request[1] - 1 and c[4] == 243]
            rk = pool[request[3]][5 + 64 : 5 + 96]
            sighash = bytes.fromhex(RECORDED[name]["sighash"])
            assert verify(rk, signature, sighash)
        # Nothing can be signed later.
        with pytest.raises(StatusError) as e:
            ledger.call_raw(requests[-1])
        assert e.value.status == 0xB007


def test_refuse_to_sign(
    device_handler: "BackgroundDeviceHandler", ledger: LedgerClient
):
    debug = device_handler.debuglink()
    commands, requests = _transaction("send")
    for screen in range(len(EXPECTED["send"])):
        host = Background(lambda: _send_all(ledger, commands))
        host.approve(debug, EXPECTED["send"][:screen])
        host.wait_for(debug, EXPECTED["send"][screen])
        debug.press_no(wait=False)
        with pytest.raises(StatusError) as e:
            host.wait()
        assert e.value.status == 0x6985
        with pytest.raises(StatusError) as e:
            ledger.call_raw(requests[0])
        assert e.value.status == 0xB007
        # The device tells for some seconds that signing was cancelled.
        debug.synchronize_at("Homescreen")


def test_request_without_spend(
    device_handler: "BackgroundDeviceHandler", ledger: LedgerClient
):
    """Only the inputs of the confirmed transaction get signed."""
    debug = device_handler.debuglink()
    commands, requests = _transaction("send")
    host = Background(lambda: _send_all(ledger, commands))
    host.approve(debug, EXPECTED["send"])
    host.wait()
    other = bytearray(requests[0])
    other[3] ^= 1
    with pytest.raises(StatusError) as e:
        ledger.call_raw(bytes(other))
    assert e.value.status == 0xB007


def test_largest(device_handler: "BackgroundDeviceHandler", ledger: LedgerClient):
    """The largest transaction which Vizor sends has to fit into memory."""
    times = 16  # 32 actions
    debug = device_handler.debuglink()
    commands, requests = _transaction("send")
    first = next(i for i, c in enumerate(commands) if c[1] == 0x58)
    actions, trailer = commands[first + 1 : -1], bytearray(commands[-1])
    balance = struct.unpack_from("<Q", trailer, 6)[0]
    struct.pack_into("<Q", trailer, 6, balance * times)
    count = bytearray(commands[first])
    count[5] *= times
    large = [*commands[:first], bytes(count), *(actions * times), bytes(trailer)]

    host = Background(lambda: _send_all(ledger, large))
    host.approve(debug, EXPECTED["send"][:-1] * times + ["0.06432 ZEC"])
    host.wait()
    for i in range(times):
        for request in requests:
            data = bytearray(request)
            data[3] += 2 * i
            assert len(ledger.call_raw(bytes(data))) == 64


@pytest.mark.setup_client(passphrase=True)
def test_passphrase_wallet(device_handler: "BackgroundDeviceHandler"):
    """The host cannot select a wallet, so the device asks which one to use."""
    debug = device_handler.debuglink()
    open_device_menu(debug)
    _select(debug, "Wallets")
    _select(debug, "Standard wallet")
    _select(debug, "Vizor mode")
    debug.press_yes()
    debug.synchronize_at("Homescreen")
    ledger = LedgerClient(_port(device_handler))
    request = _path(44 | H, 133 | H, H, 0, 0)

    host = Background(lambda: ledger.call(0x40, data=request))
    host.wait_for(debug, "Open wallet")
    debug.click(debug.screen_buttons.menu())
    with pytest.raises(StatusError) as e:
        host.wait()
    assert e.value.status == 0x6985

    host = Background(lambda: ledger.call(0x40, data=request))
    host.wait_for(debug, "Open wallet")
    _select(debug, "Standard wallet")
    key = host.wait()
    # it asks only once
    assert ledger.call(0x40, data=request) == key
    ledger.close()


def test_modified_transaction(ledger: LedgerClient):
    """A change in any part of an action is noticed, before anything is shown."""
    commands, _ = _transaction("send")
    first = next(i for i, c in enumerate(commands) if c[1] == 0x58 and c[4] == 243)
    # spend, path, cmx and epk, ciphertexts, metadata; the anchor is not signed.
    # After byte 115 of the metadata is the address which the user compares.
    packets = [i for i, c in enumerate(commands) if c[1] == 0x58 and i >= first]
    trailer = packets[-1]
    for index, offsets in (
        *((i, (0, min(len(commands[i]) - 6, 115))) for i in packets if i != trailer),
        (trailer, (0, 1, 9)),
    ):
        for offset in offsets:
            if commands[index][4] == 45 and offset == 0:
                continue  # fingerprint, which is not used
            changed = list(commands)
            data = bytearray(changed[index])
            if len(data) == 248 and not any(data[5 + 139 : 5 + 147]) and offset:
                # Randomizer of a note without value. The wallet has signed for it.
                continue
            if commands[index][4] == 81 and offset:
                continue  # see `test_modified_recovery`
            data[5 + offset] ^= 0x04 if index == trailer and offset == 0 else 1
            changed[index] = bytes(data)
            print(f"packet {index}, byte {offset}")
            with pytest.raises(StatusError) as e:
                _send_all(ledger, changed)
            assert e.value.status == 0x6A80, (index, offset)


def test_modified_recovery(
    device_handler: "BackgroundDeviceHandler", ledger: LedgerClient
):
    """The user is told if a payment cannot be recovered from the backup."""
    debug = device_handler.debuglink()
    commands, _ = _transaction("send")
    # Only the packet after the one of the payment contains an address.
    index = next(i for i, c in enumerate(commands) if c[1] == 0x58 and c[4] == 139) - 1
    data = bytearray(commands[index])
    data[-1] ^= 1
    commands[index] = bytes(data)
    host = Background(lambda: _send_all(ledger, commands))
    *payment, total = EXPECTED["send"]
    host.approve(debug, [*payment, "history", total])
    host.wait()


class _Adapter(BaseHTTPRequestHandler):
    """The interface of Ledger's emulator, which Vizor uses in its own tests."""

    ledger: LedgerClient
    commands: "list[bytes]" = []

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers["Content-Length"]))
        command = bytes.fromhex(json.loads(body)["data"])
        self.commands.append(command)
        response = self.ledger.exchange(command)
        data = json.dumps({"data": response.hex()}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args: Any) -> None:
        pass


@pytest.mark.skipif(VIZOR_PROGRAM is None, reason="run by check-vizor.sh")
def test_vizor(device_handler: "BackgroundDeviceHandler", ledger: LedgerClient):
    """The code of Vizor adds the account, and signs all kinds of transactions."""
    debug = device_handler.debuglink()
    _Adapter.ledger = ledger
    server = HTTPServer(("127.0.0.1", 0), _Adapter)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    env = {
        **os.environ,
        "VIZOR_LEDGER_SPECULOS_UFVK_API_URL": url,
        "VIZOR_LEDGER_SPECULOS_SIGNING_API_URL": url,
    }
    recorded = {}

    def run() -> None:
        assert VIZOR_PROGRAM is not None
        log = (VIZOR_DIR / "vizor.log").open("w")
        subprocess.run(
            [VIZOR_PROGRAM, str(VIZOR_DIR), *EXPECTED],
            env=env,
            stdout=log,
            stderr=log,
            check=True,
        )

    host = Background(run)
    host.approve(debug, ["24-word", "see all payments"])
    for name, texts in EXPECTED.items():
        screens = host.approve(debug, texts)
        if name == "send_hidden":
            # Vizor does not tell the address of a payment which it hides
            assert FOREIGN in _compact(screens[0])
        elif name.startswith("send"):
            # the address which the user entered, not only the receiver that is paid
            shown = _compact(screens[0]).split("address")[-1]  # the first page
            assert len(shown) > 80
            assert (VIZOR_DIR / "entered_address").read_text().startswith(shown)
    host.wait()
    server.shutdown()

    # one transaction starts with a header
    names = iter(EXPECTED)
    name = ""
    for command in _Adapter.commands:
        if command[0] == 0xE0 and command[1] == 0x52:
            name = next(names)
            sighash = (VIZOR_DIR / f"{name}.sighash").read_text()
            recorded[name] = {"sighash": sighash, "commands": []}
        if name and command[0] == 0xE0 and 0x52 <= command[1] <= 0x59:
            recorded[name]["commands"].append(command.hex())
    (VIZOR_DIR / "recorded.json").write_text(
        json.dumps(
            {
                name: recorded[name]
                for name in ("send", "migrate", "mixed", "withdraw", "tex_second")
            },
            indent=1,
        )
        + "\n"
    )
