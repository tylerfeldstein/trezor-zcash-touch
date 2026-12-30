"""Record the screens for our documentation, on demand only.

Run by `zcash-touch/tools/make-media.sh`. Every scene saves all frames and a list of the named ones.
"""

import json
import os
import socket
import time
from collections.abc import Generator
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from trezorlib import device, messages, zcash
from trezorlib._internal.emu_ble import Event, EventType
from trezorlib.exceptions import Cancelled, TrezorFailure
from trezorlib.thp.pairing import CodeEntry

from ...common import MOCK_GET_ENTROPY, MNEMONIC_SLIP39_BASIC_20_3of6
from ...device_tests.thp.connect import prepare_channel_for_pairing
from .. import recovery, reset
from ..common import CommonPass
from ..test_passphrase_bde import enter_passphrase, input_passphrase
from .common import PIN4, enter_pin, open_device_menu
from .ledger import LedgerClient
from .test_vizor import (
    EXPECTED,
    Background,
    _port,
    _send_all,
    _switch,
    _transaction,
    _viewing_key_request,
)
from .test_wallets import _select

if TYPE_CHECKING:
    from trezorlib.debuglink import DebugLink, TrezorTestContext
    from trezorlib.debuglink import DebugSession as Session
    from trezorlib.testing.device_handler import BackgroundDeviceHandler

pytestmark = [
    pytest.mark.models("t3w1"),
    pytest.mark.skipif("SAFE7_MEDIA" not in os.environ, reason="on demand only"),
]

# Public test seeds
WORDS_12 = " ".join(["all"] * 12)
WORDS_24 = " ".join(["abandon"] * 23 + ["art"])
LABEL = "My Safe 7"
# A device in daily use, with a name and a PIN
IN_USE = {"mnemonic": WORDS_24, "pin": PIN4, "label": LABEL}


class Scene:
    def __init__(self, debug: "DebugLink", name: str) -> None:
        self.debug = debug
        self.dir = Path(os.environ["SAFE7_MEDIA"]) / name
        self.dir.mkdir(parents=True)
        self.shots: list[tuple[str, str]] = []
        debug.start_recording(str(self.dir))

    def shot(self, name: str) -> None:
        """Name the screen that is visible now. With `_` it appears in animations only."""
        self.debug.read_layout()
        time.sleep(0.4)
        frames = sorted(self.dir.glob("*.png"))
        self.shots.append((name, frames[-1].name if frames else ""))
        (self.dir / "shots.json").write_text(json.dumps(self.shots))


@pytest.mark.setup_client(**IN_USE)
def test_wallets(device_handler: "BackgroundDeviceHandler"):
    debug = device_handler.debuglink()
    enter_pin(device_handler)
    debug.synchronize_at("Homescreen")
    scene = Scene(debug, "wallets")
    scene.shot("home")
    open_device_menu(debug)
    scene.shot("menu")
    _select(debug, "Wallets")
    scene.shot("coins")
    _select(debug, "Bitcoin")
    scene.shot("bitcoin")
    _select(debug, "Taproot")
    debug.synchronize_at("ReceiveScreen")
    scene.shot("bitcoin-qr")
    debug.click(debug.screen_buttons.ok())
    scene.shot("_bitcoin-qr-next")
    debug.click(debug.screen_buttons.cancel())
    debug.synchronize_at("TextScreen")
    scene.shot("bitcoin-address")
    debug.click(debug.screen_buttons.menu())
    debug.synchronize_at("VerticalMenuScreen")
    scene.shot("bitcoin-address-menu")
    debug.click(debug.screen_buttons.vertical_menu_items()[1])
    scene.shot("bitcoin-account-info")


@pytest.mark.setup_client(**IN_USE)
def test_zcash(device_handler: "BackgroundDeviceHandler"):
    debug = device_handler.debuglink()
    enter_pin(device_handler)
    open_device_menu(debug)
    _select(debug, "Wallets")
    scene = Scene(debug, "zcash")
    scene.shot("coins")
    _select(debug, "Zcash")
    scene.shot("zcash")
    _select(debug, "Shielded")
    debug.synchronize_at("ReceiveScreen")
    scene.shot("zcash-qr")
    debug.click(debug.screen_buttons.ok())
    scene.shot("_zcash-qr-next")
    debug.click(debug.screen_buttons.cancel())
    debug.synchronize_at("TextScreen")
    scene.shot("zcash-address")


@pytest.mark.setup_client(**IN_USE)
def test_post_quantum(device_handler: "BackgroundDeviceHandler"):
    debug = device_handler.debuglink()
    enter_pin(device_handler)
    open_device_menu(debug)
    _select(debug, "Wallets")
    _select(debug, "Zcash")
    scene = Scene(debug, "post-quantum")
    _select(debug, "Post-quantum")
    debug.synchronize_at("ReceiveScreen")
    scene.shot("post-quantum-qr")
    debug.click(debug.screen_buttons.cancel())
    debug.synchronize_at("TextScreen")
    scene.shot("post-quantum-address")


@pytest.mark.setup_client(uninitialized=True)
def test_create_wallet(device_handler: "BackgroundDeviceHandler"):
    debug = device_handler.debuglink()
    scene = Scene(debug, "create-wallet")
    device_handler.run_with_provided_session(
        device_handler.client.get_seedless_session(),
        device.setup,
        strength=256,
        backup_type=messages.BackupType.Bip39,
        pin_protection=False,
        passphrase_protection=False,
        entropy_check_count=0,
        _get_entropy=MOCK_GET_ENTROPY,
    )
    debug.synchronize_at("Create wallet")
    scene.shot("create-wallet")
    reset.confirm_new_wallet(debug)
    scene.shot("create-backup")
    reset.confirm_read(debug)
    scene.shot("_create-intro")
    reset.confirm_read(debug)
    scene.shot("create-no-photo")
    reset.confirm_read(debug)
    scene.shot("_create-instructions")
    debug.click(debug.screen_buttons.ok())
    scene.shot("create-words")
    words = reset.read_words(debug, confirm_instruction=False)
    scene.shot("_create-check")
    debug.click(debug.screen_buttons.ok())
    scene.shot("create-check-word")
    reset.confirm_words(debug, words, skip_intro=True)
    scene.shot("create-done")
    reset.confirm_read(debug)
    device_handler.result()


@pytest.mark.setup_client(uninitialized=True)
def test_restore_wallet(
    device_handler: "BackgroundDeviceHandler", monkeypatch: pytest.MonkeyPatch
):
    # 24 words with pictures take longer than the usual limit
    monkeypatch.setattr("trezorlib.client._DEFAULT_READ_TIMEOUT", 200.0)
    debug = device_handler.debuglink()
    scene = Scene(debug, "restore-wallet")
    device_handler.run_with_provided_session(
        device_handler.client.get_seedless_session(),
        device.recover,
        pin_protection=False,
    )
    debug.synchronize_at("Recover wallet")
    scene.shot("restore-wallet")
    recovery.confirm_recovery(debug)
    scene.shot("restore-word-count")
    recovery.select_number_of_words(debug, 24)
    scene.shot("_restore-intro")
    words = WORDS_24.split()
    debug.click(debug.screen_buttons.ok())
    scene.shot("restore-keyboard")
    for word in words:
        recovery.enter_word(debug, word)
    scene.shot("restore-done")
    debug.click(debug.screen_buttons.ok())
    device_handler.result()


@pytest.mark.setup_client(mnemonic=WORDS_24, label=LABEL)
def test_pair_usb(test_ctx: "TrezorTestContext"):
    debug = test_ctx.debug
    pairing = prepare_channel_for_pairing(test_ctx, fixed_entropy=True)
    pairing.client.app.app_name = "trezorctl"
    pairing.client.app.host_name = "MacBook"
    scene = Scene(debug, "pair-usb")

    def flow() -> Generator[None, None, None]:
        yield
        scene.shot("pair-usb-allow")
        debug.press_yes()

    with test_ctx:
        test_ctx.set_input_flow(flow())
        method = CodeEntry(pairing)
    scene.shot("pair-usb-code")
    info = debug.pairing_info(
        thp_channel_id=pairing.channel.channel_id.to_bytes(2, "big")
    )
    method.send_code(f"{info.code_entry_code:06}")
    pairing.finish()


@pytest.mark.setup_client(**IN_USE)
def test_pair_bluetooth(device_handler: "BackgroundDeviceHandler"):
    debug = device_handler.debuglink()
    enter_pin(device_handler)
    open_device_menu(debug)
    scene = Scene(debug, "pair-bluetooth")
    scene.shot("_pair-menu")
    _select(debug, "Pair & Connect")
    scene.shot("pair-connect")
    _select(debug, "Pair new device")
    scene.shot("pair-bluetooth-name")
    # the emulator takes Bluetooth events on this port
    phone = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    phone.connect(("127.0.0.1", _port(device_handler) + 5))
    phone.send(Event.new(EventType.PAIRING_REQUEST, data=b"482913").build())
    time.sleep(1)
    scene.shot("pair-bluetooth-code")
    phone.close()


@pytest.mark.setup_client(mnemonic=WORDS_24, label=LABEL)
def test_settings(device_handler: "BackgroundDeviceHandler"):
    debug = device_handler.debuglink()
    scene = Scene(debug, "settings")
    debug.synchronize_at("Homescreen")
    open_device_menu(debug)
    _select(debug, "Settings")
    scene.shot("settings")
    _select(debug, "Device")
    scene.shot("settings-device")
    debug.click(debug.screen_buttons.back())
    debug.click(debug.screen_buttons.back())
    _select(debug, "PIN not set")
    scene.shot("pin-start")
    debug.click(debug.screen_buttons.ok())
    debug.synchronize_at("PinKeyboard")
    scene.shot("pin-keypad")


@pytest.mark.setup_client(**IN_USE)
def test_vizor_mode(device_handler: "BackgroundDeviceHandler"):
    debug = device_handler.debuglink()
    enter_pin(device_handler)
    open_device_menu(debug)
    scene = Scene(debug, "vizor")
    _select(debug, "Wallets")
    scene.shot("_vizor-coins")
    for _ in range(9):
        debug.swipe_up()
    scene.shot("vizor-menu")
    _select(debug, "Vizor mode")
    scene.shot("vizor-turn-on")
    debug.press_yes()
    debug.synchronize_at("Homescreen")
    ledger = LedgerClient(_port(device_handler))
    host = Background(lambda: ledger.call(0x50, data=_viewing_key_request()))
    host.wait_for(debug, "see all payments")
    scene.shot("vizor-add-account")
    debug.press_yes()
    host.wait()
    ledger.close()


@pytest.mark.setup_client(mnemonic=WORDS_12)
@pytest.mark.parametrize(
    "scene_name, vector, names",
    [
        (
            "vizor-withdraw",
            "withdraw",
            ["vizor-own-address", "_withdraw-amount", "_withdraw-total"],
        ),
        ("vizor-migrate", "migrate", ["vizor-move-total"]),
    ],
)
def test_vizor_send(
    device_handler: "BackgroundDeviceHandler",
    scene_name: str,
    vector: str,
    names: list[str],
):
    debug = device_handler.debuglink()
    _switch(debug)
    ledger = LedgerClient(_port(device_handler))
    scene = Scene(debug, scene_name)
    commands, _ = _transaction(vector)
    host = Background(lambda: _send_all(ledger, commands))
    for name, text in zip(names, EXPECTED[vector]):
        host.wait_for(debug, text)
        scene.shot(name)
        debug.press_yes(wait=False)
    host.wait()
    ledger.close()


@pytest.mark.setup_client(**IN_USE)
def test_accounts(device_handler: "BackgroundDeviceHandler"):
    debug = device_handler.debuglink()
    enter_pin(device_handler)
    open_device_menu(debug)
    _select(debug, "Wallets")
    scene = Scene(debug, "accounts")
    _select(debug, "Ethereum")
    scene.shot("ethereum")
    _select(debug, "Other account")
    scene.shot("account-list")
    _select(debug, "Account #2")
    scene.shot("ethereum-second")


@pytest.mark.setup_client(**IN_USE, passphrase=True)
def test_passphrase(device_handler: "BackgroundDeviceHandler"):
    debug = device_handler.debuglink()
    enter_pin(device_handler)
    open_device_menu(debug)
    scene = Scene(debug, "passphrase")
    _select(debug, "Wallets")
    scene.shot("wallet-choice")
    _select(debug, "Passphrase wallet")
    debug.synchronize_at("StringKeyboard")
    scene.shot("passphrase")
    input_passphrase(debug, CommonPass.SHORT)
    enter_passphrase(debug)
    scene.shot("_passphrase-coins")


@pytest.mark.setup_client(mnemonic=WORDS_12)
def test_weak_backup(device_handler: "BackgroundDeviceHandler"):
    debug = device_handler.debuglink()
    open_device_menu(debug)
    _select(debug, "Wallets")
    _select(debug, "Zcash")
    scene = Scene(debug, "weak-backup")
    _select(debug, "Shielded")
    scene.shot("warning-12-words")


@pytest.mark.setup_client(mnemonic=MNEMONIC_SLIP39_BASIC_20_3of6)
def test_short_backup(device_handler: "BackgroundDeviceHandler"):
    debug = device_handler.debuglink()
    open_device_menu(debug)
    _select(debug, "Wallets")
    _select(debug, "Zcash")
    scene = Scene(debug, "short-backup")
    _select(debug, "Shielded")
    scene.shot("refused-20-words")


def _approve(
    session: "Session", scene: Scene, names: list[str]
) -> Generator[None, None, None]:
    for name in names:
        yield
        scene.shot(name)
        session.debug.press_yes()


@pytest.mark.setup_client(mnemonic=WORDS_24, label=LABEL)
@pytest.mark.parametrize(
    "scene_name, vector, names",
    [
        ("send", "send", ["send-address", "send-amount", "send-memo", "send-total"]),
        (
            "send-hidden",
            "send_hidden",
            ["_hidden-address", "_hidden-amount", "warning-hidden", "_hidden-total"],
        ),
        ("shield", "shield", ["shield-total"]),
        (
            "deshield",
            "deshield",
            ["deshield-address", "_deshield-amount", "_deshield-total"],
        ),
        (
            "high-fee",
            "deshield",
            ["_fee-address", "_fee-amount", "warning-fee", "_fee-total"],
        ),
    ],
)
def test_sign(session: "Session", scene_name: str, vector: str, names: list[str]):
    path = Path(os.environ["SAFE7_DEMO"]) / f"{vector}.json"
    tx = json.loads(path.read_text())
    if scene_name == "high-fee":
        tx["outputs"][0]["amount"] = 1_000
    scene = Scene(session.debug, scene_name)
    with session.test_ctx as client:
        client.set_input_flow(_approve(session, scene, names))
        zcash.sign_shielded_tx(session, tx)


@pytest.mark.setup_client(mnemonic=WORDS_24, label=LABEL)
def test_viewing_key(session: "Session"):
    scene = Scene(session.debug, "viewing-key")

    def flow() -> Generator[None, None, None]:
        yield
        scene.shot("viewing-key")
        session.debug.press_no()

    with session.test_ctx as client, pytest.raises((Cancelled, TrezorFailure)):
        client.set_input_flow(flow())
        zcash.get_viewing_key(session, 0)
