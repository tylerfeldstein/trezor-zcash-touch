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

from __future__ import annotations

import json
import typing as t

import click

from .. import messages, zcash
from . import with_session

if t.TYPE_CHECKING:
    from ..transport.session import Session

COINS = click.Choice(["Zcash", "Zcash Testnet"])


@click.group(name="zcash")
def cli() -> None:
    """Shielded and post-quantum Zcash commands."""


@cli.command()
@click.option("-a", "--account", type=int, default=0, help="Account number, from 0")
@click.option("-i", "--index", type=int, default=0, help="Address number, from 0")
@click.option("-c", "--coin", type=COINS, default="Zcash")
@click.option("-d", "--show-display", is_flag=True)
@with_session
def get_address(
    session: Session, account: int, index: int, coin: str, show_display: bool
) -> str:
    """Get a shielded address."""
    return zcash.get_address(session, account, index, coin, show_display)


@cli.command()
@click.option("-a", "--account", type=int, default=0, help="Account number, from 0")
@click.option("-c", "--coin", type=COINS, default="Zcash")
@click.option("-d", "--show-display", is_flag=True)
@with_session
def get_pq_address(
    session: Session, account: int, coin: str, show_display: bool
) -> dict[str, str]:
    """Get the post-quantum address, and the public key needed for spending.

    Payments to it are public, like those to other transparent addresses.
    """
    response = zcash.get_pq_address(session, account, coin, show_display)
    assert response.pq_public_key is not None
    return {
        "address": response.address,
        "public_key": response.pq_public_key.hex(),
    }


@cli.command()
@click.option("-a", "--account", type=int, default=0, help="Account number, from 0")
@click.option("-c", "--coin", type=COINS, default="Zcash")
@with_session
def get_viewing_key(session: Session, account: int, coin: str) -> str:
    """Get the viewing key of a shielded account.

    Keep it private. It cannot spend, but it reveals all payments and memos.
    """
    return zcash.get_viewing_key(session, account, coin)


@cli.command()
@click.argument("tx", type=click.File("r"))
@with_session
def sign_tx(session: Session, tx: t.TextIO) -> str:
    """Sign a shielded or post-quantum transaction.

    TX is the JSON file made by `zcash-bridge export`. Save the output to a file, and
    pass it to `zcash-bridge finish`.
    """
    signatures = zcash.sign_shielded_tx(session, json.load(tx))
    return json.dumps(
        [
            {
                "type": messages.ZcashTxItemType(s.type).name,
                "index": s.index,
                "signature": s.signature.hex(),
            }
            for s in signatures
        ],
        indent=2,
    )
