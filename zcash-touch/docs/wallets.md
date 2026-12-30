# Wallets on the device

Tap the bar at the bottom of the homescreen, then **Wallets**. Pick a coin and an account, and the device shows a receive address as a QR code. You don't need a computer for any of this.

<img src="images/wallets.gif" width="260" alt="Opening a Bitcoin address">

The title `BTC #1 / 1` means account 1, address 1. Tap **i** to see the address as text, which is what you should compare after sending it to someone by chat or email. The menu on that screen also has the derivation path.

**Next address** steps through 20 addresses and then starts over. It stops there because most wallet apps give up looking after 20 unused ones.

The addresses match the ones in Trezor Suite. For Bitcoin, use SegWit unless you have a reason not to: almost every wallet can pay it. Taproot is newer, and the legacy types are there for old wallets. **Other account** gets you to accounts 2 to 10.

The device is offline, so it can't show a balance.

## Passphrase wallets

If passphrases are turned on (in Suite, or with `trezorctl set passphrase on`), **Wallets** first asks which wallet to open. Choose **Passphrase wallet**, type the passphrase and tap the green check mark.

<img src="images/passphrase.gif" width="260" alt="Typing a passphrase on the device">

A mistyped passphrase opens a different, empty wallet without any error. Compare an address with one you already know before you receive money.

The computer never sees a passphrase typed here. The device forgets it when you leave the wallet browser, or when it locks if you use a PIN.

## Tap to wake

Touching the screen of a sleeping device does nothing, so it won't turn on in your pocket. Press the button instead. The stock firmware has this set the other way round. To change it, go to **Settings → Device → Tap to wake**.
