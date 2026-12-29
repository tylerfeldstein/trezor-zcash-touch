"""
Commands of the Zcash app for Ledger, as far as Vizor uses them.

specification: https://github.com/LedgerHQ/app-zcash/tree/develop/docs
"""

from micropython import const
from typing import TYPE_CHECKING

from trezor import loop, utils, workflow
from trezor.wire import ActionCancelled, DataError, PinCancelled

from . import hid

if __debug__:
    from trezor import log

if TYPE_CHECKING:
    from buffer_types import AnyBytes
    from collections.abc import Awaitable, Callable
    from trezorio import USBIF

    from apps.common.coininfo import CoinInfo

    # returns the response
    Task = Callable[["Exchange"], Awaitable[bytes]]

STATUS_OK = const(0x9000)
_STATUS_LOCKED = const(0x5515)
_STATUS_WRONG_LENGTH = const(0x6700)
_STATUS_BUSY = const(0x6901)
_STATUS_DENIED = const(0x6985)
_STATUS_NOT_USABLE = const(0x6986)
_STATUS_INVALID_DATA = const(0x6A80)
_STATUS_NO_MEMORY = const(0x6A84)
_STATUS_WRONG_P1P2 = const(0x6B00)
_STATUS_UNKNOWN_COMMAND = const(0x6D00)
_STATUS_UNKNOWN_CLASS = const(0x6E00)
_STATUS_FAILED = const(0x6F00)
_STATUS_BAD_STATE = const(0xB007)

_CLA_SYSTEM = const(0xB0)
_CLA_APP = const(0xE0)

_INS_GET_APP = const(0x01)
_INS_CLOSE_APP = const(0xA7)
_INS_OPEN_APP = const(0xD8)
_INS_GET_VERSION = const(0xC4)
_INS_GET_PUBLIC_KEY = const(0x40)
_INS_GET_VIEWING_KEY = const(0x50)
_INS_PCZT_HEADER = const(0x52)
_INS_PCZT_LAST = const(0x59)

_P1_NEXT = const(0x80)

# Version of the app whose commands are implemented. Vizor asks for at least this one.
_APP_NAME = b"Zcash"
_APP_VERSION = (3, 12, 0)

_MAX_DATA = const(255)
# How long to wait for the next command of a host which started to send a transaction.
_HOST_TIMEOUT_MS = const(30_000)


class StatusError(Exception):
    def __init__(self, status: int) -> None:
        super().__init__()
        self.status = status


class Exchange:
    """Commands which belong together, and are handled by one workflow."""

    def __init__(self, handler: "Handler", command: AnyBytes) -> None:
        self.handler = handler
        self.command = command
        self.box: loop.mailbox[AnyBytes] = loop.mailbox()
        # The host waits for an answer to `command`.
        self.pending = True

    def answer_status(self, status: int) -> None:
        if self.pending:
            self.pending = False
            hid.write_status(self.handler.iface, status)

    async def answer(self, data: AnyBytes) -> None:
        self.pending = False
        await hid.write_response(self.handler.iface, STATUS_OK, data)

    async def next_command(self) -> AnyBytes:
        """Wait for the next command, which arrives after an answer to the last one."""
        assert not self.pending
        timeout = loop.sleep(_HOST_TIMEOUT_MS)
        command = await loop.race(self.box, timeout)
        if isinstance(command, int):
            raise ActionCancelled("Host does not respond")
        self.command = command
        return command


class Handler:
    def __init__(self, iface: USBIF) -> None:
        self.iface = iface
        self.exchange: Exchange | None = None
        self.task: loop.spawn | None = None
        # rest of a viewing key which the user agreed to export
        self.rest: AnyBytes = b""
        # Seed of the wallet selected by the user, see `get_seed`. Only in the memory.
        self.passphrase_seed: bytes | None = None

    def close(self) -> None:
        """Stop what is in progress, because the host does not wait for it."""
        self.rest = b""
        if self.exchange is not None:
            self.exchange.pending = False
        if self.task is not None:
            self.task.close()

    def handle(self, command: AnyBytes) -> tuple[int, AnyBytes] | None:
        """Returns the response, or None if a workflow will send it."""
        from trezor import config

        if len(command) < 4 or (len(command) > 4 and len(command) != 5 + command[4]):
            return _STATUS_WRONG_LENGTH, b""
        cla, ins, p1, p2 = command[0], command[1], command[2], command[3]

        if not config.is_unlocked():
            self.passphrase_seed = None
            # A running workflow was allowed to finish, so do not disturb it.
            if self.task is None:
                return _STATUS_LOCKED, b""

        is_pczt = cla == _CLA_APP and _INS_PCZT_HEADER < ins <= _INS_PCZT_LAST
        if is_pczt:
            exchange = self.exchange
            if exchange is None or exchange.pending or not exchange.box.is_empty():
                self.close()
                return _STATUS_BAD_STATE, b""
            exchange.pending = True
            exchange.box.put(command)
            return None

        rest = self.rest
        self.close()
        if not config.is_unlocked():
            return _STATUS_LOCKED, b""

        if cla == _CLA_SYSTEM:
            if ins == _INS_GET_APP:
                version = ".".join(str(number) for number in _APP_VERSION).encode()
                return STATUS_OK, b"\x01" + b"".join(
                    bytes([len(text)]) + text for text in (_APP_NAME, version)
                )
            if ins == _INS_CLOSE_APP:
                return STATUS_OK, b""
            return _STATUS_UNKNOWN_COMMAND, b""
        if cla != _CLA_APP:
            return _STATUS_UNKNOWN_CLASS, b""

        if ins == _INS_OPEN_APP:
            is_known = bytes(command[5:]) == _APP_NAME
            return (STATUS_OK if is_known else _STATUS_INVALID_DATA), b""
        if ins == _INS_GET_VERSION:
            return STATUS_OK, b"80" + bytes(_APP_VERSION) + b"\x01\x00\x01"
        if ins == _INS_GET_PUBLIC_KEY:
            if p1 != 0 or p2 != 0:
                return _STATUS_WRONG_P1P2, b""
            return self.start(command, _get_public_key)
        if ins == _INS_GET_VIEWING_KEY:
            if p2 != 0 or p1 not in (0, _P1_NEXT):
                return _STATUS_WRONG_P1P2, b""
            if p1 == _P1_NEXT:
                if not rest:
                    return _STATUS_BAD_STATE, b""
                return STATUS_OK, self.take_chunk(rest)
            return self.start(command, _get_viewing_key)
        if ins == _INS_PCZT_HEADER:
            from .pczt import sign_pczt

            return self.start(command, sign_pczt)
        return _STATUS_UNKNOWN_COMMAND, b""

    def take_chunk(self, data: AnyBytes) -> AnyBytes:
        self.rest = data[_MAX_DATA:]
        return data[:_MAX_DATA]

    def start(self, command: AnyBytes, task: Task) -> tuple[int, AnyBytes] | None:
        import storage.device

        if workflow.tasks:
            # e.g. a request from another app over Bluetooth
            return _STATUS_BUSY, b""
        if not storage.device.is_initialized():
            return _STATUS_NOT_USABLE, b""

        self.exchange = Exchange(self, command)
        self.task = workflow.spawn(self._run(self.exchange, task))
        return None

    async def _run(self, exchange: Exchange, task: Task) -> None:
        status = _STATUS_DENIED  # if this gets closed, e.g. because the device locks
        try:
            response = await task(exchange)
            if exchange.pending:
                await exchange.answer(response)
        except StatusError as e:
            status = e.status
        except (ActionCancelled, PinCancelled):
            pass
        except (DataError, ValueError, EOFError) as e:
            if __debug__:
                log.exception(__name__, e)
            status = _STATUS_INVALID_DATA
        except MemoryError:
            status = _STATUS_NO_MEMORY
        except Exception as e:
            if __debug__:
                log.exception(__name__, e)
            status = _STATUS_FAILED
        finally:
            exchange.answer_status(status)
            self.exchange = None
            self.task = None

    async def get_seed(self, coin: CoinInfo) -> bytes:
        """Seed of the standard wallet, unless the user picks a passphrase wallet.

        The host has no way to select a wallet, so the user is asked on the device.
        """
        from apps.common import passphrase
        from apps.common.seed import _get_seed_without_passphrase
        from apps.zcash.shielded import is_seed_supported

        if not passphrase.is_enabled():
            seed = _get_seed_without_passphrase()
        elif self.passphrase_seed is not None:
            seed = self.passphrase_seed
        else:
            from apps.wallets.browser import select_seed

            selected = await select_seed()
            if selected is None:
                raise ActionCancelled
            seed = self.passphrase_seed = selected
        if not is_seed_supported(seed):
            raise StatusError(_STATUS_NOT_USABLE)
        return seed


def read_path(r: utils.BufferReader) -> list[int]:
    count = r.get()
    if count > 10:
        raise ValueError
    return [int.from_bytes(r.read(4), "big") for _ in range(count)]


def get_coin(path: list[int]) -> CoinInfo:
    """Coin selected by the second part of a path."""
    from apps.common.paths import HARDENED
    from apps.zcash.shielded import by_name

    if len(path) >= 3:
        for name in ("Zcash", "Zcash Testnet"):
            coin = by_name(name)
            if path[1] == coin.slip44 | HARDENED:
                return coin
    raise DataError("Unknown coin")


def get_account(path: list[int], coin: CoinInfo, purpose: int) -> int:
    """Account number in m/purpose'/coin'/account'/..."""
    from apps.common.paths import HARDENED
    from apps.zcash.shielded import check_account

    if (
        len(path) < 3
        or path[0] != purpose | HARDENED
        or path[1] != coin.slip44 | HARDENED
        or not path[2] & HARDENED
    ):
        raise DataError("Invalid path")
    account = path[2] ^ HARDENED
    check_account(account)
    return account


async def _get_public_key(exchange: Exchange) -> bytes:
    """Public key of a transparent address. Vizor compares it to recognize the wallet."""
    from trezor.crypto.curve import secp256k1

    from apps.bitcoin.common import ecdsa_hash_pubkey
    from apps.bitcoin.scripts import output_script_p2pkh
    from apps.zcash.shielded import ShieldedKeychain
    from apps.zcash.sign_shielded_tx import (
        get_transparent_keychain,
        transparent_address,
    )

    r = utils.BufferReader(exchange.command[5:])
    path = read_path(r)
    if r.remaining_count():
        raise ValueError
    coin = get_coin(path)
    get_account(path, coin, 44)
    seed = await exchange.handler.get_seed(coin)

    with ShieldedKeychain(seed, coin) as shielded_keychain:
        with get_transparent_keychain(shielded_keychain) as keychain:
            # fails if it is not the path of an address
            keychain.verify_path(path)
            node = keychain.derive(path)
            script = output_script_p2pkh(ecdsa_hash_pubkey(node.public_key(), coin))
            uncompressed = secp256k1.publickey(node.private_key(), False)

    address = transparent_address(script, coin).encode()
    # Vizor does not use the chain code. With it a host could derive other addresses.
    return (
        bytes([len(uncompressed)])
        + uncompressed
        + bytes([len(address)])
        + address
        + bytes(32)
    )


async def _get_viewing_key(exchange: Exchange) -> bytes:
    from apps.common.keychain import Keychain
    from apps.common.paths import AlwaysMatchingSchema
    from apps.zcash.get_viewing_key import confirm_export
    from apps.zcash.shielded import ShieldedKeychain, warn_if_backup_weak

    r = utils.BufferReader(exchange.command[5:])
    path = read_path(r)
    transparent_path = read_path(r)
    if r.remaining_count() or len(path) != 3 or len(transparent_path) != 3:
        raise ValueError
    coin = get_coin(path)
    account = get_account(path, coin, 32)
    if get_account(transparent_path, coin, 44) != account:
        raise DataError("Accounts differ")

    seed = await exchange.handler.get_seed(coin)
    await warn_if_backup_weak()
    await confirm_export(coin, account)

    with ShieldedKeychain(seed, coin) as keychain:
        # Only for this path, which was checked above.
        with Keychain(seed, "secp256k1", [AlwaysMatchingSchema]) as transparent:
            node = transparent.derive(transparent_path)
            transparent_key = node.chain_code() + node.public_key()
        viewing_key = keychain.unified_viewing_key(account, transparent_key).encode()
    data = len(viewing_key).to_bytes(2, "big") + viewing_key
    return bytes(exchange.handler.take_chunk(data))


async def handle_requests(iface: USBIF) -> None:
    handler = Handler(iface)
    while True:
        try:
            command = await hid.read_command(iface)
            if command is None:
                continue
            response = handler.handle(command)
            if response is not None:
                await hid.write_response(iface, *response)
        except Exception as e:
            if __debug__:
                log.exception(__name__, e)
