use std::convert::Infallible;

use anyhow::{anyhow, bail, ensure, Context, Result};
use orchard::note::NoteVersion;
use pczt::orchard::{Action, EncCiphertext};
use pczt::roles::redactor::Redactor;
use pczt::roles::signer::Signer;
use pczt::roles::verifier::Verifier;
use pczt::Pczt;
use serde_json::{json, Value};
use zcash_protocol::consensus::NetworkType;

const V6: u32 = 6;

/// Everything the device needs to verify and sign the transaction.
pub fn export(mut pczt: Pczt, account: u32) -> Result<Value> {
    pczt.resolve_fields().map_err(|e| anyhow!("{e:?}"))?;
    let global = pczt.global();
    ensure!(*global.tx_version() == V6, "not a v6 transaction");
    ensure!(
        pczt.sapling().spends().is_empty() && pczt.sapling().outputs().is_empty(),
        "Sapling is not supported"
    );
    ensure!(
        global.fallback_lock_time().unwrap_or(0) == 0,
        "lock time is not supported"
    );
    let coin_name = match global.coin_type() {
        133 => "Zcash",
        _ => "Zcash Testnet",
    };

    // Not used by the device, which computes the digest itself. Tests compare it.
    let sighash = Signer::new(pczt.clone(), NetworkType::Main)
        .map_err(|e| anyhow!("{e:?}"))?
        .shielded_sighash()
        .map_err(|e| anyhow!("{e:?}"))?;

    let (inputs, outputs) = transparent(&pczt)?;
    Ok(json!({
        "account": account,
        "coin_name": coin_name,
        "branch_id": global.consensus_branch_id(),
        "expiry": global.expiry_height(),
        "inputs": inputs,
        "outputs": outputs,
        "orchard_flags": pczt.orchard().flags(),
        "orchard": actions(&pczt, false)?,
        "ironwood_flags": pczt.ironwood().flags(),
        "ironwood": actions(&pczt, true)?,
        "sighash": hex::encode(sighash),
    }))
}

fn transparent(pczt: &Pczt) -> Result<(Vec<Value>, Vec<Value>)> {
    let mut inputs = vec![];
    let outputs = pczt
        .transparent()
        .outputs()
        .iter()
        .map(|output| {
            json!({
                "amount": output.value(),
                "script_pubkey": hex::encode(output.script_pubkey()),
            })
        })
        .collect();
    let mut missing_path = false;
    Verifier::new(pczt.clone())
        .map_err(|e| anyhow!("{e:?}"))?
        .with_transparent::<Infallible, _>(|bundle| {
            for input in bundle.inputs() {
                let path = input.bip32_derivation().values().next().map(|derivation| {
                    let path = derivation.derivation_path();
                    path.iter().map(|i| u32::from(*i)).collect::<Vec<_>>()
                });
                missing_path |= path.is_none();
                let mut prev_hash = input.prevout_txid().as_ref().to_vec();
                prev_hash.reverse();
                inputs.push(json!({
                    "address_n": path,
                    "prev_hash": hex::encode(prev_hash),
                    "prev_index": input.prevout_index(),
                    "amount": input.value().into_u64(),
                    "sequence": input.sequence().unwrap_or(u32::MAX),
                }));
            }
            Ok(())
        })
        .map_err(|e| anyhow!("{e:?}"))?;
    ensure!(!missing_path, "a transparent input has no derivation path");
    Ok((inputs, outputs))
}

/// The memos, or None where the ciphertext cannot be decrypted (dummy outputs).
fn memos(pczt: &Pczt, ironwood: bool) -> Result<Vec<Option<Vec<u8>>>> {
    let redactor = Redactor::new(pczt.clone()).map_err(|e| anyhow!("{e:?}"))?;
    let memo = |action: &Action| match action.output().enc_ciphertext() {
        EncCiphertext::MemoPlaintext(memo) => Some(memo.to_memo().to_vec()),
        EncCiphertext::Encrypted(_) => None,
    };
    Ok(if ironwood {
        let pczt = redactor
            .redact_ironwood_with(|mut bundle| {
                bundle.redact_actions(|mut action| {
                    action.replace_enc_ciphertext_with_decrypted_memo_plaintext(NoteVersion::V3)
                })
            })
            .finish();
        pczt.ironwood().actions().iter().map(memo).collect()
    } else {
        let pczt = redactor
            .redact_orchard_with(|mut bundle| {
                bundle.redact_actions(|mut action| {
                    action.replace_enc_ciphertext_with_decrypted_memo_plaintext(NoteVersion::V2)
                })
            })
            .finish();
        pczt.orchard().actions().iter().map(memo).collect()
    })
}

fn actions(pczt: &Pczt, ironwood: bool) -> Result<Vec<Value>> {
    let wire = if ironwood {
        pczt.ironwood()
    } else {
        pczt.orchard()
    };
    let memos = memos(pczt, ironwood)?;
    let mut result = Err(anyhow!("bundle was not parsed"));
    let mut collect = |bundle: &orchard::pczt::Bundle| {
        result = wire
            .actions()
            .iter()
            .zip(bundle.actions())
            .zip(&memos)
            .map(|((wire, parsed), memo)| action(wire, parsed, memo.as_deref()))
            .collect();
    };
    let verifier = Verifier::new(pczt.clone()).map_err(|e| anyhow!("{e:?}"))?;
    if ironwood {
        verifier
            .with_ironwood::<Infallible, _>(|bundle| {
                collect(bundle);
                Ok(())
            })
            .map_err(|e| anyhow!("{e:?}"))?;
    } else {
        verifier
            .with_orchard::<Infallible, _>(|bundle| {
                collect(bundle);
                Ok(())
            })
            .map_err(|e| anyhow!("{e:?}"))?;
    }
    result
}

fn action(wire: &Action, parsed: &orchard::pczt::Action, memo: Option<&[u8]>) -> Result<Value> {
    let EncCiphertext::Encrypted(enc_ciphertext) = wire.output().enc_ciphertext() else {
        bail!("missing ciphertext");
    };
    let encoded = [
        &wire.cv_net().context("missing cv_net")?[..],
        wire.spend().nullifier(),
        wire.spend().rk(),
        &wire.output().cmx().context("missing cmx")?,
        wire.output().ephemeral_key(),
        enc_ciphertext,
        wire.output().out_ciphertext(),
    ]
    .concat();

    let spend = parsed.spend();
    // The creator of the PCZT already signed the dummy spends.
    let spend = if spend.spend_auth_sig().is_some() {
        Value::Null
    } else {
        json!({
            "recipient": hex::encode(spend.recipient().context("missing recipient")?.to_raw_address_bytes()),
            "amount": spend.value().context("missing value")?.inner(),
            "rho": hex::encode(spend.rho().context("missing rho")?.to_bytes()),
            "rseed": hex::encode(spend.rseed().context("missing rseed")?.as_bytes()),
            "alpha": hex::encode(alpha(parsed)?),
        })
    };
    let output = wire.output();
    Ok(json!({
        "encoded": hex::encode(encoded),
        "rcv": hex::encode(parsed.rcv().as_ref().context("missing rcv")?.to_bytes()),
        "spend": spend,
        "recipient": hex::encode(output.recipient().context("missing recipient")?),
        "amount": output.value().context("missing value")?,
        "rseed": hex::encode(output.rseed().context("missing rseed")?),
        "memo": memo.map(hex::encode),
        "address": output.user_address(),
    }))
}

fn alpha(action: &orchard::pczt::Action) -> Result<[u8; 32]> {
    use pasta_curves::group::ff::PrimeField;
    Ok(action
        .spend()
        .alpha()
        .as_ref()
        .context("missing alpha")?
        .to_repr())
}
