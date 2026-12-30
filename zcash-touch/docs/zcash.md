# Zcash

Under **Wallets → Zcash** there are three kinds of account:

| Account | Address starts with | Payments are |
| --- | --- | --- |
| Shielded | `u1` | Private |
| Post-quantum | `tu1` | Public |
| Transparent | `t1` | Public, like Bitcoin |

## Check your backup first

Shielded and post-quantum accounts don't work with a 20-word backup, which is what the Safe 7 creates by default. Zcash derives these keys from a seed of at least 32 bytes, and 20 words give 16. No standard says how to stretch them, so an address made that way might be impossible to recover in another wallet. The device refuses instead.

| 20 words: refused | 12 words: a warning |
| :---: | :---: |
| <img src="images/refused-20-words.png" width="200" alt="20 words: refused"> | <img src="images/warning-12-words.png" width="200" alt="12 words: a warning"> |

You need 24 words, or a 33-word SLIP-39 backup. 12 and 18 words work too, but the device warns you because they hold less randomness than Zcash asks for. [Create a 24-word wallet](setup.md#4-create-a-wallet) if you don't have one, and move your coins to it.

## Receive

Tap the bar at the bottom of the homescreen, then **Wallets → Zcash → Shielded**, and let the sender scan the code.

<img src="images/zcash.gif" width="260" alt="Opening a shielded address">

| Pick Zcash | Pick Shielded | Show the code | Tap i for the text |
| :---: | :---: | :---: | :---: |
| <img src="images/coins.png" width="170" alt="Pick Zcash"> | <img src="images/zcash.png" width="170" alt="Pick Shielded"> | <img src="images/zcash-qr.png" width="170" alt="Show the code"> | <img src="images/zcash-address.png" width="170" alt="Tap i for the text"> |

**Next address** gives you another address for the same account. Nobody else can tell that two of them belong together, so you can hand out a different one each time.

To see what arrived, a wallet app needs your viewing key. [Vizor](vizor.md) asks for it when you add the device. For other apps, export it yourself:

```bash
trezorctl zcash get-viewing-key
```

<img src="images/viewing-key.png" width="220" alt="The device asks before it shares the viewing key">

The viewing key can't spend anything, but it shows every payment and memo of the account, past and future. You can't revoke it. The app also has to support the Ironwood pool, where new payments arrive.

## Send

[Vizor](vizor.md#send) is the easy way. Whichever app you use, the device shows the recipient, the amount, the memo and then the total with the fee. Hold the button on the last screen to sign.

| Recipient | Amount | Memo | Total |
| :---: | :---: | :---: | :---: |
| <img src="images/send-address.png" width="170" alt="Recipient"> | <img src="images/send-amount.png" width="170" alt="Amount"> | <img src="images/send-memo.png" width="170" alt="Memo"> | <img src="images/send-total.png" width="170" alt="Total"> |

Compare the recipient with what they gave you. A hostile computer could show you the wrong address on its own screen. To stop, open the menu at the top right and tap **Cancel**.

<img src="images/send.gif" width="260" alt="Checking and signing a payment">

You won't see your change listed. The device has already checked that it comes back to you.

If you shield coins, or move them from the old Orchard pool to Ironwood, only the fee leaves the wallet and the last screen says **Move own coins**. When you pay a **Public address**, the amount becomes public.

### From the command line

Zcash wallets pass unfinished transactions around in a format called PCZT. `zcash-bridge` converts it for the device and finishes the transaction afterwards. Build it once:

```bash
cargo build --release --manifest-path zcash-touch/tools/zcash-bridge/Cargo.toml
```

It ends up in `zcash-touch/tools/zcash-bridge/target/release/`. For a transaction from account 0:

```bash
zcash-bridge export tx.pczt 0 > tx.json
```

```bash
trezorctl zcash sign-tx tx.json > signatures.json
```

```bash
zcash-bridge finish tx.pczt signatures.json > tx.hex
```

`finish` checks the signatures, creates the proofs and prints the transaction. It doesn't broadcast it. The JSON file contains the private details of the payment, so delete it when you're done.

The PCZT must be version 6 or 7, with its inputs and outputs finalized and the note openings still in it.

## Warnings

| High fee | Hidden payment |
| :---: | :---: |
| <img src="images/warning-fee.png" width="220" alt="High fee"> | <img src="images/warning-hidden.png" width="220" alt="Hidden payment"> |

**Unusually high fee.** The fee is more than five times the normal one. Stop unless you know why.

**The app hid this payment from your history.** The payment will work, but if you ever restore the wallet, nothing will tell you where that money went.

If a transaction contradicts itself, for example because the encrypted amount isn't the one the app claimed, the device refuses it without asking. Find out what went wrong before you use that app again.

## Post-quantum addresses

The NU8 upgrade added addresses that use hash-based signatures (Bonsai) instead of elliptic curves, so that a quantum computer can't steal from them. They don't hide anything. Each account has exactly one, because [ZIP 333](https://zips.z.cash/zip-0333) doesn't allow more yet.

Find yours under **Wallets → Zcash → Post-quantum**.

| Show the code | As text |
| :---: | :---: |
| <img src="images/post-quantum-qr.png" width="220" alt="Show the code"> | <img src="images/post-quantum-address.png" width="220" alt="As text"> |

From the computer:

```bash
trezorctl zcash get-pq-address -d
```

This also prints the public key, which a wallet needs to build a transaction that spends the coins. Spending goes through `zcash-bridge`, since Vizor mode doesn't handle these addresses. Expect to wait: one signature takes at least 5 seconds.
