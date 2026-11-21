"""Unit tests for clipboard monitoring logic and duplicate handling."""

import pytest
from PySide6.QtWidgets import QApplication

from openclipboard.config import AppSettings
from openclipboard.core.clipboard_monitor import ClipboardMonitor
from openclipboard.database.connection import DatabaseManager
from openclipboard.database.models import SearchFilter
from openclipboard.database.repository import ClipboardRepository
from openclipboard.storage.image_storage import ImageStorageManager


@pytest.fixture(scope="session")
def qapp():
    """Ensure QApplication instance exists for Qt signals."""
    app = QApplication.instance()
    if not app:
        app = QApplication([])
    return app


@pytest.fixture
def monitor_context(tmp_path, qapp):
    db_manager = DatabaseManager(":memory:")
    repo = ClipboardRepository(db_manager)
    img_storage = ImageStorageManager(tmp_path / "images")
    settings = AppSettings(data_dir=str(tmp_path))
    monitor = ClipboardMonitor(repo, img_storage, settings)
    return repo, img_storage, settings, monitor


def test_monitor_text_deduplication(monitor_context):
    repo, img_storage, settings, monitor = monitor_context

    text = "Repeated clipboard text sample"
    # First handle
    monitor._handle_text_payload(text, None, "test_app")
    items = repo.search_items(SearchFilter(limit=10))
    assert len(items) == 1
    assert items[0].usage_count == 1

    # Second handle (reset last processed hash so it simulates separate copy event)
    monitor._last_processed_hash = None
    monitor._handle_text_payload(text, None, "test_app")
    items_after = repo.search_items(SearchFilter(limit=10))
    assert len(items_after) == 1
    assert items_after[0].usage_count == 2


def test_monitor_blocks_sensitive_data(monitor_context):
    repo, img_storage, settings, monitor = monitor_context
    settings.block_sensitive_data = True

    sensitive_text = "sk-1234567890abcdefghijklmnopqrstuvwxyzAB"

    blocked_events = []
    monitor.sensitive_data_blocked.connect(lambda t, d: blocked_events.append((t, d)))

    monitor._handle_text_payload(sensitive_text, None, "test_app")
    assert len(blocked_events) == 1

    # Verify not saved in database
    items = repo.search_items(SearchFilter(limit=10))
    assert len(items) == 0
