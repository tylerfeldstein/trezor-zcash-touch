# Pairing

The Safe 7 only talks to computers and phones you have paired it with. You do this once for each of them.

## USB, with trezorctl

Plug the device in and run any command:

```bash
trezorctl ping hello
```

<img src="images/pair-usb.gif" width="260" alt="The device asks to pair and shows a code">

1. The device asks **Allow trezorctl on MacBook to pair with this Trezor?** The name should be that of your computer. Tap **Confirm**.
2. It shows a six-digit code. Type it into the terminal and press Return.

```text
Please confirm action on your Trezor device.
Enter code from Trezor: 631782
hello
```

The computer keeps the pairing in its password store (Keychain on a Mac), which may ask for your permission. If the device asks to pair when you haven't started anything, tap the cross.

## Bluetooth

<img src="images/pair-bluetooth.gif" width="260" alt="Pairing a new device over Bluetooth">

1. Tap the bar at the bottom of the homescreen, then **Pair & Connect → Pair new device**.
2. Open the Bluetooth settings on your phone or computer and pick the name shown on the device.
3. Both show a number. Tap **Confirm** only if it's the same one.

| Open the menu | Pair new device | Look for this name | Compare the numbers |
| :---: | :---: | :---: | :---: |
| <img src="images/menu.png" width="170" alt="Open the menu"> | <img src="images/pair-connect.png" width="170" alt="Pair new device"> | <img src="images/pair-bluetooth-name.png" width="170" alt="Look for this name"> | <img src="images/pair-bluetooth-code.png" width="170" alt="Compare the numbers"> |

The first app that uses the connection then asks for a code, as with USB. In Trezor Suite, follow what it says on the screen.

To use `trezorctl` without a cable, unplug the device, keep the Bluetooth settings open and run:

```bash
trezorctl ble connect
```

If the device isn't found, check that **Settings → Bluetooth** says **ON**, and that the device is on **Pair new device** the first time.

## Trezor Suite

Connect the device with USB or Bluetooth and open [Suite](https://trezor.io/trezor-suite). The device asks whether to allow Suite and shows a code to type into it. Suite warns you that the firmware isn't from Trezor, which is true.

Suite can't find the device over USB while [Vizor mode](vizor.md) is on. Turn it off under **Wallets → Vizor mode**.

## Vizor

Vizor uses a different connection, and there's no code to type. You switch on Vizor mode and approve the account instead. The [Vizor guide](vizor.md#set-it-up) has every step.

## Remove a pairing

On the device, open **Pair & Connect**. You can forget a single computer or phone there, or all of them with **Forget all**. Remove the device from the Bluetooth settings of the phone or computer as well, or the next pairing may fail.

This makes `trezorctl` on your computer forget the connected device:

```bash
trezorctl device forget
```
