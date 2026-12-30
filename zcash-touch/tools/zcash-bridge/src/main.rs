//! Host side of shielded Zcash signing.
//!
//! The device does not parse PCZTs (partially created Zcash transactions). This tool
//! turns a PCZT made by a wallet into the JSON which `trezorctl zcash sign-tx` sends to
//! the device, then puts the signatures back, creates the proofs, and extracts the final
//! transaction. All cryptography is done by the official `pczt` and `orchard` crates.

mod export;
mod finish;
mod pq_vectors;
mod vectors;

use std::fs;

use anyhow::{bail, Context, Result};
use pczt::Pczt;

const USAGE: &str = "Usage:
  zcash-bridge export <in.pczt> <account>            JSON for `trezorctl zcash sign-tx`
  zcash-bridge finish <in.pczt> <signatures.json>    signed transaction as hex
  zcash-bridge complete <signed.pczt>                the same, signatures are in the file
  zcash-bridge vectors <directory> <seed as hex>     test transactions
  zcash-bridge demo <directory> <seed as hex>        the same with everyday amounts
  zcash-bridge address <seed as hex> <account> <index>
  zcash-bridge pq-address <seed as hex> <account>
  zcash-bridge pq-public-key <seed as hex> <account>
  zcash-bridge check-viewing-key <uview...> <seed as hex> <account>";

pub fn read_pczt(path: &str) -> Result<Pczt> {
    let bytes = fs::read(path).with_context(|| path.to_owned())?;
    Pczt::parse(&bytes).map_err(|e| anyhow::anyhow!("{e:?}"))
}

fn main() -> Result<()> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let args: Vec<&str> = args.iter().map(String::as_str).collect();
    match args[..] {
        ["export", path, account] => {
            let tx = export::export(read_pczt(path)?, account.parse()?)?;
            println!("{}", serde_json::to_string_pretty(&tx)?);
        }
        ["finish", path, signatures] => {
            let signatures = serde_json::from_str(&fs::read_to_string(signatures)?)?;
            let (txid, tx) = finish::finish(read_pczt(path)?, &signatures)?;
            eprintln!("txid {txid}");
            println!("{}", hex::encode(tx));
        }
        ["complete", path] => {
            let (txid, tx) = finish::complete(read_pczt(path)?)?;
            eprintln!("txid {txid}");
            println!("{}", hex::encode(tx));
        }
        ["vectors", dir, seed] => {
            vectors::write(dir, &hex::decode(seed)?, 1, "Thanks for the coffee")?
        }
        ["demo", dir, seed] => {
            vectors::write(dir, &hex::decode(seed)?, 50, "Dinner on Friday, thank you!")?
        }
        ["address", seed, account, index] => {
            let fvk = vectors::account_key(&hex::decode(seed)?, account.parse()?)?.1;
            println!("{}", vectors::unified_address(&fvk, index.parse()?)?);
        }
        ["pq-address", seed, account] => {
            let key = pq_vectors::public_key(&hex::decode(seed)?, account.parse()?)?;
            println!("{}", pq_vectors::address(&key));
        }
        ["pq-public-key", seed, account] => {
            let key = pq_vectors::public_key(&hex::decode(seed)?, account.parse()?)?;
            println!("{}", hex::encode(key.as_bytes()));
        }
        ["check-viewing-key", key, seed, account] => {
            vectors::check_viewing_key(key, &hex::decode(seed)?, account.parse()?)?;
            println!("OK");
        }
        _ => bail!("{USAGE}"),
    }
    Ok(())
}
