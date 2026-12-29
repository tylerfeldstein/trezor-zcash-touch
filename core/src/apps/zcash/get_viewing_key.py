from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from trezor.messages import ZcashGetViewingKey, ZcashViewingKey

    from apps.common.coininfo import CoinInfo


async def get_viewing_key(msg: ZcashGetViewingKey) -> ZcashViewingKey:
    from trezor.messages import ZcashViewingKey

    from .shielded import get_keychain

    with await get_keychain(msg.coin_name, msg.account) as keychain:
        await confirm_export(keychain.coin, msg.account)
        viewing_key = keychain.unified_viewing_key(msg.account)

    return ZcashViewingKey(viewing_key=viewing_key)


async def confirm_export(coin: CoinInfo, account: int) -> None:
    from trezor.ui.layouts import confirm_action

    # Unlike an xpub this also reveals who was paid, and the memos.
    await confirm_action(
        "zcash_viewing_key",
        "Export viewing key",
        f"Let the connected app see all payments and memos of {coin.coin_shortcut} "
        f"shielded account #{account + 1}?",
        "It cannot spend your coins. You cannot take this access back.",
        verb="Export",
    )
