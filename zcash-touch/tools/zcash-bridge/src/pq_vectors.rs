//! Version 7 transactions for tests, with and without post-quantum coins.

use ::transparent::address::TransparentAddress;
use ::transparent::builder::PqInputInfo;
use ::transparent::bundle::pq::bonsai::{KeyMode, PublicKey};
use ::transparent::bundle::pq::{Output, Scheme};
use ::transparent::bundle::{OutPoint, TxOut};
use anyhow::{anyhow, Result};
use orchard::keys::Scope as OrchardScope;
use orchard::note::NoteVersion;
use pczt::roles::signer::Signer;
use pczt::roles::updater::Updater;
use pczt::Pczt;
use secrecy::SecretVec;
use sha2::{Digest, Sha256};
use zcash_keys::address::UnifiedAddress;
use zcash_keys::keys::transparent::pq::{
    pq_receiver, receiver_output, PqKeyIndex, PqKeyOrigin, SeedPqSigner,
};
use zcash_keys::keys::transparent::TransparentKeyScope;
use zcash_primitives::transaction::builder::Builder;
use zcash_primitives::transaction::fees::zip317;
use zcash_primitives::transaction::TxVersion;
use zcash_protocol::consensus::{MainNetwork, NetworkType, MAIN_NETWORK};
use zcash_protocol::memo::MemoBytes;
use zcash_protocol::value::Zatoshis;
use zip32::{AccountId, Scope};

use crate::vectors::{
    builder, finalize, own_public_address, received, zat, Fee, Setup, NU8_HEIGHT,
};

type V7Builder = Builder<MainNetwork, ()>;

/// The official signer, and the only key which ZIP 333 allows for the account.
fn official_signer(seed: &[u8], account: u32) -> Result<(SeedPqSigner, PublicKey)> {
    let origin = PqKeyOrigin::zip333(
        NetworkType::Main,
        AccountId::try_from(account)?,
        Scope::External,
        PqKeyIndex::from_u32(0).expect("valid index"),
        Scheme::BONSAI,
        KeyMode::Regular,
    );
    let mut signer =
        SeedPqSigner::new(SecretVec::new(seed.to_vec())).map_err(|e| anyhow!("{e:?}"))?;
    let key = signer.public_key(&origin).map_err(|e| anyhow!("{e:?}"))?;
    signer.register(origin, key);
    Ok((signer, key))
}

pub fn public_key(seed: &[u8], account: u32) -> Result<PublicKey> {
    Ok(official_signer(seed, account)?.1)
}

/// SHA-256 of the signatures made by the official signer. It is deterministic, so the
/// device has to make the same ones.
pub fn signature_hashes(pczt: &Pczt, seed: &[u8]) -> Result<Vec<String>> {
    if pczt.transparent().pq_inputs().is_empty() {
        return Ok(vec![]);
    }
    let (official, key) = official_signer(seed, 0)?;
    let mut signer = Signer::new(pczt.clone(), NetworkType::Main).map_err(|e| anyhow!("{e:?}"))?;
    signer.sign_pq(&official).map_err(|e| anyhow!("{e:?}"))?;
    let signed = signer.finish();
    let inputs = signed.transparent().pq_inputs().iter();
    Ok(inputs
        .map(|input| hex::encode(Sha256::digest(input.partial_signatures()[key.as_bytes()])))
        .collect())
}

pub fn address(key: &PublicKey) -> String {
    UnifiedAddress::from_pq_p2sh_receiver(None, pq_receiver(key), None, None).encode(&MAIN_NETWORK)
}

/// Other addresses which lead to the same output, for tests of the address check.
pub fn other_addresses(setup: &Setup) -> Result<serde_json::Value> {
    let receiver = pq_receiver(&public_key(&[9; 32], 0)?);
    let encode = |orchard, height: Option<u32>, time| {
        UnifiedAddress::from_pq_p2sh_receiver(orchard, receiver, height.map(Into::into), time)
            .encode(&MAIN_NETWORK)
    };
    Ok(serde_json::json!({
        "plain": encode(None, None, None),
        "with_orchard": encode(Some(setup.foreign), None, None),
        "expires_later": encode(None, Some(NU8_HEIGHT + 1_000_000), None),
        "expires_sooner": encode(None, Some(NU8_HEIGHT), None),
        "expires_at_time": encode(None, None, Some(1_900_000_000)),
        "other": address(&public_key(&[10; 32], 0)?),
    }))
}

fn output(key: &PublicKey, value: Zatoshis) -> Output<Zatoshis> {
    receiver_output(&pq_receiver(key), value)
}

fn spend(builder: &mut V7Builder, key: &PublicKey, index: u32, value: u64) -> Result<()> {
    let input = PqInputInfo::from_parts(
        OutPoint::new([5; 32], index),
        output(key, zat(value)),
        zcash_script::script::Code(key.single_key_body().to_vec()),
    )
    .map_err(|e| anyhow!("{e:?}"))?;
    builder.add_transparent_pq_input(input);
    Ok(())
}

/// Build the transaction twice: without the change to learn the fee, and with it.
fn with_change(total: u64, build: impl Fn(Zatoshis) -> Result<V7Builder>) -> Result<Pczt> {
    let fee = build(zat(1))?
        .get_fee(&zip317::FeeRule::standard())
        .map_err(|e| anyhow!("{e:?}"))?;
    finalize(build(zat(total - fee.into_u64()))?)
}

fn v7(
    orchard: Option<&(orchard::Note, orchard::tree::MerklePath)>,
    ironwood: Option<&(orchard::Note, orchard::tree::MerklePath)>,
) -> Result<V7Builder> {
    let mut builder = builder(NU8_HEIGHT, orchard, ironwood);
    builder.propose_version::<Fee>(TxVersion::V7)?;
    Ok(builder)
}

pub fn all(setup: &Setup) -> Result<Vec<(&'static str, Pczt)>> {
    let own = public_key(&setup.seed, 0)?;
    let foreign = public_key(&[9; 32], 0)?;
    let fvk = &setup.fvk;
    let external = fvk.address_at(0u32, OrchardScope::External);
    let internal = fvk.address_at(0u32, OrchardScope::Internal);
    let internal_ovk = Some(fvk.to_ovk(OrchardScope::Internal));
    let note = received(external, 1_000_000, NoteVersion::V3);
    let old_note = received(internal, 500_000, NoteVersion::V2);

    // Pay someone, the rest goes back.
    let pq_send = with_change(1_000_000 - 400_000, |change| {
        let mut builder = v7(None, None)?;
        spend(&mut builder, &own, 0, 1_000_000)?;
        builder.add_transparent_pq_output(output(&foreign, zat(400_000)));
        builder.add_transparent_pq_output(output(&own, change));
        Ok(builder)
    })?;

    // Move two coins to the Ironwood pool.
    let pq_shield = with_change(1_000_000, |change| {
        let mut builder = v7(None, None)?;
        spend(&mut builder, &own, 0, 700_000)?;
        spend(&mut builder, &own, 3, 300_000)?;
        builder.add_ironwood_output::<Fee>(
            internal_ovk.clone(),
            internal,
            change,
            MemoBytes::empty(),
        )?;
        Ok(builder)
    })?;

    // Move a part of a shielded coin to the own post-quantum address.
    let pq_receive = with_change(1_000_000 - 300_000, |change| {
        let mut builder = v7(None, Some(&note))?;
        builder.add_ironwood_spend::<Fee>(fvk.clone(), note.0, note.1.clone())?;
        builder.add_transparent_pq_output(output(&own, zat(300_000)));
        builder.add_ironwood_output::<Fee>(
            internal_ovk.clone(),
            internal,
            change,
            MemoBytes::empty(),
        )?;
        Ok(builder)
    })?;

    // Version 7 without anything post-quantum.
    let v7_send = with_change(1_000_000 - 400_000, |change| {
        let mut builder = v7(None, Some(&note))?;
        builder.add_ironwood_spend::<Fee>(fvk.clone(), note.0, note.1.clone())?;
        builder.add_ironwood_output::<Fee>(
            Some(fvk.to_ovk(OrchardScope::External)),
            setup.foreign,
            zat(400_000),
            MemoBytes::from_bytes(b"Version 7")?,
        )?;
        builder.add_ironwood_output::<Fee>(
            internal_ovk.clone(),
            internal,
            change,
            MemoBytes::empty(),
        )?;
        Ok(builder)
    })?;

    // Everything at once: all kinds of inputs, and all kinds of outputs.
    let (pubkey, own_address, derivation) =
        own_public_address(setup, TransparentKeyScope::EXTERNAL)?;
    let total = 200_000 + 600_000 + 300_000 + 1_000_000 + 500_000;
    let v7_mixed = with_change(total - 111_000 - 222_000 - 333_000, |change| {
        let mut builder = v7(Some(&old_note), Some(&note))?;
        builder.add_transparent_p2pkh_input(
            pubkey,
            OutPoint::new([3; 32], 1),
            TxOut::new(zat(200_000), own_address.script().into()),
        )?;
        spend(&mut builder, &own, 0, 600_000)?;
        spend(&mut builder, &own, 1, 300_000)?;
        builder.add_orchard_spend::<Fee>(fvk.clone(), old_note.0, old_note.1.clone())?;
        builder.add_ironwood_spend::<Fee>(fvk.clone(), note.0, note.1.clone())?;
        builder
            .add_transparent_output(&TransparentAddress::PublicKeyHash([7; 20]), zat(111_000))?;
        builder.add_transparent_pq_output(output(&foreign, zat(222_000)));
        builder.add_transparent_pq_output(output(&own, zat(333_000)));
        builder.add_ironwood_output::<Fee>(
            internal_ovk.clone(),
            internal,
            change,
            MemoBytes::empty(),
        )?;
        Ok(builder)
    })?;
    let v7_mixed = Updater::new(v7_mixed)
        .map_err(|e| anyhow!("{e:?}"))?
        .update_transparent_with(|mut bundle| {
            bundle.update_input_with(0, |mut input| {
                input.set_bip32_derivation(pubkey.serialize(), derivation);
                Ok(())
            })
        })
        .map_err(|e| anyhow!("{e:?}"))?
        .finish();

    Ok(vec![
        ("pq_send", pq_send),
        ("pq_shield", pq_shield),
        ("pq_receive", pq_receive),
        ("v7_send", v7_send),
        ("v7_mixed", v7_mixed),
    ])
}
