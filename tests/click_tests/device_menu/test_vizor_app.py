"""Record the Vizor app and the device side by side, on demand only.

Run by `zcash-touch/tools/make-vizor-media.sh`. The app adds the account, shows
its address and sends a payment. The emulator answers it, as in `test_vizor.py`.
"""

import base64
import json
import os
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from trezorlib import device

from .common import enter_pin, open_device_menu
from .ledger import LedgerClient
from .test_media import IN_USE, Scene
from .test_vizor import Background, _compact, _port, _switch
from .test_wallets import _select

if TYPE_CHECKING:
    from trezorlib.testing.device_handler import BackgroundDeviceHandler

APP = os.environ.get("SAFE7_VIZOR_APP")  # command which starts the app

pytestmark = [
    pytest.mark.models("t3w1"),
    pytest.mark.skipif(APP is None, reason="on demand only"),
]

MEMO = "Dinner on Friday, thank you!"  # as in the `demo` of zcash-bridge
BALANCE = 1_248_500_000


class _Server(BaseHTTPRequestHandler):
    """Takes commands for the device, and pictures of the app."""

    ledger: LedgerClient
    lock = threading.Lock()
    payment: "dict[str, Any]"
    directory: Path
    arrived: "dict[str, threading.Event]" = {}
    released: "dict[str, threading.Event]" = {}

    def do_GET(self) -> None:
        self._reply(self.payment)

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if self.path == "/apdu":
            with self.lock:
                response = self.ledger.exchange(bytes.fromhex(json.loads(body)["data"]))
            self._reply({"data": response.hex()})
            return
        name = Path(self.path).name
        (self.directory / f"{name}.png").write_bytes(body)
        if name in self.arrived:
            self.arrived[name].set()
            assert self.released[name].wait(60)
        self._reply({})

    def _reply(self, value: "dict[str, Any]") -> None:
        data = json.dumps(value).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args: Any) -> None:
        pass


@pytest.mark.setup_client(**IN_USE)
def test_vizor_app(device_handler: "BackgroundDeviceHandler"):
    vectors = Path(os.environ["SAFE7_VIZOR_DIR"])
    media = Path(os.environ["SAFE7_MEDIA"])
    debug = device_handler.debuglink()
    enter_pin(device_handler)
    # the app needs a while to start
    device_handler.run_with_session(device.apply_settings, auto_lock_delay_ms=600_000)
    debug.synchronize_at("Auto-lock")
    debug.press_yes()
    device_handler.result()
    _switch(debug)

    transaction = json.loads((vectors / "send.json").read_text())
    amounts = [int(action["amount"]) for action in transaction["ironwood"]]
    expected = ["u1", "0.2 ZEC", MEMO, "0.20002 ZEC"]
    _Server.ledger = LedgerClient(_port(device_handler), timeout=120)
    _Server.directory = media / "app"
    _Server.directory.mkdir(parents=True)
    _Server.payment = {
        "pczt": base64.b64encode((vectors / "vizor/send.pczt").read_bytes()).decode(),
        "address": (vectors / "vizor/entered_address").read_text(),
        "amount": amounts[0],
        "fee": 2_000,
        "balance": BALANCE,
        "memo": MEMO,
        "branch": f"{transaction['branch_id']:08x}",
    }
    for name in ("app-approve", "app-receive", "app-sign"):
        _Server.arrived[name] = threading.Event()
        _Server.released[name] = threading.Event()
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Server)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"

    def run() -> None:
        assert APP is not None
        with (media / "app.log").open("w") as log:
            subprocess.run(
                APP,
                shell=True,
                check=True,
                stdout=log,
                stderr=log,
                env={
                    **os.environ,
                    "VIZOR_LEDGER_SPECULOS_UFVK_API_URL": url,
                    "VIZOR_LEDGER_SPECULOS_SIGNING_API_URL": url,
                },
            )

    app = Background(run)

    def wait_for_app(name: str) -> None:
        while not _Server.arrived[name].wait(0.5):
            if app.error is not None:
                raise app.error

    # Add the account
    wait_for_app("app-approve")
    app.wait_for(debug, "see all payments")
    scene = Scene(debug, "app-add")
    scene.shot("app-add-device")
    debug.press_yes(wait=False)
    _Server.released["app-approve"].set()

    # The same address on both
    wait_for_app("app-receive")
    open_device_menu(debug)
    _select(debug, "Wallets")
    _select(debug, "Zcash")
    _select(debug, "Shielded")
    debug.synchronize_at("ReceiveScreen")
    scene = Scene(debug, "app-receive")
    scene.shot("app-receive-device")
    debug.click(debug.screen_buttons.cancel())
    debug.synchronize_at("TextScreen")
    scene.shot("app-receive-device-text")
    (media / "device_address").write_text(_compact(debug.read_layout().text_content()))
    debug.press_yes()
    for _ in range(5):
        if debug.read_layout().main_component() == "Homescreen":
            break
        debug.click(debug.screen_buttons.menu())
    debug.synchronize_at("Homescreen")
    scene = Scene(debug, "app-home")
    scene.shot("app-home-device")
    _Server.released["app-receive"].set()

    # Check the payment
    wait_for_app("app-sign")
    scene = Scene(debug, "app-send")
    names = ["address", "amount", "memo", "total"]
    for name, text in zip(names, expected):
        app.wait_for(debug, text)
        scene.shot(f"app-send-device-{name}")
        if name == "address":
            _Server.released["app-sign"].set()
        debug.press_yes(wait=False)
    app.thread.join(90)
    app.wait()
    server.shutdown()
    _Server.ledger.close()
