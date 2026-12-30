# Wallets on the device

You can look up your receive addresses on the device itself, without a computer. Bitcoin, Ethereum, Zcash, Solana, XRP, Litecoin, Dogecoin, Bitcoin Cash, Stellar, Tron and Ravencoin are there.

## Receive some Bitcoin

<img src="images/wallets.gif" width="260" alt="Opening a Bitcoin address">

1. Tap the bar at the bottom of the homescreen, then **Wallets**.
2. Pick **Bitcoin**, then the type of address. **SegWit** is right for almost everyone.
3. Let the sender scan the code.

| Open Wallets | Pick a coin | Pick an account | Show the code |
| :---: | :---: | :---: | :---: |
| <img src="images/menu.png" width="170" alt="Open Wallets"> | <img src="images/coins.png" width="170" alt="Pick a coin"> | <img src="images/bitcoin.png" width="170" alt="Pick an account"> | <img src="images/bitcoin-qr.png" width="170" alt="Show the code"> |

If you send the address by chat or email instead, tap **i** to see it as text and compare it with what you sent. The menu in the corner has the derivation path.

| Address as text | Its menu | Account info |
| :---: | :---: | :---: |
| <img src="images/bitcoin-address.png" width="170" alt="Address as text"> | <img src="images/bitcoin-address-menu.png" width="170" alt="Its menu"> | <img src="images/bitcoin-account-info.png" width="170" alt="Account info"> |

The title `BTC #1 / 1` means account 1, address 1.

**Next address** steps through 20 addresses and then starts over. It stops there because most wallet apps give up looking after 20 unused ones.

The addresses match the ones in Trezor Suite. Taproot is newer than SegWit and some wallets can't pay it yet. The legacy types are there for old wallets.

The device is offline, so it can't show a balance. Use [Trezor Suite](pairing.md#trezor-suite) for that, or [Vizor](vizor.md) for shielded Zcash.

## More accounts

Tap **Other account** at the end of a coin's list to open accounts 2 to 10.

| Other account | Pick a number | Second account |
| :---: | :---: | :---: |
| <img src="images/ethereum.png" width="170" alt="Other account"> | <img src="images/account-list.png" width="170" alt="Pick a number"> | <img src="images/ethereum-second.png" width="170" alt="Second account"> |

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

| Settings, then Device | Tap to wake |
| :---: | :---: |
| <img src="images/settings.png" width="170" alt="Settings, then Device"> | <img src="images/settings-device.png" width="170" alt="Tap to wake"> |
