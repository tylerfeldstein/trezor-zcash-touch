//! Keys (ZIP 333) and signatures (ZIP 273, ZIP 274) of post-quantum
//! transparent outputs.

use alloc::boxed::Box;

use zeroize::Zeroizing;
use zip32::registered::{cryptovalue_from_subpath, PathElement};
use zip32::ChildIndex;
use zpq_blake2_160::params::{PUBLIC_KEY_BYTES, SIGNATURE_BYTES};
use zpq_blake2_160::{KeyMode, SigningKey};

use super::ZcashError;

const ZIP_NUMBER: u16 = 333;
const DERIVATION_CONTEXT: &[u8] = b"Zcash PQ transparent keys";
const EXTERNAL_SCOPE: u32 = 0;
const KEY_INDEX: u32 = 0;
const SCHEME_BONSAI: u8 = 1;
const MODE: KeyMode = KeyMode::Regular;
const SECRET_LENGTH: usize = 40;
const PUBLIC_SEED_LENGTH: usize = 20;

/// Context of the signatures which OP_CHECKPQSIG verifies.
const SIGNATURE_CONTEXT: &[u8] = b"ZcashT";

type Signature = Box<[u8; SIGNATURE_BYTES]>;

/// The scope and the index are fixed, because ZIP 333 does not allow signers to
/// derive any other key yet.
#[inline(never)]
fn signing_key(seed: &[u8], coin_type: u32, account: u32) -> Result<SigningKey, ZcashError> {
    if !(32..=252).contains(&seed.len()) {
        return Err(ZcashError::SeedLength);
    }
    if coin_type >= 1 << 31 || account >= 1 << 31 {
        return Err(ZcashError::InvalidKey);
    }
    let path = [
        PathElement::new(ChildIndex::hardened(coin_type), &[]),
        PathElement::new(ChildIndex::hardened(account), &[]),
        PathElement::new(ChildIndex::hardened(EXTERNAL_SCOPE), &[]),
        PathElement::new(
            ChildIndex::hardened(KEY_INDEX),
            &[SCHEME_BONSAI, MODE as u8],
        ),
    ];
    let material = cryptovalue_from_subpath(DERIVATION_CONTEXT, seed, ZIP_NUMBER, &path)
        .map(Zeroizing::new)
        .map_err(|_| ZcashError::InvalidKey)?;

    // from_seed wipes the secret, Zeroizing covers the other paths
    let mut secret = Zeroizing::new([0; SECRET_LENGTH]);
    secret.copy_from_slice(&material[..SECRET_LENGTH]);
    let mut public_seed = [0; PUBLIC_SEED_LENGTH];
    public_seed.copy_from_slice(&material[SECRET_LENGTH..SECRET_LENGTH + PUBLIC_SEED_LENGTH]);
    Ok(SigningKey::from_seed(MODE, &mut secret, public_seed))
}

/// Post-quantum public key of the account.
pub fn pq_public_key(
    seed: &[u8],
    coin_type: u32,
    account: u32,
) -> Result<[u8; PUBLIC_KEY_BYTES], ZcashError> {
    Ok(signing_key(seed, coin_type, account)?.public_key())
}

/// Not inlined, so that the stack never holds two signatures.
#[inline(never)]
fn sign_once(key: &SigningKey, sighash: &[u8; 32]) -> Result<Signature, ZcashError> {
    key.sign(sighash, SIGNATURE_CONTEXT)
        .map(Box::new)
        .map_err(|_| ZcashError::SigningFault)
}

/// Signature of a spent output. Refuses to sign unless `public_key` is the one
/// of this account.
///
/// A signature with a computation error can be valid and still reveal enough to
/// forge others. The signer is deterministic, so signing twice exposes a
/// transient error. The verification exposes an error in the prepared key,
/// which would affect both signatures.
pub fn pq_sign(
    seed: &[u8],
    coin_type: u32,
    account: u32,
    public_key: &[u8; PUBLIC_KEY_BYTES],
    sighash: &[u8; 32],
) -> Result<Signature, ZcashError> {
    let key = signing_key(seed, coin_type, account)?;
    if key.public_key() != *public_key {
        return Err(ZcashError::WrongSigningKey);
    }
    let signature = sign_once(&key, sighash)?;
    if signature != sign_once(&key, sighash)?
        || !zpq_blake2_160::verify(public_key, sighash, SIGNATURE_CONTEXT, &signature[..])
    {
        return Err(ZcashError::SigningFault);
    }
    Ok(signature)
}
