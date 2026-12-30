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

"""Shielded and post-quantum Zcash. Other transparent-only transactions are signed with `btc.sign_tx`."""

from __future__ import annotations

import typing as t

from . import messages

if t.TYPE_CHECKING:
    from .transport.session import Session


def get_address(
    session: Session,
    account: int,
    address_index: int = 0,
    coin_name: str = "Zcash",
    show_display: bool = False,
) -> str:
    """Get a unified address with a single, shielded receiver."""
    return session.call(
        messages.ZcashGetAddress(
            account=account,
            address_index=address_index,
            coin_name=coin_name,
            show_display=show_display,
        ),
        expect=messages.ZcashAddress,
    ).address


def get_pq_address(
    session: Session,
    account: int,
    coin_name: str = "Zcash",
    show_display: bool = False,
) -> messages.ZcashAddress:
    """Get the post-quantum address of the account, and its public key.

    The public key becomes known to everybody once the first coin is spent.
    """
    return session.call(
        messages.ZcashGetAddress(
            account=account,
            coin_name=coin_name,
            show_display=show_display,
            post_quantum=True,
        ),
        expect=messages.ZcashAddress,
    )


def get_viewing_key(session: Session, account: int, coin_name: str = "Zcash") -> str:
    """Get the unified full viewing key, which reveals all payments of the account."""
    return session.call(
        messages.ZcashGetViewingKey(account=account, coin_name=coin_name),
        expect=messages.ZcashViewingKey,
    ).viewing_key


def _action(data: dict[str, t.Any]) -> messages.ZcashAction:
    spend = data["spend"]
    memo = data["memo"]
    return messages.ZcashAction(
        encoded=bytes.fromhex(data["encoded"]),
        rcv=bytes.fromhex(data["rcv"]),
        spend=(
            messages.ZcashSpentNote(
                recipient=bytes.fromhex(spend["recipient"]),
                amount=spend["amount"],
                rho=bytes.fromhex(spend["rho"]),
                rseed=bytes.fromhex(spend["rseed"]),
                alpha=bytes.fromhex(spend["alpha"]),
            )
            if spend is not None
            else None
        ),
        recipient=bytes.fromhex(data["recipient"]),
        amount=data["amount"],
        rseed=bytes.fromhex(data["rseed"]),
        memo=bytes.fromhex(memo) if memo is not None else None,
        address=data["address"],
    )


def sign_shielded_tx(
    session: Session, tx: dict[str, t.Any]
) -> list[messages.ZcashSignature]:
    """Sign a transaction exported from a PCZT by the `zcash-bridge` tool.

    It has shielded or post-quantum parts, or both.
    """
    pq_inputs = tx.get("pq_inputs", [])
    pq_outputs = tx.get("pq_outputs", [])
    items = {
        messages.ZcashTxItemType.INPUT: [
            messages.ZcashTransparentInput(
                address_n=txi["address_n"],
                prev_hash=bytes.fromhex(txi["prev_hash"]),
                prev_index=txi["prev_index"],
                amount=txi["amount"],
                sequence=txi["sequence"],
            )
            for txi in tx["inputs"]
        ],
        messages.ZcashTxItemType.PQ_INPUT: [
            messages.ZcashPqInput(
                prev_hash=bytes.fromhex(txi["prev_hash"]),
                prev_index=txi["prev_index"],
                amount=txi["amount"],
                sequence=txi["sequence"],
            )
            for txi in pq_inputs
        ],
        messages.ZcashTxItemType.PQ_OUTPUT: [
            messages.ZcashPqOutput(
                amount=txo["amount"],
                scheme=txo["scheme"],
                commitment=bytes.fromhex(txo["commitment"]),
                address=txo["address"],
            )
            for txo in pq_outputs
        ],
        messages.ZcashTxItemType.OUTPUT: [
            messages.ZcashTransparentOutput(
                amount=txo["amount"],
                script_pubkey=bytes.fromhex(txo["script_pubkey"]),
            )
            for txo in tx["outputs"]
        ],
        messages.ZcashTxItemType.ORCHARD: [_action(a) for a in tx["orchard"]],
        messages.ZcashTxItemType.IRONWOOD: [_action(a) for a in tx["ironwood"]],
    }

    response = session.call(
        messages.ZcashSignShieldedTx(
            account=tx["account"],
            coin_name=tx["coin_name"],
            branch_id=tx["branch_id"],
            expiry=tx["expiry"],
            inputs_count=len(tx["inputs"]),
            outputs_count=len(tx["outputs"]),
            orchard_count=len(tx["orchard"]),
            orchard_flags=tx["orchard_flags"],
            ironwood_count=len(tx["ironwood"]),
            ironwood_flags=tx["ironwood_flags"],
            version=tx.get("version", 6),
            pq_inputs_count=len(pq_inputs),
            pq_outputs_count=len(pq_outputs),
        )
    )
    while isinstance(response, messages.ZcashTxItemRequest):
        response = session.call(items[response.type][response.index])
    signatures = []
    while isinstance(response, messages.ZcashPqSignature):
        signatures.append(
            messages.ZcashSignature(
                type=messages.ZcashTxItemType.PQ_INPUT,
                index=response.index,
                signature=response.signature,
            )
        )
        response = session.call(messages.ZcashPqSignatureAck())
    signed = messages.ZcashSignedShieldedTx.ensure_isinstance(response)
    return signatures + list(signed.signatures)
