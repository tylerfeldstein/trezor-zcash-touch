from micropython import const
from typing import TYPE_CHECKING

from trezor.enums import InputScriptType

from apps.common.paths import HARDENED

if TYPE_CHECKING:
    from collections.abc import Callable

    from apps.common.keychain import Keychain

    # derives the address for the given path
    AddressFn = Callable[[Keychain, list[int]], str]
    # (account, index) -> path
    PathFn = Callable[[int, int], list[int]]

# Wallets stop looking for funds after this many consecutive unused addresses (BIP-44
# gap limit). The device cannot see the blockchain, so it never offers an address
# which the user's wallet software might fail to discover.
GAP_LIMIT = const(20)

# Highest account number offered in the menu.
MAX_ACCOUNTS = const(10)


class Account:
    """One way of receiving a coin, e.g. "Bitcoin / Taproot"."""

    def __init__(
        self,
        name: str,
        curve: str,
        pattern: str,
        slip44_id: int,
        path: PathFn,
        address: AddressFn,
        case_sensitive: bool = True,
        fresh_addresses: bool = False,
    ) -> None:
        self.name = name
        self.curve = curve
        self.pattern = pattern
        self.slip44_id = slip44_id
        self.path = path
        self.address = address
        self.case_sensitive = case_sensitive
        # True if the account has more than one receive address
        self.fresh_addresses = fresh_addresses

    def keychain(self, seed: bytes) -> Keychain:
        """Keychain restricted to the paths of this account type."""
        from apps.common.keychain import Keychain
        from apps.common.paths import PathSchema

        schema = PathSchema.parse(self.pattern, self.slip44_id)
        return Keychain(seed, self.curve, [schema])


# (name, ticker) in the order in which they are listed
COINS = (
    ("Bitcoin", "BTC"),
    ("Ethereum", "ETH"),
    ("Zcash", "ZEC"),
    ("Solana", "SOL"),
    ("XRP", "XRP"),
    ("Litecoin", "LTC"),
    ("Dogecoin", "DOGE"),
    ("Bitcoin Cash", "BCH"),
    ("Stellar", "XLM"),
    ("Tron", "TRX"),
    ("Dash", "DASH"),
    ("DigiByte", "DGB"),
    ("Vertcoin", "VTC"),
    ("Ravencoin", "RVN"),
)

# Names under which the coins above are known to `coininfo`, if different.
_COININFO_NAMES = {"Bitcoin Cash": "Bcash"}


def for_coin(name: str) -> list[Account]:
    """List the account types of a coin, the recommended one first."""
    if name == "Ethereum":
        return [_ethereum()]
    if name == "Solana":
        return [_solana()]
    if name == "XRP":
        return [_ripple()]
    if name == "Stellar":
        return [_stellar()]
    if name == "Tron":
        return [_tron()]
    return _bitcoinlike(_COININFO_NAMES.get(name, name))


def _bitcoinlike(coin_name: str) -> list[Account]:
    from apps.bitcoin import addresses
    from apps.bitcoin.keychain import PATTERN_BIP49, PATTERN_BIP84, PATTERN_BIP86
    from apps.common import coininfo
    from apps.common.paths import PATTERN_BIP44

    coin = coininfo.by_name(coin_name)

    def make(
        name: str,
        purpose: int,
        pattern: str,
        script_type: InputScriptType,
        case_sensitive: bool,
    ) -> Account:
        def path(account: int, index: int) -> list[int]:
            return [
                purpose | HARDENED,
                coin.slip44 | HARDENED,
                account | HARDENED,
                0,
                index,
            ]

        def address(keychain: Keychain, address_n: list[int]) -> str:
            node = keychain.derive(address_n)
            return addresses.get_address(script_type, coin, node)

        return Account(
            name,
            coin.curve_name,
            pattern,
            coin.slip44,
            path,
            address,
            case_sensitive,
            fresh_addresses=True,
        )

    result = []
    if coin.segwit and coin.bech32_prefix:
        result.append(
            make("SegWit", 84, PATTERN_BIP84, InputScriptType.SPENDWITNESS, False)
        )
    if coin.taproot:
        result.append(
            make("Taproot", 86, PATTERN_BIP86, InputScriptType.SPENDTAPROOT, False)
        )
    if coin.segwit and coin.address_type_p2sh is not None:
        result.append(
            make(
                "Legacy SegWit", 49, PATTERN_BIP49, InputScriptType.SPENDP2SHWITNESS, True
            )
        )
    result.append(
        make(
            "Transparent" if coin_name == "Zcash" else "Legacy",
            44,
            PATTERN_BIP44,
            InputScriptType.SPENDADDRESS,
            coin.cashaddr_prefix is None,
        )
    )
    return result


def _ethereum() -> Account:
    from apps.common.paths import PATTERN_BIP44
    from apps.ethereum import CURVE
    from apps.ethereum.helpers import address_from_bytes

    return Account(
        "Ethereum and tokens",
        CURVE,
        PATTERN_BIP44,
        60,
        # Ethereum accounts differ in the last component of the path
        lambda account, _: [44 | HARDENED, 60 | HARDENED, HARDENED, 0, account],
        lambda keychain, path: address_from_bytes(
            keychain.derive(path).ethereum_pubkeyhash()
        ),
    )


def _solana() -> Account:
    from trezor.crypto import base58

    from apps.solana import CURVE, PATTERNS, SLIP44_ID
    from apps.solana.get_public_key import derive_public_key

    return Account(
        "Solana and tokens",
        CURVE,
        PATTERNS[2],
        SLIP44_ID,
        lambda account, _: [
            44 | HARDENED,
            SLIP44_ID | HARDENED,
            account | HARDENED,
            HARDENED,
        ],
        lambda keychain, path: base58.encode(derive_public_key(keychain, path)),
    )


def _ripple() -> Account:
    from apps.ripple import CURVE, PATTERN, SLIP44_ID
    from apps.ripple.helpers import address_from_public_key

    return Account(
        "XRP Ledger",
        CURVE,
        PATTERN,
        SLIP44_ID,
        lambda account, _: [
            44 | HARDENED,
            SLIP44_ID | HARDENED,
            account | HARDENED,
            0,
            0,
        ],
        lambda keychain, path: address_from_public_key(
            keychain.derive(path).public_key()
        ),
    )


def _stellar() -> Account:
    from apps.common.seed import remove_ed25519_prefix
    from apps.stellar import CURVE, PATTERN, SLIP44_ID
    from apps.stellar.helpers import address_from_public_key

    return Account(
        "Stellar",
        CURVE,
        PATTERN,
        SLIP44_ID,
        lambda account, _: [
            44 | HARDENED,
            SLIP44_ID | HARDENED,
            account | HARDENED,
        ],
        lambda keychain, path: address_from_public_key(
            remove_ed25519_prefix(keychain.derive(path).public_key())
        ),
    )


def _tron() -> Account:
    from apps.tron import CURVE, PATTERN, SLIP44_ID
    from apps.tron.helpers import get_encoded_address

    return Account(
        "Tron and tokens",
        CURVE,
        PATTERN,
        SLIP44_ID,
        lambda account, _: [
            44 | HARDENED,
            SLIP44_ID | HARDENED,
            account | HARDENED,
            0,
            0,
        ],
        lambda keychain, path: get_encoded_address(
            b"\x41" + keychain.derive(path).ethereum_pubkeyhash()
        ),
    )
