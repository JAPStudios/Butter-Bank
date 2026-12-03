import json
import os
import tempfile
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from keygen import generate_keypair, migrate_legacy_key
from bft_node import load_validator_key
from wallet import read_wallet


class ValidatorKeyEncryptionTests(unittest.TestCase):
    def test_generated_validator_key_is_encrypted_and_loadable(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "validator.wallet"
            public = generate_keypair(path, "correct horse battery staple")
            raw = path.read_text(encoding="utf-8")
            self.assertNotIn("private_key", raw)
            self.assertEqual(read_wallet(path, "correct horse battery staple")[1], public)
            loaded = load_validator_key(path, "correct horse battery staple")
            self.assertEqual(loaded.public_key().public_bytes_raw().hex(), public)

    def test_wrong_passphrase_and_tampering_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "validator.wallet"
            generate_keypair(path, "correct horse battery staple")
            with self.assertRaisesRegex(ValueError, "passphrase is incorrect"):
                read_wallet(path, "incorrect passphrase")
            data = json.loads(path.read_text(encoding="utf-8"))
            data["ciphertext"] = ("A" if data["ciphertext"][0] != "A" else "B") + data["ciphertext"][1:]
            path.write_text(json.dumps(data), encoding="utf-8")
            path.chmod(0o600)
            with self.assertRaises(ValueError):
                read_wallet(path, "correct horse battery staple")

    def test_legacy_seed_migration_preserves_public_key(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "validator.key"
            key = Ed25519PrivateKey.generate()
            path.write_text(key.private_bytes_raw().hex() + "\n", encoding="ascii")
            path.chmod(0o600)
            expected = key.public_key().public_bytes_raw().hex()
            self.assertEqual(migrate_legacy_key(path, "correct horse battery staple"), expected)
            loaded, public = read_wallet(path, "correct horse battery staple")
            self.assertEqual(public, expected)
            self.assertEqual(loaded.private_bytes_raw(), key.private_bytes_raw())


if __name__ == "__main__":
    unittest.main()
