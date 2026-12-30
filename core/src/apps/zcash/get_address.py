from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from trezor.messages import ZcashAddress, ZcashGetAddress


async def get_address(msg: ZcashGetAddress) -> ZcashAddress:
    from trezor.messages import ZcashAddress
    from trezor.ui.layouts import show_address
    from trezor.wire import DataError

    from apps.common.paths import address_n_to_str

    from .shielded import account_path, get_keychain, pq_account_path

    account = msg.account
    pq_public_key = None
    with await get_keychain(msg.coin_name, account) as keychain:
        coin = keychain.coin
        if msg.post_quantum:
            if msg.address_index:
                raise DataError("Account has only one post-quantum address")
            address = keychain.pq_address(account)
            pq_public_key = keychain.pq_public_key(account)
            kind, path = "Post-quantum", pq_account_path(coin, account)
        else:
            address = keychain.unified_address(account, msg.address_index)
            kind, path = "Shielded", account_path(coin, account)

        if msg.show_display:
            await show_address(
                address,
                subtitle=f"{coin.coin_shortcut} {kind}",
                path=address_n_to_str(path),
                account=f"{coin.coin_shortcut} #{account + 1}",
            )

    return ZcashAddress(address=address, pq_public_key=pq_public_key)
