"""
Signature digest of v6 transactions with shielded actions.

specification: https://zips.z.cash/zip-0229 and https://zips.z.cash/zip-0244
"""

from micropython import const
from typing import TYPE_CHECKING

from apps.common.writers import (
    write_bytes_fixed,
    write_bytes_unchecked,
    write_uint8,
    write_uint32_le,
    write_uint64_le,
)

from .hasher import SaplingHasher, TransparentHasher, blake_hash_writer_32

if TYPE_CHECKING:
    from buffer_types import AnyBytes

    from trezor.messages import ZcashTransparentInput, ZcashTransparentOutput

_TX_VERSION = const(6)
_OVERWINTERED = const(0x8000_0000)
_VERSION_GROUP_ID = const(0xD884_B698)

# Encoded action: cv_net, nullifier, rk, cmx, epk, enc_ciphertext, out_ciphertext
ACTION_LENGTH = const(820)


def tx_hash_personal(branch_id: int) -> bytes:
    from trezor.utils import empty_bytearray

    personal = empty_bytearray(16)
    write_bytes_fixed(personal, b"ZcashTxHash_", 12)
    write_uint32_le(personal, branch_id)
    return bytes(personal)


class ActionsHasher:
    """Digest of the actions in the Orchard or the Ironwood pool."""

    def __init__(self, ironwood: bool, flags: int, version: int = 6) -> None:
        if ironwood:
            self.personal = b"ZTxIdIronwd_Hash" if version == 7 else b"ZTxIdIronwd_H_v6"
            compact, memos, noncompact = (
                b"ZTxIdIrnActCH_v6",
                b"ZTxIdIrnActMH_v6",
                b"ZTxIdIrnActNH_v6",
            )
        else:
            self.personal = b"ZTxIdOrchardH_v7" if version == 7 else b"ZTxIdOrchardH_v6"
            compact, memos, noncompact = (
                b"ZTxIdOrcActCHash",
                b"ZTxIdOrcActMHash",
                b"ZTxIdOrcActNHash",
            )
        self.compact = blake_hash_writer_32(compact)
        self.memos = blake_hash_writer_32(memos)
        self.noncompact = blake_hash_writer_32(noncompact)
        self.flags = flags
        self.version = version
        self.empty = True
        # Amount which leaves the pool. It is not taken from the host.
        self.value_balance = 0

    def add_action(self, encoded: AnyBytes, spent: int, created: int) -> None:
        assert len(encoded) == ACTION_LENGTH
        data = memoryview(encoded)
        self.empty = False
        self.value_balance += spent - created

        write_bytes_unchecked(self.compact, data[32:64])  # nullifier
        write_bytes_unchecked(self.compact, data[96:212])  # cmx, epk, note
        write_bytes_unchecked(self.memos, data[212:724])  # memo
        write_bytes_unchecked(self.noncompact, data[0:32])  # cv_net
        write_bytes_unchecked(self.noncompact, data[64:96])  # rk
        write_bytes_unchecked(self.noncompact, data[724:820])  # tag, out_ciphertext

    def digest(self) -> bytes:
        # The anchor is authorizing data in v6, it is not a part of the digest.
        h = blake_hash_writer_32(self.personal)
        if not self.empty:
            write_bytes_fixed(h, self.compact.get_digest(), 32)
            write_bytes_fixed(h, self.memos.get_digest(), 32)
            write_bytes_fixed(h, self.noncompact.get_digest(), 32)
            write_uint8(h, self.flags)
            if self.version == 6:
                # signed 64-bit integer, v7 has it elsewhere
                write_uint64_le(h, self.value_balance & 0xFFFF_FFFF_FFFF_FFFF)
        return h.get_digest()


class ShieldedTxHasher:
    def __init__(
        self, branch_id: int, expiry: int, orchard_flags: int, ironwood_flags: int
    ) -> None:
        h = blake_hash_writer_32(b"ZTxIdHeadersHash")
        write_uint32_le(h, _TX_VERSION | _OVERWINTERED)
        write_uint32_le(h, _VERSION_GROUP_ID)
        write_uint32_le(h, branch_id)
        write_uint32_le(h, 0)  # lock_time
        write_uint32_le(h, expiry)
        self.header_digest = h.get_digest()

        self.personal = tx_hash_personal(branch_id)

        self.transparent = TransparentHasher()
        self.has_inputs = False
        self.orchard = ActionsHasher(False, orchard_flags)
        self.ironwood = ActionsHasher(True, ironwood_flags)

    def add_input(self, txi: ZcashTransparentInput, script_pubkey: AnyBytes) -> None:
        self.has_inputs = True
        self.transparent.add_input(txi, script_pubkey)  # type: ignore [is not assignable to parameter]

    def add_output(self, txo: ZcashTransparentOutput, script_pubkey: AnyBytes) -> None:
        self.transparent.add_output(txo, script_pubkey)  # type: ignore [is not assignable to parameter]

    def _digest(self, transparent_digest: bytes) -> bytes:
        h = blake_hash_writer_32(self.personal)
        write_bytes_fixed(h, self.header_digest, 32)
        write_bytes_fixed(h, transparent_digest, 32)
        write_bytes_fixed(h, SaplingHasher().digest(), 32)
        write_bytes_fixed(h, self.orchard.digest(), 32)
        write_bytes_fixed(h, self.ironwood.digest(), 32)
        return h.get_digest()

    def action_digest(self, _ironwood: bool, _index: int) -> bytes:
        """What a shielded spend signs, the same for all of them."""
        if self.has_inputs:
            return self._digest(self.transparent.sig_digest(None, None))
        # Without transparent inputs it is the transaction id, see S.2 in ZIP 244.
        return self._digest(self.transparent.digest())

    def input_digest(
        self, _index: int, txi: ZcashTransparentInput, script_pubkey: AnyBytes
    ) -> bytes:
        """What a transparent input signs."""
        return self._digest(self.transparent.sig_digest(txi, script_pubkey))  # type: ignore [is not assignable to parameter]
