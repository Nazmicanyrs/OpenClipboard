"""Tests for newly added features: Trash/Undo, Tags, Vault, Transforms, Colors, File Lists, Migrations, i18n."""

from datetime import datetime, timedelta, timezone
import hashlib
import pytest
from PySide6.QtWidgets import QApplication

from openclipboard.config import AppSettings
from openclipboard.constants import ContentType
from openclipboard.core.clipboard_monitor import ClipboardMonitor
from openclipboard.core.text_transforms import TextTransforms, extract_color_hex
from openclipboard.database.connection import CURRENT_SCHEMA_VERSION, DatabaseManager
from openclipboard.database.models import ClipboardItem, SearchFilter
from openclipboard.database.repository import ClipboardRepository
from openclipboard.security.encryption import VaultCrypto
from openclipboard.services.i18n import tr
from openclipboard.storage.image_storage import ImageStorageManager
from openclipboard.ui.main_window import classify_date_bucket


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if not app:
        app = QApplication([])
    return app


@pytest.fixture
def repo():
    db = DatabaseManager(":memory:")
    return ClipboardRepository(db)


def test_schema_version_recorded():
    db = DatabaseManager(":memory:")
    assert db.get_schema_version() == CURRENT_SCHEMA_VERSION


def test_legacy_v1_database_migration(tmp_path):
    """Ensure an existing v1 database without deleted_at/is_encrypted upgrades cleanly."""
    import sqlite3

    legacy_db = tmp_path / "legacy_v1.db"
    conn = sqlite3.connect(legacy_db)
    conn.executescript("""
        CREATE TABLE clipboard_items (
            id TEXT PRIMARY KEY,
            content_type TEXT NOT NULL,
            text_content TEXT,
            html_content TEXT,
            image_path TEXT,
            content_hash TEXT NOT NULL,
            category_id INTEGER,
            category_name TEXT NOT NULL DEFAULT 'General',
            created_at TEXT NOT NULL,
            last_used_at TEXT NOT NULL,
            usage_count INTEGER NOT NULL DEFAULT 1,
            is_favorite INTEGER NOT NULL DEFAULT 0,
            is_pinned INTEGER NOT NULL DEFAULT 0,
            is_sensitive INTEGER NOT NULL DEFAULT 0,
            sensitive_type TEXT NOT NULL DEFAULT 'none',
            source_app TEXT,
            byte_size INTEGER NOT NULL DEFAULT 0,
            extra_metadata TEXT
        );
        INSERT INTO clipboard_items (id, content_type, text_content, content_hash, created_at, last_used_at)
        VALUES ('old-1', 'text', 'Legacy entry', 'hash-old-1', '2026-01-01T00:00:00', '2026-01-01T00:00:00');
    """)
    conn.commit()
    conn.close()

    # Upgrading legacy DB must succeed without OperationalError
    db = DatabaseManager(legacy_db)
    assert db.get_schema_version() == CURRENT_SCHEMA_VERSION
    repo = ClipboardRepository(db)
    old_item = repo.get_item_by_id("old-1")
    assert old_item is not None
    assert old_item.text_content == "Legacy entry"
    assert old_item.deleted_at is None
    assert old_item.is_encrypted is False


def test_soft_delete_restore_and_empty_trash(repo):
    item = ClipboardItem(
        content_type=ContentType.PLAIN_TEXT,
        text_content="Temporary draft",
        content_hash="h_trash_1",
    )
    repo.add_item(item)

    assert repo.soft_delete_item(item.id) is True
    # Excluded from active search
    assert len(repo.search_items(SearchFilter())) == 0
    # Visible in Trash
    trash_items = repo.search_items(SearchFilter(only_trash=True))
    assert len(trash_items) == 1
    assert trash_items[0].id == item.id

    # Restore
    assert repo.restore_item(item.id) is True
    assert len(repo.search_items(SearchFilter())) == 1
    assert len(repo.search_items(SearchFilter(only_trash=True))) == 0

    # Soft delete again and empty trash
    repo.soft_delete_item(item.id)
    repo.empty_trash()
    assert repo.get_item_by_id(item.id) is None


def test_tags_crud_and_filtering(repo):
    item = ClipboardItem(
        content_type=ContentType.CODE,
        text_content="print('hello')",
        content_hash="h_tag_1",
    )
    repo.add_item(item)
    assert repo.add_tag_to_item(item.id, "python") is True
    assert repo.add_tag_to_item(item.id, "snippet") is True

    fetched = repo.get_item_by_id(item.id)
    assert set(fetched.tags) == {"python", "snippet"}

    filtered = repo.search_items(SearchFilter(tag_name="python"))
    assert len(filtered) == 1
    assert filtered[0].id == item.id

    assert repo.remove_tag_from_item(item.id, "snippet") is True
    fetched2 = repo.get_item_by_id(item.id)
    assert fetched2.tags == ["python"]


def test_vault_encrypted_item_excluded_from_fts(repo):
    secret = "SuperSecretVaultToken_999"
    passphrase = "VaultMasterPassword!"
    encrypted = VaultCrypto.encrypt(secret, passphrase)

    vault_item = ClipboardItem(
        content_type=ContentType.PLAIN_TEXT,
        text_content=None,
        content_hash=hashlib.sha256(encrypted.encode()).hexdigest(),
        is_sensitive=True,
        is_encrypted=True,
        encrypted_payload=encrypted,
        extra_metadata={"vault_title": "Prod API"},
    )
    repo.add_item(vault_item)

    # Not visible in regular history or FTS search
    assert len(repo.search_items(SearchFilter())) == 0
    assert len(repo.search_items(SearchFilter(query="SuperSecretVaultToken"))) == 0

    # Visible in vault query and decryptable
    vault_items = repo.search_items(SearchFilter(only_vault=True))
    assert len(vault_items) == 1
    assert VaultCrypto.decrypt(vault_items[0].encrypted_payload, passphrase) == secret


def test_text_transforms():
    assert TextTransforms.to_upper("abc") == "ABC"
    assert TextTransforms.to_lower("ABC") == "abc"
    assert TextTransforms.to_title("hello world") == "Hello World"
    assert TextTransforms.trim_whitespace("  a  \n  b  ") == "a\nb"
    assert '"a": 1' in TextTransforms.pretty_json('{"a":1}')
    assert TextTransforms.minify_json('{\n  "a": 1\n}') == '{"a":1}'
    encoded = TextTransforms.base64_encode("OpenClipboard")
    assert TextTransforms.base64_decode(encoded) == "OpenClipboard"
    url_enc = TextTransforms.url_encode("hello world&x=1")
    assert TextTransforms.url_decode(url_enc) == "hello world&x=1"


def test_color_hex_extraction():
    assert extract_color_hex("#7c3aed") == "#7C3AED"
    assert extract_color_hex("#fff") == "#FFFFFF"
    assert extract_color_hex("rgb(124, 58, 237)") == "#7C3AED"
    assert extract_color_hex("rgba(0, 0, 0, 0.5)") == "#000000"
    assert extract_color_hex("not a color") is None
    assert extract_color_hex("rgb(999, 0, 0)") is None


def test_file_list_capture(tmp_path, qapp):
    db = DatabaseManager(":memory:")
    repo = ClipboardRepository(db)
    img_storage = ImageStorageManager(tmp_path / "images")
    settings = AppSettings(data_dir=str(tmp_path))
    monitor = ClipboardMonitor(repo, img_storage, settings)

    monitor._handle_files_payload(["C:\\docs\\a.pdf", "C:\\docs\\b.docx"], "explorer.exe")
    items = repo.search_items(SearchFilter())
    assert len(items) == 1
    assert items[0].content_type == ContentType.FILE_LIST
    assert items[0].extra_metadata["file_count"] == 2


def test_i18n_and_date_bucketing():
    assert tr("today", "en") == "Today"
    assert tr("today", "tr") == "Bugün"

    now = datetime.now(timezone.utc)
    assert classify_date_bucket(now.isoformat(), "en") == "Today"
    assert classify_date_bucket((now - timedelta(days=1)).isoformat(), "en") == "Yesterday"
    assert classify_date_bucket((now - timedelta(days=3)).isoformat(), "en") == "This Week"
    assert classify_date_bucket((now - timedelta(days=20)).isoformat(), "en") == "Older"
