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

import copy
import json
import os
from pathlib import Path

import pytest

from trezorlib import messages, zcash
from trezorlib.debuglink import DebugSession as Session
from trezorlib.exceptions import Cancelled, TrezorFailure

from ...common import COMMON_FIXTURES_DIR, MNEMONIC_SLIP39_BASIC_20_3of6
from .redpallas import verify

pytestmark = [
    pytest.mark.altcoin,
    pytest.mark.zcash,
    pytest.mark.models("t3w1"),
    pytest.mark.setup_client(mnemonic=" ".join(["all"] * 12)),
]

# Made by `zcash-bridge vectors`, i.e. by the official libraries. The digests come from
# there as well, so they check the one that is computed by the device.
VECTORS = json.loads((COMMON_FIXTURES_DIR / "zcash" / "shielded.json").read_text())
SIGNATURES_DIR = os.environ.get("SAFE7_ZCASH_DIR")
if SIGNATURES_DIR:
    VECTORS = {
        f.stem: json.loads(f.read_text())
        for f in Path(SIGNATURES_DIR).glob("*.json")
        if "." not in f.stem
    }

# What has to be on the screens, in this order. Nothing else may be confirmed.
EXPECTED = {
    "send": ["FOREIGN", "0.004 ZEC", "Thanks for the coffee", "0.00402 ZEC"],
    "send_nu6_3": ["FOREIGN", "0.004 ZEC", "0.0041 ZEC"],
    "send_nu7": ["FOREIGN", "0.004 ZEC", "0.0041 ZEC"],
    "send_unicode_memo": ["FOREIGN", "0.004 ZEC", "636166c3a9", "0.00402 ZEC"],
    "send_hidden": ["FOREIGN", "0.004 ZEC", "history", "0.00402 ZEC"],
    "migrate": ["0.00004 ZEC"],
    "deshield": ["t1", "0.003 ZEC", "0.00303 ZEC"],
    "shield": ["0.00004 ZEC"],
    "mixed": ["0.00004 ZEC"],
}
FOREIGN_ADDRESS = "u1qne4zajqqedjz599jp977y2rgecqtrygjxuj03c04r5q2v6qk5p7fnv9xwvzkqnau3067070smaan33ly70su6cry8lfxl4crgqxkt5r"

OTHER_ADDRESS = "u1hdhtryekwwppmy3rd7zv2h93qcfgyuwpja6dfz5wseyxt79jvrvepqzxrumdu2kxw7dz5vhh8zpwphsltrm6g47242yz2htk7ql7uguy"
# from `zcash-bridge address`
ADDRESSES = [
    [
        "u1uzslnccvrw4r2y2kgjz7fm477xcnzge9z45scm4e6l6c63ren0ru29teedxw5vxu7c8xchp3ec2pu3wkgldc5zphwtm4w3fchcwrl26c",
        "u19whtuck5ry2d53xa348ecvfgsudtk8vt2qexe9w50lzwkzxx3lxcn60ztjfe2m33e0jz4xd4kxe3yhz65xq9jzvjcrtjrhvrf5mzat26",
    ],
    [
        "u1u2e4d2ctdr0sq2rtglp3myfzpewgtslzjss0p4jtldylakd8dm5n9rtflehnykkq6c0g5rfzrswl5tx02uzulwa4xqdpmm9pnuuslzs8",
        "u12ysfdghwdartmvylrt3nczj6rth7fplvlazcyvq3pkf0a6wme9mn5qv4eaz53080fwvua6qfg3xpzcygf2x7rvxc0hzth6g4lumdrh77",
    ],
]
# checked by `zcash-bridge check-viewing-key`
VIEWING_KEY = "uview1sm5jrljgqsuzfxaqk53dt2u273fawaxzratjpfhmt2he954p7p6z07n9uz65z47af9zcupldhqx2qdn0p90p2wceatwhff6dthfxwnyua6v84tjgf7dftvzz5fs87hcuru0k4qfuhra4dvxf2rmhm7wp8d27pqfyf7n3larlc8pxhu6l4uv4rysaz492u"


def _compact(text: str) -> str:
    return "".join(text.split())


def _sign(session: Session, tx: dict, screens: list[str] | None = None):
    def flow():
        while True:
            yield
            if screens is not None:
                screens.append(_compact(session.debug.read_layout().text_content()))
            session.debug.press_yes()

    with session.test_ctx as client:
        client.set_input_flow(flow())
        return zcash.sign_shielded_tx(session, tx)


@pytest.mark.parametrize("name", EXPECTED)
def test_sign(session: Session, name: str):
    tx = VECTORS[name]
    if "SAFE7_SCREENSHOTS" in os.environ:
        out = Path(os.environ["SAFE7_SCREENSHOTS"]) / name
        out.mkdir(parents=True, exist_ok=True)
        session.debug.start_recording(str(out))
    screens: list[str] = []
    signatures = _sign(session, tx, screens)

    assert len(screens) == len(EXPECTED[name]), screens
    for screen, expected in zip(screens, EXPECTED[name]):
        expected = FOREIGN_ADDRESS if expected == "FOREIGN" else expected
        assert _compact(expected) in screen

    items = {
        messages.ZcashTxItemType.ORCHARD: tx["orchard"],
        messages.ZcashTxItemType.IRONWOOD: tx["ironwood"],
    }
    # exactly our own inputs are signed
    assert [(s.type, s.index) for s in signatures] == [
        (messages.ZcashTxItemType.INPUT, i) for i in range(len(tx["inputs"]))
    ] + [
        (item_type, i)
        for item_type, actions in items.items()
        for i, action in enumerate(actions)
        if action["spend"] is not None
    ]
    for s in signatures:
        if s.type != messages.ZcashTxItemType.INPUT:
            rk = bytes.fromhex(items[s.type][s.index]["encoded"])[64:96]
            sighash = bytes.fromhex(tx["sighash"])
            assert verify(rk, s.signature, sighash)
            assert not verify(rk, s.signature, sighash[::-1])

    if SIGNATURES_DIR:
        result = [
            {"type": s.type.name, "index": s.index, "signature": s.signature.hex()}
            for s in signatures
        ]
        path = Path(SIGNATURES_DIR) / f"{name}.signatures.json"
        path.write_text(json.dumps(result))


def test_largest(session: Session):
    """The largest transaction which is accepted has to fit into memory."""
    tx = copy.deepcopy(VECTORS["send"])
    tx["ironwood"] *= 25
    screens: list[str] = []
    signatures = _sign(session, tx, screens)
    # address, amount and memo of each payment, and the total
    assert len(screens) == 25 * 3 + 1
    assert _compact("0.1005 ZEC") in screens[-1]
    assert [s.index for s in signatures] == [
        i for i, action in enumerate(tx["ironwood"]) if action["spend"] is not None
    ]

    tx["ironwood"].append(tx["ironwood"][0])
    with pytest.raises(TrezorFailure, match="too large"):
        _sign(session, tx)


def _flip(data: str, offset: int) -> str:
    raw = bytearray.fromhex(data)
    raw[offset] ^= 1
    return raw.hex()


def _own(tx: dict) -> dict:
    """The action which spends our note."""
    return next(a for a in tx["ironwood"] if a["spend"] is not None)


def _paid(tx: dict) -> dict:
    """The action which pays someone else."""
    return next(a for a in tx["ironwood"] if a["amount"] == 400_000)


def _lower_amount(tx):
    _paid(tx)["amount"] = 1


def _hide_as_change(tx):
    change = next(a for a in tx["ironwood"] if a["amount"] == 598_000)
    _paid(tx)["recipient"] = change["recipient"]


def _other_memo(tx):
    _paid(tx)["memo"] = _flip(_paid(tx)["memo"], 0)


def _missing_memo(tx):
    _paid(tx)["memo"] = None


def _other_address(tx):
    _paid(tx)["address"] = OTHER_ADDRESS


def _other_seed(tx):
    _paid(tx)["rseed"] = _flip(_paid(tx)["rseed"], 0)


def _undisclosed_spend(tx):
    _own(tx)["spend"] = None


def _higher_input(tx):
    _own(tx)["spend"]["amount"] += 1_000_000


def _other_alpha(tx):
    _own(tx)["spend"]["alpha"] = _flip(_own(tx)["spend"]["alpha"], 0)


def _other_rho(tx):
    _own(tx)["spend"]["rho"] = _flip(_own(tx)["spend"]["rho"], 0)


def _other_account(tx):
    tx["account"] = 1


def _other_testnet(tx):
    tx["coin_name"] = "Zcash Testnet"


def _unknown_branch(tx):
    tx["branch_id"] = 0xC2D6D0B4


def _reserved_flags(tx):
    tx["ironwood_flags"] |= 8


def _no_spend(tx):
    tx["ironwood"] = [a for a in tx["ironwood"] if a["spend"] is None]


def _restricted_pool(tx):
    tx["ironwood_flags"] &= 3


def _wrong_pool(tx):
    tx["orchard"], tx["ironwood"] = tx["ironwood"], []


def _huge_amount(tx):
    _paid(tx)["amount"] = 2**64 - 1


def _huge_input(tx):
    _own(tx)["spend"]["amount"] = 2**63


def _truncated(tx):
    _paid(tx)["encoded"] = _paid(tx)["encoded"][:-2]


@pytest.mark.parametrize(
    "tamper, error",
    [
        (_lower_amount, "amount mismatch"),
        (_hide_as_change, "output mismatch"),
        (_other_memo, "note mismatch"),
        (_missing_memo, "note mismatch"),
        (_other_address, "Address does not match"),
        (_other_seed, "mismatch|encoding"),
        (_undisclosed_spend, "amount mismatch"),
        (_higher_input, "amount mismatch"),
        (_other_alpha, "signing key|encoding"),
        (_other_rho, "does not belong|encoding"),
        (_other_account, "does not belong"),
        (_other_testnet, "does not belong"),
        (_unknown_branch, "consensus branch"),
        (_reserved_flags, "flags"),
        (_no_spend, "No input|exceed"),
        (_restricted_pool, "does not accept"),
        (_wrong_pool, "mismatch|does not belong"),
        (_huge_amount, "Invalid amount"),
        (_huge_input, "Invalid amount"),
        (_truncated, "encoding"),
    ],
    ids=lambda x: x.__name__ if callable(x) else "",
)
def test_lying_host(session: Session, tamper, error: str):
    """Nothing the host claims is believed, and nobody is asked to confirm it."""
    tx = copy.deepcopy(VECTORS["send"])
    tamper(tx)
    screens: list[str] = []
    with pytest.raises(TrezorFailure, match=error):
        _sign(session, tx, screens)
    assert not screens


# cv_net, nullifier, rk, cmx, epk, enc_ciphertext, out_ciphertext
@pytest.mark.parametrize("offset", [0, 32, 64, 96, 128, 160, 739])
def test_modified_action(session: Session, offset: int):
    tx = copy.deepcopy(VECTORS["send"])
    action = next((a for a in tx["ironwood"] if a["spend"] and a["memo"]), None)
    assert action is not None
    action["encoded"] = _flip(action["encoded"], offset)
    with pytest.raises(TrezorFailure):
        _sign(session, tx)


def test_foreign_transparent_input(session: Session):
    tx = copy.deepcopy(VECTORS["shield"])
    tx["inputs"][0]["address_n"][2] += 1
    with pytest.raises(TrezorFailure, match="does not belong"):
        _sign(session, tx)


def test_entered_address(session: Session):
    """The address is shown as the user knows it, if it leads to the same recipient."""
    tx = copy.deepcopy(VECTORS["send"])
    _paid(tx)["address"] = FOREIGN_ADDRESS
    screens: list[str] = []
    _sign(session, tx, screens)
    assert FOREIGN_ADDRESS in screens[0]


def test_transparent_output_amount(session: Session):
    """Coins which the host leaves out of the outputs show up in the fee."""
    tx = copy.deepcopy(VECTORS["deshield"])
    tx["outputs"][0]["amount"] = 1_000
    screens: list[str] = []
    _sign(session, tx, screens)
    assert len(screens) == 4
    assert _compact("0.00001 ZEC") in screens[1]
    assert "Unusuallyhigh" in screens[2] and _compact("0.00302 ZEC") in screens[2]
    assert _compact("0.00303 ZEC") in screens[3]
    assert _compact("0.00302 ZEC") in screens[3]

    tx["outputs"][0]["amount"] = 1_000_000
    with pytest.raises(TrezorFailure, match="exceed inputs"):
        _sign(session, tx)


def test_unknown_output_script(session: Session):
    tx = copy.deepcopy(VECTORS["deshield"])
    tx["outputs"][0]["script_pubkey"] = "6a04deadbeef"
    with pytest.raises(TrezorFailure, match="Unsupported output script"):
        _sign(session, tx)


@pytest.mark.parametrize(
    "name, screen",
    [
        (name, screen)
        for name in ("send", "send_hidden", "deshield", "mixed")
        for screen in range(len(EXPECTED[name]))
    ],
)
def test_cancel(session: Session, name: str, screen: int):
    """Refusing any of the screens stops the signing."""

    def flow():
        for _ in range(screen):
            yield
            session.debug.press_yes()
        yield
        session.debug.press_no()

    with session.test_ctx as client, pytest.raises(Cancelled):
        client.set_input_flow(flow())
        zcash.sign_shielded_tx(session, VECTORS[name])


@pytest.mark.parametrize("index", [0, 1])
@pytest.mark.parametrize("account", [0, 1])
def test_get_address(session: Session, account: int, index: int):
    assert zcash.get_address(session, account, index) == ADDRESSES[account][index]
    assert (
        zcash.get_address(session, account, index, show_display=True)
        == ADDRESSES[account][index]
    )


def test_get_viewing_key(session: Session):
    assert zcash.get_viewing_key(session, 0) == VIEWING_KEY


@pytest.mark.setup_client(mnemonic=MNEMONIC_SLIP39_BASIC_20_3of6)
def test_short_seed(session: Session):
    """ZIP 32 needs a seed of at least 32 bytes."""
    with pytest.raises(TrezorFailure, match="too short"):
        zcash.get_address(session, 0)
