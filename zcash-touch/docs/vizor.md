# Vizor

[Vizor](https://vizor.cash) is a wallet app for shielded Zcash. It shows your balance and history, and prepares payments that you approve on the device.

It supports Ledger but not Trezor, so this firmware has a **Vizor mode** in which the device answers like a Ledger running the Zcash app. That's why Vizor calls your Safe 7 a Ledger in the pictures below. You use the normal version of Vizor.

You need Vizor for macOS, Windows or Linux, a USB cable, and a [backup that is long enough](zcash.md#check-your-backup-first).

## Set it up

You do this once. It takes a few minutes.

### 1. Turn on Vizor mode

On the device, open **Wallets**, scroll to the end and tap **Vizor mode**. Read the text, scroll down and confirm with **Turn on**.

<div align="center">
<table>
  <tbody>
  <tr>
    <td align="center">
      <b>Open Wallets</b><br><br>
      <img src="images/menu.png" width="190" alt="Open Wallets">
    </td>
    <td align="center">
      <b>Scroll to the end</b><br><br>
      <img src="images/vizor-menu.png" width="190" alt="Scroll to the end">
    </td>
    <td align="center">
      <b>Read and turn on</b><br><br>
      <img src="images/vizor-turn-on.png" width="190" alt="Read and turn on">
    </td>
  </tr>
  </tbody>
</table>
</div>

### 2. Choose Ledger in Vizor

Plug the device in and unlock it. In Vizor, click **Import wallet**, then **Connect hardware wallet**, then **Connect Ledger**.

<img src="images/app-pick.png" width="720" alt="Vizor asks which hardware wallet to connect">

Leave **USB** selected and click **Connect Ledger**.

<img src="images/app-connect.png" width="720" alt="Vizor is ready to connect over USB">

### 3. Share the viewing key

The device asks whether the app may see your payments. Vizor needs this to show your balance, and can't spend with it. Scroll down and confirm.

<img src="images/app-add.png" width="720" alt="Vizor waits while the device asks about the viewing key">

### 4. Finish in Vizor

Vizor asks when the wallet was created, so that it knows where to start looking for payments. If you aren't sure, pick an earlier date. Then give the account a name and set a password. The password only protects the app on that computer.

<img src="images/app-name.png" width="720" alt="Naming the account in Vizor">

When the sync is done, you see your balance.

<img src="images/app-home.png" width="720" alt="The wallet in Vizor, with balance and recent payments">

## Receive

1. Click **Receive** in Vizor.
2. On the device, open **Wallets → Zcash → Shielded** and tap **i**.
3. If the start and end of both addresses match, copy it or let the sender scan it.

<img src="images/app-receive.png" width="720" alt="The same address in Vizor and on the device">

After you ask for another address on either side, the two can differ, but they all belong to your wallet.

## Send

<img src="images/app-payment.gif" width="720" alt="A payment from start to end, in Vizor and on the device">

### 1. Write the payment

Click **Send**, paste the address, and type the amount and a message if you want one. Only the recipient can read the message. Click **Review**.

<img src="images/app-send.png" width="720" alt="Filling in a payment in Vizor">

### 2. Confirm with Ledger

<img src="images/app-review.png" width="720" alt="Vizor shows the payment before it goes to the device">

### 3. Check it on the device

First comes the recipient. Compare it with the address they gave you, not only with the one in Vizor.

<img src="images/app-check.png" width="720" alt="The device shows the recipient">

Then the amount and the message.

<img src="images/app-amount.png" width="720" alt="The device shows the amount">

<img src="images/app-memo.png" width="720" alt="The device shows the message">

The last screen has the total and the fee. Hold the button to sign. If anything looks wrong, open the menu at the top right and tap **Cancel**, and nothing is sent.

<img src="images/app-total.png" width="720" alt="The device shows the total and waits for you to hold the button">

### 4. Done

Vizor sends the transaction, and it shows up in your history.

<img src="images/app-sent.png" width="720" alt="Vizor says that the payment was sent">

<img src="images/app-done.png" width="720" alt="The payment is in the history">

A payment to an exchange address starting with `tex` takes two transactions, so you confirm twice. The device shows `t1` addresses for these, and the first is your own. **Public address of this wallet** means the coins stay yours but become publicly visible.

## Every day

Unlock the device, plug it in and open Vizor. You don't have to connect it again, and you can look at your balance without the device.

While Vizor mode is on, Trezor Suite and `trezorctl` can't find the device over USB, and it doesn't work as a security key. Turn the mode off in the same place when you need them. Suite over Bluetooth isn't affected.

## Problems

- **Vizor doesn't find the device.** Check that Vizor mode is on, the device is unlocked, and the cable carries data and not only power.
- **Vizor says the device is busy.** Wait until the device is back on its homescreen, then try again.
- **You use a passphrase.** The device asks for the wallet on every transaction, because Vizor can't tell it which one it needs. If you open the wrong wallet, Vizor refuses to go on.
- **Vizor on your phone doesn't find the device.** It looks for a Ledger over Bluetooth. The Safe 7 has a separate Bluetooth chip that announces itself as a Trezor and only runs software signed by Trezor, so this firmware can't change that.
- **Another Ledger app doesn't work.** Vizor mode only has the commands Vizor uses.
