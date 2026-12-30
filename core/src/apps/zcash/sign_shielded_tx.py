"""
Signing of v6 transactions with shielded inputs or outputs, and of v7 transactions.

The host is not trusted. It sends every part of the transaction once, along with the
secrets that open the commitments inside. The device checks that the actions do what the
host claims, computes the digest and the fee itself, and signs only after the user has
confirmed all payments. Nothing is signed blindly.
"""

from micropython import const
from typing import TYPE_CHECKING

import trezorzcash
from trezor.enums import ZcashTxItemType
from trezor.wire import DataError

if TYPE_CHECKING:
    from buffer_types import AnyBytes

    from trezor.messages import (
        ZcashAction,
        ZcashPqInput,
        ZcashPqOutput,
        ZcashSignedShieldedTx,
        ZcashSignShieldedTx,
        ZcashTransparentInput,
        ZcashTransparentOutput,
    )

    from apps.common.coininfo import CoinInfo
    from apps.common.keychain import Keychain

    from .shielded import ShieldedKeychain

# Shielded v6 transactions exist since NU6.3 and stay valid in NU7 and NU8 (ZIP 280).
# A later upgrade may change the format, so it has to be added here explicitly.
_BRANCH_NU8 = const(0x42E1_3092)
BRANCH_IDS = (0x37A5_165B, 0x7719_0AD9, _BRANCH_NU8)
_MAX_MONEY = const(21_000_000 * 100_000_000)
MAX_ITEMS = const(50)  # all kinds together
_MAX_ADDRESS_INDEX = const(1_000_000)
_FLAG_CROSS_ADDRESS = const(0b100)
# The last one is for the short-lived addresses of ZIP 320. An app needs them to pay an
# address which accepts only transparent coins.
_PATTERN_INPUT = "m/44'/coin_type'/account'/[0,1,2]/address_index"

# ZIP 317, reduced by ZIP 2009 between NU7 and NU8
_MARGINAL_FEE = const(1_000)
_MARGINAL_FEE_BEFORE_NU8 = const(5_000)
_GRACE_ACTIONS = const(2)
_HIGH_FEE_FACTOR = const(5)
# Sizes in v7, where an action stands for 800 bytes of post-quantum inputs. Other inputs
# count five times.
_PQ_INPUT_SIZE = const(7_903)
_P2PKH_INPUT_SIZE = const(151)
_P2PKH_OUTPUT_SIZE = const(34)
_PQ_OUTPUT_SIZE = const(42)


class Payment:
    """Output which the user has to confirm."""

    def __init__(
        self,
        address: str,
        amount: int,
        description: str,
        memo: bytes | None = None,
        recoverable: bool = True,
    ) -> None:
        self.address = address
        self.amount = amount
        self.description = description
        self.memo = memo
        self.recoverable = recoverable


async def sign_shielded_tx(msg: ZcashSignShieldedTx) -> ZcashSignedShieldedTx:
    import gc

    from .shielded import get_keychain

    _check_header(msg)
    # What stays until the end is then stored next to each other. See advance().
    gc.collect()
    with await get_keychain(msg.coin_name, msg.account) as keychain:
        with get_transparent_keychain(keychain) as transparent_keychain:
            signer = Signer(msg, keychain, transparent_keychain)
            await signer.load()
            await signer.confirm()
            await signer.send_pq_signatures()
            return signer.sign()


def _check_header(msg: ZcashSignShieldedTx) -> None:
    if msg.branch_id not in BRANCH_IDS:
        raise DataError("Unsupported consensus branch")
    if msg.version == 7:
        if msg.branch_id != _BRANCH_NU8:
            raise DataError("Version 7 needs NU8")
    elif msg.version != 6:
        raise DataError("Unsupported transaction version")
    elif msg.pq_inputs_count + msg.pq_outputs_count:
        raise DataError("Post-quantum addresses need version 7")
    elif msg.orchard_count + msg.ironwood_count == 0:
        raise DataError("No shielded actions")
    if count_items(msg) > MAX_ITEMS:
        raise DataError("Transaction is too large")
    # The higher bits are reserved and have to be zero.
    if msg.orchard_flags > 0b011 or msg.ironwood_flags > 0b111:
        raise DataError("Invalid flags")


def count_items(tx: ZcashSignShieldedTx) -> int:
    return (
        tx.inputs_count
        + tx.pq_inputs_count
        + tx.outputs_count
        + tx.pq_outputs_count
        + tx.orchard_count
        + tx.ironwood_count
    )


def get_transparent_keychain(keychain: ShieldedKeychain) -> Keychain:
    from apps.common.keychain import Keychain
    from apps.common.paths import PathSchema

    schema = PathSchema.parse(_PATTERN_INPUT, keychain.coin.slip44)
    return Keychain(keychain.seed, "secp256k1", [schema])


def _check_amount(amount: int) -> int:
    if amount > _MAX_MONEY:
        raise DataError("Invalid amount")
    return amount


class Signer:
    def __init__(
        self,
        tx: ZcashSignShieldedTx,
        keychain: ShieldedKeychain,
        transparent_keychain: Keychain,
    ) -> None:
        from trezor.ui.layouts.progress import progress

        self.tx = tx
        self.keychain = keychain
        self.transparent_keychain = transparent_keychain
        self.coin: CoinInfo = keychain.coin
        self.fvk = keychain.full_viewing_key(tx.account)
        header = (tx.branch_id, tx.expiry, tx.orchard_flags, tx.ironwood_flags)
        if tx.version == 7:
            from .v7_hasher import V7TxHasher

            self.hasher = V7TxHasher(*header, tx.pq_inputs_count, tx.pq_outputs_count)
        else:
            from .shielded_hasher import ShieldedTxHasher

            self.hasher = ShieldedTxHasher(*header)

        self.payments: list[Payment] = []
        self.inputs: list[ZcashTransparentInput] = []
        self.pq_inputs: list[ZcashPqInput] = []
        # what our post-quantum outputs contain
        self.pq_commitment = b""
        # (type, index, alpha, rk) of the notes to be spent
        self.spends: list[tuple[ZcashTxItemType, int, AnyBytes, bytes]] = []
        self.total_in = 0
        self.total_out = 0
        self.total_change = 0
        # pools in which a note was sent to another address
        self.cross_address: set[ZcashTxItemType] = set()

        self.progress = progress("Checking transaction...")
        self.steps = count_items(tx)
        self.step = 0

    def advance(self) -> None:
        import gc

        # Without this, what we keep ends up scattered between garbage. In a large
        # transaction no space is left in one piece for the confirmation screens.
        gc.collect()

        self.step += 1
        self.progress.report(1000 * self.step // self.steps)

    async def load(self) -> None:
        """Verify all parts of the transaction, and collect what is to be confirmed."""
        from trezor.messages import (
            ZcashAction,
            ZcashPqInput,
            ZcashPqOutput,
            ZcashTransparentInput,
            ZcashTransparentOutput,
            ZcashTxItemRequest,
        )
        from trezor.wire.context import call

        tx = self.tx
        self.progress.report(0)
        if tx.pq_inputs_count + tx.pq_outputs_count:
            from .post_quantum import commitment

            self.pq_commitment = commitment(self.keychain.pq_public_key(tx.account))
        for index in range(tx.inputs_count):
            request = ZcashTxItemRequest(type=ZcashTxItemType.INPUT, index=index)
            self.add_input(await call(request, ZcashTransparentInput))
            self.advance()
        for index in range(tx.pq_inputs_count):
            request = ZcashTxItemRequest(type=ZcashTxItemType.PQ_INPUT, index=index)
            self.add_pq_input(await call(request, ZcashPqInput))
            self.advance()
        for index in range(tx.outputs_count):
            request = ZcashTxItemRequest(type=ZcashTxItemType.OUTPUT, index=index)
            self.add_output(await call(request, ZcashTransparentOutput))
            self.advance()
        for index in range(tx.pq_outputs_count):
            request = ZcashTxItemRequest(type=ZcashTxItemType.PQ_OUTPUT, index=index)
            self.add_pq_output(await call(request, ZcashPqOutput))
            self.advance()
        for item_type, count in (
            (ZcashTxItemType.ORCHARD, tx.orchard_count),
            (ZcashTxItemType.IRONWOOD, tx.ironwood_count),
        ):
            for index in range(count):
                request = ZcashTxItemRequest(type=item_type, index=index)
                action = await call(request, ZcashAction)
                self.add_action(item_type, index, action)
                self.advance()

        self.check()

    def check(self) -> None:
        """Checks which need the whole transaction."""
        # Orchard only lets coins out, or back to the address from which they came. The
        # network enforces it, but the official crate asks signers to check it as well.
        for item_type, flags in (
            (ZcashTxItemType.ORCHARD, self.tx.orchard_flags),
            (ZcashTxItemType.IRONWOOD, self.tx.ironwood_flags),
        ):
            if item_type in self.cross_address and not flags & _FLAG_CROSS_ADDRESS:
                raise DataError("Pool does not accept payments")

        if not self.inputs and not self.pq_inputs and not self.spends:
            raise DataError("No input belongs to this account")
        if self.total_in > _MAX_MONEY or self.total_out > self.total_in:
            raise DataError("Outputs exceed inputs")

    def script_pubkey(self, txi: ZcashTransparentInput) -> AnyBytes:
        from apps.bitcoin.common import ecdsa_hash_pubkey
        from apps.bitcoin.scripts import output_script_p2pkh

        node = self.transparent_keychain.derive(txi.address_n)
        return output_script_p2pkh(ecdsa_hash_pubkey(node.public_key(), self.coin))

    def add_input(self, txi: ZcashTransparentInput) -> None:
        from apps.common.paths import HARDENED

        path = txi.address_n
        if (
            len(path) != 5
            or path[0] != 44 | HARDENED
            or path[1] != self.coin.slip44 | HARDENED
            or path[2] != self.tx.account | HARDENED
            or path[3] not in (0, 1, 2)
            or path[4] > _MAX_ADDRESS_INDEX
        ):
            raise DataError("Input does not belong to this account")
        if len(txi.prev_hash) != 32:
            raise DataError("Invalid previous transaction")

        # The signature commits to the amounts, so a false one makes it invalid.
        self.total_in += _check_amount(txi.amount)
        self.hasher.add_input(txi, self.script_pubkey(txi))
        self.inputs.append(txi)

    def add_output(
        self,
        txo: ZcashTransparentOutput,
        address: str | None = None,
        is_own: bool = False,
    ) -> None:
        self.total_out += _check_amount(txo.amount)
        self.hasher.add_output(txo, txo.script_pubkey)
        self.payments.append(
            Payment(
                address or transparent_address(txo.script_pubkey, self.coin),
                txo.amount,
                "Public address of this wallet" if is_own else "Public address",
            )
        )

    def add_pq_input(self, txi: ZcashPqInput) -> None:
        from .v7_hasher import V7TxHasher

        assert isinstance(self.hasher, V7TxHasher)
        if len(txi.prev_hash) != 32:
            raise DataError("Invalid previous transaction")

        # The signature commits to the amounts and to our own address, so it is invalid
        # if the output has another amount or belongs to someone else.
        self.total_in += _check_amount(txi.amount)
        self.hasher.add_pq_input(txi, self.pq_commitment)
        self.pq_inputs.append(txi)

    def add_pq_output(self, txo: ZcashPqOutput) -> None:
        from .post_quantum import (
            COMMITMENT_LENGTH,
            SCHEME_BONSAI,
            encode_address,
            receiver,
        )
        from .unified_addresses import Typecode
        from .v7_hasher import V7TxHasher

        assert isinstance(self.hasher, V7TxHasher)
        commitment = txo.commitment
        if txo.scheme != SCHEME_BONSAI or len(commitment) != COMMITMENT_LENGTH:
            raise DataError("Unsupported post-quantum output")

        amount = _check_amount(txo.amount)
        self.total_out += amount
        self.hasher.add_pq_output(amount, commitment)

        is_own = commitment == self.pq_commitment
        if is_own and self.pq_inputs:
            # ZIP 333: change goes back to the address from which the coins came
            self.total_change += amount
            return

        address = txo.address
        if address is None:
            address = encode_address(commitment, self.coin)
        else:
            _check_unified_address(
                address, Typecode.PQ, receiver(commitment), self.coin, self.tx.expiry
            )
        self.payments.append(
            Payment(
                address,
                amount,
                (
                    "Post-quantum address of this wallet"
                    if is_own
                    else "Post-quantum address"
                ),
            )
        )

    def add_action(
        self, item_type: ZcashTxItemType, index: int, action: ZcashAction
    ) -> None:
        from .shielded import encode_receiver
        from .unified_addresses import Typecode

        ironwood = item_type == ZcashTxItemType.IRONWOOD
        memo = action.memo
        spend = action.spend
        spent = 0
        spend_args = None
        if spend is not None:
            spent = _check_amount(spend.amount)
            spend_args = (
                spend.recipient,
                spent,
                spend.rho,
                spend.rseed,
                spend.alpha,
            )
        amount = _check_amount(action.amount)

        # Everything used below was sent by the host, and is proved here to match the
        # encoded action, which is what gets signed.
        try:
            owner, recoverable, found_memo = trezorzcash.verify_action(
                ironwood,
                self.fvk,
                action.encoded,
                action.rcv,
                spend_args,
                (action.recipient, amount, action.rseed, memo),
            )
        except ValueError as e:
            raise DataError(str(e))

        if memo is not None and not memo:
            # The app did not tell the memo, so it was read from the encrypted note.
            memo = found_memo

        if amount and (spend is None or spend.recipient != action.recipient):
            self.cross_address.add(item_type)

        pool = self.hasher.ironwood if ironwood else self.hasher.orchard
        pool.add_action(action.encoded, spent, amount)
        self.total_in += spent
        self.total_out += amount

        if spend is not None:
            rk = bytes(memoryview(action.encoded)[64:96])
            self.spends.append((item_type, index, spend.alpha, rk))

        if owner == trezorzcash.INTERNAL:
            # Change addresses are never shown to anyone, so it has to be our change.
            self.total_change += amount
            return
        if memo is not None:
            # Most of the 512 bytes are padding, do not keep it for each payment.
            memo = None if _is_memo_empty(memo) else _strip_memo(memo)
        if amount == 0 and memo is None:
            # Padding, which hides the number of real outputs.
            return

        if action.address is not None:
            address = action.address
            _check_unified_address(
                address,
                Typecode.ORCHARD,
                action.recipient,
                self.coin,
                self.tx.expiry,
            )
        else:
            address = encode_receiver(action.recipient, self.coin)
        is_own = owner == trezorzcash.EXTERNAL
        self.payments.append(
            Payment(
                address,
                amount,
                "Shielded address of this wallet" if is_own else "Shielded address",
                memo,
                recoverable or is_own,
            )
        )

    async def confirm(self) -> None:
        import gc

        from trezor import TR, workflow
        from trezor.ui.layouts import confirm_output, confirm_total, show_warning

        for index, payment in enumerate(self.payments):
            await confirm_output(
                payment.address,
                self._format(payment.amount),
                output_index=index if len(self.payments) > 1 else None,
                description=payment.description,
            )
            if payment.memo is not None:
                await _confirm_memo(payment.memo)
            if not payment.recoverable:
                await show_warning(
                    "zcash_unrecoverable",
                    "The app hid this payment from your history. You will not see it "
                    "after restoring the wallet.",
                )
            gc.collect()

        fee = self.total_in - self.total_out
        tx = self.tx
        actions = _transparent_actions(tx) + tx.orchard_count + tx.ironwood_count
        marginal_fee = (
            _MARGINAL_FEE if tx.branch_id == _BRANCH_NU8 else _MARGINAL_FEE_BEFORE_NU8
        )
        if fee > _HIGH_FEE_FACTOR * marginal_fee * max(actions, _GRACE_ACTIONS):
            await show_warning(
                "fee_over_threshold", TR.bitcoin__unusually_high_fee, self._format(fee)
            )

        await confirm_total(
            self._format(self.total_in - self.total_change),
            self._format(fee),
            title=None if self.payments else "Move own coins",
            account_title=TR.address_details__account_info,
            account_items=[
                (
                    TR.words__account,
                    f"{self.coin.coin_shortcut} Shielded #{tx.account + 1}",
                    False,
                )
            ],
        )
        # Signing takes long on the device, and needs nothing more from the user.
        workflow.autolock_interrupts_workflow = False

    def _format(self, amount: int) -> str:
        from trezor.strings import format_amount

        return f"{format_amount(amount, self.coin.decimals)} {self.coin.coin_shortcut}"

    async def send_pq_signatures(self) -> None:
        """Each fills most of a message, so they are sent one by one."""
        if not self.pq_inputs:
            return

        from trezor import TR
        from trezor.messages import ZcashPqSignature, ZcashPqSignatureAck
        from trezor.ui.layouts.progress import progress
        from trezor.wire.context import call

        from .v7_hasher import V7TxHasher

        assert isinstance(self.hasher, V7TxHasher)
        self.progress = progress(TR.progress__signing_transaction)
        self.progress.report(0)
        self.step = 0
        self.steps = len(self.pq_inputs)

        for index, txi in enumerate(self.pq_inputs):
            digest = self.hasher.pq_input_digest(index, txi, self.pq_commitment)
            signature = self.keychain.pq_sign(self.tx.account, digest)
            self.advance()
            await call(
                ZcashPqSignature(index=index, signature=signature), ZcashPqSignatureAck
            )
            del signature

    def sign(self) -> ZcashSignedShieldedTx:
        from trezor import TR
        from trezor.messages import ZcashSignature, ZcashSignedShieldedTx
        from trezor.ui.layouts.progress import progress

        from apps.bitcoin.common import ecdsa_sign

        self.progress = progress(TR.progress__signing_transaction)
        self.progress.report(0)
        self.step = 0
        self.steps = len(self.inputs) + len(self.spends)

        signatures: list[ZcashSignature] = []
        for index, txi in enumerate(self.inputs):
            digest = self.hasher.input_digest(index, txi, self.script_pubkey(txi))
            node = self.transparent_keychain.derive(txi.address_n)
            signatures.append(
                ZcashSignature(
                    type=ZcashTxItemType.INPUT,
                    index=index,
                    signature=ecdsa_sign(node, digest),
                )
            )
            self.advance()

        for item_type, index, alpha, rk in self.spends:
            ironwood = item_type == ZcashTxItemType.IRONWOOD
            digest = self.hasher.action_digest(ironwood, index)
            signature = self.keychain.sign(self.tx.account, alpha, rk, digest)
            signatures.append(
                ZcashSignature(type=item_type, index=index, signature=signature)
            )
            self.advance()

        return ZcashSignedShieldedTx(signatures=signatures)


def transparent_address(script_pubkey: AnyBytes, coin: CoinInfo) -> str:
    from trezor.crypto import base58

    from apps.bitcoin.scripts import output_script_p2pkh, output_script_p2sh
    from apps.common import address_type

    for version, start, build in (
        (coin.address_type, 3, output_script_p2pkh),
        (coin.address_type_p2sh, 2, output_script_p2sh),
    ):
        pubkey_hash = bytes(script_pubkey[start : start + 20])
        if len(pubkey_hash) == 20 and build(pubkey_hash) == script_pubkey:
            return base58.encode_check(
                address_type.tobytes(version) + pubkey_hash, coin.b58_hash
            )
    raise DataError("Unsupported output script")


def _transparent_actions(tx: ZcashSignShieldedTx) -> int:
    """How much the transparent part counts for the fee (ZIP 317)."""
    if tx.version == 6:
        return max(tx.inputs_count, tx.outputs_count)
    inputs = (
        5 * _P2PKH_INPUT_SIZE * tx.inputs_count + _PQ_INPUT_SIZE * tx.pq_inputs_count
    )
    outputs = (
        _P2PKH_OUTPUT_SIZE * tx.outputs_count + _PQ_OUTPUT_SIZE * tx.pq_outputs_count
    )
    return max((inputs + 799) // 800, (outputs + 33) // 34)


def _check_unified_address(
    address: str, typecode: int, recipient: AnyBytes, coin: CoinInfo, expiry: int
) -> None:
    """Check that the address entered by the user is the one that gets paid."""
    from .unified_addresses import Typecode, decode

    items = decode(address, coin)
    if items.get(typecode) != recipient:
        raise DataError("Address does not match the output")
    if Typecode.EXPIRY_HEIGHT in items:
        limit = int.from_bytes(items[Typecode.EXPIRY_HEIGHT], "little")
        if not 0 < expiry <= limit:
            raise DataError("Address expires before the transaction")


def _is_memo_empty(memo: AnyBytes) -> bool:
    """No memo (ZIP 302), or an empty text."""
    return memo[0] in (0x00, 0xF6) and not any(memo[1:])


def _strip_memo(memo: AnyBytes) -> bytes:
    """Remove the padding after a memo (ZIP 302)."""
    length = len(memo)
    while length and memo[length - 1] == 0:
        length -= 1
    return bytes(memoryview(memo)[:length])


async def _confirm_memo(content: bytes) -> None:
    from trezor.ui.layouts import confirm_blob

    # The font does not have all characters. Show the bytes rather than hide something.
    if all(byte == 0x0A or 0x20 <= byte < 0x7F for byte in content):
        await confirm_blob("zcash_memo", "Memo", content.decode())
    else:
        await confirm_blob("zcash_memo", "Memo", content, "Not plain text")
