# Licenses

The firmware is Trezor's and mostly GPL-3.0. `common/`, `python/` and `legacy/` are LGPL-3.0, and most of `crypto/` is MIT. [LICENSE.md](../../LICENSE.md) has the details. Additions to a folder use that folder's license, and everything in `zcash-touch/` is [GPL-3.0](../../COPYING).

The Rust packages added to the firmware are `orchard`, `halo2_poseidon`, `sinsemilla`, `reddsa`, `zcash_note_encryption`, `zcash_spec`, `zip32`, `zpq-blake2-160` and their dependencies. All of them are under MIT, Apache-2.0 or BSD-3-Clause. `rust/pasta_curves` is a modified copy under MIT or Apache-2.0 and keeps both license texts.

`zcash-bridge` runs on the computer and uses about 190 packages, under MIT, Apache-2.0, BSD, CC0, Unlicense, Zlib or Unicode-3.0.

The test vectors in `core/tests/test_apps.zcash.shielded.py` come from [zcash-test-vectors](https://github.com/zcash/zcash-test-vectors).

Some parts of Trezor's repository have other terms and are passed on unchanged:

- compiled binaries for the bootloader, the secure monitor and Bluetooth, in `core/embed/models/T3W1`
- STMicroelectronics' NFC code in `core/embed/io/nfc/st25`, whose license (SLA0051) is not a free software license. The Safe 7 build doesn't enable NFC
- the TT Satoshi font, which is Trezor's brand font

If you distribute compiled firmware, the GPL requires you to offer the matching source, and the MIT and BSD packages require you to include their notices.
