# flake8: noqa: F403,F405
from common import *  # isort:skip

from trezor import utils

if utils.UI_LAYOUT == "ECKHART":
    from apps.wallets import accounts


@unittest.skipUnless(utils.UI_LAYOUT == "ECKHART", "on-device wallets not supported")
class TestWallets(unittest.TestCase):
    def test_all_accounts(self):
        """Every offered account yields distinct, well-formed addresses."""
        seed = bytes(range(64))
        for coin, _ in accounts.COINS:
            for account in accounts.for_coin(coin):
                with account.keychain(seed) as keychain:
                    seen = []
                    for number in range(2):
                        for index in range(2 if account.fresh_addresses else 1):
                            path = account.path(number, index)
                            address = account.address(keychain, path)
                            self.assertTrue(address not in seen)
                            seen.append(address)
                            self.assertTrue(
                                account.describe_path(path).startswith("m/")
                            )


if __name__ == "__main__":
    unittest.main()
