"""Duplicate content detection and hashing."""

import hashlib
from typing import Optional, Tuple
from openclipboard.database.models import ClipboardItem
from openclipboard.database.repository import ClipboardRepository


class DuplicateDetector:
    """Computes deterministic hashes and detects existing clipboard entries."""

    @staticmethod
    def compute_text_hash(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    @staticmethod
    def compute_bytes_hash(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    @classmethod
    def check_duplicate(
        cls, repository: ClipboardRepository, content_hash: str
    ) -> Tuple[bool, Optional[ClipboardItem]]:
        existing = repository.get_item_by_hash(content_hash)
        if existing:
            return True, existing
        return False, None
