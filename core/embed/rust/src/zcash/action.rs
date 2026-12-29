use alloc::collections::BTreeMap;

use orchard::bundle::BundleVersion;
use orchard::keys::{FullViewingKey, Scope};
use orchard::note::{RandomSeed, Rho};
use orchard::note_encryption::{IronwoodDomain, OrchardDomain};
use orchard::pczt::{Action, Output, Spend};
use orchard::value::NoteValue;
use orchard::{Address, Note};
use zcash_note_encryption::{
    try_output_recovery_with_pkd_esk, Domain, NoteEncryption, ShieldedOutput,
};

use super::ZcashError;

const ENC_CIPHERTEXT_SIZE: usize = 580;
const OUT_CIPHERTEXT_SIZE: usize = 80;

/// Consensus encoding of an action, i.e. what the signature hash commits to:
/// `cv_net || nullifier || rk || cmx || epk || enc_ciphertext ||
/// out_ciphertext`
pub const ACTION_SIZE: usize = 5 * 32 + ENC_CIPHERTEXT_SIZE + OUT_CIPHERTEXT_SIZE;

pub type Memo = [u8; 512];

/// Opening of the note being spent.
pub struct SpendData<'a> {
    pub recipient: &'a [u8; 43],
    pub value: u64,
    pub rho: &'a [u8; 32],
    pub rseed: &'a [u8; 32],
    pub alpha: &'a [u8; 32],
}

/// What the host says about the memo of an output.
pub enum MemoClaim<'a> {
    /// The output contains this memo.
    Is(&'a Memo),
    /// The ciphertext is deliberately random. This is allowed only for outputs
    /// without value.
    Random,
    /// Nothing, it has to be read from the ciphertext.
    Unknown,
}

/// Opening of the note being created.
pub struct OutputData<'a> {
    pub recipient: &'a [u8; 43],
    pub value: u64,
    pub rseed: &'a [u8; 32],
    pub memo: MemoClaim<'a>,
}

#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub enum Owner {
    /// Someone else's address
    Foreign,
    /// A receive address of this account
    External,
    /// The change address space of this account, never given to anyone
    Internal,
}

#[derive(Debug, PartialEq, Eq)]
pub struct ActionInfo {
    pub owner: Owner,
    /// The outgoing ciphertext can be opened by this account, so a wallet
    /// restored from the seed will still show the payment.
    pub recoverable: bool,
    /// Memo read from the ciphertext, if the host did not say what it is.
    pub memo: Option<Memo>,
}

fn take<'a, const N: usize>(data: &mut &'a [u8]) -> Result<&'a [u8; N], ZcashError> {
    let (head, tail) = data
        .split_first_chunk::<N>()
        .ok_or(ZcashError::InvalidEncoding)?;
    *data = tail;
    Ok(head)
}

/// Check one action of a transaction against the claims of the host.
///
/// `spend` is None if the host claims that the action does not spend a note of
/// this account. The action must then not consume any value: it is a dummy
/// which is signed by its creator.
///
/// `rcv` opens the value commitment, `cv_net`.
pub fn verify_action(
    ironwood: bool,
    fvk: &[u8; 96],
    encoded: &[u8],
    rcv: &[u8; 32],
    spend: Option<SpendData>,
    output: OutputData,
) -> Result<ActionInfo, ZcashError> {
    let version = if ironwood {
        BundleVersion::ironwood_v3()
    } else {
        BundleVersion::orchard_v3()
    };
    let note_version = version.note_version();
    let fvk = FullViewingKey::from_bytes(fvk).ok_or(ZcashError::InvalidKey)?;

    let mut data = encoded;
    let cv_net = take::<32>(&mut data)?;
    let nullifier = take::<32>(&mut data)?;
    let rk = take::<32>(&mut data)?;
    let cmx = take::<32>(&mut data)?;
    let epk = take::<32>(&mut data)?;
    let enc_ciphertext = take::<ENC_CIPHERTEXT_SIZE>(&mut data)?;
    let out_ciphertext = take::<OUT_CIPHERTEXT_SIZE>(&mut data)?;
    if !data.is_empty() {
        return Err(ZcashError::InvalidEncoding);
    }

    let is_ours = spend.is_some();
    let parsed_spend = Spend::parse(
        *nullifier,
        *rk,
        None,
        spend.as_ref().map(|s| *s.recipient),
        Some(spend.as_ref().map_or(0, |s| s.value)),
        spend.as_ref().map(|s| *s.rho),
        spend.as_ref().map(|s| *s.rseed),
        None,
        None,
        spend.as_ref().map(|s| *s.alpha),
        None,
        None,
        note_version,
        BTreeMap::new(),
    )
    .map_err(|_| ZcashError::InvalidEncoding)?;

    let nullifier = *parsed_spend.nullifier();
    let parsed_output = Output::parse(
        nullifier,
        *cmx,
        *epk,
        enc_ciphertext.to_vec(),
        out_ciphertext.to_vec(),
        Some(*output.recipient),
        Some(output.value),
        Some(*output.rseed),
        None,
        None,
        None,
        note_version,
        BTreeMap::new(),
    )
    .map_err(|_| ZcashError::InvalidEncoding)?;

    let action = Action::parse(*cv_net, parsed_spend, parsed_output, Some(*rcv))
        .map_err(|_| ZcashError::InvalidEncoding)?;

    // The amounts are those to which the transaction commits.
    action
        .verify_cv_net()
        .map_err(|_| ZcashError::AmountMismatch)?;
    action
        .output()
        .verify_note_commitment(action.spend())
        .map_err(|_| ZcashError::OutputMismatch)?;

    // The spent note is ours, and we are asked to authorize exactly this one.
    if is_ours {
        action
            .spend()
            .verify_nullifier(Some(&fvk))
            .map_err(|_| ZcashError::NotOurNote)?;
        action
            .spend()
            .verify_rk(Some(&fvk))
            .map_err(|_| ZcashError::WrongSigningKey)?;
    }

    let recipient: Address = Option::from(Address::from_raw_address_bytes(output.recipient))
        .ok_or(ZcashError::InvalidEncoding)?;
    let owner = match fvk.scope_for_address(&recipient) {
        None => Owner::Foreign,
        Some(Scope::External) => Owner::External,
        Some(Scope::Internal) => Owner::Internal,
    };

    // The spent nullifier makes the new note unique.
    let rho =
        Option::from(Rho::from_bytes(&nullifier.to_bytes())).ok_or(ZcashError::InvalidEncoding)?;
    let rseed: RandomSeed = Option::from(RandomSeed::from_bytes(*output.rseed, &rho))
        .ok_or(ZcashError::InvalidEncoding)?;
    let note: Note = Option::from(Note::from_parts(
        recipient,
        NoteValue::from_raw(output.value),
        rho,
        rseed,
        note_version,
    ))
    .ok_or(ZcashError::InvalidEncoding)?;

    let mut read_memo = None;
    let is_readable = match output.memo {
        MemoClaim::Is(memo) => {
            let matches = if ironwood {
                ciphertext_matches::<IronwoodDomain>(note, memo, epk, enc_ciphertext)
            } else {
                ciphertext_matches::<OrchardDomain>(note, memo, epk, enc_ciphertext)
            };
            if !matches {
                return Err(ZcashError::CiphertextMismatch);
            }
            true
        }
        MemoClaim::Unknown => {
            read_memo = if ironwood {
                decrypt_memo(&IronwoodDomain::for_pczt_action(&action), &note, &action)
            } else {
                decrypt_memo(&OrchardDomain::for_pczt_action(&action), &note, &action)
            };
            read_memo.is_some()
        }
        MemoClaim::Random => false,
    };
    if !is_readable && output.value != 0 {
        // Nobody could ever find or spend this note.
        return Err(ZcashError::CiphertextMismatch);
    }

    let recoverable = is_readable
        && [Scope::External, Scope::Internal].into_iter().any(|scope| {
            matches!(
                action.recover_output_with_ovk(&fvk.to_ovk(scope), version),
                Ok(Some(_))
            )
        });

    Ok(ActionInfo {
        owner,
        recoverable,
        memo: read_memo,
    })
}

/// Note encryption is deterministic given the note and the memo. Encrypting
/// them again and comparing proves that the recipient will receive the note,
/// together with the memo that was shown to the user.
fn ciphertext_matches<D>(
    note: Note,
    memo: &Memo,
    epk: &[u8; 32],
    enc_ciphertext: &[u8; ENC_CIPHERTEXT_SIZE],
) -> bool
where
    D: Domain<Note = Note, Memo = Memo>,
{
    let encryption = NoteEncryption::<D>::new(None, note, *memo);
    D::epk_bytes(encryption.epk()).0 == *epk
        && encryption.encrypt_note_plaintext().as_ref() == enc_ciphertext
}

/// Open the ciphertext with the secrets of its sender, which follow from the
/// note. This fails unless the ciphertext is authentic, and the note inside is
/// the one to which the action commits. The caller has checked that `note` is
/// that one, too.
fn decrypt_memo<D>(domain: &D, note: &Note, output: &impl ShieldedOutput<D>) -> Option<Memo>
where
    D: Domain<Note = Note, Memo = Memo>,
{
    let esk = D::derive_esk(note)?;
    try_output_recovery_with_pkd_esk(domain, D::get_pk_d(note), esk, output)
        .map(|(_note, _recipient, memo)| memo)
}
