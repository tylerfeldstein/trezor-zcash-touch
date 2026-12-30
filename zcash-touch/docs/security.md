# Security

Nobody has audited this code independently.

The firmware assumes that the connected computer is hostile. Before you see a transaction, the device recomputes the commitments and encrypted notes from the amounts, recipients and memos the computer sent, and refuses the transaction if anything differs. It works out the fee and the digest itself, from the values it has checked. It only treats an output as change if it goes to your account's own change key.

The computer creates the zero-knowledge proofs, because they need far more memory than the device has. That doesn't require your spending key, which never leaves the device.

The cryptography comes from two published crates: [`orchard`](https://github.com/zcash/orchard), by the Zcash developers, and [`zpq-blake2-160`](https://github.com/valargroup/bonsai) for post-quantum signatures. One dependency, `pasta_curves`, is a patched copy that keeps its lookup tables in flash to save memory. [`CHANGES.trezor.md`](../../rust/pasta_curves/CHANGES.trezor.md) lists the changes.

## Known limits

- The app that creates a payment knows everything about it. With your viewing key it knows about every payment of the account.
- Someone with the device in their hands could try to read keys from its power use or timing. The code for post-quantum signatures has no protection against this, and nobody has measured the shielded code on this chip.
- The device doesn't show when a transaction expires. A computer could keep a signed one and broadcast it later, as with Bitcoin.
- A memo attached to your own change isn't shown.
- Addresses are given to the computer without asking you, like those of other coins. The viewing key always needs your confirmation.
- The firmware refuses network upgrades it doesn't know. After the next one you need a new version before you can send shielded coins.

To report a vulnerability, see [SECURITY.md](../../SECURITY.md).

## Installing it on a Safe 7

The Safe 7 only runs firmware signed by Trezor until you unlock its bootloader. Unlocking can't be undone, and it destroys the key with which the device proves to Trezor Suite that it's genuine. It may also erase the device, so make sure you have your backup before you start.

Trezor explains both steps: [unlocking the bootloader](https://trezor.io/learn/security-privacy/unlocking-the-bootloader-on-trezor-safe-devices) and [installing custom firmware](https://trezor.io/support/troubleshooting/device-issues/install-custom-firmware-on-trezor-safe-7). Afterwards Suite warns you that the firmware isn't from Trezor.
