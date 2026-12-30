# Wallets on the device

You can look up your receive addresses on the device itself, without a computer. Bitcoin, Ethereum, Zcash, Solana, XRP, Litecoin, Dogecoin, Bitcoin Cash, Stellar, Tron and Ravencoin are there.

## Receive some Bitcoin

<img src="images/wallets.gif" width="260" alt="Opening a Bitcoin address">

1. Tap the bar at the bottom of the homescreen, then **Wallets**.
2. Pick **Bitcoin**, then the type of address. **SegWit** is right for almost everyone.
3. Let the sender scan the code.

<div align="center">
<table>
  <tbody>
  <tr>
    <td align="center">
      <b>Open Wallets</b><br><br>
      <img src="images/menu.png" width="220" alt="Open Wallets">
    </td>
    <td align="center">
      <b>Pick a coin</b><br><br>
      <img src="images/coins.png" width="220" alt="Pick a coin">
    </td>
  </tr>
  </tbody>
  <tbody>
  <tr>
    <td align="center">
      <b>Pick an account</b><br><br>
      <img src="images/bitcoin.png" width="220" alt="Pick an account">
    </td>
    <td align="center">
      <b>Show the code</b><br><br>
      <img src="images/bitcoin-qr.png" width="220" alt="Show the code">
    </td>
  </tr>
  </tbody>
</table>
</div>

If you send the address by chat or email instead, tap **i** to see it as text and compare it with what you sent. The menu in the corner has the derivation path.

<div align="center">
<table>
  <tbody>
  <tr>
    <td align="center">
      <b>Address as text</b><br><br>
      <img src="images/bitcoin-address.png" width="190" alt="Address as text">
    </td>
    <td align="center">
      <b>Its menu</b><br><br>
      <img src="images/bitcoin-address-menu.png" width="190" alt="Its menu">
    </td>
    <td align="center">
      <b>Account info</b><br><br>
      <img src="images/bitcoin-account-info.png" width="190" alt="Account info">
    </td>
  </tr>
  </tbody>
</table>
</div>

The title `BTC #1 / 1` means account 1, address 1.

**Next address** steps through 20 addresses and then starts over. It stops there because most wallet apps give up looking after 20 unused ones.

The addresses match the ones in Trezor Suite. Taproot is newer than SegWit and some wallets can't pay it yet. The legacy types are there for old wallets.

The device is offline, so it can't show a balance. Use [Trezor Suite](pairing.md#trezor-suite) for that, or [Vizor](vizor.md) for shielded Zcash.

## More accounts

Tap **Other account** at the end of a coin's list to open accounts 2 to 10.

<div align="center">
<table>
  <tbody>
  <tr>
    <td align="center">
      <b>Other account</b><br><br>
      <img src="images/ethereum.png" width="190" alt="Other account">
    </td>
    <td align="center">
      <b>Pick a number</b><br><br>
      <img src="images/account-list.png" width="190" alt="Pick a number">
    </td>
    <td align="center">
      <b>Second account</b><br><br>
      <img src="images/ethereum-second.png" width="190" alt="Second account">
    </td>
  </tr>
  </tbody>
</table>
</div>

## Passphrase wallets

A passphrase is an extra secret on top of your backup. Each one opens a separate wallet. Turn the feature on in Suite, or with:

```bash
trezorctl set passphrase on
```

**Wallets** then asks which wallet to open. Choose **Passphrase wallet**, type the passphrase and tap the green check mark.

<img src="images/passphrase.gif" width="260" alt="Typing a passphrase on the device">

Your 24 words don't include the passphrase, so write it down separately. A mistyped passphrase opens a different, empty wallet without any error. Compare an address with one you already know before you receive money.

The computer never sees a passphrase typed here. The device forgets it when you leave the wallet browser, or when it locks if you use a PIN.

## Tap to wake

Touching the screen of a sleeping device does nothing, so it won't turn on in your pocket. Press the button instead. The stock firmware has this set the other way round. To change it, go to **Settings → Device → Tap to wake**.

<div align="center">
<table>
  <tbody>
  <tr>
    <td align="center">
      <b>Settings, then Device</b><br><br>
      <img src="images/settings.png" width="220" alt="Settings, then Device">
    </td>
    <td align="center">
      <b>Tap to wake</b><br><br>
      <img src="images/settings-device.png" width="220" alt="Tap to wake">
    </td>
  </tr>
  </tbody>
</table>
</div>
