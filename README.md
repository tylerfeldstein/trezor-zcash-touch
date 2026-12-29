# Trezor Safe 7, custom firmware

Trezor's open-source firmware with two additions:

- **Wallets on the device.** Browse coins and accounts, and show receive addresses with QR codes, using only the touchscreen.
- **Shielded Zcash.** Receive addresses, viewing key export, and transaction signing for the Orchard and Ironwood pools.

Everything from the stock firmware stays. The code has only run on the emulator, and nobody has audited it. Do not use it with real funds. See [status and limits](docs/04-security/03-status-and-limits.md).

| Path | Content |
| --- | --- |
| `trezor-firmware/` | Submodule: our fork, branch `safe7/main`, based on tag `core/v2.13.2` |
| `tools/` | Scripts to build and test, and `zcash-bridge`, the host side of shielded signing |
| `docs/` | [Documentation](docs/README.md), one topic per file |

Start with [setup](docs/01-getting-started/01-setup.md).
