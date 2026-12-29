from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from trezor.messages import ZcashAddress, ZcashGetAddress


async def get_address(msg: ZcashGetAddress) -> ZcashAddress:
    from trezor.messages import ZcashAddress
    from trezor.ui.layouts import show_address

    from apps.common.paths import address_n_to_str

    from .shielded import account_path, get_keychain

    with await get_keychain(msg.coin_name, msg.account) as keychain:
        address = keychain.unified_address(msg.account, msg.address_index)

        if msg.show_display:
            await show_address(
                address,
                subtitle=f"{keychain.coin.coin_shortcut} Shielded",
                path=address_n_to_str(account_path(keychain.coin, msg.account)),
                account=f"{keychain.coin.coin_shortcut} #{msg.account + 1}",
            )

    return ZcashAddress(address=address)
