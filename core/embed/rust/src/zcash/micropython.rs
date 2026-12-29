use core::sync::atomic::{AtomicBool, Ordering};

use super::{ActionInfo, Memo, OutputData, Owner, SpendData, ZcashError};
use crate::micropython::buffer::get_buffer;
use crate::micropython::macros::{obj_fn_3, obj_fn_var, obj_module};
use crate::micropython::map::Map;
use crate::micropython::module::Module;
use crate::micropython::qstr::Qstr;
use crate::micropython::{tracked_allocator, util, Error, Obj};

impl From<ZcashError> for Error {
    fn from(e: ZcashError) -> Self {
        Error::ValueError(e.message())
    }
}

/// Run `f` with a heap that lives only for the duration of the call.
fn with_alloc<R>(f: impl FnOnce() -> R) -> R {
    static TABLES_READY: AtomicBool = AtomicBool::new(false);
    if !TABLES_READY.swap(true, Ordering::Relaxed) {
        tracked_allocator::permanent::with_permanent_alloc(super::build_tables);
    }
    tracked_allocator::with_alloc(f)
}

/// View a bytes-like object as an array of the expected length.
///
/// SAFETY: the reference must not outlive the call from MicroPython.
unsafe fn array<'a, const N: usize>(obj: Obj) -> Result<&'a [u8; N], Error> {
    let buffer: &'a [u8] = unsafe { get_buffer(obj)? };
    buffer
        .try_into()
        .map_err(|_| Error::ValueError(c"Invalid length"))
}

extern "C" fn zcash_full_viewing_key(seed: Obj, coin_type: Obj, account: Obj) -> Obj {
    let block = || {
        // SAFETY: the reference is discarded at the end of this block.
        let seed = unsafe { get_buffer(seed)? };
        let (coin_type, account) = (coin_type.try_into()?, account.try_into()?);
        let fvk = with_alloc(|| super::full_viewing_key(seed, coin_type, account))?;
        fvk.as_slice().try_into()
    };
    unsafe { util::try_or_raise(block) }
}

extern "C" fn zcash_address(fvk: Obj, index: Obj, internal: Obj) -> Obj {
    let block = || {
        // SAFETY: the reference is discarded at the end of this block.
        let fvk = unsafe { array(fvk)? };
        let (index, internal) = (index.try_into()?, internal.try_into()?);
        let address = with_alloc(|| super::address(fvk, index, internal))?;
        address.as_slice().try_into()
    };
    unsafe { util::try_or_raise(block) }
}

extern "C" fn zcash_verify_action(n_args: usize, args: *const Obj) -> Obj {
    let block = |args: &[Obj], _kwargs: &Map| {
        let ironwood = args[0].try_into()?;
        // SAFETY: all references are discarded at the end of this block, and the
        // objects are kept alive by the caller.
        let (fvk, encoded, rcv, spend, output) = unsafe {
            let spend = if args[4] == Obj::const_none() {
                None
            } else {
                let [recipient, value, rho, rseed, alpha]: [Obj; 5] =
                    util::iter_into_array(args[4])?;
                Some(SpendData {
                    recipient: array(recipient)?,
                    value: value.try_into()?,
                    rho: array(rho)?,
                    rseed: array(rseed)?,
                    alpha: array(alpha)?,
                })
            };
            let [recipient, value, rseed, memo]: [Obj; 4] = util::iter_into_array(args[5])?;
            let memo: Option<&Memo> = if memo == Obj::const_none() {
                None
            } else {
                Some(array(memo)?)
            };
            let output = OutputData {
                recipient: array(recipient)?,
                value: value.try_into()?,
                rseed: array(rseed)?,
                memo,
            };
            (
                array(args[1])?,
                get_buffer(args[2])?,
                array(args[3])?,
                spend,
                output,
            )
        };

        let ActionInfo { owner, recoverable } =
            with_alloc(|| super::verify_action(ironwood, fvk, encoded, rcv, spend, output))?;
        let owner = match owner {
            Owner::Foreign => FOREIGN,
            Owner::External => EXTERNAL,
            Owner::Internal => INTERNAL,
        };
        (Obj::small_int(owner), Obj::from(recoverable)).try_into()
    };
    unsafe { util::try_with_args_and_kwargs(n_args, args, &Map::EMPTY, block) }
}

extern "C" fn zcash_sign(n_args: usize, args: *const Obj) -> Obj {
    let block = |args: &[Obj], _kwargs: &Map| {
        // SAFETY: references are discarded at the end of this block.
        let (seed, alpha, rk, sighash) = unsafe {
            (
                get_buffer(args[0])?,
                array(args[3])?,
                array(args[4])?,
                array(args[5])?,
            )
        };
        let (coin_type, account) = (args[1].try_into()?, args[2].try_into()?);
        let signature = with_alloc(|| super::sign(seed, coin_type, account, alpha, rk, sighash))?;
        signature.as_slice().try_into()
    };
    unsafe { util::try_with_args_and_kwargs(n_args, args, &Map::EMPTY, block) }
}

const FOREIGN: u16 = 0;
const EXTERNAL: u16 = 1;
const INTERNAL: u16 = 2;

#[no_mangle]
#[rustfmt::skip]
pub static mp_module_trezorzcash: Module = obj_module! {
    Qstr::MP_QSTR___name__ => Qstr::MP_QSTR_trezorzcash.to_obj(),

    /// FOREIGN: int
    /// """The output belongs to someone else."""
    Qstr::MP_QSTR_FOREIGN => Obj::small_int(FOREIGN),

    /// EXTERNAL: int
    /// """The output goes to a receive address of this account."""
    Qstr::MP_QSTR_EXTERNAL => Obj::small_int(EXTERNAL),

    /// INTERNAL: int
    /// """The output goes to a change address of this account."""
    Qstr::MP_QSTR_INTERNAL => Obj::small_int(INTERNAL),

    /// def full_viewing_key(seed: AnyBytes, coin_type: int, account: int) -> bytes:
    ///     """
    ///     Raw Orchard full viewing key (96 bytes) of the ZIP 32 account
    ///     m/32'/coin_type'/account'.
    ///     """
    Qstr::MP_QSTR_full_viewing_key => obj_fn_3!(zcash_full_viewing_key).as_obj(),

    /// def address(fvk: AnyBytes, index: int, internal: bool) -> bytes:
    ///     """
    ///     Raw Orchard receiver (43 bytes) with the given diversifier index. The
    ///     same receivers are used in the Orchard and Ironwood pools.
    ///     """
    Qstr::MP_QSTR_address => obj_fn_3!(zcash_address).as_obj(),

    /// def verify_action(
    ///     ironwood: bool,
    ///     fvk: AnyBytes,
    ///     encoded: AnyBytes,
    ///     rcv: AnyBytes,
    ///     spend: tuple[AnyBytes, int, AnyBytes, AnyBytes, AnyBytes] | None,
    ///     output: tuple[AnyBytes, int, AnyBytes, AnyBytes | None],
    /// ) -> tuple[int, bool]:
    ///     """
    ///     Verify that an action commits to the claimed notes, raise ValueError
    ///     if it does not. Return the owner of the output, and whether it can be
    ///     recovered from the seed.
    ///
    ///     `encoded` is cv_net, nullifier, rk, cmx, epk, enc_ciphertext and
    ///     out_ciphertext. `spend` is (recipient, value, rho, rseed, alpha), or
    ///     None for an action which spends nothing. `output` is (recipient, value,
    ///     rseed, memo).
    ///     """
    Qstr::MP_QSTR_verify_action => obj_fn_var!(6, 6, zcash_verify_action).as_obj(),

    /// def sign(
    ///     seed: AnyBytes,
    ///     coin_type: int,
    ///     account: int,
    ///     alpha: AnyBytes,
    ///     rk: AnyBytes,
    ///     sighash: AnyBytes,
    /// ) -> bytes:
    ///     """
    ///     Spend authorization signature (64 bytes). Raise ValueError if `rk` is
    ///     not the key of this account randomized by `alpha`.
    ///     """
    Qstr::MP_QSTR_sign => obj_fn_var!(6, 6, zcash_sign).as_obj(),
};
