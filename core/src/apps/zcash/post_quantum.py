"""
Post-quantum transparent outputs (ZIP 273) and their addresses (ZIP 333).

An output commits to a script. Ours is always the public key of the account, followed by
OP_CHECKPQSIG.
"""

from micropython import const
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from buffer_types import AnyBytes

    from apps.common.coininfo import CoinInfo

SCHEME_BONSAI = const(1)
FORMAT = const(0)
COMMITMENT_LENGTH = const(32)
_PUBLIC_KEY_LENGTH = const(40)
_OP_CHECKPQSIG = const(0xBA)


def commitment(public_key: AnyBytes) -> bytes:
    """What an output has to contain to be spent with this key."""
    from trezor.crypto.hashlib import blake2b

    assert len(public_key) == _PUBLIC_KEY_LENGTH
    h = blake2b(outlen=32, personal=b"ZcashIP273Script")
    h.update(bytes([_PUBLIC_KEY_LENGTH]))
    h.update(public_key)
    h.update(bytes([_OP_CHECKPQSIG]))
    return h.digest()


def receiver(output_commitment: AnyBytes) -> bytes:
    """Item of a unified address."""
    return bytes([SCHEME_BONSAI]) + output_commitment


def encode_address(output_commitment: AnyBytes, coin: CoinInfo) -> str:
    """Address with a single, post-quantum receiver.

    ZIP 333 forbids to combine it with a shielded receiver which is already in use.
    """
    from .unified_addresses import PREFIXES_TRANSPARENT, Typecode, encode_items

    return encode_items(
        {Typecode.PQ: receiver(output_commitment)},
        PREFIXES_TRANSPARENT[coin.coin_name],
    )
