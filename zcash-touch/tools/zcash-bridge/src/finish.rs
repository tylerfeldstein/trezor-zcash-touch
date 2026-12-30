use std::convert::Infallible;
use std::sync::OnceLock;

use ::transparent::bundle::pq::bonsai;
use anyhow::{anyhow, ensure, Context, Result};
use orchard::circuit::ProvingKey;
use pczt::roles::prover::Prover;
use pczt::roles::signer::{Signer, SpendAuthSignature};
use pczt::roles::spend_finalizer::SpendFinalizer;
use pczt::roles::tx_extractor::TransactionExtractor;
use pczt::roles::updater::Updater;
use pczt::roles::verifier::Verifier;
use pczt::Pczt;
use rand::{rand_core::UnwrapErr, rngs::SysRng};
use serde_json::Value;
use zcash_protocol::consensus::NetworkType;

fn proving_key() -> &'static ProvingKey {
    static KEY: OnceLock<ProvingKey> = OnceLock::new();
    KEY.get_or_init(|| ProvingKey::build(orchard::circuit::OrchardCircuitVersion::PostNu6_3))
}

/// Signatures of P2PKH inputs can only be applied when the public keys are known. The
/// wallet recorded them along with the derivation paths.
fn reveal_public_keys(pczt: Pczt) -> Result<Pczt> {
    let mut keys = vec![];
    let pczt = Verifier::new(pczt)
        .map_err(|e| anyhow!("{e:?}"))?
        .with_transparent::<Infallible, _>(|bundle| {
            for input in bundle.inputs() {
                keys.push(input.bip32_derivation().keys().next().copied());
            }
            Ok(())
        })
        .map_err(|e| anyhow!("{e:?}"))?
        .finish();
    Ok(Updater::new(pczt)
        .map_err(|e| anyhow!("{e:?}"))?
        .update_transparent_with(|mut bundle| {
            for (index, key) in keys.iter().enumerate() {
                if let Some(key) = key {
                    bundle.update_input_with(index, |mut input| {
                        input.set_hash160_preimage(key.to_vec());
                        Ok(())
                    })?;
                }
            }
            Ok(())
        })
        .map_err(|e| anyhow!("{e:?}"))?
        .finish())
}

/// Apply the signatures from the device, create the proofs and extract the transaction.
///
/// Every signature and proof gets verified on the way.
pub fn finish(pczt: Pczt, signatures: &Value) -> Result<(String, Vec<u8>)> {
    let mut signer =
        Signer::new(reveal_public_keys(pczt)?, NetworkType::Main).map_err(|e| anyhow!("{e:?}"))?;
    for item in signatures.as_array().context("expected a list")? {
        let index = item["index"].as_u64().context("index")? as usize;
        let signature = hex::decode(item["signature"].as_str().context("signature")?)?;
        let kind = item["type"].as_str().context("type")?;
        let pool = match kind {
            "INPUT" => {
                let signature = secp256k1::ecdsa::Signature::from_der(&signature)?;
                signer
                    .append_transparent_signature(index, signature)
                    .map_err(|e| anyhow!("input {index}: {e:?}"))?;
                continue;
            }
            "PQ_INPUT" => {
                let signature =
                    bonsai::Signature::from_bytes(&signature).map_err(|e| anyhow!("{e:?}"))?;
                signer
                    .append_pq_signature(index, signature)
                    .map_err(|e| anyhow!("post-quantum input {index}: {e:?}"))?;
                continue;
            }
            "ORCHARD" => orchard::ValuePool::Orchard,
            "IRONWOOD" => orchard::ValuePool::Ironwood,
            _ => return Err(anyhow!("unknown type {kind}")),
        };
        let signature: [u8; 64] = signature
            .try_into()
            .map_err(|_| anyhow!("invalid signature length"))?;
        signer
            .apply_orchard_spend_auth_signature(&SpendAuthSignature::from_parts(
                pool, index, signature,
            ))
            .map_err(|e| anyhow!("{kind} {index}: {e:?}"))?;
    }

    complete(signer.finish())
}

/// Create the proofs of a signed transaction, and extract it.
pub fn complete(pczt: Pczt) -> Result<(String, Vec<u8>)> {
    let mut prover = Prover::new(pczt).map_err(|e| anyhow!("{e:?}"))?;
    if prover.requires_orchard_proof() {
        prover = prover
            .create_orchard_proof(UnwrapErr(SysRng), proving_key())
            .map_err(|e| anyhow!("{e:?}"))?;
    }
    if prover.requires_ironwood_proof() {
        prover = prover
            .create_ironwood_proof(UnwrapErr(SysRng), proving_key())
            .map_err(|e| anyhow!("{e:?}"))?;
    }
    let pczt = SpendFinalizer::new(prover.finish())
        .finalize_spends()
        .map_err(|e| anyhow!("{e:?}"))?;
    let tx = TransactionExtractor::new(pczt)
        .extract(UnwrapErr(SysRng))
        .map_err(|e| anyhow!("{e:?}"))?;
    let mut bytes = vec![];
    tx.write(&mut bytes)?;
    ensure!(!bytes.is_empty());
    Ok((tx.txid().to_string(), bytes))
}
