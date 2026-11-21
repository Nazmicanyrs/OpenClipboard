"""Unit tests for image storage, backups, and exports."""

import io
from pathlib import Path
from PIL import Image
import pytest

from openclipboard.constants import ContentType
from openclipboard.database.connection import DatabaseManager
from openclipboard.database.models import ClipboardItem
from openclipboard.database.repository import ClipboardRepository
from openclipboard.storage.backup_manager import BackupManager
from openclipboard.storage.image_storage import ImageStorageManager


@pytest.fixture
def temp_dirs(tmp_path):
    img_dir = tmp_path / "images"
    backup_dir = tmp_path / "backups"
    return img_dir, backup_dir


def test_image_storage_save_and_thumbnail(temp_dirs):
    img_dir, _ = temp_dirs
    manager = ImageStorageManager(img_dir)

    # Create dummy 100x100 red image in memory
    img = Image.new("RGB", (100, 100), color="red")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    raw_bytes = buf.getvalue()

    filename, width, height, size = manager.save_image_bytes(
        item_id="test_item_1", image_bytes=raw_bytes, original_format="PNG"
    )

    assert width == 100
    assert height == 100
    assert size > 0

    saved_path = manager.get_image_path(filename)
    assert saved_path is not None
    assert saved_path.exists()

    thumb_path = manager.get_thumbnail_path("test_item_1")
    assert thumb_path is not None
    assert thumb_path.exists()

    # Test delete
    assert manager.delete_image(filename) is True
    assert not saved_path.exists()
    assert not thumb_path.exists()


def test_path_traversal_prevention(temp_dirs):
    img_dir, _ = temp_dirs
    manager = ImageStorageManager(img_dir)

    with pytest.raises(ValueError, match="Path traversal"):
        manager._resolve_safe_path("../outside.png")


def test_json_export_and_import(tmp_path, temp_dirs):
    img_dir, backup_dir = temp_dirs
    db_manager = DatabaseManager(":memory:")
    repo = ClipboardRepository(db_manager)
    backup_mgr = BackupManager(repo, img_dir, backup_dir)

    item1 = ClipboardItem(
        content_type=ContentType.PLAIN_TEXT,
        text_content="Export test item 1",
        content_hash="hash_exp1",
    )
    repo.add_item(item1)

    export_file = tmp_path / "export.json"
    exported_count = backup_mgr.export_to_json(export_file)
    assert exported_count == 1
    assert export_file.exists()

    # Create fresh repo and import
    repo2 = ClipboardRepository(DatabaseManager(":memory:"))
    backup_mgr2 = BackupManager(repo2, img_dir, backup_dir)

    imported_count = backup_mgr2.import_from_json(export_file)
    assert imported_count == 1
    imported_item = repo2.get_item_by_hash("hash_exp1")
    assert imported_item is not None
    assert imported_item.text_content == "Export test item 1"
