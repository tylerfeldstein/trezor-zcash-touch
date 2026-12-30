"""On-device wallet browser: coin list, receive QR code, next address, address text."""

import os
import time
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from trezorlib import btc, messages, ripple, stellar
from trezorlib.tools import parse_path

from ..common import CommonPass
from ..test_autolock import PIN4, set_autolock_delay
from ..test_passphrase_bde import enter_passphrase, input_passphrase
from .common import close_device_menu, menu_idx, open_device_menu

if TYPE_CHECKING:
    from trezorlib.debuglink import DebugLink
    from trezorlib.testing.device_handler import BackgroundDeviceHandler

pytestmark = [pytest.mark.models("eckhart")]

# Published SLIP-14 ("all all all...") vectors, used elsewhere in this test suite.
VECTORS = [
    ("Bitcoin", "SegWit", "bc1qannfxke2tfd4l7vhepehpvt05y83v3qsf6nfkk"),
    (
        "Bitcoin",
        "Taproot",
        "bc1ptxs597p3fnpd8gwut5p467ulsydae3rp9z75hd99w8k3ljr9g9rqx6ynaw",
    ),
    ("Ethereum", "Ethereum and tokens", "0x73d0385F4d8E00C5e6504C6030F47BF6212736A8"),
    ("Solana", "Solana and tokens", "14CCvQzQzHCVgZM3j9soPnXuJXh1RmCfwLVUcdfbZVBS"),
    ("Tron", "Tron and tokens", "TY72iA3SBtrds3QLYsS7LwYfkzXwAXCRWT"),
    # from the zcash_keys crate, see zcash-touch/tools/zcash-bridge
    (
        "Zcash",
        "Shielded",
        "u1uzslnccvrw4r2y2kgjz7fm477xcnzge9z45scm4e6l6c63ren0ru29teedxw5vxu7c8xchp3ec2pu3wkgldc5zphwtm4w3fchcwrl26c",
    ),
    (
        "Zcash",
        "Post-quantum",
        "tu1c7hjslqxkqrlnex7ev0kz43nm4s7aru69dxkkq09vwy2s9wxlecymp6rysl86cq4nheej8z5yhnn4rz8dclsq4tm",
    ),
]


def _open_wallets(debug: "DebugLink") -> None:
    open_device_menu(debug)
    _select(debug, "Wallets")


def _select(debug: "DebugLink", label: str) -> None:
    menu = debug.read_layout().vertical_menu_content()
    debug.button_actions.navigate_to_menu_item(menu_idx(label, menu))


def _open_account(debug: "DebugLink", coin: str, account: str) -> None:
    _select(debug, coin)
    _select(debug, account)
    if account in ("Shielded", "Post-quantum"):
        # the 12-word test seed is weaker than what Zcash asks for
        assert "24-word" in debug.read_layout().text_content()
        debug.click(debug.screen_buttons.ok())


def _qr_text(debug: "DebugLink") -> str:
    debug.synchronize_at("ReceiveScreen")
    qr = debug.read_layout().find_unique_value_by_key("qr", default={}, only_type=dict)
    return qr["text"]


def _close(debug: "DebugLink") -> None:
    debug.click(debug.screen_buttons.menu())


def _same(qr: str, address: str) -> bool:
    # case-insensitive addresses are uppercased to make the QR code smaller
    return qr == address or qr.lower() == address


@pytest.mark.parametrize("coin, account, address", VECTORS)
def test_receive_vectors(
    device_handler: "BackgroundDeviceHandler", coin: str, account: str, address: str
):
    debug = device_handler.debuglink()
    _open_wallets(debug)
    _open_account(debug, coin, account)
    assert _same(_qr_text(debug), address)

    for _ in range(3):  # QR, account list, coin list
        _close(debug)
    close_device_menu(debug)


def test_matches_host_and_next_address(device_handler: "BackgroundDeviceHandler"):
    debug = device_handler.debuglink()

    session = device_handler.client.get_session()
    cases = {
        ("Litecoin", "SegWit"): lambda i: btc.get_address(
            session,
            "Litecoin",
            parse_path(f"m/84h/2h/0h/0/{i}"),
            script_type=messages.InputScriptType.SPENDWITNESS,
        ),
        ("Bitcoin", "Legacy SegWit"): lambda i: btc.get_address(
            session,
            "Bitcoin",
            parse_path(f"m/49h/0h/0h/0/{i}"),
            script_type=messages.InputScriptType.SPENDP2SHWITNESS,
        ),
        ("Zcash", "Transparent"): lambda i: btc.get_address(
            session, "Zcash", parse_path(f"m/44h/133h/0h/0/{i}")
        ),
        ("Dogecoin", "Legacy"): lambda i: btc.get_address(
            session, "Dogecoin", parse_path(f"m/44h/3h/0h/0/{i}")
        ),
    }
    expected = {k: [f(i) for i in range(3)] for k, f in cases.items()}
    xrp = ripple.get_address(session, parse_path("m/44h/144h/0h/0/0"))
    xlm = stellar.get_address(session, parse_path("m/44h/148h/0h"))

    _open_wallets(debug)
    for (coin, account), addresses in expected.items():
        _select(debug, coin)
        _select(debug, account)
        for i, address in enumerate(addresses):
            assert _same(_qr_text(debug), address), (coin, account, i)
            debug.click(debug.screen_buttons.ok())
        _close(debug)
        _close(debug)

    for coin, account, address in (
        ("XRP", "XRP Ledger", xrp),
        ("Stellar", "Stellar", xlm),
    ):
        _select(debug, coin)
        _select(debug, account)
        assert _same(_qr_text(debug), address)
        _close(debug)
        _close(debug)

    _close(debug)
    close_device_menu(debug)


@pytest.mark.skipif("SAFE7_SCREENSHOTS" not in os.environ, reason="on demand only")
@pytest.mark.parametrize("coin, account, address", VECTORS)
def test_screenshots(
    device_handler: "BackgroundDeviceHandler", coin: str, account: str, address: str
):
    """Record the screens, `zcash-touch/tools/check-qr.sh` then decodes the QR codes in them."""
    debug = device_handler.debuglink()
    out = Path(os.environ["SAFE7_SCREENSHOTS"]) / address
    out.mkdir(parents=True, exist_ok=True)
    debug.start_recording(str(out))
    _open_wallets(debug)
    _open_account(debug, coin, account)
    _qr_text(debug)
    if coin in ("Bitcoin", "Tron", "Zcash"):
        debug.click(debug.screen_buttons.cancel())  # address as text
    else:
        debug.click(debug.screen_buttons.ok())
    debug.synchronize_at("TextScreen")
    debug.click(debug.screen_buttons.menu())
    debug.synchronize_at("VerticalMenuScreen")
    debug.click(debug.screen_buttons.vertical_menu_items()[0])
    debug.synchronize_at("QrScreen")  # stock QR screen
    debug.stop_recording()


@pytest.mark.setup_client(passphrase=True)
def test_passphrase_wallet(device_handler: "BackgroundDeviceHandler"):
    """A passphrase entered on the device opens a different wallet."""
    debug = device_handler.debuglink()
    _open_wallets(debug)
    _select(debug, "Passphrase wallet")
    debug.synchronize_at("StringKeyboard")
    input_passphrase(debug, CommonPass.SHORT)
    enter_passphrase(debug)
    _open_account(debug, "Zcash", "Shielded")
    # from `zcash-bridge address`
    assert _qr_text(debug) == (
        "u18ksl7xynpkf20ljyhw3qmhnhkmmfzzntfm7mx5yvpmhahkv5tjj6p9m283r3ulaauqhw00wr0xrss0ww2s3r43xfhyxfryskgqmfd6vu"
    )


@pytest.mark.setup_client(passphrase=True)
def test_standard_wallet(device_handler: "BackgroundDeviceHandler"):
    debug = device_handler.debuglink()
    _open_wallets(debug)
    _select(debug, "Standard wallet")
    _open_account(debug, "Bitcoin", "SegWit")
    assert _same(_qr_text(debug), VECTORS[0][2])


@pytest.mark.setup_client(pin=PIN4, passphrase=True)
def test_autolock_closes_wallet(device_handler: "BackgroundDeviceHandler"):
    """An open passphrase wallet does not stay on the screen of a locked device."""
    set_autolock_delay(device_handler, 10_000)
    debug = device_handler.debuglink()
    _open_wallets(debug)
    _select(debug, "Passphrase wallet")
    debug.synchronize_at("StringKeyboard")
    input_passphrase(debug, CommonPass.SHORT)
    enter_passphrase(debug)
    _open_account(debug, "Bitcoin", "SegWit")
    assert _qr_text(debug)

    time.sleep(10.5)
    layout = debug.read_layout()
    assert layout.main_component() == "Homescreen"
    assert "Unlock" in layout.json_str
    assert device_handler.features().unlocked is False
