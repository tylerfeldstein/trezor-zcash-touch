"""
Shielded accounts (ZIP 32) and their unified addresses (ZIP 316).

One account key controls the notes in both pools of the Orchard protocol: Orchard, and
Ironwood which replaced it in NU6.3. The same address receives into both, the sender's
wallet chooses the pool.
"""

from micropython import const
from typing import TYPE_CHECKING

import trezorzcash

from apps.common.paths import HARDENED

if TYPE_CHECKING:
    from buffer_types import AnyBytes

    from apps.common.coininfo import CoinInfo

_PURPOSE = const(32)
_PURPOSE_PQ = const(333)
_MAX_ACCOUNT = const(100)
_VIEWING_KEY_PREFIXES = {
    "Zcash": "uview",
    "Zcash Testnet": "uviewtest",
}


def by_name(coin_name: str) -> CoinInfo:
    from trezor.wire import DataError

    from apps.common import coininfo

    if coin_name not in ("Zcash", "Zcash Testnet"):
        raise DataError("Not a Zcash coin.")
    return coininfo.by_name(coin_name)


def check_account(account: int) -> None:
    from trezor.wire import DataError

    if account > _MAX_ACCOUNT:
        raise DataError("Account number is too high.")


def account_path(coin: CoinInfo, account: int) -> list[int]:
    return [_PURPOSE | HARDENED, coin.slip44 | HARDENED, account | HARDENED]


def is_seed_supported(seed: AnyBytes) -> bool:
    """ZIP 32 needs at least 32 bytes. A 20-word SLIP-39 backup has only 16."""
    return len(seed) >= 32


def is_backup_weak() -> bool:
    """Whether the backup has less than the 256 bits of entropy required by ZIP 32.

    Such BIP-39 backups are common, and wallets do use them. Refusing them would lock
    the user out of existing funds.
    """
    from apps.common import mnemonic

    secret = mnemonic.get_secret()
    if secret is None or not mnemonic.is_bip39():
        return False
    return len(secret.split()) < 24


async def warn_if_backup_weak(kind: str = "shielded") -> None:
    from trezor.ui.layouts import show_warning

    if is_backup_weak():
        await show_warning(
            "zcash_backup",
            f"Zcash recommends a 24-word wallet backup for {kind} funds. This "
            "wallet has a shorter one.",
        )


def _join_free_memory() -> None:
    """The post-quantum signer needs 10 kB in one piece."""
    import gc

    gc.collect()


class ShieldedKeychain:
    """Shielded keys of a wallet. Nothing derived here is stored on the device."""

    def __init__(self, seed: AnyBytes, coin: CoinInfo) -> None:
        self.seed = seed
        self.coin = coin
        self._account = -1
        self._fvk = b""
        self._pq_account = -1
        self._pq_public_key = b""

    def __enter__(self) -> "ShieldedKeychain":
        return self

    def __exit__(self, _exc_type: object, _exc_val: object, _tb: object) -> None:
        self._account = -1
        self._fvk = b""
        del self.seed

    def full_viewing_key(self, account: int) -> bytes:
        """Raw Orchard full viewing key. Anyone who has it can see all payments."""
        if account != self._account:
            self._fvk = trezorzcash.full_viewing_key(
                self.seed, self.coin.slip44, account
            )
            self._account = account
        return self._fvk

    def unified_address(self, account: int, index: int) -> str:
        """Address with a single, shielded receiver.

        There is no transparent receiver, because senders could pick it and make the
        payment public.
        """
        fvk = self.full_viewing_key(account)
        return encode_receiver(trezorzcash.address(fvk, index, False), self.coin)

    def pq_public_key(self, account: int) -> bytes:
        """Post-quantum public key. ZIP 333 allows only one for each account."""
        if account != self._pq_account:
            # takes seconds on the device
            _join_free_memory()
            self._pq_public_key = trezorzcash.pq_public_key(
                self.seed, self.coin.slip44, account
            )
            self._pq_account = account
        return self._pq_public_key

    def pq_address(self, account: int) -> str:
        from .post_quantum import commitment, encode_address

        return encode_address(commitment(self.pq_public_key(account)), self.coin)

    def pq_sign(self, account: int, sighash: AnyBytes) -> bytes:
        public_key = self.pq_public_key(account)
        _join_free_memory()
        return trezorzcash.pq_sign(
            self.seed, self.coin.slip44, account, public_key, sighash
        )

    def unified_viewing_key(
        self, account: int, transparent_key: bytes | None = None
    ) -> str:
        """Unified full viewing key (ZIP 316) of a shielded account.

        `transparent_key` is the chain code and the public key of the transparent
        account with the same number. Wallets which support both kinds need it.
        """
        from .unified_addresses import Typecode, encode_items

        fvk = self.full_viewing_key(account)
        items = {Typecode.ORCHARD: fvk}
        if transparent_key is not None:
            items[Typecode.P2PKH] = transparent_key
        return encode_items(items, _VIEWING_KEY_PREFIXES[self.coin.coin_name])

    def sign(
        self, account: int, alpha: AnyBytes, rk: AnyBytes, sighash: AnyBytes
    ) -> bytes:
        return trezorzcash.sign(
            self.seed, self.coin.slip44, account, alpha, rk, sighash
        )


def pq_account_path(coin: CoinInfo, account: int) -> list[int]:
    # external scope, first key
    return [
        _PURPOSE_PQ | HARDENED,
        coin.slip44 | HARDENED,
        account | HARDENED,
        HARDENED,
        HARDENED,
    ]


def encode_receiver(receiver: AnyBytes, coin: CoinInfo) -> str:
    from .unified_addresses import Typecode, encode

    return encode({Typecode.ORCHARD: bytes(receiver)}, coin)


async def get_keychain(coin_name: str, account: int) -> ShieldedKeychain:
    from trezor.wire import ProcessError

    from apps.common.seed import get_seed

    coin = by_name(coin_name)
    check_account(account)
    seed = await get_seed()
    if not is_seed_supported(seed):
        raise ProcessError("Wallet backup is too short for this kind of Zcash address")
    return ShieldedKeychain(seed, coin)
