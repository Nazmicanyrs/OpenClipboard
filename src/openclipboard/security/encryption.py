"""Encryption and decryption routines using Argon2id and AES-256-GCM."""

import base64
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id


class VaultCrypto:
    """Provides secure encryption and key derivation for sensitive items and backups."""

    SALT_SIZE = 16
    NONCE_SIZE = 12
    KEY_LENGTH = 32

    @classmethod
    def derive_key(cls, passphrase: str, salt: bytes) -> bytes:
        """Derive a 256-bit symmetric encryption key using Argon2id."""
        kdf = Argon2id(
            salt=salt,
            length=cls.KEY_LENGTH,
            iterations=2,
            lanes=4,
            memory_cost=65536,
        )
        return kdf.derive(passphrase.encode("utf-8"))

    @classmethod
    def encrypt(cls, plaintext: str, passphrase: str) -> str:
        """Encrypt plaintext string using Argon2id and AES-256-GCM."""
        salt = os.urandom(cls.SALT_SIZE)
        nonce = os.urandom(cls.NONCE_SIZE)
        key = cls.derive_key(passphrase, salt)

        aesgcm = AESGCM(key)
        ciphertext = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)

        payload = salt + nonce + ciphertext
        return base64.b64encode(payload).decode("ascii")

    @classmethod
    def decrypt(cls, encrypted_b64: str, passphrase: str) -> str:
        """Decrypt base64 payload produced by `encrypt`."""
        payload = base64.b64decode(encrypted_b64.encode("ascii"))
        if len(payload) < cls.SALT_SIZE + cls.NONCE_SIZE + 16:
            raise ValueError("Invalid encrypted payload length")

        salt = payload[:cls.SALT_SIZE]
        nonce = payload[cls.SALT_SIZE:cls.SALT_SIZE + cls.NONCE_SIZE]
        ciphertext = payload[cls.SALT_SIZE + cls.NONCE_SIZE:]

        key = cls.derive_key(passphrase, salt)
        aesgcm = AESGCM(key)
        decrypted_bytes = aesgcm.decrypt(nonce, ciphertext, None)
        return decrypted_bytes.decode("utf-8")
