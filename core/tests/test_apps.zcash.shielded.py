# flake8: noqa: F403,F405
from common import *  # isort:skip

from trezor import utils

if utils.USE_ZCASH_SHIELDED:
    import trezorzcash

    from apps.zcash.shielded import ShieldedKeychain, by_name
    from apps.zcash.unified_addresses import Typecode, decode


@unittest.skipUnless(utils.USE_ZCASH_SHIELDED, "Zcash shielded pools not supported")
class TestZcashShielded(unittest.TestCase):
    # (root_seed, account, diversifier_index, orchard_raw_addr) from
    # https://github.com/zcash/zcash-test-vectors/blob/master/test-vectors/json/unified_address.json
    VECTORS = (
        (
            "000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f",
            1,
            3,
            "cecbe5e689a453a3fe10ccf7617e6c1fb382819d7fc9200a1f42092ac84a30378f8c1fb90dff71a6d5042d",
        ),
        (
            "000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f",
            2,
            6,
            "3ed501c9c63abaf4d0136821f9647e764555a47033ad91d734df12d046c969751330bbf493a241ec4b88bc",
        ),
        (
            "000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f",
            8,
            2,
            "04915d2bebce11111ce195226cde8440263c50204b2272ac8a96b38dbd70db8969ec9b6c87cd15d9d76512",
        ),
        (
            "000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f",
            18,
            2,
            "0dacf7b768abb04a02b2e30bf31440300b64275f3677d02e52ba0f4ce779cafee8ceea69acf2e1f0fee926",
        ),
    )

    def test_receivers(self):
        for seed, account, index, expected in self.VECTORS:
            fvk = trezorzcash.full_viewing_key(bytes.fromhex(seed), 133, account)
            self.assertEqual(
                trezorzcash.address(fvk, index, False), bytes.fromhex(expected)
            )
            # change addresses are never the same as receive addresses
            self.assertNotEqual(
                trezorzcash.address(fvk, index, True), bytes.fromhex(expected)
            )

    def test_unified_address(self):
        coin = by_name("Zcash")
        for seed, account, index, expected in self.VECTORS:
            with ShieldedKeychain(bytes.fromhex(seed), coin) as keychain:
                address = keychain.unified_address(account, index)
            self.assertEqual(
                decode(address, coin), {Typecode.ORCHARD: bytes.fromhex(expected)}
            )

    def test_invalid(self):
        seed = bytes(range(32))
        with self.assertRaises(ValueError):
            trezorzcash.full_viewing_key(seed, 133, 0x8000_0000)
        with self.assertRaises(ValueError):
            # 20-word SLIP-39 backup
            trezorzcash.full_viewing_key(bytes(16), 133, 0)
        with self.assertRaises(ValueError):
            trezorzcash.address(bytes(96), 0, False)
        with self.assertRaises(ValueError):
            trezorzcash.address(bytes(95), 0, False)
        with self.assertRaises(ValueError):
            # rk of another key
            trezorzcash.sign(seed, 133, 0, bytes(32), bytes(32), bytes(32))


if __name__ == "__main__":
    unittest.main()
