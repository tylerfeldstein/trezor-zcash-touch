<div align="center">

# Trezor Zcash Touch

**Shielded Zcash and a touchscreen wallet browser for the Trezor Safe 7**

<a href="https://tylerfeldstein.us/?tip=1" target="_blank" rel="noopener"><img src="https://img.shields.io/badge/Donate-Bitcoin%20%C2%B7%20Lightning%20%C2%B7%20Ethereum%20%C2%B7%20Zcash%20%C2%B7%20Monero-f7931a?logo=bitcoin&amp;logoColor=white" alt="Donate with Bitcoin, Lightning, Ethereum, Zcash or Monero"></a>
<a href="https://buymeacoffee.com/tylerfeldstein" target="_blank" rel="noopener"><img src="https://img.shields.io/badge/Buy%20me%20a-coffee-ffdd00?logo=buymeacoffee&amp;logoColor=black" alt="Buy me a coffee"></a>
[![Hire me](https://img.shields.io/badge/hire-me-0a7ea4)](https://tylerfeldstein.us)

<img src="zcash-touch/docs/images/zcash.gif" width="250" alt="Opening a shielded Zcash address">
&nbsp;&nbsp;
<img src="zcash-touch/docs/images/vizor-send.gif" width="250" alt="Checking a shielded payment from the Vizor wallet">
&nbsp;&nbsp;
<img src="zcash-touch/docs/images/wallets.gif" width="250" alt="Browsing coins and showing a Bitcoin address">

[What it looks like](#what-it-looks-like) · [Apps](#apps) · [Quick start](#quick-start) · [Guides](#guides) · [How it works](zcash-touch/docs/guides/06-how-it-works.md) · [All documentation](zcash-touch/docs/README.md) · [Donate](#donate)

</div>

This is an unofficial modification of [Trezor's open-source firmware](https://github.com/trezor/trezor-firmware), version 2.13.2. It keeps the features of the stock firmware and adds three:

- **Wallets on the device.** Open any of 11 coins on the touchscreen, and show receive addresses with QR codes. No computer needed.
- **Shielded Zcash.** Private receive addresses, viewing key export, and signing for the Orchard and Ironwood pools. The device checks every part of a transaction before it asks you.
- **Vizor wallet.** Turn on [Vizor mode](zcash-touch/docs/guides/07-vizor.md), and add the device in the [Vizor](https://vizor.cash) app over USB, as you would add a Ledger.

## What it looks like

### Receive shielded Zcash

Private addresses on the device itself, with a new one for every sender.

| Pick an account | Scan | Compare the text |
| :---: | :---: | :---: |
| <img src="zcash-touch/docs/images/zcash.png" width="180" alt="Shielded and transparent Zcash accounts"> | <img src="zcash-touch/docs/images/zcash-qr.png" width="180" alt="QR code of a shielded address"> | <img src="zcash-touch/docs/images/zcash-address.png" width="180" alt="Shielded address as text"> |

### Send shielded Zcash

The device checks the hidden parts of the transaction, then shows what they contain.

| Recipient | Amount | Memo | Total and fee |
| :---: | :---: | :---: | :---: |
| <img src="zcash-touch/docs/images/vizor-send-address.png" width="180" alt="Shielded address of the recipient"> | <img src="zcash-touch/docs/images/vizor-send-amount.png" width="180" alt="Amount"> | <img src="zcash-touch/docs/images/vizor-send-memo.png" width="180" alt="Memo"> | <img src="zcash-touch/docs/images/vizor-send-total.png" width="180" alt="Total and fee, hold to sign"> |

### Use it with a wallet app

[Vizor](https://vizor.cash) on the left, the device on the right, during the same payment. The app prepares it, the device checks and signs it.

<img src="zcash-touch/docs/images/app-payment.gif" width="860" alt="A payment from start to end, in Vizor and on the device">

**Add the device.** Vizor asks for the viewing key, the device asks you.

<img src="zcash-touch/docs/images/app-1-add.png" width="860" alt="Vizor waits while the device asks whether to share the viewing key">

**Receive.** Both show the same address. Trust the one on the device.

<img src="zcash-touch/docs/images/app-2-receive.png" width="860" alt="The same shielded address in Vizor and on the device">

**Sign.** The device shows what the transaction really contains, whatever the app says.

<img src="zcash-touch/docs/images/app-7-sign.png" width="860" alt="Vizor waits while the device shows the total and the fee">

**Sent.**

<img src="zcash-touch/docs/images/app-8-sent.png" width="860" alt="Vizor shows the completed payment">

To set it up, turn on Vizor mode once. After that, Vizor finds the device over USB.

| | 1. Pick Vizor mode | 2. Turn it on |
| :---: | :---: | :---: |
| <img src="zcash-touch/docs/images/vizor.gif" width="180" alt="Turning on Vizor mode and adding an account"> | <img src="zcash-touch/docs/images/vizor-menu.png" width="180" alt="Vizor mode at the end of the list of wallets"> | <img src="zcash-touch/docs/images/vizor-turn-on.png" width="180" alt="Question before Vizor mode is turned on"> |

[Use the Vizor wallet](zcash-touch/docs/guides/07-vizor.md) has every step.

### Know where your coins go

| Shield, or move to the newest pool | Withdraw to your own public address | Pay a public address |
| :---: | :---: | :---: |
| <img src="zcash-touch/docs/images/vizor-move-total.png" width="180" alt="Moving own coins, only the fee leaves the wallet"> | <img src="zcash-touch/docs/images/vizor-own-address.png" width="180" alt="The device recognizes a public address of the same wallet"> | <img src="zcash-touch/docs/images/deshield-address.png" width="180" alt="Paying a transparent address of somebody else"> |

### Receive any coin

| Pick a coin | Pick an account | Scan | Compare the text |
| :---: | :---: | :---: | :---: |
| <img src="zcash-touch/docs/images/coins.png" width="180" alt="List of coins"> | <img src="zcash-touch/docs/images/bitcoin.png" width="180" alt="Bitcoin account types"> | <img src="zcash-touch/docs/images/bitcoin-qr.png" width="180" alt="QR code of a Bitcoin address"> | <img src="zcash-touch/docs/images/bitcoin-address.png" width="180" alt="Bitcoin address as text"> |

Bitcoin, Ethereum, Zcash, Solana, XRP, Litecoin, Dogecoin, Bitcoin Cash, Stellar, Tron and Ravencoin.

### Open a hidden wallet

| | Pick the wallet | Type the passphrase on the device |
| :---: | :---: | :---: |
| <img src="zcash-touch/docs/images/passphrase.gif" width="180" alt="Opening a passphrase wallet"> | <img src="zcash-touch/docs/images/wallet-choice.png" width="180" alt="Standard or passphrase wallet"> | <img src="zcash-touch/docs/images/passphrase.png" width="180" alt="Keyboard for the passphrase"> |

### Get warned

| High fee | Payment you could not find again | Backup too short |
| :---: | :---: | :---: |
| <img src="zcash-touch/docs/images/warning-fee.png" width="180" alt="Warning about a high fee"> | <img src="zcash-touch/docs/images/warning-hidden.png" width="180" alt="Warning about a hidden payment"> | <img src="zcash-touch/docs/images/refused-20-words.png" width="180" alt="Shielded Zcash refused with a 20-word backup"> |

## Apps

| App | For | Connection |
| --- | --- | --- |
| [Vizor](https://vizor.cash) | Shielded Zcash: balance, receive, send, shield | USB, on macOS, Windows and Linux. [Guide](zcash-touch/docs/guides/07-vizor.md) |
| `trezorctl` and `zcash-bridge` | Shielded Zcash from the command line | USB or Bluetooth. [Guide](zcash-touch/docs/guides/03-send-zcash.md) |
| [Trezor Suite](https://trezor.io/trezor-suite) | Everything the stock firmware does | USB or Bluetooth |
| MetaMask, Rabby, Exodus, Backpack and [others](https://trezor.io/third-party-wallet-apps) | Ethereum, Solana and more | As with the stock firmware |

```mermaid
flowchart LR
    V[Vizor] -- "USB, Vizor mode" --> D
    T[trezorctl + zcash-bridge] -- "USB or Bluetooth" --> D
    S[Trezor Suite and other apps] -- "USB or Bluetooth" --> D
    D[Safe 7: check, show, sign]
```

[Which app for what](zcash-touch/docs/guides/08-apps.md) has the details, and what does not work.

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
| [8. Which app for what](zcash-touch/docs/guides/08-apps.md) | Apps which work with this firmware |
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
  <tbody>
  <tr>
    <td align="center" width="33%">
      <a href="https://tylerfeldstein.us/?tip=bitcoin"><picture>
        <source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/bitcoin.png">
        <img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/bitcoin.webp" width="130" alt="A gold Bitcoin that turns">
      </picture></a><br>
      <a href="https://tylerfeldstein.us/?tip=bitcoin"><img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/bitcoin-button.png" width="130" alt="Donate Bitcoin"></a><br>
      <sub>On-chain</sub>
    </td>
    <td align="center" width="33%">
      <a href="https://tylerfeldstein.us/?tip=lightning"><picture>
        <source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/lightning.png">
        <img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/lightning.webp" width="130" alt="A violet and gold Lightning coin that turns">
      </picture></a><br>
      <a href="https://tylerfeldstein.us/?tip=lightning"><img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/lightning-button.png" width="130" alt="Donate Lightning"></a><br>
      <sub>Instant</sub>
    </td>
    <td align="center" width="33%">
      <a href="https://tylerfeldstein.us/?tip=ethereum"><picture>
        <source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/ethereum.png">
        <img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/ethereum.webp" width="130" alt="A blue and silver Ethereum coin that turns">
      </picture></a><br>
      <a href="https://tylerfeldstein.us/?tip=ethereum"><img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/ethereum-button.png" width="130" alt="Donate Ethereum"></a><br>
      <sub>On-chain</sub>
    </td>
  </tr>
  </tbody>
  <tbody>
  <tr>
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
    <td align="center" width="33%">
      <a href="https://buymeacoffee.com/tylerfeldstein"><picture>
        <source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/latte.png">
        <img src="https://raw.githubusercontent.com/tylerfeldstein/tylerfeldstein/main/images/donate/latte.webp" width="130" alt="A latte in a double-walled glass that turns">
      </picture></a><br>
      <a href="https://buymeacoffee.com/tylerfeldstein"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" width="130" alt="Buy me a coffee"></a><br>
      <sub>Card</sub>
    </td>
  </tr>
  <tr>
    <td align="center" colspan="3">Pick a coin to get its payment details and QR code.</td>
  </tr>
  </tbody>
</table>

## Credits and license

Built on [Trezor's firmware](https://github.com/trezor/trezor-firmware). The Zcash cryptography is the [`orchard`](https://github.com/zcash/orchard) crate and its relatives, by the Zcash developers. The pictures of the app show [Vizor](https://github.com/chainapsis/vizor-wallet) with made-up coins.

Released under [GPL-3.0](COPYING), like most of the firmware. [Licenses](zcash-touch/docs/05-maintenance/03-licenses.md) lists every part.

This project is not affiliated with, endorsed by or supported by Trezor, SatoshiLabs, Ledger, Vizor or the Zcash organizations. Trezor, Ledger and Zcash are trademarks of their owners, named here only to say what this runs on and works with. Please do not report problems with this firmware to them.
