# flake8: noqa: F403,F405
from common import *  # isort:skip

from trezor import utils

if utils.USE_ZCASH_SHIELDED:
    import trezorzcash

    from apps.zcash.post_quantum import commitment, receiver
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

    # (coin, account, public_key, receiver) from
    # https://github.com/zcash/zcash-test-vectors/blob/master/zcash_test_vectors/zip_0333.py
    PQ_VECTORS = (
        (
            "Zcash",
            0,
            "468f0d04793e876ef4a99d54f09a65bb834469208b1259af35c2d2fb51f32a3799b11ef946934069",
            "01198acbcfdde71dd5f75de93181ae31f614872522646523a10cced7edfbb85f40",
        ),
        (
            "Zcash Testnet",
            0,
            "59affd5a6017040de78affbbbfbf0fa6e7e348b33d674ce52ac5d1bc5f75a3daf42b8dcaca7763e6",
            "016ae42241229eec55adbbbad833c7fbd1fb71a817f43fb4da53b4f38231eb701f",
        ),
        (
            "Zcash",
            1,
            "083c9edacb1cbfa37210be0d6e77be57e9dad5bb34d8e1b74ac46e12db0a24ba546400f3c084bc74",
            "01c928a558a983407bf27124c63235488ce0cf112c8d977e8cd13dec62e82cf3e2",
        ),
    )

    def test_pq_address(self):
        with ShieldedKeychain(bytes(range(32)), by_name("Zcash")) as mainnet:
            with ShieldedKeychain(
                bytes(range(32)), by_name("Zcash Testnet")
            ) as testnet:
                for coin, account, public_key, expected in self.PQ_VECTORS:
                    keychain = mainnet if coin == "Zcash" else testnet
                    key = keychain.pq_public_key(account)
                    self.assertEqual(key, bytes.fromhex(public_key))
                    self.assertEqual(receiver(commitment(key)), bytes.fromhex(expected))
                    address = keychain.pq_address(account)
                    prefix = "tu1" if coin == "Zcash" else "tutest1"
                    self.assertTrue(address.startswith(prefix))
                    self.assertEqual(
                        decode(address, by_name(coin)),
                        {Typecode.PQ: bytes.fromhex(expected)},
                    )

    def test_pq_keys_fail_closed(self):
        seed = bytes(range(32))
        for args in ((seed[:31], 133, 0), (bytes(253), 133, 0), (seed, 133, 1 << 31)):
            with self.assertRaises(ValueError):
                trezorzcash.pq_public_key(*args)
        key = trezorzcash.pq_public_key(seed, 133, 0)
        signature = trezorzcash.pq_sign(seed, 133, 0, key, bytes(32))
        self.assertEqual(len(signature), 7812)
        for args in (
            (seed, 133, 1, key, bytes(32)),
            (seed, 1, 0, key, bytes(32)),
            (seed, 133, 0, bytes(40), bytes(32)),
            (seed, 133, 0, key[:-1], bytes(32)),
            (seed, 133, 0, key, bytes(31)),
        ):
            with self.assertRaises(ValueError):
                trezorzcash.pq_sign(*args)

    def test_revision_2_addresses(self):
        from trezor.wire import DataError

        from apps.zcash.unified_addresses import encode_items

        coin = by_name("Zcash")
        pq, orchard, p2pkh = bytes(33), bytes(43), bytes(20)
        for prefix, items in (
            ("tu", {0x04: pq}),
            ("tu", {0x03: orchard, 0x04: pq}),
            ("tu", {0x04: pq, 0xE0: bytes(4)}),
            ("tu", {0x00: p2pkh, 0x03: orchard}),
            ("zu", {0x03: orchard}),
        ):
            self.assertEqual(decode(encode_items(items, prefix), coin), items)
        for prefix, items in (
            ("tu", {0x04: pq[1:]}),
            ("tu", {0x00: p2pkh, 0x04: pq}),
            ("tu", {0x01: p2pkh, 0x04: pq}),
            ("tu", {0x02: orchard, 0x04: pq}),
            ("tu", {0x00: p2pkh, 0x01: p2pkh, 0x03: orchard}),
            ("tu", {0x04: pq, 0xE1: bytes(8)}),
            ("tu", {0x04: pq, 0xFC: bytes(1)}),
            ("tu", {0xC1: pq}),
            ("zu", {0x03: orchard, 0x04: pq}),
            ("zu", {0x00: p2pkh, 0x03: orchard}),
            ("u", {0x03: orchard, 0xE0: bytes(4)}),
            ("tutest", {0x04: pq}),
        ):
            with self.assertRaises(DataError):
                decode(encode_items(items, prefix), coin)
        # not a receiver in the first revision
        first = encode_items({0x03: orchard, 0x04: pq}, "u")
        self.assertEqual(decode(first, coin), {0x03: orchard})


if __name__ == "__main__":
    unittest.main()
