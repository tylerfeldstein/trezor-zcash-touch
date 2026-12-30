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

"""Version 7 transactions and post-quantum addresses."""

import copy
import json
import os
from hashlib import sha256
from pathlib import Path

import pytest

from trezorlib import messages, zcash
from trezorlib.debuglink import DebugSession as Session
from trezorlib.exceptions import Cancelled, TrezorFailure

from ...common import COMMON_FIXTURES_DIR, MNEMONIC_SLIP39_BASIC_20_3of6
from .redpallas import verify
from .test_shielded import _compact, _sign

pytestmark = [
    pytest.mark.altcoin,
    pytest.mark.zcash,
    pytest.mark.models("t3w1"),
    pytest.mark.setup_client(mnemonic=" ".join(["all"] * 12)),
]

# What has to be on the screens, in this order. Nothing else may be confirmed.
EXPECTED = {
    "pq_send": ["FOREIGN", "0.004 ZEC", "0.0041 ZEC"],
    "pq_shield": ["0.00022 ZEC"],
    "pq_receive": ["OWN", "0.003 ZEC", "0.00304 ZEC"],
    "v7_send": ["u1", "0.004 ZEC", "Version 7", "0.00402 ZEC"],
    "v7_mixed": [
        "t1",
        "0.00111 ZEC",
        "FOREIGN",
        "0.00222 ZEC",
        # The own post-quantum output is change here, because the same address is spent.
        "0.00358 ZEC",
    ],
}

# Made by `zcash-bridge vectors`, i.e. by the official libraries, with their digests and
# the hashes of their post-quantum signatures.
SIGNATURES_DIR = os.environ.get("SAFE7_ZCASH_DIR")
if SIGNATURES_DIR:
    VECTORS = {
        name: json.loads((Path(SIGNATURES_DIR) / f"{name}.json").read_text())
        for name in EXPECTED
    }
else:
    VECTORS = json.loads((COMMON_FIXTURES_DIR / "zcash" / "v7.json").read_text())

# from `zcash-bridge pq-address`
FOREIGN = "tu1sxxcnv3ag56u2mp3jt3wmqt00fgjvf7tkc40axyc4dz6l7y2ufpfx7jhtyzc2zclw39ttfm8ekv500uc5umz33sd"
OWN = [
    "tu1c7hjslqxkqrlnex7ev0kz43nm4s7aru69dxkkq09vwy2s9wxlecymp6rysl86cq4nheej8z5yhnn4rz8dclsq4tm",
    "tu1wp8mx0r3yd06hfxhrvcan0fgljhwefaza00972yksrh37paww4svvyp56rlasakwwwmr39x0wv6f2x5mysaa56xv",
]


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
        expected = {"FOREIGN": FOREIGN, "OWN": OWN[0]}.get(expected, expected)
        assert _compact(expected) in screen

    # exactly our own inputs are signed
    expected_items = [("PQ_INPUT", i) for i in range(len(tx["pq_inputs"]))]
    expected_items += [("INPUT", i) for i in range(len(tx["inputs"]))]
    for kind in ("orchard", "ironwood"):
        expected_items += [
            (kind.upper(), i)
            for i, action in enumerate(tx[kind])
            if action["spend"] is not None
        ]
    assert [(s.type.name, s.index) for s in signatures] == expected_items

    for s in signatures:
        if s.type == messages.ZcashTxItemType.PQ_INPUT:
            assert len(s.signature) == 7812
            digest = sha256(s.signature).hexdigest()
            assert digest == tx["pq_signature_hashes"][s.index]
        elif s.type != messages.ZcashTxItemType.INPUT:
            kind = s.type.name
            rk = bytes.fromhex(tx[kind.lower()][s.index]["encoded"])[64:96]
            # each one is different in version 7
            assert len(set(tx["sighashes"][kind])) == len(tx[kind.lower()])
            for i, sighash in enumerate(tx["sighashes"][kind]):
                is_valid = verify(rk, s.signature, bytes.fromhex(sighash))
                assert is_valid == (i == s.index)

    if SIGNATURES_DIR:
        # `zcash-bridge finish` verifies all of them
        result = [
            {"type": s.type.name, "index": s.index, "signature": s.signature.hex()}
            for s in signatures
        ]
        path = Path(SIGNATURES_DIR) / f"{name}.signatures.json"
        path.write_text(json.dumps(result))


def test_largest(session: Session):
    """Many post-quantum inputs have to fit into memory."""
    tx = copy.deepcopy(VECTORS["pq_send"])
    tx["pq_inputs"] *= 5
    tx["pq_outputs"] = [tx["pq_outputs"][0]] * 11 + [tx["pq_outputs"][1]]
    tx["pq_outputs"] += [{**tx["pq_outputs"][-1], "amount": 0}] * 33
    screens: list[str] = []
    signatures = _sign(session, tx, screens)
    assert len(screens) == 11 * 2 + 1
    assert [s.index for s in signatures] == list(range(5))
    assert len({s.signature for s in signatures}) == 5

    tx["pq_outputs"].append(tx["pq_outputs"][-1])
    with pytest.raises(TrezorFailure, match="too large"):
        _sign(session, tx)


def _lower_version(tx):
    tx["version"] = 6


def _unknown_version(tx):
    tx["version"] = 8


def _earlier_branch(tx):
    tx["branch_id"] = 0x77190AD9


def _other_scheme(tx):
    tx["pq_outputs"][0]["scheme"] = 2


def _short_commitment(tx):
    tx["pq_outputs"][0]["commitment"] = tx["pq_outputs"][0]["commitment"][2:]


def _short_txid(tx):
    tx["pq_inputs"][0]["prev_hash"] = tx["pq_inputs"][0]["prev_hash"][2:]


def _huge_output(tx):
    tx["pq_outputs"][0]["amount"] = 2**63


def _huge_input(tx):
    tx["pq_inputs"][0]["amount"] = 2**64 - 1


def _higher_output(tx):
    tx["pq_outputs"][0]["amount"] += 1_000_000


def _no_input(tx):
    tx["pq_inputs"] = []


def _other_address(tx):
    tx["pq_outputs"][0]["address"] = tx["addresses"]["other"]


def _shielded_address(tx):
    tx["pq_outputs"][0]["address"] = VECTORS["v7_send"]["ironwood"][0]["address"] or (
        "u1qne4zajqqedjz599jp977y2rgecqtrygjxuj03c04r5q2v6qk5p7fnv9xwvzkqnau3067070sma"
        "an33ly70su6cry8lfxl4crgqxkt5r"
    )


def _expired_address(tx):
    tx["pq_outputs"][0]["address"] = tx["addresses"]["expires_sooner"]


def _address_with_time(tx):
    tx["pq_outputs"][0]["address"] = tx["addresses"]["expires_at_time"]


def _no_expiry(tx):
    tx["expiry"] = 0
    tx["pq_outputs"][0]["address"] = tx["addresses"]["expires_later"]


@pytest.mark.parametrize(
    "tamper, error",
    [
        (_lower_version, "need version 7"),
        (_unknown_version, "Unsupported transaction version"),
        (_earlier_branch, "needs NU8"),
        (_other_scheme, "Unsupported post-quantum output"),
        (_short_commitment, "Unsupported post-quantum output"),
        (_short_txid, "Invalid previous transaction"),
        (_huge_output, "Invalid amount"),
        (_huge_input, "Invalid amount"),
        (_higher_output, "exceed inputs"),
        (_no_input, "No input"),
        (_other_address, "does not match"),
        (_shielded_address, "does not match"),
        (_expired_address, "expires"),
        (_address_with_time, "unsupported conditions"),
        (_no_expiry, "expires"),
    ],
    ids=lambda x: x.__name__ if callable(x) else "",
)
def test_lying_host(session: Session, tamper, error: str):
    tx = copy.deepcopy(VECTORS["pq_send"])
    tamper(tx)
    screens: list[str] = []
    with pytest.raises(TrezorFailure, match=error):
        _sign(session, tx, screens)
    assert not screens


@pytest.mark.parametrize(
    "key, field",
    [
        ("pq_inputs", "prev_hash"),
        ("pq_inputs", "prev_index"),
        ("pq_inputs", "amount"),
        ("pq_inputs", "sequence"),
        ("pq_outputs", "amount"),
        ("pq_outputs", "commitment"),
        (None, "expiry"),
    ],
)
def test_signature_commits(session: Session, key: str | None, field: str):
    """What the device cannot check changes the signature, so that the lie is useless."""
    tx = copy.deepcopy(VECTORS["pq_send"])
    item = tx if key is None else tx[key][0]
    if isinstance(item[field], str):
        item[field] = "ff" + item[field][2:]
    else:
        item[field] ^= 1
    (signature,) = _sign(session, tx)
    assert sha256(signature.signature).hexdigest() != tx["pq_signature_hashes"][0]


@pytest.mark.parametrize("name", ["plain", "with_orchard", "expires_later"])
def test_entered_address(session: Session, name: str):
    """The address is shown as the user knows it, if it leads to the same output."""
    tx = copy.deepcopy(VECTORS["pq_send"])
    address = tx["addresses"][name]
    tx["pq_outputs"][0]["address"] = address
    screens: list[str] = []
    _sign(session, tx, screens)
    # a long address continues on the next page
    shown = screens[0].replace(_compact("Post-quantum address"), "")
    assert address.startswith(shown) and len(shown) > 80


def test_own_output_is_not_change(session: Session):
    """Without a spent post-quantum coin the own address is shown (ZIP 333)."""
    screens: list[str] = []
    _sign(session, VECTORS["pq_receive"], screens)
    assert _compact("of this wallet") in screens[0]


def test_other_account_is_not_change(session: Session):
    """The change of the vector belongs to account 0, not to account 1."""
    tx = copy.deepcopy(VECTORS["pq_send"])
    tx["account"] = 1
    screens: list[str] = []
    _sign(session, tx, screens)
    assert len(screens) == 5
    assert OWN[0] in screens[2]
    assert "ofthiswallet" not in screens[2]


@pytest.mark.parametrize(
    "name, screen",
    [(name, i) for name in EXPECTED for i in range(len(EXPECTED[name]))],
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


@pytest.mark.parametrize("account", [0, 1])
def test_get_address(session: Session, account: int):
    for show_display in (False, True):
        response = zcash.get_pq_address(session, account, show_display=show_display)
        assert response.address == OWN[account]
        assert response.pq_public_key is not None
        assert len(response.pq_public_key) == 40


def test_single_address(session: Session):
    with pytest.raises(TrezorFailure, match="only one post-quantum address"):
        session.call(
            messages.ZcashGetAddress(account=0, address_index=1, post_quantum=True)
        )


@pytest.mark.setup_client(mnemonic=MNEMONIC_SLIP39_BASIC_20_3of6)
def test_short_seed(session: Session):
    with pytest.raises(TrezorFailure, match="too short"):
        zcash.get_pq_address(session, 0)
