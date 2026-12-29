"""Record the screens for our documentation, on demand only.

Run by `zcash-touch/tools/make-media.sh`. Every scene saves all frames and a list of the named ones.
"""

import copy
import json
import os
import time
from collections.abc import Generator
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from trezorlib import zcash
from trezorlib.exceptions import Cancelled, TrezorFailure

from ...common import COMMON_FIXTURES_DIR, MNEMONIC_SLIP39_BASIC_20_3of6
from ..common import CommonPass
from ..test_passphrase_bde import enter_passphrase, input_passphrase
from .common import open_device_menu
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
    from trezorlib.debuglink import DebugLink
    from trezorlib.debuglink import DebugSession as Session
    from trezorlib.testing.device_handler import BackgroundDeviceHandler

pytestmark = [
    pytest.mark.models("t3w1"),
    pytest.mark.skipif("SAFE7_MEDIA" not in os.environ, reason="on demand only"),
]

# Public test seeds
WORDS_12 = " ".join(["all"] * 12)
WORDS_24 = " ".join(["abandon"] * 23 + ["art"])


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


@pytest.mark.setup_client(mnemonic=WORDS_24)
def test_wallets(device_handler: "BackgroundDeviceHandler"):
    debug = device_handler.debuglink()
    scene = Scene(debug, "wallets")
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


@pytest.mark.setup_client(mnemonic=WORDS_24)
def test_zcash(device_handler: "BackgroundDeviceHandler"):
    debug = device_handler.debuglink()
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


@pytest.mark.setup_client(mnemonic=WORDS_24)
def test_vizor_mode(device_handler: "BackgroundDeviceHandler"):
    debug = device_handler.debuglink()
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
            "vizor-send",
            "send",
            [
                "vizor-send-address",
                "vizor-send-amount",
                "vizor-send-memo",
                "vizor-send-total",
            ],
        ),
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


@pytest.mark.setup_client(mnemonic=WORDS_24)
def test_accounts(device_handler: "BackgroundDeviceHandler"):
    debug = device_handler.debuglink()
    open_device_menu(debug)
    _select(debug, "Wallets")
    scene = Scene(debug, "accounts")
    _select(debug, "Ethereum")
    scene.shot("ethereum")
    _select(debug, "Other account")
    scene.shot("account-list")
    _select(debug, "Account #2")
    scene.shot("ethereum-second")


@pytest.mark.setup_client(mnemonic=WORDS_24, passphrase=True)
def test_passphrase(device_handler: "BackgroundDeviceHandler"):
    debug = device_handler.debuglink()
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


def _high_fee(vectors: dict) -> dict:
    tx = copy.deepcopy(vectors["deshield"])
    tx["outputs"][0]["amount"] = 1_000
    return tx


@pytest.mark.setup_client(mnemonic=WORDS_12)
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
            None,
            ["_fee-address", "_fee-amount", "warning-fee", "_fee-total"],
        ),
    ],
)
def test_sign(session: "Session", scene_name: str, vector: str, names: list[str]):
    path = COMMON_FIXTURES_DIR / "zcash" / "shielded.json"
    vectors = json.loads(path.read_text())
    tx = vectors[vector] if vector else _high_fee(vectors)
    scene = Scene(session.debug, scene_name)
    with session.test_ctx as client:
        client.set_input_flow(_approve(session, scene, names))
        zcash.sign_shielded_tx(session, tx)


@pytest.mark.setup_client(mnemonic=WORDS_12)
def test_viewing_key(session: "Session"):
    scene = Scene(session.debug, "viewing-key")

    def flow() -> Generator[None, None, None]:
        yield
        scene.shot("viewing-key")
        session.debug.press_no()

    with session.test_ctx as client, pytest.raises((Cancelled, TrezorFailure)):
        client.set_input_flow(flow())
        zcash.get_viewing_key(session, 0)
