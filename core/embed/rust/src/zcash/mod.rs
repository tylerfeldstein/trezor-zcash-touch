//! Zcash shielded (Orchard protocol) support for the Orchard and Ironwood
//! pools.
//!
//! This is a thin layer over the official `orchard` crate: no elliptic curve
//! or hash arithmetic is implemented here. The host is untrusted. It sends the
//! parts of a partially created transaction (PCZT), and `verify_action` proves
//! that the amounts, the recipient and the memo it claims are the ones to which
//! the transaction commits.

mod action;
mod keys;
mod micropython;
mod rng;

pub use action::{verify_action, ActionInfo, Memo, OutputData, Owner, SpendData};
pub use keys::{address, build_tables, full_viewing_key, sign};

/// Everything here fails closed: the reason is only used for the message shown
/// to the host.
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub enum ZcashError {
    InvalidKey,
    SeedLength,
    InvalidEncoding,
    /// `cv_net` does not commit to the claimed amounts.
    AmountMismatch,
    /// The spent note does not belong to this account.
    NotOurNote,
    /// `cmx` does not commit to the claimed recipient and amount.
    OutputMismatch,
    /// The encrypted note would not deliver what is shown to the user.
    CiphertextMismatch,
    /// `rk` and `alpha` do not belong to the spending key.
    WrongSigningKey,
}

impl ZcashError {
    pub fn message(self) -> &'static core::ffi::CStr {
        match self {
            Self::InvalidKey => c"Invalid Zcash key",
            Self::SeedLength => c"Zcash requires a seed of 32 to 252 bytes",
            Self::InvalidEncoding => c"Invalid shielded action encoding",
            Self::AmountMismatch => c"Shielded amount mismatch",
            Self::NotOurNote => c"Spent note does not belong to this account",
            Self::OutputMismatch => c"Shielded output mismatch",
            Self::CiphertextMismatch => c"Encrypted note mismatch",
            Self::WrongSigningKey => c"Wrong shielded signing key",
        }
    }
}
