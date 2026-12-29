use orchard::keys::{FullViewingKey, Scope, SpendAuthorizingKey, SpendingKey};
use orchard::primitives::redpallas::{SpendAuth, VerificationKey};
use pasta_curves::group::ff::{Field, PrimeField};
use pasta_curves::pallas;
use zip32::AccountId;

use super::rng::DeviceRng;
use super::ZcashError;

fn spending_key(seed: &[u8], coin_type: u32, account: u32) -> Result<SpendingKey, ZcashError> {
    // The orchard crate does not enforce this rule of ZIP 32. It excludes 20-word
    // SLIP-39 backups, for which no standard defines the shielded keys.
    if !(32..=252).contains(&seed.len()) {
        return Err(ZcashError::SeedLength);
    }
    let account = AccountId::try_from(account).map_err(|_| ZcashError::InvalidKey)?;
    // ZIP 32 path m/32'/coin_type'/account'
    SpendingKey::from_zip32_seed(seed, coin_type, account).map_err(|_| ZcashError::InvalidKey)
}

/// Raw encoding of the Orchard full viewing key (ak, nk, rivk).
pub fn full_viewing_key(seed: &[u8], coin_type: u32, account: u32) -> Result<[u8; 96], ZcashError> {
    let sk = spending_key(seed, coin_type, account)?;
    Ok(FullViewingKey::from(&sk).to_bytes())
}

/// Raw receiver for the given diversifier index. The same receivers are valid
/// in the Orchard and Ironwood pools.
pub fn address(fvk: &[u8; 96], index: u32, internal: bool) -> Result<[u8; 43], ZcashError> {
    let fvk = FullViewingKey::from_bytes(fvk).ok_or(ZcashError::InvalidKey)?;
    let scope = if internal {
        Scope::Internal
    } else {
        Scope::External
    };
    Ok(fvk.address_at(index, scope).to_raw_address_bytes())
}

/// Spend authorization signature. Refuses to sign unless `rk` is the spend
/// validating key of this account randomized by `alpha`.
pub fn sign(
    seed: &[u8],
    coin_type: u32,
    account: u32,
    alpha: &[u8; 32],
    rk: &[u8; 32],
    sighash: &[u8; 32],
) -> Result<[u8; 64], ZcashError> {
    let alpha: pallas::Scalar =
        Option::from(pallas::Scalar::from_repr(*alpha)).ok_or(ZcashError::InvalidEncoding)?;
    let ask = SpendAuthorizingKey::from(&spending_key(seed, coin_type, account)?);
    let rsk = ask.randomize(&alpha);

    let vk = VerificationKey::<SpendAuth>::from(&rsk);
    if <[u8; 32]>::from(&vk) != *rk {
        return Err(ZcashError::WrongSigningKey);
    }
    let signature = rsk.sign(DeviceRng, sighash);
    // Do not release a signature corrupted by a fault.
    vk.verify(sighash, &signature)
        .map_err(|_| ZcashError::WrongSigningKey)?;
    Ok((&signature).into())
}

/// Make `pasta_curves` build its lazily initialized square root tables.
pub fn build_tables() {
    core::hint::black_box((pallas::Base::ONE.sqrt(), pallas::Scalar::ONE.sqrt()));
}
