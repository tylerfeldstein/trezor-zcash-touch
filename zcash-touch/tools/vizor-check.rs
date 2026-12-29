//! Uses Vizor's own code to add an account of a hardware wallet and to sign transactions.
//! Everything goes through the functions which are called by the app, unchanged.
//! `check-vizor.sh` copies this file to the examples of Vizor.
//!
//! vizor-check <directory> <name>...    signs <name>.pczt, writes <name>.signed

use std::{env, fs, path::Path};

use rust_lib_zcash_wallet::api::{ledger as api, wallet};
use rust_lib_zcash_wallet::wallet::ledger::LedgerAppSupport;

fn main() -> Result<(), String> {
    let args: Vec<String> = env::args().skip(1).collect();
    let dir = Path::new(&args[0]);
    let network = || "main".to_owned();

    let app = api::ledger_open_zcash_app(network())?;
    println!("app {} {}", app.app_name, app.app_version);
    let export = api::ledger_export_account(0, network(), app.app_version.clone())?;
    fs::write(dir.join("viewing_key"), &export.ufvk).map_err(|e| e.to_string())?;

    let db = dir.join("wallet.db").to_string_lossy().into_owned();
    let account = wallet::import_hardware_account(
        db.clone(),
        network(),
        "Safe 7".into(),
        export.ufvk,
        vec![0; 32], // the test transactions do not name a seed
        export.account_index,
        None,
        "ledger".into(),
        None,
    )?;

    // What the app derives from version 3.12.0.
    let support = LedgerAppSupport {
        memo_hash: true,
        nu7_branch: true,
        orchard_to_ironwood: true,
        user_address: true,
        nu8_branch: true,
    };
    for name in &args[1..] {
        println!("signing {name}");
        let pczt = fs::read(dir.join(format!("{name}.pczt"))).map_err(|e| e.to_string())?;
        let signed = api::ledger_sign_pczt_full(
            db.clone(),
            account.account_uuid.clone(),
            pczt,
            network(),
            support,
            Some(app.app_version.clone()),
        )
        .map_err(|error| format!("{name}: {error}"))?;
        fs::write(dir.join(format!("{name}.signed")), signed).map_err(|e| e.to_string())?;
        println!("signed {name}");
    }
    Ok(())
}
