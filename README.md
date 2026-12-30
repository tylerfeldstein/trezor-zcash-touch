<div align="center">

# Trezor Zcash Touch

**Shielded Zcash and a touchscreen wallet browser for the Trezor Safe 7**

<a href="https://tylerfeldstein.us/?tip=1" target="_blank" rel="noopener"><img src="https://img.shields.io/badge/Donate-Bitcoin%20%C2%B7%20Lightning%20%C2%B7%20Ethereum%20%C2%B7%20Zcash%20%C2%B7%20Monero-f7931a?logo=bitcoin&amp;logoColor=white" alt="Donate with Bitcoin, Lightning, Ethereum, Zcash or Monero"></a>
<a href="https://buymeacoffee.com/tylerfeldstein" target="_blank" rel="noopener"><img src="https://img.shields.io/badge/Buy%20me%20a-coffee-ffdd00?logo=buymeacoffee&amp;logoColor=black" alt="Buy me a coffee"></a>
[![Hire me](https://img.shields.io/badge/hire-me-0a7ea4)](https://tylerfeldstein.us)

<img src="zcash-touch/docs/images/zcash.gif" width="220" alt="Opening a shielded Zcash address">
&nbsp;&nbsp;
<img src="zcash-touch/docs/images/send.gif" width="220" alt="Checking a shielded payment">
&nbsp;&nbsp;
<img src="zcash-touch/docs/images/wallets.gif" width="220" alt="Browsing coins and showing a Bitcoin address">

[Setup](zcash-touch/docs/setup.md) · [Pairing](zcash-touch/docs/pairing.md) · [Wallets](zcash-touch/docs/wallets.md) · [Zcash](zcash-touch/docs/zcash.md) · [Vizor](zcash-touch/docs/vizor.md) · [Security](zcash-touch/docs/security.md) · [Development](zcash-touch/docs/development.md) · [Donate](#donate)

</div>

This is [Trezor's open-source firmware](https://github.com/trezor/trezor-firmware) for the Safe 7, version 2.13.2, with shielded Zcash added. It's unofficial, and Trezor has nothing to do with it.

Everything in the stock firmware is still there. On top of that you can:

- open your wallets on the touchscreen and show receive addresses as QR codes, without a computer
- receive and send shielded Zcash, with every hidden amount, address and memo checked on the device before you sign
- use the post-quantum addresses that came with Zcash's NU8 upgrade
- connect the device to [Vizor](https://vizor.cash), a desktop wallet for shielded Zcash

The wallet browser covers Bitcoin, Ethereum, Zcash, Solana, XRP, Litecoin, Dogecoin, Bitcoin Cash, Stellar, Tron and Ravencoin.

## Start here

1. [Set up the device](zcash-touch/docs/setup.md): install the tools and the firmware, then create or restore a wallet.
2. [Pair it](zcash-touch/docs/pairing.md) with your computer or phone, over USB or Bluetooth.
3. [Connect Vizor](zcash-touch/docs/vizor.md) to see your shielded balance and send payments.

<div align="center">
<table>
  <tbody>
  <tr>
    <td align="center">
      <b>Create a wallet</b><br><br>
      <img src="zcash-touch/docs/images/create-wallet.gif" width="220" alt="Create a wallet">
    </td>
    <td align="center">
      <b>Pair over USB</b><br><br>
      <img src="zcash-touch/docs/images/pair-usb.gif" width="220" alt="Pair over USB">
    </td>
  </tr>
  </tbody>
  <tbody>
  <tr>
    <td align="center">
      <b>Pair over Bluetooth</b><br><br>
      <img src="zcash-touch/docs/images/pair-bluetooth.gif" width="220" alt="Pair over Bluetooth">
    </td>
    <td align="center">
      <b>Turn on Vizor mode</b><br><br>
      <img src="zcash-touch/docs/images/vizor.gif" width="220" alt="Turn on Vizor mode">
    </td>
  </tr>
  </tbody>
</table>
</div>

After that, these are the things you do every day:

- [Receive Bitcoin and other coins](zcash-touch/docs/wallets.md)
- [Receive shielded Zcash](zcash-touch/docs/zcash.md#receive)
- [Send shielded Zcash](zcash-touch/docs/vizor.md#send)
- [Open a passphrase wallet](zcash-touch/docs/wallets.md#passphrase-wallets)

## Sending shielded Zcash

Vizor prepares the payment. The device works out what the transaction really contains, shows it to you, and signs it when you hold the button.

<img src="zcash-touch/docs/images/app-payment.gif" width="860" alt="A payment from start to end, in Vizor and on the device">

Follow it [step by step](zcash-touch/docs/vizor.md#send), or [sign from the command line](zcash-touch/docs/zcash.md#from-the-command-line).

This is what Vizor looks like once the device is connected:

<img src="zcash-touch/docs/images/app-home.png" width="860" alt="Vizor with a shielded balance, next to the device">

## Before you install it

- Unlocking the bootloader can't be undone. [Read this first](zcash-touch/docs/security.md#installing-it-on-a-safe-7).
- Nobody has audited the code independently.
- Shielded Zcash needs a 24-word or 33-word backup. The Safe 7 creates 20 words by default, and [those don't work](zcash-touch/docs/zcash.md#check-your-backup-first).
- Trezor Suite works as before, but it only knows transparent Zcash. It won't show your shielded balance.
- Vizor connects over USB, so its phone apps don't work with the device.

## Try it in the emulator

You need a Mac with Apple silicon. [Install the tools](zcash-touch/docs/development.md#setup), then build and start the emulator with a public test wallet:

```bash
zcash-touch/tools/build-emulator.sh
```

```bash
source zcash-touch/tools/env.sh && ./core/emu.py -s -t
```

Tap the bar at the bottom of the homescreen, then **Wallets**. Never type a real seed into the emulator.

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

Most of this is [Trezor's firmware](https://github.com/trezor/trezor-firmware). The shielded cryptography is the [`orchard`](https://github.com/zcash/orchard) crate by the Zcash developers, and the post-quantum signatures are [Bonsai](https://github.com/valargroup/bonsai). The pictures show [Vizor](https://github.com/chainapsis/vizor-wallet) with made-up coins.

The license is [GPL-3.0](COPYING), like most of the firmware. Some parts [have others](zcash-touch/docs/licenses.md).

This project is not affiliated with Trezor, SatoshiLabs, Ledger, Vizor or the Zcash organizations, and their names are trademarks of their owners. Please report problems [here](SECURITY.md), not to them.
