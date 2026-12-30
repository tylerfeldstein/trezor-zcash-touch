# Vizor

[Vizor](https://vizor.cash) is a wallet app for shielded Zcash. It supports Ledger but not Trezor, so this firmware has a **Vizor mode** in which the device answers like a Ledger running the Zcash app. You use the normal version of Vizor.

<img src="images/app-payment.gif" width="720" alt="A payment from start to end, in Vizor and on the device">

You need Vizor for macOS, Windows or Linux, a USB cable, and a [backup that is long enough](zcash.md#check-your-backup-first).

## Set it up

1. On the device, open **Wallets**, scroll to the end and tap **Vizor mode**. Confirm with **Turn on**.
2. Plug the device in and unlock it.
3. In Vizor, choose **Connect Ledger** and then USB.
4. The device asks whether to share the viewing key. Vizor needs it to see your payments, and can't spend with it.
5. Vizor asks when the wallet was created, and for a name and a password. The password only protects the app on that computer.

While Vizor mode is on, Trezor Suite can't find the device over USB, and it doesn't work as a security key. Both still work after you turn the mode off in the same place. Suite over Bluetooth isn't affected.

## Receive

Open **Receive** in Vizor. The first shielded address on the device should be the same one. After you ask for another address on either side, the two can differ, but they all belong to your wallet.

## Send

Create the payment in Vizor and click **Confirm with Ledger**. Compare every screen on the device with what you meant to send, then hold to sign. Vizor broadcasts the transaction.

<img src="images/app-7-sign.png" width="720" alt="Vizor waits while the device shows the total and the fee">

A payment to an exchange address starting with `tex` takes two transactions, so you confirm twice. The device shows `t1` addresses for these, and the first is your own.

**Public address of this wallet** means the coins stay yours but become publicly visible.

## Problems

- **Vizor says the device is busy.** Wait until the device is back on its homescreen, then try again.
- **You use a passphrase.** The device asks for the wallet on every transaction, because Vizor can't tell it which one it needs. If you open the wrong wallet, Vizor refuses to go on.
- **Vizor on your phone doesn't find the device.** It looks for a Ledger over Bluetooth. The Safe 7 has a separate Bluetooth chip that announces itself as a Trezor and only runs software signed by Trezor, so this firmware can't change that.
- **Another Ledger app doesn't work.** Vizor mode only has the commands Vizor uses.
