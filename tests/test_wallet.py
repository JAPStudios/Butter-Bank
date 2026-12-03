import json
import os
import tempfile
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from wallet import (
    change_wallet_passphrase, encrypt_legacy_wallet, public_hex,
    read_wallet, write_new_wallet,
)


class WalletFileTests(unittest.TestCase):
    def write_wallet(self, path):
        key = Ed25519PrivateKey.generate()
        path.write_text(json.dumps({
            "private_key": key.private_bytes_raw().hex(),
            "public_key": public_hex(key),
        }))
        path.chmod(0o600)
        return key

    def test_reads_valid_owner_only_wallet(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "wallet.json"
            expected = self.write_wallet(path)
            actual, address = read_wallet(path)
            self.assertEqual(actual.private_bytes_raw(), expected.private_bytes_raw())
            self.assertEqual(address, public_hex(expected))

    @unittest.skipIf(os.name == "nt", "POSIX permission semantics")
    def test_rejects_group_or_world_readable_wallet(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "wallet.json"
            self.write_wallet(path)
            path.chmod(0o644)
            with self.assertRaisesRegex(ValueError, "permissions 0600"):
                read_wallet(path)

    @unittest.skipIf(os.name == "nt", "POSIX symlink semantics")
    def test_rejects_wallet_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            real = Path(directory) / "real.json"
            link = Path(directory) / "linked.json"
            self.write_wallet(real)
            link.symlink_to(real)
            with self.assertRaisesRegex(ValueError, "non-symlink"):
                read_wallet(link)

    def test_rejects_mismatched_public_key(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "wallet.json"
            self.write_wallet(path)
            data = json.loads(path.read_text())
            data["public_key"] = Ed25519PrivateKey.generate().public_key().public_bytes_raw().hex()
            path.write_text(json.dumps(data))
            path.chmod(0o600)
            with self.assertRaisesRegex(ValueError, "does not match"):
                read_wallet(path)


    def test_new_wallet_encrypts_private_key_and_round_trips(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "biscuits.wallet"
            key = Ed25519PrivateKey.generate()
            passphrase = "correct horse battery staple"
            public = write_new_wallet(path, key, passphrase)
            stored = path.read_text(encoding="utf-8")
            self.assertNotIn(key.private_bytes_raw().hex(), stored)
            self.assertEqual(public, public_hex(key))
            loaded, loaded_public = read_wallet(path, passphrase)
            self.assertEqual(loaded.private_bytes_raw(), key.private_bytes_raw())
            self.assertEqual(loaded_public, public)

    def test_wrong_passphrase_and_tampered_wallet_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "biscuits.wallet"
            passphrase = "correct horse battery staple"
            key = Ed25519PrivateKey.generate()
            write_new_wallet(path, key, passphrase)
            with self.assertRaisesRegex(ValueError, "passphrase is incorrect"):
                read_wallet(path, "incorrect passphrase")
            data = json.loads(path.read_text(encoding="utf-8"))
            ciphertext = data["ciphertext"]
            data["ciphertext"] = ("A" if ciphertext[0] != "A" else "B") + ciphertext[1:]
            path.write_text(json.dumps(data), encoding="utf-8")
            path.chmod(0o600)
            with self.assertRaises(ValueError):
                read_wallet(path, passphrase)

    def test_legacy_wallet_can_be_encrypted_without_changing_keypair(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "legacy-wallet.json"
            key = Ed25519PrivateKey.generate()
            private = key.private_bytes_raw().hex()
            public = public_hex(key)
            path.write_text(json.dumps({
                "private_key": private, "public_key": public
            }), encoding="utf-8")
            path.chmod(0o600)
            migrated_public = encrypt_legacy_wallet(
                path, "correct horse battery staple"
            )
            self.assertEqual(migrated_public, public)
            stored = path.read_text(encoding="utf-8")
            self.assertNotIn(private, stored)
            loaded, loaded_public = read_wallet(
                path, "correct horse battery staple"
            )
            self.assertEqual(loaded_public, public)
            self.assertEqual(loaded.private_bytes_raw().hex(), private)

    def test_passphrase_rotation_preserves_keypair(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "biscuits.wallet"
            key = Ed25519PrivateKey.generate()
            old_passphrase = "correct horse battery staple"
            new_passphrase = "a different secure passphrase"
            public = write_new_wallet(path, key, old_passphrase)
            change_wallet_passphrase(path, old_passphrase, new_passphrase)
            with self.assertRaises(ValueError):
                read_wallet(path, old_passphrase)
            loaded, loaded_public = read_wallet(path, new_passphrase)
            self.assertEqual(loaded_public, public)
            self.assertEqual(loaded.private_bytes_raw(), key.private_bytes_raw())


if __name__ == "__main__":
    unittest.main()
