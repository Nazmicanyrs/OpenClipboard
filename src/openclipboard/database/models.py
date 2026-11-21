"""Data models and schemas for OpenClipboard."""

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from openclipboard.constants import ContentType, SensitiveType


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO 8601 format."""
    return datetime.now(timezone.utc).isoformat()


class ClipboardItem(BaseModel):
    """Represents a clipboard record."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    content_type: ContentType = ContentType.PLAIN_TEXT
    text_content: Optional[str] = None
    html_content: Optional[str] = None
    image_path: Optional[str] = None
    content_hash: str
    category_id: Optional[int] = None
    category_name: str = "General"
    created_at: str = Field(default_factory=utc_now_iso)
    last_used_at: str = Field(default_factory=utc_now_iso)
    usage_count: int = 1
    is_favorite: bool = False
    is_pinned: bool = False
    is_sensitive: bool = False
    sensitive_type: SensitiveType = SensitiveType.NONE
    source_app: Optional[str] = None
    byte_size: int = 0
    extra_metadata: Dict[str, Any] = Field(default_factory=dict)
    deleted_at: Optional[str] = None
    is_encrypted: bool = False
    encrypted_payload: Optional[str] = None
    vault_id: Optional[str] = None
    tags: List[str] = Field(default_factory=list)


class CategoryModel(BaseModel):
    """Represents a category in OpenClipboard."""
    id: Optional[int] = None
    name: str
    color: str = "#4A90E2"
    icon: Optional[str] = None
    created_at: str = Field(default_factory=utc_now_iso)


class TagModel(BaseModel):
    """Represents a tag."""
    id: Optional[int] = None
    name: str


class SnippetTemplate(BaseModel):
    """Represents a dynamic reusable snippet template."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    content: str
    category: str = "General"
    created_at: str = Field(default_factory=utc_now_iso)
    usage_count: int = 0


class VaultModel(BaseModel):
    """Represents a named encrypted vault with its own master passphrase verifier."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    created_at: str = Field(default_factory=utc_now_iso)


class SearchFilter(BaseModel):
    """Filter parameters for querying clipboard history."""
    query: Optional[str] = None
    content_type: Optional[ContentType] = None
    category_name: Optional[str] = None
    tag_name: Optional[str] = None
    is_favorite: Optional[bool] = None
    is_sensitive: Optional[bool] = None
    only_trash: bool = False
    only_vault: bool = False
    vault_id: Optional[str] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    limit: int = 100
    offset: int = 0
