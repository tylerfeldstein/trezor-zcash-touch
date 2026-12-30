"""
Signature digest of v7 transactions.

specification: https://zips.z.cash/zip-0248

A transaction is a list of bundles, one for each pool. Each signature commits to all of
them, to the spent outputs, and to its own position.
"""

from micropython import const
from typing import TYPE_CHECKING

from apps.common.writers import (
    write_bytes_fixed,
    write_bytes_prefixed,
    write_compact_size,
    write_uint8,
    write_uint16_le,
    write_uint32_le,
    write_uint64_le,
)

from .hasher import TransparentHasher, blake_hash_writer_32, write_prevout
from .post_quantum import COMMITMENT_LENGTH, FORMAT, SCHEME_BONSAI
from .shielded_hasher import ActionsHasher, tx_hash_personal

if TYPE_CHECKING:
    from buffer_types import AnyBytes

    from trezor.messages import (
        ZcashPqInput,
        ZcashTransparentInput,
        ZcashTransparentOutput,
    )
    from trezor.utils import HashWriter, Writer

_HEADER = const(0x8000_0007)  # version and the overwintered flag
_VERSION_GROUP_ID = const(0x8787_A320)

_TRANSPARENT = const(0)
_ORCHARD = const(3)
_IRONWOOD = const(4)
_FEE = const(5)
_VARIANT = const(0)


def _write_bundle_id(w: Writer, bundle_type: int) -> None:
    write_compact_size(w, bundle_type)
    write_compact_size(w, _VARIANT)


def _write_pq_output(w: Writer, amount: int, commitment: AnyBytes) -> None:
    write_uint64_le(w, amount)
    write_uint8(w, FORMAT)
    write_uint8(w, SCHEME_BONSAI)
    write_bytes_fixed(w, commitment, COMMITMENT_LENGTH)


class V7TxHasher:
    """The post-quantum inputs have to be added before the post-quantum outputs."""

    def __init__(
        self,
        branch_id: int,
        expiry: int,
        orchard_flags: int,
        ironwood_flags: int,
        pq_inputs_count: int,
        pq_outputs_count: int,
    ) -> None:
        h = blake_hash_writer_32(b"ZTxIdHeadersH_v7")
        write_uint32_le(h, _HEADER)
        write_uint32_le(h, _VERSION_GROUP_ID)
        write_uint32_le(h, branch_id)
        write_uint32_le(h, expiry)
        self.header_digest = h.get_digest()
        self.personal = tx_hash_personal(branch_id)

        self.transparent = TransparentHasher()
        self.has_inputs = False
        # inputs - outputs, legacy and post-quantum together
        self.transparent_balance = 0
        self.orchard = ActionsHasher(False, orchard_flags, 7)
        self.ironwood = ActionsHasher(True, ironwood_flags, 7)

        self.pq_inputs_left = pq_inputs_count
        self.pq_outputs_left = pq_outputs_count
        self.has_pq = pq_inputs_count + pq_outputs_count > 0
        self.pq_spent = blake_hash_writer_32(b"ZTxPqSpentOutHsh")
        self.pq_effects = blake_hash_writer_32(b"ZTxIdPqTrnspHash")
        write_compact_size(self.pq_effects, pq_inputs_count)
        if not pq_inputs_count:
            write_compact_size(self.pq_effects, pq_outputs_count)

    def add_input(self, txi: ZcashTransparentInput, script_pubkey: AnyBytes) -> None:
        self.has_inputs = True
        self.transparent_balance += txi.amount
        self.transparent.add_input(txi, script_pubkey)  # type: ignore [is not assignable to parameter]

    def add_output(self, txo: ZcashTransparentOutput, script_pubkey: AnyBytes) -> None:
        self.transparent_balance -= txo.amount
        self.transparent.add_output(txo, script_pubkey)  # type: ignore [is not assignable to parameter]

    def add_pq_input(self, txi: ZcashPqInput, commitment: AnyBytes) -> None:
        self.has_inputs = True
        self.transparent_balance += txi.amount
        write_prevout(self.pq_effects, txi)  # type: ignore [is not assignable to parameter]
        write_uint32_le(self.pq_effects, txi.sequence)
        _write_pq_output(self.pq_spent, txi.amount, commitment)
        self.pq_inputs_left -= 1
        if not self.pq_inputs_left:
            # the outputs follow
            write_compact_size(self.pq_effects, self.pq_outputs_left)

    def add_pq_output(self, amount: int, commitment: AnyBytes) -> None:
        assert not self.pq_inputs_left
        self.transparent_balance -= amount
        _write_pq_output(self.pq_effects, amount, commitment)
        self.pq_outputs_left -= 1

    def _value_digest(self) -> bytes:
        """What each pool adds to, or takes from the transaction. The sum is zero."""
        orchard = self.orchard.value_balance
        ironwood = self.ironwood.value_balance
        h = blake_hash_writer_32(b"ZTxIdVPDeltaHash")
        for bundle_type, value in (
            (_TRANSPARENT, self.transparent_balance),
            (_ORCHARD, orchard),
            (_IRONWOOD, ironwood),
            (_FEE, -(self.transparent_balance + orchard + ironwood)),
        ):
            if value:
                _write_bundle_id(h, bundle_type)
                # signed 64-bit integer
                write_uint64_le(h, value & 0xFFFF_FFFF_FFFF_FFFF)
        return h.get_digest()

    def _transparent_digest(self) -> bytes:
        h = blake_hash_writer_32(b"ZTxIdTranspaH_v7")
        write_bytes_fixed(h, self.transparent.prevouts.get_digest(), 32)
        write_bytes_fixed(h, self.transparent.sequence.get_digest(), 32)
        write_bytes_fixed(h, self.transparent.outputs.get_digest(), 32)
        write_bytes_fixed(h, self.pq_effects.get_digest(), 32)
        if self.has_inputs:
            write_uint32_le(h, 0)  # lock_time
        return h.get_digest()

    def txid_digest(self) -> bytes:
        assert not self.pq_inputs_left and not self.pq_outputs_left

        effects = blake_hash_writer_32(b"ZTxIdEffBnd_Hash")
        if self.has_pq or not self.transparent.empty:
            _write_bundle_id(effects, _TRANSPARENT)
            write_bytes_fixed(effects, self._transparent_digest(), 32)
        for bundle_type, actions in (
            (_ORCHARD, self.orchard),
            (_IRONWOOD, self.ironwood),
        ):
            if not actions.empty:
                _write_bundle_id(effects, bundle_type)
                write_bytes_fixed(effects, actions.digest(), 32)

        h = blake_hash_writer_32(self.personal)
        write_bytes_fixed(h, self.header_digest, 32)
        write_bytes_fixed(h, self._value_digest(), 32)
        write_bytes_fixed(h, effects.get_digest(), 32)
        return h.get_digest()

    def _begin(self, bundle_type: int) -> HashWriter:
        h = blake_hash_writer_32(b"ZcashSigHash_v7_")
        write_uint8(h, 0)  # sighash variant
        write_bytes_fixed(h, self.txid_digest(), 32)
        write_bytes_fixed(h, self.transparent.amounts.get_digest(), 32)
        write_bytes_fixed(h, self.transparent.scriptpubkeys.get_digest(), 32)
        write_bytes_fixed(h, self.pq_spent.get_digest(), 32)
        _write_bundle_id(h, bundle_type)
        return h

    def action_digest(self, ironwood: bool, index: int) -> bytes:
        """What a shielded spend signs."""
        h = self._begin(_IRONWOOD if ironwood else _ORCHARD)
        write_uint16_le(h, index)
        return h.get_digest()

    def input_digest(
        self, index: int, txi: ZcashTransparentInput, script_pubkey: AnyBytes
    ) -> bytes:
        """What a transparent input signs."""
        h = self._begin(_TRANSPARENT)
        write_prevout(h, txi)  # type: ignore [is not assignable to parameter]
        write_uint64_le(h, txi.amount)
        write_bytes_prefixed(h, script_pubkey)
        write_uint32_le(h, txi.sequence)
        write_uint16_le(h, index)
        return h.get_digest()

    def pq_input_digest(
        self, index: int, txi: ZcashPqInput, commitment: AnyBytes
    ) -> bytes:
        """What a post-quantum input signs."""
        h = self._begin(_TRANSPARENT)
        write_bytes_fixed(h, b"ZTxPqSigContext_", 16)
        write_prevout(h, txi)  # type: ignore [is not assignable to parameter]
        _write_pq_output(h, txi.amount, commitment)
        write_uint32_le(h, txi.sequence)
        write_uint16_le(h, index)
        return h.get_digest()
