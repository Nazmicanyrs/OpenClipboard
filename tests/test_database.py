"""Unit tests for SQLite database operations and FTS5 search."""

import pytest
from openclipboard.constants import ContentType
from openclipboard.database.connection import DatabaseManager
from openclipboard.database.models import ClipboardItem, SearchFilter
from openclipboard.database.repository import ClipboardRepository


@pytest.fixture
def repo():
    """Create a temporary in-memory database repository for testing."""
    db_manager = DatabaseManager(":memory:")
    return ClipboardRepository(db_manager)


def test_add_and_get_item(repo):
    item = ClipboardItem(
        content_type=ContentType.PLAIN_TEXT,
        text_content="Hello OpenClipboard test",
        content_hash="hash_12345",
        category_name="General",
    )
    saved = repo.add_item(item)
    assert saved.id == item.id

    retrieved = repo.get_item_by_id(item.id)
    assert retrieved is not None
    assert retrieved.text_content == "Hello OpenClipboard test"
    assert retrieved.content_hash == "hash_12345"


def test_fts5_search(repo):
    item1 = ClipboardItem(
        content_type=ContentType.PLAIN_TEXT,
        text_content="Python programming language is awesome",
        content_hash="h1",
    )
    item2 = ClipboardItem(
        content_type=ContentType.CODE,
        text_content="const express = require('express');",
        content_hash="h2",
    )
    repo.add_item(item1)
    repo.add_item(item2)

    # Search word 'Python'
    res = repo.search_items(SearchFilter(query="Python"))
    assert len(res) == 1
    assert res[0].id == item1.id

    # Search 'express'
    res2 = repo.search_items(SearchFilter(query="express"))
    assert len(res2) == 1
    assert res2[0].id == item2.id


def test_toggle_favorite_and_pinned(repo):
    item = ClipboardItem(
        content_type=ContentType.PLAIN_TEXT,
        text_content="Favorite test",
        content_hash="h_fav",
    )
    repo.add_item(item)

    is_fav = repo.toggle_favorite(item.id)
    assert is_fav is True
    assert repo.get_item_by_id(item.id).is_favorite is True

    is_fav = repo.toggle_favorite(item.id)
    assert is_fav is False
    assert repo.get_item_by_id(item.id).is_favorite is False

    is_pin = repo.toggle_pinned(item.id)
    assert is_pin is True
    assert repo.get_item_by_id(item.id).is_pinned is True


def test_cleanup_max_items(repo):
    # Add 10 items
    for i in range(10):
        repo.add_item(
            ClipboardItem(
                content_type=ContentType.PLAIN_TEXT,
                text_content=f"Item {i}",
                content_hash=f"h_{i}",
            )
        )

    # Keep only 5
    deleted = repo.cleanup_old_items(max_items=5, retention_days=None)
    assert deleted == 5
    remaining = repo.search_items(SearchFilter(limit=100))
    assert len(remaining) == 5


def test_clear_all_preserves_favorites(repo):
    normal = ClipboardItem(
        content_type=ContentType.PLAIN_TEXT,
        text_content="Normal item",
        content_hash="h_norm",
    )
    fav = ClipboardItem(
        content_type=ContentType.PLAIN_TEXT,
        text_content="Favorite item",
        content_hash="h_fav2",
        is_favorite=True,
    )
    repo.add_item(normal)
    repo.add_item(fav)

    repo.clear_all(keep_favorites=True)
    items = repo.search_items(SearchFilter(limit=10))
    assert len(items) == 1
    assert items[0].id == fav.id
