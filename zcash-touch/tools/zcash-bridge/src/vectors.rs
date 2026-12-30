//! Realistic transactions for tests. The coins are made up, and exist on no network.

use std::convert::Infallible;
use std::fs;
use std::path::Path;

use ::transparent::address::TransparentAddress;
use ::transparent::bundle::{OutPoint, TxOut};
use ::transparent::pczt::Bip32Derivation;
use anyhow::{anyhow, ensure, Result};
use orchard::keys::{FullViewingKey, Scope, SpendingKey};
use orchard::note::{NoteVersion, RandomSeed, Rho};
use orchard::tree::{MerkleHashOrchard, MerklePath};
use orchard::value::NoteValue;
use orchard::{Address, Note};
use pczt::roles::creator::Creator;
use pczt::roles::io_finalizer::IoFinalizer;
use pczt::roles::signer::Signer;
use pczt::roles::updater::Updater;
use pczt::Pczt;
use rand::{rand_core::UnwrapErr, rngs::SysRng};
use zcash_keys::address::UnifiedAddress;
use zcash_keys::keys::transparent::{
    AccountPrivKey, IncomingViewingKey, NonHardenedChildIndex, TransparentKeyScope,
};
use zcash_keys::keys::UnifiedFullViewingKey;
use zcash_primitives::transaction::builder::{BuildConfig, Builder, BundlePadding, PcztResult};
use zcash_primitives::transaction::fees::zip317;
use zcash_protocol::consensus::{BlockHeight, MAIN_NETWORK};
use zcash_protocol::memo::MemoBytes;
use zcash_protocol::value::Zatoshis;
use zip32::{AccountId, ChildIndex};

/// The builder is generic over the errors of the fee rule.
pub type Fee = Infallible;

const NU6_3_HEIGHT: u32 = 3_430_000;
const NU7_HEIGHT: u32 = 3_550_000;
pub const NU8_HEIGHT: u32 = 3_730_000;

pub fn account_key(seed: &[u8], account: u32) -> Result<(SpendingKey, FullViewingKey)> {
    let sk = SpendingKey::from_zip32_seed(seed, 133, AccountId::try_from(account)?)
        .map_err(|e| anyhow!("{e:?}"))?;
    let fvk = FullViewingKey::from(&sk);
    Ok((sk, fvk))
}

pub fn unified_address(fvk: &FullViewingKey, index: u32) -> Result<String> {
    let address = fvk.address_at(index, Scope::External);
    Ok(encode(address))
}

fn encode(address: Address) -> String {
    UnifiedAddress::from_receivers(Some(address), None, None, None, None)
        .expect("has a shielded receiver")
        .encode(&MAIN_NETWORK)
}

/// Check that a viewing key from the device is what other wallets expect.
pub fn check_viewing_key(encoded: &str, seed: &[u8], account: u32) -> Result<()> {
    let decoded =
        UnifiedFullViewingKey::decode(&MAIN_NETWORK, encoded).map_err(|e| anyhow!("{e:?}"))?;
    let fvk = account_key(seed, account)?.1;
    let orchard = decoded.orchard().map(|key| key.to_bytes());
    ensure!(orchard == Some(fvk.to_bytes()), "wrong key");
    ensure!(decoded.p2pkh().is_none(), "unexpected transparent key");
    Ok(())
}

pub struct Setup {
    pub seed: Vec<u8>,
    pub fvk: FullViewingKey,
    pub foreign: Address,
    /// Multiplies the amounts of some transactions, for pictures.
    pub scale: u64,
}

/// A note received earlier. It is the only leaf of the commitment tree.
pub fn received(address: Address, value: u64, version: NoteVersion) -> (Note, MerklePath) {
    let rho = Rho::from_bytes(&[1; 32]).unwrap();
    let rseed = (0u8..=255)
        .find_map(|b| RandomSeed::from_bytes([b; 32], &rho).into_option())
        .unwrap();
    let note = Note::from_parts(address, NoteValue::from_raw(value), rho, rseed, version).unwrap();
    let zero = MerkleHashOrchard::from_bytes(&[0; 32]).unwrap();
    (note, MerklePath::from_parts(0, [zero; 32]))
}

pub fn zat(value: u64) -> Zatoshis {
    Zatoshis::from_u64(value).unwrap()
}

/// ZIP 317. The official builder refuses any other fee.
fn fee(height: u32, actions: u64) -> u64 {
    actions * if height < NU8_HEIGHT { 5_000 } else { 1_000 }
}

fn memo(text: &str) -> MemoBytes {
    MemoBytes::from_bytes(text.as_bytes()).unwrap()
}

pub fn builder(
    height: u32,
    orchard: Option<&(Note, MerklePath)>,
    ironwood: Option<&(Note, MerklePath)>,
) -> Builder<zcash_protocol::consensus::MainNetwork, ()> {
    let anchor = |(note, path): &(Note, MerklePath)| path.root(note.commitment().into());
    Builder::new(
        MAIN_NETWORK,
        BlockHeight::from_u32(height),
        BuildConfig::Standard {
            sapling_anchor: None,
            orchard_anchor: orchard.map(anchor),
            ironwood_anchor: Some(ironwood.map_or(orchard::Anchor::empty_tree(), anchor)),
            orchard_padding: BundlePadding::DEFAULT,
            ironwood_padding: BundlePadding::DEFAULT,
        },
    )
}

pub fn finalize(builder: Builder<zcash_protocol::consensus::MainNetwork, ()>) -> Result<Pczt> {
    let PcztResult { pczt_parts, .. } = builder
        .build_for_pczt(UnwrapErr(SysRng), &zip317::FeeRule::standard())
        .map_err(|e| anyhow!("{e:?}"))?;
    let pczt = Creator::build_from_parts(pczt_parts).map_err(|e| anyhow!("{e:?}"))?;
    IoFinalizer::new(pczt)
        .finalize_io(UnwrapErr(SysRng))
        .map_err(|e| anyhow!("{e:?}"))
}

/// Ironwood: pay someone 0.004 with a memo, the rest is change.
fn send(setup: &Setup, height: u32, text: &str, hidden: bool) -> Result<Pczt> {
    let Setup {
        fvk,
        foreign,
        scale,
        ..
    } = setup;
    let coin = received(
        fvk.address_at(0u32, Scope::External),
        1_000_000 * scale,
        NoteVersion::V3,
    );
    let mut builder = builder(height, None, Some(&coin));
    builder.add_ironwood_spend::<Fee>(fvk.clone(), coin.0, coin.1)?;
    let ovk = (!hidden).then(|| fvk.to_ovk(Scope::External));
    builder.add_ironwood_output::<Fee>(ovk, *foreign, zat(400_000 * scale), memo(text))?;
    builder.add_ironwood_output::<Fee>(
        Some(fvk.to_ovk(Scope::Internal)),
        fvk.address_at(0u32, Scope::Internal),
        zat(600_000 * scale - fee(height, 2)),
        MemoBytes::empty(),
    )?;
    finalize(builder)
}

/// Move everything from the Orchard to the Ironwood pool of the same account.
fn migrate(setup: &Setup) -> Result<Pczt> {
    let fvk = &setup.fvk;
    let address = fvk.address_at(0u32, Scope::Internal);
    let coin = received(address, 1_000_000, NoteVersion::V2);
    let mut builder = builder(NU8_HEIGHT, Some(&coin), None);
    builder.add_orchard_spend::<Fee>(fvk.clone(), coin.0, coin.1)?;
    builder.add_ironwood_output::<Fee>(
        Some(fvk.to_ovk(Scope::Internal)),
        address,
        zat(1_000_000 - fee(NU8_HEIGHT, 4)),
        MemoBytes::empty(),
    )?;
    finalize(builder)
}

/// Pay a public address from the Ironwood pool.
fn deshield(setup: &Setup) -> Result<Pczt> {
    let fvk = &setup.fvk;
    let coin = received(
        fvk.address_at(0u32, Scope::External),
        1_000_000 * setup.scale,
        NoteVersion::V3,
    );
    let mut builder = builder(NU8_HEIGHT, None, Some(&coin));
    builder.add_ironwood_spend::<Fee>(fvk.clone(), coin.0, coin.1)?;
    builder.add_transparent_output(
        &TransparentAddress::PublicKeyHash([7; 20]),
        zat(300_000 * setup.scale),
    )?;
    builder.add_ironwood_output::<Fee>(
        Some(fvk.to_ovk(Scope::Internal)),
        fvk.address_at(0u32, Scope::Internal),
        zat(700_000 * setup.scale - fee(NU8_HEIGHT, 3)),
        MemoBytes::empty(),
    )?;
    finalize(builder)
}

/// Move transparent coins of the account to its Ironwood pool. With `mixed` a shielded
/// coin is spent as well, so both kinds of signatures are needed.
fn shield(setup: &Setup, mixed: bool) -> Result<Pczt> {
    let fvk = &setup.fvk;
    let account = AccountPrivKey::from_seed(&MAIN_NETWORK, &setup.seed, AccountId::ZERO)
        .map_err(|e| anyhow!("{e:?}"))?;
    let (address, index) = account
        .to_account_pubkey()
        .derive_external_ivk()
        .map_err(|e| anyhow!("{e:?}"))?
        .default_address();
    let pubkey = account
        .derive_external_secret_key(index)
        .map_err(|e| anyhow!("{e:?}"))?
        .public_key();

    let coin = mixed.then(|| {
        received(
            fvk.address_at(0u32, Scope::External),
            1_000_000,
            NoteVersion::V3,
        )
    });
    let mut builder = builder(NU8_HEIGHT, None, coin.as_ref());
    let mut change = 1_000_000 - fee(NU8_HEIGHT, 4);
    if let Some((note, path)) = coin {
        change += note.value().inner();
        builder.add_ironwood_spend::<Fee>(fvk.clone(), note, path)?;
    }
    for n in 0..2u32 {
        builder.add_transparent_p2pkh_input(
            pubkey,
            OutPoint::new([3; 32], n),
            TxOut::new(zat(500_000), address.script().into()),
        )?;
    }
    builder.add_ironwood_output::<Fee>(
        Some(fvk.to_ovk(Scope::Internal)),
        fvk.address_at(0u32, Scope::Internal),
        zat(change),
        MemoBytes::empty(),
    )?;
    let pczt = finalize(builder)?;

    let updater = Updater::new(pczt).map_err(|e| anyhow!("{e:?}"))?;
    let path = vec![
        ChildIndex::hardened(44).index(),
        ChildIndex::hardened(133).index(),
        ChildIndex::hardened(0).index(),
        0,
        index.index(),
    ];
    Ok(updater
        .update_transparent_with(|mut bundle| {
            for n in 0..2 {
                bundle.update_input_with(n, |mut input| {
                    input.set_bip32_derivation(
                        pubkey.serialize(),
                        Bip32Derivation::parse([0; 32], path.clone()).expect("valid path"),
                    );
                    Ok(())
                })?;
            }
            Ok(())
        })
        .map_err(|e| anyhow!("{e:?}"))?
        .finish())
}

/// First public address of the account, and what a wallet knows about it.
pub fn own_public_address(
    setup: &Setup,
    scope: TransparentKeyScope,
) -> Result<(secp256k1::PublicKey, TransparentAddress, Bip32Derivation)> {
    let index = NonHardenedChildIndex::ZERO;
    let pubkey = AccountPrivKey::from_seed(&MAIN_NETWORK, &setup.seed, AccountId::ZERO)
        .map_err(|e| anyhow!("{e:?}"))?
        .derive_secret_key(scope, index)
        .map_err(|e| anyhow!("{e:?}"))?
        .public_key();
    let scope = if scope == TransparentKeyScope::EPHEMERAL {
        2
    } else {
        0
    };
    let account = [44, 133, 0].map(|i| ChildIndex::hardened(i).index());
    let path = [account.as_slice(), &[scope, index.index()]].concat();
    let derivation = Bip32Derivation::parse([0; 32], path).map_err(|e| anyhow!("{e:?}"))?;
    Ok((pubkey, TransparentAddress::from_pubkey(&pubkey), derivation))
}

/// Move coins from the Ironwood pool to a public address of the same account.
fn withdraw(setup: &Setup, scope: TransparentKeyScope) -> Result<Pczt> {
    let fvk = &setup.fvk;
    let (pubkey, address, derivation) = own_public_address(setup, scope)?;
    let coin = received(
        fvk.address_at(0u32, Scope::External),
        1_000_000 * setup.scale,
        NoteVersion::V3,
    );
    let mut builder = builder(NU8_HEIGHT, None, Some(&coin));
    builder.add_ironwood_spend::<Fee>(fvk.clone(), coin.0, coin.1)?;
    builder.add_transparent_output(&address, zat(300_000 * setup.scale))?;
    builder.add_ironwood_output::<Fee>(
        Some(fvk.to_ovk(Scope::Internal)),
        fvk.address_at(0u32, Scope::Internal),
        zat(700_000 * setup.scale - fee(NU8_HEIGHT, 3)),
        MemoBytes::empty(),
    )?;
    let pczt = finalize(builder)?;
    if scope == TransparentKeyScope::EPHEMERAL {
        // Vizor does not tell the device that a short-lived address is its own.
        return Ok(pczt);
    }
    Ok(Updater::new(pczt)
        .map_err(|e| anyhow!("{e:?}"))?
        .update_transparent_with(|mut bundle| {
            bundle.update_output_with(0, |mut output| {
                output.set_bip32_derivation(pubkey.serialize(), derivation);
                Ok(())
            })
        })
        .map_err(|e| anyhow!("{e:?}"))?
        .finish())
}

/// Second step of paying an address which accepts only transparent coins (ZIP 320). The
/// first one moved the coins to a short-lived public address of the wallet.
fn pay_from_public_address(setup: &Setup) -> Result<Pczt> {
    let (pubkey, address, derivation) = own_public_address(setup, TransparentKeyScope::EPHEMERAL)?;
    let mut builder = builder(NU8_HEIGHT, None, None);
    builder.add_transparent_p2pkh_input(
        pubkey,
        OutPoint::new([4; 32], 0),
        TxOut::new(zat(300_000), address.script().into()),
    )?;
    builder.add_transparent_output(
        &TransparentAddress::PublicKeyHash([7; 20]),
        zat(300_000 - fee(NU8_HEIGHT, 2)),
    )?;
    Ok(Updater::new(finalize(builder)?)
        .map_err(|e| anyhow!("{e:?}"))?
        .update_transparent_with(|mut bundle| {
            bundle.update_input_with(0, |mut input| {
                input.set_bip32_derivation(pubkey.serialize(), derivation);
                Ok(())
            })
        })
        .map_err(|e| anyhow!("{e:?}"))?
        .finish())
}

/// Add what a wallet knows, and tells the device: which account owns the spent notes, and
/// the address entered by the user.
fn annotate(pczt: Pczt, foreign: Address, entered: &str) -> Result<Pczt> {
    let update = |mut bundle: orchard::pczt::Updater<'_>| {
        let actions: Vec<(bool, bool)> = bundle
            .bundle()
            .actions()
            .iter()
            .map(|action| {
                (
                    action.spend().value().is_some_and(|v| v.inner() != 0),
                    *action.output().recipient() == Some(foreign),
                )
            })
            .collect();
        for (index, (is_spend, is_payment)) in actions.into_iter().enumerate() {
            bundle.update_action_with(index, |mut action| {
                if is_spend {
                    let path = [32, 133, 0].map(|i| ChildIndex::hardened(i).index());
                    let derivation = orchard::pczt::Zip32Derivation::parse([0; 32], path.to_vec());
                    action.set_spend_zip32_derivation(derivation.expect("valid path"));
                }
                if is_payment {
                    action.set_output_user_address(entered.to_owned());
                }
                Ok(())
            })?;
        }
        Ok(())
    };
    Ok(Updater::new(pczt)
        .map_err(|e| anyhow!("{e:?}"))?
        .update_orchard_with(update)
        .map_err(|e| anyhow!("{e:?}"))?
        .update_ironwood_with(update)
        .map_err(|e| anyhow!("{e:?}"))?
        .finish())
}

/// With another `scale` and `text` than in our tests, the payments look like everyday ones.
pub fn write(dir: &str, seed: &[u8], scale: u64, text: &str) -> Result<()> {
    let setup = Setup {
        scale,
        seed: seed.to_vec(),
        fvk: account_key(seed, 0)?.1,
        foreign: account_key(&[9; 32], 0)?
            .1
            .address_at(0u32, Scope::External),
    };
    let vizor = Path::new(dir).join("vizor");
    fs::create_dir_all(&vizor)?;
    let entered = UnifiedAddress::from_receivers(
        Some(setup.foreign),
        None,
        Some(TransparentAddress::PublicKeyHash([7; 20])),
        None,
        None,
    )
    .expect("has a shielded receiver")
    .encode(&MAIN_NETWORK);
    fs::write(vizor.join("entered_address"), &entered)?;
    let write_vizor = |name: &str, pczt: Pczt| -> Result<()> {
        let pczt = annotate(pczt, setup.foreign, &entered)?;
        let sighash = Signer::new(pczt.clone(), zcash_protocol::consensus::NetworkType::Main)
            .map_err(|e| anyhow!("{e:?}"))?
            .shielded_sighash()
            .map_err(|e| anyhow!("{e:?}"))?;
        fs::write(
            vizor.join(name).with_extension("sighash"),
            hex::encode(sighash),
        )?;
        let bytes = pczt.serialize().map_err(|e| anyhow!("{e:?}"))?;
        Ok(fs::write(vizor.join(name).with_extension("pczt"), bytes)?)
    };
    write_vizor("withdraw", withdraw(&setup, TransparentKeyScope::EXTERNAL)?)?;
    write_vizor(
        "tex_first",
        withdraw(&setup, TransparentKeyScope::EPHEMERAL)?,
    )?;
    write_vizor("tex_second", pay_from_public_address(&setup)?)?;

    for (name, pczt) in [
        ("send", send(&setup, NU8_HEIGHT, text, false)?),
        ("send_nu6_3", send(&setup, NU6_3_HEIGHT, "", false)?),
        ("send_nu7", send(&setup, NU7_HEIGHT, "", false)?),
        (
            "send_unicode_memo",
            send(&setup, NU8_HEIGHT, "caf\u{e9}", false)?,
        ),
        ("send_hidden", send(&setup, NU8_HEIGHT, "", true)?),
        ("migrate", migrate(&setup)?),
        ("deshield", deshield(&setup)?),
        ("shield", shield(&setup, false)?),
        ("mixed", shield(&setup, true)?),
    ] {
        let tx = crate::export::export(pczt.clone(), 0)?;
        let path = Path::new(dir).join(name);
        fs::write(
            path.with_extension("json"),
            serde_json::to_string_pretty(&tx)?,
        )?;
        let bytes = pczt.clone().serialize().map_err(|e| anyhow!("{e:?}"))?;
        fs::write(path.with_extension("pczt"), bytes)?;
        write_vizor(name, pczt)?;
        println!("{name}");
    }
    for (name, pczt) in crate::pq_vectors::all(&setup)? {
        let path = Path::new(dir).join(name);
        let mut tx = crate::export::export(pczt.clone(), 0)?;
        if name == "pq_send" {
            tx["addresses"] = crate::pq_vectors::other_addresses(&setup)?;
        }
        tx["pq_signature_hashes"] =
            serde_json::json!(crate::pq_vectors::signature_hashes(&pczt, seed)?);
        fs::write(
            path.with_extension("json"),
            serde_json::to_string_pretty(&tx)?,
        )?;
        let bytes = pczt.serialize().map_err(|e| anyhow!("{e:?}"))?;
        fs::write(path.with_extension("pczt"), bytes)?;
        println!("{name}");
    }
    Ok(())
}
