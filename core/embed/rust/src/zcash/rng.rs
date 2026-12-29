use core::convert::Infallible;

use rand_core::{TryCryptoRng, TryRng};

use crate::trezorhal::random;

/// The hardware random number generator of the device.
pub struct DeviceRng;

impl TryRng for DeviceRng {
    type Error = Infallible;

    fn try_next_u32(&mut self) -> Result<u32, Infallible> {
        let mut buf = [0; 4];
        random::bytes(&mut buf);
        Ok(u32::from_le_bytes(buf))
    }

    fn try_next_u64(&mut self) -> Result<u64, Infallible> {
        let mut buf = [0; 8];
        random::bytes(&mut buf);
        Ok(u64::from_le_bytes(buf))
    }

    fn try_fill_bytes(&mut self, dest: &mut [u8]) -> Result<(), Infallible> {
        random::bytes(dest);
        Ok(())
    }
}

impl TryCryptoRng for DeviceRng {}
