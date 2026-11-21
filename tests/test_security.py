"""Unit tests for security, sensitive heuristics, and encryption."""

import pytest
from openclipboard.constants import SensitiveType
from openclipboard.security.encryption import VaultCrypto
from openclipboard.security.sensitive_detector import SensitiveDetector


def test_private_key_detection():
    sample = "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEA0...\n-----END RSA PRIVATE KEY-----"
    res = SensitiveDetector.detect(sample)
    assert res.is_sensitive is True
    assert res.sensitive_type == SensitiveType.PRIVATE_KEY


def test_api_key_detection():
    # OpenAI key format
    sample_openai = "sk-1234567890abcdefghijklmnopqrstuvwxyzAB"
    res = SensitiveDetector.detect(sample_openai)
    assert res.is_sensitive is True
    assert res.sensitive_type == SensitiveType.API_KEY

    # AWS key format
    sample_aws = "AKIAIOSFODNN7EXAMPLE"
    res2 = SensitiveDetector.detect(sample_aws)
    assert res2.is_sensitive is True
    assert res2.sensitive_type == SensitiveType.API_KEY


def test_jwt_access_token_detection():
    sample_jwt = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4ifQ.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
    res = SensitiveDetector.detect(sample_jwt)
    assert res.is_sensitive is True
    assert res.sensitive_type == SensitiveType.ACCESS_TOKEN


def test_credit_card_luhn_detection():
    # Valid test number (passes Luhn)
    valid_visa = "4532 0150 0000 0007"
    res = SensitiveDetector.detect(valid_visa)
    assert res.is_sensitive is True
    assert res.sensitive_type == SensitiveType.CREDIT_CARD

    # Random invalid digits (fails Luhn)
    invalid_num = "4532 0150 0000 0008"
    res_inv = SensitiveDetector.detect(invalid_num)
    assert res_inv.is_sensitive is False


def test_normal_text_not_sensitive():
    sample = "Hello world! Please check out https://example.com for more info."
    res = SensitiveDetector.detect(sample)
    assert res.is_sensitive is False
    assert res.sensitive_type == SensitiveType.NONE


def test_encryption_and_decryption():
    secret = "SuperSecretPassword123!"
    passphrase = "MasterKey2026$#@"

    encrypted = VaultCrypto.encrypt(secret, passphrase)
    assert encrypted != secret

    decrypted = VaultCrypto.decrypt(encrypted, passphrase)
    assert decrypted == secret


def test_decryption_with_wrong_password_fails():
    secret = "SensitivePayload"
    passphrase = "CorrectPassword"
    wrong_passphrase = "WrongPassword"

    encrypted = VaultCrypto.encrypt(secret, passphrase)
    with pytest.raises(Exception):
        VaultCrypto.decrypt(encrypted, wrong_passphrase)
