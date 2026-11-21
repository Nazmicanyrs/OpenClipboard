"""Sensitive data detector using heuristics, pattern matching, and Luhn validation."""

import re
from typing import NamedTuple
from openclipboard.constants import SensitiveType


class SensitiveDetectionResult(NamedTuple):
    is_sensitive: bool
    sensitive_type: SensitiveType
    description: str


def _passes_luhn(card_number_str: str) -> bool:
    """Validate a credit card number using Luhn algorithm."""
    digits = [int(c) for c in card_number_str if c.isdigit()]
    if len(digits) < 13 or len(digits) > 19:
        return False
    checksum = 0
    reverse_digits = digits[::-1]
    for idx, d in enumerate(reverse_digits):
        if idx % 2 == 1:
            doubled = d * 2
            checksum += doubled if doubled < 10 else doubled - 9
        else:
            checksum += d
    return checksum % 10 == 0


class SensitiveDetector:
    """Detects potential credentials, API secrets, private keys, and payment data."""

    PATTERNS = {
        SensitiveType.PRIVATE_KEY: [
            re.compile(r"-----BEGIN\s+[A-Za-z0-9_\s-]*KEY", re.IGNORECASE),
        ],
        SensitiveType.API_KEY: [
            re.compile(r"\b(sk-[a-zA-Z0-9]{20,})\b"),
            re.compile(r"\b(sk_live_[0-9a-zA-Z]{24,})\b"),
            re.compile(r"\b(AKIA[0-9A-Z]{16})\b"),
            re.compile(r"\b(gh[pousr]_[A-Za-z0-9_]{36,})\b"),
            re.compile(r"\b(xox[baprs]-[0-9a-zA-Z-]{10,})\b"),
            re.compile(r"(?i)\b(api[_-]?key|secret[_-]?key|client[_-]?secret)\s*[:=]\s*['\"][A-Za-z0-9\-_]{16,}['\"]"),
        ],
        SensitiveType.ACCESS_TOKEN: [
            re.compile(r"\beyJ[a-zA-Z0-9_-]{10,}\.eyJ[a-zA-Z0-9_-]{10,}\.[a-zA-Z0-9_-]{10,}\b"),
            re.compile(r"(?i)\bbearer\s+[a-zA-Z0-9_\-\.]{20,}\b"),
        ],
        SensitiveType.DB_CONN_STR: [
            re.compile(r"(postgres|postgresql|mysql|mongodb(\+srv)?|redis|mssql)://[a-zA-Z0-9_\-\.\:]+@[a-zA-Z0-9_\-\.]+"),
        ],
        SensitiveType.PASSWORD: [
            re.compile(r"(?i)\b(password|passwd|pwd)\s*[:=]\s*['\"][^'\"]{6,}['\"]"),
            re.compile(r"(?i)\b(db_password|database_password)\s*[:=]\s*['\"][^'\"]+['\"]"),
        ],
        SensitiveType.AUTH_HEADER: [
            re.compile(r"(?i)authorization\s*:\s*(basic|bearer)\s+[a-zA-Z0-9+/=._-]+"),
        ],
    }

    CREDIT_CARD_CANDIDATE = re.compile(r"\b(?:\d[ -]*?){13,19}\b")

    @classmethod
    def detect(cls, text: str) -> SensitiveDetectionResult:
        if not text or not text.strip():
            return SensitiveDetectionResult(False, SensitiveType.NONE, "")

        sample = text.strip()

        for p in cls.PATTERNS[SensitiveType.PRIVATE_KEY]:
            if p.search(sample):
                return SensitiveDetectionResult(True, SensitiveType.PRIVATE_KEY, "Cryptographic Private Key detected")

        for p in cls.PATTERNS[SensitiveType.API_KEY]:
            if p.search(sample):
                return SensitiveDetectionResult(True, SensitiveType.API_KEY, "API Key or Secret Token detected")

        for p in cls.PATTERNS[SensitiveType.ACCESS_TOKEN]:
            if p.search(sample):
                return SensitiveDetectionResult(True, SensitiveType.ACCESS_TOKEN, "Access Token or JWT detected")

        for p in cls.PATTERNS[SensitiveType.DB_CONN_STR]:
            if p.search(sample):
                return SensitiveDetectionResult(True, SensitiveType.DB_CONN_STR, "Database Connection URI with credentials detected")

        for p in cls.PATTERNS[SensitiveType.PASSWORD]:
            if p.search(sample):
                return SensitiveDetectionResult(True, SensitiveType.PASSWORD, "Password string assignment detected")

        for p in cls.PATTERNS[SensitiveType.AUTH_HEADER]:
            if p.search(sample):
                return SensitiveDetectionResult(True, SensitiveType.AUTH_HEADER, "HTTP Authorization header detected")

        for match in cls.CREDIT_CARD_CANDIDATE.finditer(sample):
            candidate_digits = re.sub(r"\D", "", match.group(0))
            if 13 <= len(candidate_digits) <= 19 and _passes_luhn(candidate_digits):
                return SensitiveDetectionResult(True, SensitiveType.CREDIT_CARD, "Payment Card Number detected")

        return SensitiveDetectionResult(False, SensitiveType.NONE, "")
