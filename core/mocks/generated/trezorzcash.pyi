from typing import *
from buffer_types import *
FOREIGN: int
"""The output belongs to someone else."""
EXTERNAL: int
"""The output goes to a receive address of this account."""
INTERNAL: int
"""The output goes to a change address of this account."""


# rust/src/zcash/micropython.rs
def full_viewing_key(seed: AnyBytes, coin_type: int, account: int) -> bytes:
    """
    Raw Orchard full viewing key (96 bytes) of the ZIP 32 account
    m/32'/coin_type'/account'.
    """


# rust/src/zcash/micropython.rs
def address(fvk: AnyBytes, index: int, internal: bool) -> bytes:
    """
    Raw Orchard receiver (43 bytes) with the given diversifier index. The
    same receivers are used in the Orchard and Ironwood pools.
    """


# rust/src/zcash/micropython.rs
def verify_action(
    ironwood: bool,
    fvk: AnyBytes,
    encoded: AnyBytes,
    rcv: AnyBytes,
    spend: tuple[AnyBytes, int, AnyBytes, AnyBytes, AnyBytes] | None,
    output: tuple[AnyBytes, int, AnyBytes, AnyBytes | None],
) -> tuple[int, bool, bytes | None]:
    """
    Verify that an action commits to the claimed notes, raise ValueError
    if it does not. Return the owner of the output, and whether it can be
    recovered from the seed, and the memo.
    `encoded` is cv_net, nullifier, rk, cmx, epk, enc_ciphertext and
    out_ciphertext. `spend` is (recipient, value, rho, rseed, alpha), or
    None for an action which spends nothing. `output` is (recipient, value,
    rseed, memo). The memo is None if the ciphertext is random, and empty
    if it is not known. It is then read from the ciphertext, and returned.
    """


# rust/src/zcash/micropython.rs
def sign(
    seed: AnyBytes,
    coin_type: int,
    account: int,
    alpha: AnyBytes,
    rk: AnyBytes,
    sighash: AnyBytes,
) -> bytes:
    """
    Spend authorization signature (64 bytes). Raise ValueError if `rk` is
    not the key of this account randomized by `alpha`.
    """


# rust/src/zcash/micropython.rs
def pq_public_key(seed: AnyBytes, coin_type: int, account: int) -> bytes:
    """
    Post-quantum public key (40 bytes) of the account. ZIP 333 allows only
    one: the external key with index 0.
    """


# rust/src/zcash/micropython.rs
def pq_sign(
    seed: AnyBytes,
    coin_type: int,
    account: int,
    public_key: AnyBytes,
    sighash: AnyBytes,
) -> bytes:
    """
    Post-quantum signature (7812 bytes). Raise ValueError if `public_key`
    is not the key of this account.
    """
