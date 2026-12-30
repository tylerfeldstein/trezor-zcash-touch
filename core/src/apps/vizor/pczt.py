"""
Transactions sent by Vizor: a PCZT (ZIP 374) split into commands.

Everything received is checked and shown by the same code as in `apps.zcash`. This module
only reads the format.
"""

from micropython import const
from typing import TYPE_CHECKING

from trezor import utils
from trezor.enums import ZcashTxItemType
from trezor.wire import DataError

from .handler import StatusError, get_account, get_coin, read_path

if TYPE_CHECKING:
    from buffer_types import AnyBytes

    from trezor.messages import ZcashSignature

    from apps.common.coininfo import CoinInfo
    from apps.zcash.sign_shielded_tx import Signer

    from .handler import Exchange

_INS_HEADER = const(0x52)
_INS_INPUTS = const(0x53)
_INS_OUTPUTS = const(0x54)
_INS_SIGN_INPUT = const(0x55)
_INS_ORCHARD = const(0x56)
_INS_SIGN_ORCHARD = const(0x57)
_INS_IRONWOOD = const(0x58)
_INS_SIGN_IRONWOOD = const(0x59)

_P1_FIRST = const(0x00)
_P1_LAST = const(0x01)
_P1_NEXT = const(0x80)
_P2_FINISHED = const(0x01)

_STATUS_WRONG_P1P2 = const(0x6B00)
_STATUS_BAD_STATE = const(0xB007)

_PCZT_VERSION = const(2)
_TX_VERSION = const(6)
_VERSION_GROUP_ID = const(0xD884_B698)
_SIGHASH_ALL = const(1)
_NOTE_VERSION_IRONWOOD = const(3)
_EXTENSION_USER_ADDRESS = const(2)
_P2PKH_SCRIPT_LEN = const(25)
_FINGERPRINT_LEN = const(32)

_ENC_CIPHERTEXT_LEN = const(580)
_OUT_CIPHERTEXT_LEN = const(80)

# inputs, outputs, Orchard, Ironwood
_SECTIONS = const(4)


class Reader(utils.BufferReader):
    def uint(self, length: int) -> int:
        return int.from_bytes(self.read(length), "little")

    def optional_uint32(self) -> int | None:
        flag = self.get()
        if flag > 1:
            raise ValueError
        return self.uint(4) if flag else None

    def finish(self) -> None:
        if self.remaining_count():
            raise DataError("Unexpected data")


class Transaction:
    """What `Signer` needs to know. The host sends the counts and flags on the way."""

    def __init__(self, branch_id: int, expiry: int) -> None:
        self.version = 6
        self.account = -1
        self.branch_id = branch_id
        self.expiry = expiry
        self.inputs_count = 0
        self.outputs_count = 0
        self.pq_inputs_count = 0
        self.pq_outputs_count = 0
        self.orchard_count = 0
        self.orchard_flags = 0
        self.ironwood_count = 0
        self.ironwood_flags = 0


class Input:
    def __init__(
        self,
        address_n: list[int],
        prev_hash: bytes,
        prev_index: int,
        amount: int,
        sequence: int,
    ) -> None:
        self.address_n = address_n
        self.prev_hash = prev_hash
        self.prev_index = prev_index
        self.amount = amount
        self.sequence = sequence


class Output:
    def __init__(
        self,
        amount: int,
        script_pubkey: bytes,
        path: list[int] | None,
        address: str | None,
    ) -> None:
        self.amount = amount
        self.script_pubkey = script_pubkey
        self.path = path
        self.address = address


class SpentNote:
    def __init__(self, r: Reader) -> None:
        self.recipient = r.read(43)
        self.amount = r.uint(8)
        self.rho = r.read(32)
        self.rseed = r.read(32)
        self.alpha = r.read(32)


class Action:
    def __init__(self) -> None:
        self.encoded = b""
        self.spend: SpentNote | None = None
        self.recipient = b""
        self.amount = 0
        self.rseed = b""
        self.rcv = b""
        # The host does not tell the memo. It is read from the encrypted note.
        self.memo = b""
        self.address: str | None = None


async def sign_pczt(exchange: Exchange) -> bytes:
    from trezor import loop, workflow

    from . import restart

    # The progress is drawn without asking for the display.
    workflow.close_others()

    try:
        loader = Loader(exchange)
        signer = await loader.load()
        await signer.confirm()
        await _send_signatures(exchange, signer.sign().signatures)
    finally:
        # As after messages from other apps. A large transaction fragments the memory.
        loop.schedule(restart())
    return b""


async def _send_signatures(
    exchange: Exchange, signatures: list[ZcashSignature]
) -> None:
    """Answer the last command of the transaction, then requests for signatures."""
    instructions = {
        ZcashTxItemType.INPUT: _INS_SIGN_INPUT,
        ZcashTxItemType.ORCHARD: _INS_SIGN_ORCHARD,
        ZcashTxItemType.IRONWOOD: _INS_SIGN_IRONWOOD,
    }
    remaining: dict[tuple[int, int], AnyBytes] = {
        (instructions[s.type], s.index): s.signature for s in signatures
    }
    response: AnyBytes = b""
    while True:
        await exchange.answer(response)
        if not remaining:
            return
        command = await exchange.next_command()
        signature = remaining.pop((command[1], command[3]), None)
        if signature is None:
            raise StatusError(_STATUS_BAD_STATE)
        response = signature
        if command[1] == _INS_SIGN_INPUT:
            response = bytes(signature) + bytes([_SIGHASH_ALL])


class Loader:
    def __init__(self, exchange: Exchange) -> None:
        from trezor.ui.layouts.progress import progress

        self.exchange = exchange
        self.is_section_open = False
        self.items = 0

        self.progress = progress("Checking transaction...")
        self.progress.report(0)

        self.coin: CoinInfo
        self.tx: Transaction
        self._read_header()

        # Created when the first path tells the account.
        self.signer: Signer | None = None
        # Outputs received before that.
        self.outputs: list[Output] = []

    # Packets
    # =======

    async def _packet(self, ins: int, is_first: bool = False) -> Reader:
        """The next packet. The host gets an answer only when the last one was used."""
        exchange = self.exchange
        if is_first:
            if self.is_section_open:
                raise DataError("Unexpected data")
        elif not self.is_section_open:
            raise DataError("Missing data")

        from .handler import STATUS_OK

        exchange.answer_status(STATUS_OK)
        command = await exchange.next_command()
        if command[1] != ins:
            raise StatusError(_STATUS_BAD_STATE)
        p1 = command[2]
        if is_first:
            # There is a single packet if the section is empty.
            if p1 != _P1_FIRST:
                raise StatusError(_STATUS_WRONG_P1P2)
            self.is_section_open = True
        elif p1 == _P1_LAST:
            self.is_section_open = False
        elif p1 != _P1_NEXT:
            raise StatusError(_STATUS_WRONG_P1P2)
        return Reader(command[5:])

    async def _field(self, ins: int, buffer: memoryview) -> None:
        """Read a field with the expected length, split into packets."""
        r = await self._packet(ins)
        length = r.get()
        if length == 253:
            length = r.uint(2)
        if length != len(buffer):
            raise DataError("Unexpected length")
        offset = 0
        while True:
            data = r.read()
            if not data or offset + len(data) > length:
                raise DataError("Unexpected length")
            buffer[offset : offset + len(data)] = data
            offset += len(data)
            if offset == length:
                return
            r = await self._packet(ins)

    async def _count(self, ins: int) -> int:
        from apps.zcash.sign_shielded_tx import MAX_ITEMS

        r = await self._packet(ins, is_first=True)
        count = r.get()  # more than 252 would be another encoding, and is too much
        r.finish()
        self.items += count
        if self.items > MAX_ITEMS:
            raise DataError("Transaction is too large")
        if count == 0:
            self.is_section_open = False
        return count

    # Sections
    # ========

    def _read_header(self) -> None:
        from apps.common.paths import HARDENED
        from apps.zcash.sign_shielded_tx import BRANCH_IDS

        command = self.exchange.command
        if command[2] != _P1_FIRST or command[3] != 0:
            raise StatusError(_STATUS_WRONG_P1P2)
        r = Reader(command[5:])
        if (
            r.read(4) != b"PCZT"
            or r.uint(4) != _PCZT_VERSION
            or r.uint(4) != _TX_VERSION
            or r.uint(4) != _VERSION_GROUP_ID
        ):
            raise DataError("Unsupported transaction version")
        branch_id = r.uint(4)
        if branch_id not in BRANCH_IDS:
            raise DataError("Unsupported consensus branch")
        if r.optional_uint32():
            raise DataError("Unsupported lock time")
        expiry = r.uint(4)
        coin_type = r.uint(4)
        r.get()  # which parts the wallet may still change, not relevant for signatures
        r.finish()

        self.coin = get_coin([0, coin_type | HARDENED, 0])
        self.tx = Transaction(branch_id, expiry)

    async def load(self) -> Signer:
        tx = self.tx
        tx.inputs_count = await self._count(_INS_INPUTS)
        for index in range(tx.inputs_count):
            await self._read_input()
            self._advance(0, index, tx.inputs_count)

        tx.outputs_count = await self._count(_INS_OUTPUTS)
        for index in range(tx.outputs_count):
            await self._read_output()
            self._advance(1, index, tx.outputs_count)

        tx.orchard_count = await self._count(_INS_ORCHARD)
        await self._read_pool(ZcashTxItemType.ORCHARD, tx.orchard_count)
        tx.ironwood_count = await self._count(_INS_IRONWOOD)
        await self._read_pool(ZcashTxItemType.IRONWOOD, tx.ironwood_count)

        if self.is_section_open:
            raise DataError("Unexpected data")
        if self.exchange.command[3] != _P2_FINISHED:
            raise StatusError(_STATUS_WRONG_P1P2)
        signer = self.signer
        if signer is None:
            raise DataError("No input belongs to this account")
        signer.check()
        return signer

    def _advance(self, section: int, index: int, count: int) -> None:
        import gc

        # see `Signer.advance`
        gc.collect()
        done = section * count + index + 1
        self.progress.report(1000 * done // (_SECTIONS * count))

    async def _select_account(self, path: list[int], purpose: int) -> Signer:
        """All parts of a transaction have to belong to one account."""
        from apps.zcash.shielded import ShieldedKeychain
        from apps.zcash.sign_shielded_tx import Signer, get_transparent_keychain

        tx = self.tx
        account = get_account(path, self.coin, purpose)
        if self.signer is None:
            seed = await self.exchange.handler.get_seed(self.coin)
            tx.account = account
            keychain = ShieldedKeychain(seed, self.coin)
            self.signer = Signer(
                tx,  # type: ignore [is not assignable to parameter]
                keychain,
                get_transparent_keychain(keychain),
            )
            for output in self.outputs:
                self._add_output(self.signer, output)
            self.outputs.clear()
        elif account != tx.account:
            raise DataError("Transaction uses more than one account")
        return self.signer

    async def _read_input(self) -> None:
        r = await self._packet(_INS_INPUTS)
        prev_hash = bytes(reversed(r.read(32)))  # as it is displayed
        prev_index = r.uint(4)
        sequence = r.optional_uint32()
        amount = r.uint(8)
        r.finish()

        script_pubkey = bytearray(_P2PKH_SCRIPT_LEN)
        await self._field(_INS_INPUTS, memoryview(script_pubkey))

        r = await self._packet(_INS_INPUTS)
        if r.get() != _SIGHASH_ALL:
            raise DataError("Unsupported signature type")
        path = _read_derivation(r)
        r.finish()
        if path is None:
            raise DataError("Input does not belong to this account")

        signer = await self._select_account(path, 44)
        txi = Input(
            path,
            prev_hash,
            prev_index,
            amount,
            0xFFFF_FFFF if sequence is None else sequence,
        )
        signer.add_input(txi)  # type: ignore [is not assignable to parameter]
        if signer.script_pubkey(txi) != script_pubkey:  # type: ignore [is not assignable to parameter]
            raise DataError("Input does not belong to this account")

    async def _read_output(self) -> None:
        from apps.zcash.unified_addresses import Typecode

        r = await self._packet(_INS_OUTPUTS)
        amount = r.uint(8)
        r.finish()

        r = await self._packet(_INS_OUTPUTS)
        script_pubkey = r.read(r.get())
        r.finish()

        r = await self._packet(_INS_OUTPUTS)
        path = _read_derivation(r)
        address = None
        if r.remaining_count():
            if path is not None:
                raise DataError("Unexpected data")
            # The kind of script is checked when the address of the script is created.
            if len(script_pubkey) == _P2PKH_SCRIPT_LEN:
                paid = (Typecode.P2PKH, script_pubkey[3:23])
            else:
                paid = (Typecode.P2SH, script_pubkey[2:22])
            address = _read_user_address(
                r, paid, (Typecode.SAPLING, Typecode.ORCHARD), self.coin
            )
        r.finish()

        output = Output(amount, script_pubkey, path, address)
        if self.signer is None:
            self.outputs.append(output)
        else:
            self._add_output(self.signer, output)

    def _add_output(self, signer: Signer, output: Output) -> None:
        from apps.zcash.sign_shielded_tx import transparent_address

        transparent_address(output.script_pubkey, self.coin)  # raises if not supported
        is_own = False
        if output.path is not None:
            if get_account(output.path, self.coin, 44) != self.tx.account:
                raise DataError("Transaction uses more than one account")
            self._check_own_output(signer, output)
            is_own = True
        signer.add_output(output, output.address, is_own)  # type: ignore [is not assignable to parameter]

    def _check_own_output(self, signer: Signer, output: Output) -> None:
        from apps.bitcoin.common import ecdsa_hash_pubkey
        from apps.bitcoin.scripts import output_script_p2pkh

        assert output.path is not None
        keychain = signer.transparent_keychain
        keychain.verify_path(output.path)
        public_key = keychain.derive(output.path).public_key()
        script = output_script_p2pkh(ecdsa_hash_pubkey(public_key, self.coin))
        if script != output.script_pubkey:
            raise DataError("Output does not belong to this account")

    async def _read_pool(self, item_type: ZcashTxItemType, count: int) -> None:
        if count == 0:
            return
        is_ironwood = item_type == ZcashTxItemType.IRONWOOD
        ins = _INS_IRONWOOD if is_ironwood else _INS_ORCHARD

        for index in range(count):
            await self._read_action(item_type, ins, index)
            self._advance(3 if is_ironwood else 2, index, count)

        r = await self._packet(ins)
        flags = r.get()
        value_balance = r.uint(8)
        if r.get():
            value_balance = -value_balance
        # The anchor is authorizing data in v6, the signatures do not commit to it.
        r.read(32)
        r.finish()

        # The higher bits are reserved and have to be zero.
        if flags > (0b111 if is_ironwood else 0b011):
            raise DataError("Invalid flags")
        assert self.signer is not None  # there was an action
        hasher = self.signer.hasher
        pool = hasher.ironwood if is_ironwood else hasher.orchard
        if pool.value_balance != value_balance:
            raise DataError("Invalid value balance")
        pool.flags = flags
        if is_ironwood:
            self.tx.ironwood_flags = flags
        else:
            self.tx.orchard_flags = flags

    async def _read_action(
        self, item_type: ZcashTxItemType, ins: int, index: int
    ) -> None:
        from apps.zcash.shielded_hasher import ACTION_LENGTH
        from apps.zcash.unified_addresses import Typecode

        action = Action()
        encoded = bytearray(ACTION_LENGTH)
        view = memoryview(encoded)

        r = await self._packet(ins)
        view[0:96] = r.read(96)  # cv_net, nullifier, rk
        spend = SpentNote(r)
        r.finish()
        if spend.amount:
            # Otherwise it is padding, which has been signed by the wallet.
            action.spend = spend

        r = await self._packet(ins)
        r.read(_FINGERPRINT_LEN)
        path = read_path(r)
        r.finish()
        if len(path) != 3:
            raise DataError("Invalid path")

        r = await self._packet(ins)
        view[96:160] = r.read(64)  # cmx, epk
        r.finish()
        end = 160 + _ENC_CIPHERTEXT_LEN
        await self._field(ins, view[160:end])
        await self._field(ins, view[end : end + _OUT_CIPHERTEXT_LEN])
        action.encoded = encoded

        r = await self._packet(ins)
        action.recipient = r.read(43)
        action.amount = r.uint(8)
        action.rseed = r.read(32)
        action.rcv = r.read(32)
        if item_type == ZcashTxItemType.IRONWOOD and r.get() != _NOTE_VERSION_IRONWOOD:
            raise DataError("Unsupported note version")
        if r.remaining_count():
            action.address = _read_user_address(
                r,
                (Typecode.ORCHARD, action.recipient),
                (Typecode.P2PKH, Typecode.P2SH, Typecode.SAPLING),
                self.coin,
            )
        r.finish()

        signer = await self._select_account(path, 32)
        signer.add_action(item_type, index, action)  # type: ignore [is not assignable to parameter]


def _read_derivation(r: Reader) -> list[int] | None:
    """Path of a transparent key, if it is one of ours."""
    count = r.get()
    if count == 0:
        return None
    if count != 1:
        raise DataError("Unsupported script")
    # The public key is not used, because the script gets compared.
    r.read(33 + _FINGERPRINT_LEN)
    return read_path(r)


def _read_user_address(
    r: Reader, paid: tuple[int, bytes], allowed: tuple[int, ...], coin: CoinInfo
) -> str:
    """Unified address which the user entered.

    The host sends only the other receivers. Together with the one which gets paid they
    result in the same text, so the user can compare it.
    """
    from apps.zcash.unified_addresses import RECEIVER_LENGTHS, encode

    if r.get() != _EXTENSION_USER_ADDRESS or r.get() != r.remaining_count():
        raise DataError("Unsupported extension")
    receivers = {paid[0]: paid[1]}
    last = -1
    while r.remaining_count():
        typecode = r.get()
        if typecode not in allowed or typecode <= last:
            raise DataError("Invalid address")
        last = typecode
        receivers[typecode] = r.read(RECEIVER_LENGTHS[typecode])
    if 0 in receivers and 1 in receivers:
        raise DataError("Invalid address")
    if max(receivers) < 2:
        raise DataError("Invalid address")  # no shielded receiver
    return encode(receivers, coin)  # type: ignore [is not assignable to parameter]
