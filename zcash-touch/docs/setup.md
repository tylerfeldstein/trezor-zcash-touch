# Set up your Safe 7

This page starts with a Safe 7 and a computer, and ends with a wallet that can hold shielded Zcash. The commands are for a Mac. On Linux, install `git`, `libusb` and [`uv`](https://docs.astral.sh/uv/) with your package manager and the rest is the same.

You can practise all of it [in the emulator](development.md#setup) first, with play money and no device.

## 1. Install trezorctl

`trezorctl` is Trezor's command line tool. You need the copy from this repository, because the official one doesn't know the shielded Zcash commands.

```bash
brew install git libusb uv
```

```bash
git clone --depth 1 https://github.com/tylerfeldstein/trezor-zcash-touch.git
```

```bash
cd trezor-zcash-touch
```

```bash
uv tool install "./python[ble]"
```

If the shell can't find `trezorctl` afterwards, run `uv tool update-shell` and open a new terminal window. This should print a list of commands:

```bash
trezorctl zcash --help
```

## 2. Put the firmware on the device

Unlocking the bootloader can't be undone, and it may erase the device. Read [what it does](security.md#installing-it-on-a-safe-7) and have your backup in front of you before you go on.

There is no ready-made file to download, so you build the firmware yourself. That takes a full copy of the repository, the [development tools](development.md#setup) and [Docker](https://www.docker.com/products/docker-desktop/):

```bash
zcash-touch/tools/build-device.sh
```

The first run takes a while. When it prints `OK`, the firmware is in `build/device/firmware.bin`. Trezor describes how to [unlock the bootloader](https://trezor.io/learn/security-privacy/unlocking-the-bootloader-on-trezor-safe-devices) and then [install the file](https://trezor.io/support/troubleshooting/device-issues/install-custom-firmware-on-trezor-safe-7).

## 3. Connect it to your computer

Plug the device in and say hello to it:

```bash
trezorctl ping hello
```

The first command from a new computer starts the pairing. The device asks whether to allow it, then shows a code.

| Tap Confirm | Read the code |
| :---: | :---: |
| <img src="images/pair-usb-allow.png" width="220" alt="Tap Confirm"> | <img src="images/pair-usb-code.png" width="220" alt="Read the code"> |

Type the six digits into the terminal:

```text
Please confirm action on your Trezor device.
Enter code from Trezor: 631782
hello
```

It answered `hello`, so the two are paired. For Bluetooth and Trezor Suite, see [Pairing](pairing.md).

## 4. Create a wallet

Skip to [step 5](#5-or-restore-a-wallet-you-already-have) if you have a 24-word backup that you want to keep using.

Use this command and not the setup in Trezor Suite. Suite makes a 20-word backup, and [shielded Zcash can't use one](zcash.md#check-your-backup-first).

```bash
trezorctl device setup -t 256 -b bip39 -p -l "My Safe 7"
```

`-t 256 -b bip39` gives you 24 words, `-p` asks for a PIN, and `-l` is the name shown on the homescreen. Everything else happens on the device.

<img src="images/create-wallet.gif" width="260" alt="Creating a wallet and writing down its 24 words">

Get a pen and paper before you start.

| Hold to agree | Paper only | Write down 24 words | Prove that you did |
| :---: | :---: | :---: | :---: |
| <img src="images/create-wallet.png" width="170" alt="Hold to agree"> | <img src="images/create-no-photo.png" width="170" alt="Paper only"> | <img src="images/create-words.png" width="170" alt="Write down 24 words"> | <img src="images/create-check-word.png" width="170" alt="Prove that you did"> |

Anyone who has these words has your coins. Don't photograph them, and don't type them into a computer or a phone. If you lose both the words and the device, nobody can help you.

## 5. Or restore a wallet you already have

```bash
trezorctl device recover -p -l "My Safe 7"
```

<img src="images/restore-wallet.gif" width="260" alt="Typing a 24-word backup on the device">

Choose how many words you have, then type each one on the device. A few letters are enough, and it suggests the rest.

| Hold to agree | Pick the word count | Type the words | Done |
| :---: | :---: | :---: | :---: |
| <img src="images/restore-wallet.png" width="170" alt="Hold to agree"> | <img src="images/restore-word-count.png" width="170" alt="Pick the word count"> | <img src="images/restore-keyboard.png" width="170" alt="Type the words"> | <img src="images/restore-done.png" width="170" alt="Done"> |

Words are only ever typed on the device. If an app or a website asks for them, it's trying to rob you.

## 6. Set a PIN

Skip this if you used `-p`. Without a PIN the homescreen glows yellow and says **PIN not set**. Tap the bar at the bottom, then **PIN not set**. You can also start it from the computer:

```bash
trezorctl set pin
```

| Tap Continue | Type a new PIN | Finished |
| :---: | :---: | :---: |
| <img src="images/pin-start.png" width="200" alt="Tap Continue"> | <img src="images/pin-keypad.png" width="200" alt="Type a new PIN"> | <img src="images/home.png" width="200" alt="Finished"> |

The digits move around every time, so fingerprints on the glass don't give your PIN away.

## 7. Look at your first address

On the homescreen, tap the bar at the bottom, then **Wallets → Zcash → Shielded**.

<img src="images/zcash.gif" width="260" alt="Opening the first shielded Zcash address">

Now ask the computer for the same address. `-d` shows it on the device too, so you can compare:

```bash
trezorctl zcash get-address -d
```

If they match, you're ready. Next, [connect Vizor](vizor.md) to see your balance and send payments, or read about [receiving other coins](wallets.md).
