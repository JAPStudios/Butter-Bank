"""Generate and migrate encrypted Ed25519 validator keys."""
import argparse
import os
import tempfile
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from wallet import (
    _prompt_new_passphrase,
    public_hex,
    read_wallet,
    write_new_wallet,
)


def generate_keypair(path, passphrase=None):
    """Create an encrypted validator wallet without overwriting an existing file."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    private_key = Ed25519PrivateKey.generate()
    if passphrase is None:
        passphrase = _prompt_new_passphrase()
    public_key = write_new_wallet(target, private_key, passphrase)
    return public_key


def migrate_legacy_key(path, passphrase):
    """Encrypt an existing raw-hex validator seed in place, preserving its keypair."""
    target = Path(path)
    if target.is_symlink() or not target.is_file():
        raise ValueError("validator key must be a regular non-symlink file")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(target, flags)
    try:
        metadata = os.fstat(descriptor)
        if not os.path.isfile(target) or (os.name != "nt" and metadata.st_mode & 0o077):
            raise ValueError("validator key must be a regular file with permissions 0600")
        with os.fdopen(descriptor, "r", encoding="ascii") as stream:
            descriptor = None
            seed_text = stream.read().strip()
    finally:
        if descriptor is not None:
            os.close(descriptor)
    try:
        seed = bytes.fromhex(seed_text)
    except ValueError:
        raise ValueError("legacy validator key must be a 32-byte hex seed")
    if len(seed) != 32:
        raise ValueError("legacy validator key must be a 32-byte hex seed")
    key = Ed25519PrivateKey.from_private_bytes(seed)
    # Write to a sibling temporary file, then atomically replace the legacy file.
    fd, temporary = tempfile.mkstemp(prefix=target.name + ".", suffix=".tmp", dir=target.parent)
    os.close(fd)
    os.unlink(temporary)
    try:
        write_new_wallet(temporary, key, passphrase)
        current = target.stat()
        if (current.st_dev, current.st_ino) != (metadata.st_dev, metadata.st_ino):
            raise RuntimeError("validator key changed during migration; refusing replacement")
        os.replace(temporary, target)
        if os.name == "posix":
            directory_fd = os.open(target.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise
    return public_hex(key)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", help="new encrypted validator wallet")
    parser.add_argument("--encrypt-existing", help="migrate an existing raw-hex validator key in place")
    args = parser.parse_args()
    if bool(args.output) == bool(args.encrypt_existing):
        parser.error("supply exactly one of --output or --encrypt-existing")
    passphrase = _prompt_new_passphrase()
    if args.output:
        public_key = generate_keypair(args.output, passphrase)
        print("Validator public key:", public_key)
        print("Encrypted validator wallet saved:", args.output)
    else:
        public_key = migrate_legacy_key(args.encrypt_existing, passphrase)
        print("Validator public key preserved:", public_key)
        print("Encrypted validator wallet saved:", args.encrypt_existing)


if __name__ == "__main__":
    main()
