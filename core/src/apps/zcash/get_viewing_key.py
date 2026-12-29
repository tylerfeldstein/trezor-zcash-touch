from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from trezor.messages import ZcashGetViewingKey, ZcashViewingKey


async def get_viewing_key(msg: ZcashGetViewingKey) -> ZcashViewingKey:
    from trezor.messages import ZcashViewingKey
    from trezor.ui.layouts import confirm_action

    from .shielded import get_keychain

    with await get_keychain(msg.coin_name, msg.account) as keychain:
        # Unlike an xpub this also reveals who was paid, and the memos.
        await confirm_action(
            "zcash_viewing_key",
            "Export viewing key",
            f"Let the connected app see all payments and memos of {keychain.coin.coin_shortcut} "
            f"shielded account #{msg.account + 1}?",
            "It cannot spend your coins. You cannot take this access back.",
            verb="Export",
        )
        viewing_key = keychain.unified_viewing_key(msg.account)

    return ZcashViewingKey(viewing_key=viewing_key)
