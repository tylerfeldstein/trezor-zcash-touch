from typing import TYPE_CHECKING

import storage.device
import trezorui_api
from trezor import utils
from trezor.ui.layouts.common import interact
from trezor.wire import ActionCancelled

from . import accounts

if TYPE_CHECKING:
    from collections.abc import Iterable

    from .accounts import Account

# NOTE: texts are English-only for now, they are not in the translation blobs signed
# by the vendor.


async def browse() -> None:
    """Entry point: pick a wallet, then a coin, then show receive addresses."""
    seed = await select_seed()
    if seed is None:
        return

    while True:
        items = list(accounts.COINS)
        if utils.USE_ZCASH_SHIELDED:
            is_enabled = storage.device.get_vizor_mode()
            items.append(("Vizor mode", "On" if is_enabled else "Off"))
        choice = await _choose("Wallets", items)
        if choice is None:
            return
        if choice == len(accounts.COINS):
            if await _switch_vizor_mode():
                return
            continue
        name, ticker = accounts.COINS[choice]
        await _browse_coin(seed, name, ticker)


async def select_seed() -> bytes | None:
    """Seed of the standard wallet, or of a passphrase wallet if the user wants one.

    The seed of a passphrase wallet is kept only while the browser is open, it is never
    written to the session cache.
    """
    from apps.common import mnemonic, passphrase
    from apps.common.seed import raise_if_not_initialized

    raise_if_not_initialized()

    if passphrase.is_enabled():
        choice = await _choose(
            "Open wallet",
            (("Standard wallet", ""), ("Passphrase wallet", "Enter on this device")),
        )
        if choice is None:
            return None
        if choice == 1:
            from trezor.ui.layouts import request_passphrase_on_device

            text = await request_passphrase_on_device(passphrase.MAX_PASSPHRASE_LEN)
            return mnemonic.get_seed(text)

    return mnemonic.get_seed()


async def _browse_coin(seed: bytes, name: str, ticker: str) -> None:
    account_types = accounts.for_coin(name)
    account_no = 0

    while True:
        items = [(a.name, f"{ticker} account #{account_no + 1}") for a in account_types]
        items.append(("Other account", ""))

        choice = await _choose(name, items)
        if choice is None:
            return
        if choice < len(account_types):
            account = account_types[choice]
            try:
                await account.confirm_usable(seed)
            except ActionCancelled:
                continue
            await _receive(seed, account, ticker, account_no)
        else:
            selected = await _choose(
                name,
                [(f"Account #{i + 1}", "") for i in range(accounts.MAX_ACCOUNTS)],
            )
            if selected is not None:
                account_no = selected


async def _receive(seed: bytes, account: Account, ticker: str, account_no: int) -> None:
    index = 0
    with account.keychain(seed) as keychain:
        while True:
            path = account.path(account_no, index)
            address = account.address(keychain, path)

            title = f"{ticker} #{account_no + 1}"
            if account.fresh_addresses:
                title += f" / {index + 1}"

            with trezorui_api.show_receive_qr(
                title=title,
                address=address,
                case_sensitive=account.case_sensitive,
                allow_next=account.fresh_addresses,
            ) as layout:
                result = await interact(layout, None, raise_on_cancel=None)

            if result is trezorui_api.CONFIRMED:
                index = (index + 1) % accounts.GAP_LIMIT
            elif result is trezorui_api.INFO:
                await _show_address_text(
                    address,
                    f"{ticker} {account.name}",
                    account.describe_path(path),
                    account.case_sensitive,
                )
            else:
                return


async def _show_address_text(
    address: str, account_name: str, path: str, case_sensitive: bool
) -> None:
    from trezor.enums import ButtonRequestType

    with trezorui_api.flow_get_address(
        address=address,
        title="Receive address",
        subtitle=account_name,
        description=None,
        hint=None,
        chunkify=len(address) <= 100,
        address_qr=address,
        case_sensitive=case_sensitive,
        account=account_name,
        path=path,
        xpubs=(),
        br_code=ButtonRequestType.Address,
        br_name="wallets_address",
    ) as layout:
        await interact(layout, None, raise_on_cancel=None)


async def _switch_vizor_mode() -> bool:
    """Returns True if the mode has changed. The event loop is about to restart then."""
    from trezor.ui.layouts import confirm_action

    from apps import vizor

    enable = not storage.device.get_vizor_mode()
    if enable:
        action = (
            "Use this device in the Vizor wallet? Connect it with a USB cable, and add it "
            "there as a Ledger."
        )
        description = (
            "Trezor Suite does not find the device over USB in the meantime, and it does "
            "not work as a security key."
        )
    else:
        action = "Turn off Vizor mode?"
        description = "Trezor Suite and the security key work over USB again."
    try:
        await confirm_action(
            "vizor_mode",
            "Vizor mode",
            action,
            description,
            verb="Turn on" if enable else "Turn off",
        )
    except ActionCancelled:
        return False
    vizor.set_enabled(enable)
    return True


async def _choose(title: str, items: Iterable[tuple[str, str]]) -> int | None:
    with trezorui_api.show_wallet_list(title=title, items=items) as layout:
        result = await interact(layout, None, raise_on_cancel=None)
    return result if isinstance(result, int) else None
