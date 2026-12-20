import time, unittest
from stellar_sdk import Keypair
from orbitgift.core import (GiftError, build_claimants, parse_asset,
                            validate_address, validate_amount)

A = Keypair.random().public_key
B = Keypair.random().public_key


class TestValidation(unittest.TestCase):
    def test_address(self):
        self.assertEqual(validate_address(A), A)
        for bad in ["", "G123", A.lower(), "not-an-address"]:
            with self.assertRaises(GiftError):
                validate_address(bad)

    def test_amount(self):
        self.assertEqual(str(validate_amount("25")), "25")
        self.assertEqual(str(validate_amount("0.0000001")), "1E-7")
        for bad in ["0", "-5", "abc", "1.00000001", "999999999999999"]:
            with self.assertRaises(GiftError):
                validate_amount(bad)

    def test_asset(self):
        self.assertTrue(parse_asset("XLM").is_native())
        usdc = parse_asset(f"USDC:{A}")
        self.assertEqual(usdc.code, "USDC")
        for bad in ["USDC", "US DC:" + A, "USDC:bad"]:
            with self.assertRaises(GiftError):
                parse_asset(bad)

    def test_claimants(self):
        expiry = int(time.time()) + 3600
        cs = build_claimants(B, A, expiry)
        self.assertEqual([c.destination for c in cs], [B, A])
        with self.assertRaises(GiftError):
            build_claimants(B, A, int(time.time()) - 10)

    def test_secret_env_required(self):
        import os
        from orbitgift.core import OrbitGift
        os.environ.pop("ORBITGIFT_SECRET", None)
        with self.assertRaises(GiftError):
            OrbitGift().create_gift(B, "1")


if __name__ == "__main__":
    unittest.main()
