<div align="center">

# Trezor Zcash Touch

**Shielded Zcash and a touchscreen wallet browser for the Trezor Safe 7**

<a href="https://tylerfeldstein.us/?tip=1" target="_blank" rel="noopener"><img src="https://img.shields.io/badge/Donate-Bitcoin%20%C2%B7%20Zcash%20%C2%B7%20Monero-f7931a?logo=bitcoin&amp;logoColor=white" alt="Donate with Bitcoin, Zcash or Monero"></a>
<a href="https://buymeacoffee.com/tylerfeldstein" target="_blank" rel="noopener"><img src="https://img.shields.io/badge/Buy%20me%20a-coffee-ffdd00?logo=buymeacoffee&amp;logoColor=black" alt="Buy me a coffee"></a>
[![Hire me](https://img.shields.io/badge/hire-me-0a7ea4)](https://tylerfeldstein.us)

<img src="zcash-touch/docs/images/wallets.gif" width="250" alt="Browsing coins and showing a Bitcoin address">
&nbsp;&nbsp;
<img src="zcash-touch/docs/images/zcash.gif" width="250" alt="Opening a shielded Zcash address">
&nbsp;&nbsp;
<img src="zcash-touch/docs/images/send.gif" width="250" alt="Checking a shielded payment">

[Quick start](#quick-start) · [Guides](#guides) · [How it works](zcash-touch/docs/guides/06-how-it-works.md) · [All documentation](zcash-touch/docs/README.md) · [Donate](#donate)

</div>

This is an unofficial modification of [Trezor's open-source firmware](https://github.com/trezor/trezor-firmware), version 2.13.2. It keeps the features of the stock firmware and adds three:

- **Wallets on the device.** Open any of 11 coins on the touchscreen, and show receive addresses with QR codes. No computer needed.
- **Shielded Zcash.** Private receive addresses, viewing key export, and signing for the Orchard and Ironwood pools. The device checks every part of a transaction before it asks you.
- **Vizor wallet.** Turn on [Vizor mode](zcash-touch/docs/guides/07-vizor.md), and add the device in the [Vizor](https://vizor.cash) app over USB, as you would add a Ledger.

## What it looks like

### Receive any coin

| Pick a coin | Pick an account | Scan | Compare the text |
| :---: | :---: | :---: | :---: |
| <img src="zcash-touch/docs/images/coins.png" width="180" alt="List of coins"> | <img src="zcash-touch/docs/images/bitcoin.png" width="180" alt="Bitcoin account types"> | <img src="zcash-touch/docs/images/bitcoin-qr.png" width="180" alt="QR code of a Bitcoin address"> | <img src="zcash-touch/docs/images/bitcoin-address.png" width="180" alt="Bitcoin address as text"> |

Bitcoin, Ethereum, Zcash, Solana, XRP, Litecoin, Dogecoin, Bitcoin Cash, Stellar, Tron and Ravencoin.

### Send shielded Zcash

| Recipient | Amount | Memo | Total and fee |
| :---: | :---: | :---: | :---: |
| <img src="zcash-touch/docs/images/send-address.png" width="180" alt="Shielded address of the recipient"> | <img src="zcash-touch/docs/images/send-amount.png" width="180" alt="Amount"> | <img src="zcash-touch/docs/images/send-memo.png" width="180" alt="Memo"> | <img src="zcash-touch/docs/images/send-total.png" width="180" alt="Total and fee, hold to sign"> |

### Get warned

| High fee | Payment you could not find again | Backup too short |
| :---: | :---: | :---: |
| <img src="zcash-touch/docs/images/warning-fee.png" width="180" alt="Warning about a high fee"> | <img src="zcash-touch/docs/images/warning-hidden.png" width="180" alt="Warning about a hidden payment"> | <img src="zcash-touch/docs/images/refused-20-words.png" width="180" alt="Shielded Zcash refused with a 20-word backup"> |

## Compared with the stock firmware

| | Stock 2.13.2 | This firmware |
| --- | :---: | :---: |
| Everything in the stock firmware | ✓ | ✓ |
| Browse coins and accounts on the device | – | ✓ |
| Receive addresses with QR codes, without a computer | – | ✓ |
| Transparent Zcash | ✓ | ✓ |
| Shielded Zcash: receive, viewing key, send | – | ✓ |
| Works with the Vizor wallet over USB | – | [In Vizor mode](zcash-touch/docs/guides/07-vizor.md) |
| Touching the screen does not wake the device | Has to be turned on | [Default](zcash-touch/docs/02-design/05-sleep.md) |
| Works with Trezor Suite | ✓ | Suite does not know the shielded part |
| Signed by Trezor | ✓ | **No** |

## Quick start

You need a Mac with Apple silicon. You can try everything in the emulator first.

1. Follow [setup](zcash-touch/docs/01-getting-started/01-setup.md) to get the code and the tools.
2. Build the emulator:

   ```bash
   zcash-touch/tools/build-emulator.sh
   ```

3. Start it with a public test wallet:

   ```bash
   source zcash-touch/tools/env.sh && ./core/emu.py -s -t
   ```

4. Tap the bar at the bottom of the homescreen, then **Wallets**.

Never type a real seed into the emulator.

## Guides

| Guide | |
| --- | --- |
| [1. Browse wallets and receive](zcash-touch/docs/guides/01-wallets.md) | Coins, accounts, QR codes, next address |
| [2. Receive shielded Zcash](zcash-touch/docs/guides/02-receive-zcash.md) | Which backup you need, private addresses, viewing key |
| [3. Send shielded Zcash](zcash-touch/docs/guides/03-send-zcash.md) | The whole path from an unsigned to a finished transaction |
| [4. Passphrase wallets](zcash-touch/docs/guides/04-passphrase.md) | Opening a hidden wallet on the device |
| [5. Warnings](zcash-touch/docs/guides/05-warnings.md) | What each warning means and what to do |
| [6. How it works](zcash-touch/docs/guides/06-how-it-works.md) | The parts, and why the device can trust what it shows |
| [7. Use the Vizor wallet](zcash-touch/docs/guides/07-vizor.md) | A wallet app for shielded Zcash, over USB |
| [Installing on your Safe 7](zcash-touch/docs/04-security/02-installing-on-a-device.md) | Read this first. Unlocking the bootloader cannot be undone |

## Staying up to date

This follows Trezor's releases. `zcash-touch/tools/update-from-trezor.sh` says whether there is a new one, and [merges it](zcash-touch/docs/05-maintenance/02-upstream.md).

## Security

The connected computer is assumed to be hostile. The device recomputes commitments, encrypted notes, fee and digest, and refuses what does not match. Curve arithmetic and signatures come from the official `orchard` crate. We wrote none of our own.

- [Threat model](zcash-touch/docs/04-security/01-threat-model.md)
- [Internal review](zcash-touch/docs/04-security/04-review-2026-12-29.md). It does not replace an audit.
- [How it is tested](zcash-touch/docs/01-getting-started/03-testing.md): hostile hosts, malformed data, and transactions checked by the official Zcash verifier

## Repository

| Path | Content |
| --- | --- |
| [`zcash-touch/docs/`](zcash-touch/docs/README.md) | Guides and documentation of what we added, one topic per file |
| `zcash-touch/tools/` | Scripts to build, test and record, and `zcash-bridge`, the computer's side of shielded signing |
| `core/src/apps/wallets/`, `core/src/apps/zcash/` | The wallet browser and shielded Zcash. [Where the rest is](zcash-touch/docs/02-design/04-code-map.md) |
| Everything else | Trezor's firmware. Its documentation is in [`docs/`](docs/) |

## Donate

It's free, and it stays that way. My bank account is open source too: anyone can look, and there's not much to see. If this was worth a tap, toss a few sats my way. It keeps me fed, and it keeps me tinkering until someone hires me.

Better yet, hire me. My hardware wallet is very well protected, mostly because there's nothing in it. I taught it to speak shielded Zcash for fun, so imagine what I'd do for a salary: [tylerfeldstein.us](https://tylerfeldstein.us).

<table>
  <tr>
    <td align="center" width="33%">
      <a href="https://tylerfeldstein.us/?tip=bitcoin"><picture>
        <source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/bitcoin.png">
        <img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/bitcoin.webp" width="130" alt="A gold Bitcoin that turns">
      </picture></a><br>
      <a href="https://tylerfeldstein.us/?tip=bitcoin"><img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/bitcoin-button.png" width="130" alt="Donate Bitcoin"></a><br>
      <sub>My favorite</sub>
    </td>
    <td align="center" width="33%">
      <a href="https://tylerfeldstein.us/?tip=zcash"><picture>
        <source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/zcash.png">
        <img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/zcash.webp" width="130" alt="A black and gold Zcash coin that turns">
      </picture></a><br>
      <a href="https://tylerfeldstein.us/?tip=zcash"><img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/zcash-button.png" width="130" alt="Donate Zcash"></a><br>
      <sub>Shielded</sub>
    </td>
    <td align="center" width="33%">
      <a href="https://tylerfeldstein.us/?tip=monero"><picture>
        <source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/monero.png">
        <img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/monero.webp" width="130" alt="A copper and silver Monero coin that turns">
      </picture></a><br>
      <a href="https://tylerfeldstein.us/?tip=monero"><img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/monero-button.png" width="130" alt="Donate Monero"></a><br>
      <sub>Private</sub>
    </td>
  </tr>
  <tr>
    <td align="center" colspan="3">
      Pick a coin to get its address and QR code. Rather use a card or PayPal?<br><br>
      <a href="https://buymeacoffee.com/tylerfeldstein"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" height="38" alt="Buy me a coffee"></a>
    </td>
  </tr>
</table>

## Credits and license

Built on [Trezor's firmware](https://github.com/trezor/trezor-firmware). The Zcash cryptography is the [`orchard`](https://github.com/zcash/orchard) crate and its relatives, by the Zcash developers.

Released under [GPL-3.0](COPYING), like most of the firmware. [Licenses](zcash-touch/docs/05-maintenance/03-licenses.md) lists every part.

This project is not affiliated with, endorsed by or supported by Trezor, SatoshiLabs or the Zcash organizations. Trezor and Zcash are trademarks of their owners, named here only to say what this runs on and works with. Please do not report problems with this firmware to them.
