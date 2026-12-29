"""
Lets the Vizor wallet use this device as if it were a Ledger with the Zcash app.

The device speaks the open protocol of that app over USB, so the wallet needs no change.
The user enables this in the wallet browser. It replaces the security key interface.

documentation: zcash-touch/docs/03-zcash/07-vizor.md
"""


def boot() -> None:
    import usb
    from trezor import loop

    from .handler import handle_requests

    loop.schedule(handle_requests(usb.iface_webauthn))


def set_enabled(enable: bool) -> None:
    """Store the setting, and restart the USB and the event loop to apply it."""
    import storage.device
    from trezor import loop

    storage.device.set_vizor_mode(enable)
    loop.schedule(restart())


async def restart() -> None:
    """Restart the event loop, which also frees the memory."""
    import storage.device
    import usb
    from trezor import loop, utils, workflow

    await workflow.join_all()
    if not utils.EMULATOR:
        # Does nothing if the setting is the same. In the emulator there is nothing to
        # change, because the interfaces are UDP sockets.
        usb.bus.open(storage.device.get_device_id(), storage.device.get_vizor_mode())
    loop.clear()
