"""Repository layer for database operations in OpenClipboard."""

import json
import logging
import sqlite3
from typing import Any, Dict, List, Optional

from openclipboard.constants import ContentType, SensitiveType
from openclipboard.database.connection import DatabaseManager
from openclipboard.database.models import (
    CategoryModel,
    ClipboardItem,
    SearchFilter,
    SnippetTemplate,
    TagModel,
    VaultModel,
)
from openclipboard.security.encryption import VaultCrypto

logger = logging.getLogger(__name__)
VAULT_VERIFIER_TOKEN = "OPENCLIPBOARD_VAULT_OK_V1"


def _row_to_item(row: sqlite3.Row, tags: Optional[List[str]] = None) -> ClipboardItem:
    """Convert sqlite3.Row to ClipboardItem model."""
    extra_metadata = {}
    if row["extra_metadata"]:
        try:
            extra_metadata = json.loads(row["extra_metadata"])
        except Exception:
            extra_metadata = {}

    keys = row.keys()
    return ClipboardItem(
        id=row["id"],
        content_type=ContentType(row["content_type"]),
        text_content=row["text_content"],
        html_content=row["html_content"],
        image_path=row["image_path"],
        content_hash=row["content_hash"],
        category_id=row["category_id"],
        category_name=row["category_name"],
        created_at=row["created_at"],
        last_used_at=row["last_used_at"],
        usage_count=row["usage_count"],
        is_favorite=bool(row["is_favorite"]),
        is_pinned=bool(row["is_pinned"]),
        is_sensitive=bool(row["is_sensitive"]),
        sensitive_type=SensitiveType(row["sensitive_type"]),
        source_app=row["source_app"],
        byte_size=row["byte_size"],
        extra_metadata=extra_metadata,
        deleted_at=row["deleted_at"] if "deleted_at" in keys else None,
        is_encrypted=bool(row["is_encrypted"]) if "is_encrypted" in keys else False,
        encrypted_payload=row["encrypted_payload"] if "encrypted_payload" in keys else None,
        vault_id=row["vault_id"] if "vault_id" in keys else None,
        tags=tags or [],
    )


class ClipboardRepository:
    """Provides high-performance data access for clipboard items, tags, trash, and vault."""

    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager

    def add_item(self, item: ClipboardItem) -> ClipboardItem:
        """Insert a new clipboard item into SQLite."""
        sql = """
        INSERT INTO clipboard_items (
            id, content_type, text_content, html_content, image_path,
            content_hash, category_id, category_name, created_at,
            last_used_at, usage_count, is_favorite, is_pinned,
            is_sensitive, sensitive_type, source_app, byte_size, extra_metadata,
            deleted_at, is_encrypted, encrypted_payload, vault_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        params = (
            item.id,
            item.content_type.value,
            item.text_content,
            item.html_content,
            item.image_path,
            item.content_hash,
            item.category_id,
            item.category_name,
            item.created_at,
            item.last_used_at,
            item.usage_count,
            int(item.is_favorite),
            int(item.is_pinned),
            int(item.is_sensitive),
            item.sensitive_type.value,
            item.source_app,
            item.byte_size,
            json.dumps(item.extra_metadata or {}),
            item.deleted_at,
            int(item.is_encrypted),
            item.encrypted_payload,
            item.vault_id,
        )
        with self.db_manager.get_connection() as conn:
            conn.execute(sql, params)
            conn.commit()
        for tag in item.tags:
            self.add_tag_to_item(item.id, tag)
        return item

    def get_item_by_id(self, item_id: str) -> Optional[ClipboardItem]:
        """Retrieve a clipboard item by UUID (including tags)."""
        with self.db_manager.get_connection() as conn:
            cursor = conn.execute("SELECT * FROM clipboard_items WHERE id = ?", (item_id,))
            row = cursor.fetchone()
            if row:
                tags = self._fetch_tags_for_item(conn, item_id)
                return _row_to_item(row, tags)
        return None

    def get_item_by_hash(self, content_hash: str) -> Optional[ClipboardItem]:
        """Find an active (non-deleted, non-encrypted) item with identical content hash."""
        with self.db_manager.get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT * FROM clipboard_items
                WHERE content_hash = ? AND deleted_at IS NULL AND is_encrypted = 0
                ORDER BY last_used_at DESC LIMIT 1
                """,
                (content_hash,),
            )
            row = cursor.fetchone()
            if row:
                tags = self._fetch_tags_for_item(conn, row["id"])
                return _row_to_item(row, tags)
        return None

    def increment_usage(self, item_id: str) -> None:
        """Update last_used_at and increment usage_count for an item."""
        with self.db_manager.get_connection() as conn:
            conn.execute(
                """
                UPDATE clipboard_items
                SET usage_count = usage_count + 1,
                    last_used_at = datetime('now')
                WHERE id = ?
                """,
                (item_id,),
            )
            conn.commit()

    def update_item(self, item: ClipboardItem) -> bool:
        """Update fields of an existing clipboard item."""
        sql = """
        UPDATE clipboard_items SET
            content_type = ?,
            text_content = ?,
            html_content = ?,
            image_path = ?,
            category_name = ?,
            last_used_at = ?,
            usage_count = ?,
            is_favorite = ?,
            is_pinned = ?,
            is_sensitive = ?,
            sensitive_type = ?,
            byte_size = ?,
            extra_metadata = ?
        WHERE id = ?
        """
        params = (
            item.content_type.value,
            item.text_content,
            item.html_content,
            item.image_path,
            item.category_name,
            item.last_used_at,
            item.usage_count,
            int(item.is_favorite),
            int(item.is_pinned),
            int(item.is_sensitive),
            item.sensitive_type.value,
            item.byte_size,
            json.dumps(item.extra_metadata or {}),
            item.id,
        )
        with self.db_manager.get_connection() as conn:
            cursor = conn.execute(sql, params)
            conn.commit()
            return cursor.rowcount > 0

    def update_text_content(self, item_id: str, new_text: str) -> bool:
        """Update text content and byte size directly."""
        byte_size = len(new_text.encode("utf-8"))
        with self.db_manager.get_connection() as conn:
            cursor = conn.execute(
                """
                UPDATE clipboard_items
                SET text_content = ?, byte_size = ?, last_used_at = datetime('now')
                WHERE id = ?
                """,
                (new_text, byte_size, item_id),
            )
            conn.commit()
            return cursor.rowcount > 0

    def toggle_favorite(self, item_id: str) -> bool:
        """Toggle favorite status of an item."""
        with self.db_manager.get_connection() as conn:
            conn.execute(
                "UPDATE clipboard_items SET is_favorite = ((is_favorite | 1) - (is_favorite & 1)) WHERE id = ?",
                (item_id,),
            )
            conn.commit()
            cursor = conn.execute("SELECT is_favorite FROM clipboard_items WHERE id = ?", (item_id,))
            row = cursor.fetchone()
            return bool(row["is_favorite"]) if row else False

    def toggle_pinned(self, item_id: str) -> bool:
        """Toggle pinned status of an item."""
        with self.db_manager.get_connection() as conn:
            conn.execute(
                "UPDATE clipboard_items SET is_pinned = ((is_pinned | 1) - (is_pinned & 1)) WHERE id = ?",
                (item_id,),
            )
            conn.commit()
            cursor = conn.execute("SELECT is_pinned FROM clipboard_items WHERE id = ?", (item_id,))
            row = cursor.fetchone()
            return bool(row["is_pinned"]) if row else False

    def soft_delete_item(self, item_id: str) -> bool:
        """Move item to Trash (soft delete)."""
        with self.db_manager.get_connection() as conn:
            cursor = conn.execute(
                "UPDATE clipboard_items SET deleted_at = datetime('now') WHERE id = ? AND deleted_at IS NULL",
                (item_id,),
            )
            conn.commit()
            return cursor.rowcount > 0

    def restore_item(self, item_id: str) -> bool:
        """Restore a soft-deleted item from Trash."""
        with self.db_manager.get_connection() as conn:
            cursor = conn.execute(
                "UPDATE clipboard_items SET deleted_at = NULL WHERE id = ? AND deleted_at IS NOT NULL",
                (item_id,),
            )
            conn.commit()
            return cursor.rowcount > 0

    def empty_trash(self) -> List[str]:
        """Permanently remove all items in Trash and return their image paths if any."""
        with self.db_manager.get_connection() as conn:
            rows = conn.execute(
                "SELECT image_path FROM clipboard_items WHERE deleted_at IS NOT NULL AND image_path IS NOT NULL"
            ).fetchall()
            image_paths = [r["image_path"] for r in rows]
            conn.execute("DELETE FROM clipboard_items WHERE deleted_at IS NOT NULL")
            conn.commit()
            return image_paths

    def delete_item(self, item_id: str) -> bool:
        """Permanently delete an item from database."""
        with self.db_manager.get_connection() as conn:
            cursor = conn.execute("DELETE FROM clipboard_items WHERE id = ?", (item_id,))
            conn.commit()
            return cursor.rowcount > 0

    def clear_all(self, keep_favorites: bool = True) -> int:
        """Clear non-vault clipboard items, optionally preserving favorites and pins."""
        with self.db_manager.get_connection() as conn:
            if keep_favorites:
                cursor = conn.execute(
                    "DELETE FROM clipboard_items WHERE is_favorite = 0 AND is_pinned = 0 AND is_encrypted = 0"
                )
            else:
                cursor = conn.execute("DELETE FROM clipboard_items WHERE is_encrypted = 0")
            conn.commit()
            return cursor.rowcount

    def search_items(self, filters: SearchFilter) -> List[ClipboardItem]:
        """Perform search with FTS5 or SQL filtering."""
        params: List[Any] = []
        where_clauses: List[str] = []

        if filters.only_trash:
            where_clauses.append("c.deleted_at IS NOT NULL")
        else:
            where_clauses.append("c.deleted_at IS NULL")

        if filters.only_vault:
            where_clauses.append("c.is_encrypted = 1")
            if filters.vault_id:
                where_clauses.append("c.vault_id = ?")
                params.append(filters.vault_id)
        else:
            where_clauses.append("c.is_encrypted = 0")

        query_str = (filters.query or "").strip()

        if query_str and not filters.only_vault:
            safe_query = "".join(c if c.isalnum() or c.isspace() else " " for c in query_str).strip()
            if safe_query:
                fts_tokens = [f'"{token}"*' for token in safe_query.split()]
                fts_expr = " AND ".join(fts_tokens)
                where_clauses.append("c.id IN (SELECT id FROM clipboard_fts WHERE clipboard_fts MATCH ?)")
                params.append(fts_expr)
            else:
                where_clauses.append("c.text_content LIKE ?")
                params.append(f"%{query_str}%")

        if filters.content_type:
            where_clauses.append("c.content_type = ?")
            params.append(filters.content_type.value)

        if filters.category_name and filters.category_name != "All History":
            where_clauses.append("c.category_name = ?")
            params.append(filters.category_name)

        if filters.tag_name:
            where_clauses.append(
                """
                c.id IN (
                    SELECT cit.clipboard_item_id
                    FROM clipboard_item_tags cit
                    JOIN tags t ON t.id = cit.tag_id
                    WHERE LOWER(t.name) = LOWER(?)
                )
                """
            )
            params.append(filters.tag_name)

        if filters.is_favorite is not None:
            where_clauses.append("c.is_favorite = ?")
            params.append(1 if filters.is_favorite else 0)

        if filters.is_sensitive is not None:
            where_clauses.append("c.is_sensitive = ?")
            params.append(1 if filters.is_sensitive else 0)

        if filters.date_from:
            where_clauses.append("c.created_at >= ?")
            params.append(filters.date_from)

        if filters.date_to:
            where_clauses.append("c.created_at <= ?")
            params.append(filters.date_to)

        where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
        sql = f"""
        SELECT c.* FROM clipboard_items c
        {where_sql}
        ORDER BY c.is_pinned DESC, c.last_used_at DESC
        LIMIT ? OFFSET ?
        """
        params.extend([filters.limit, filters.offset])

        with self.db_manager.get_connection() as conn:
            cursor = conn.execute(sql, params)
            rows = cursor.fetchall()
            if not rows:
                return []
            tags_map = self._fetch_tags_bulk(conn, [r["id"] for r in rows])
            return [_row_to_item(r, tags_map.get(r["id"], [])) for r in rows]

    # --- Tag Operations ---

    def _fetch_tags_for_item(self, conn: sqlite3.Connection, item_id: str) -> List[str]:
        rows = conn.execute(
            """
            SELECT t.name FROM tags t
            JOIN clipboard_item_tags cit ON t.id = cit.tag_id
            WHERE cit.clipboard_item_id = ?
            ORDER BY t.name ASC
            """,
            (item_id,),
        ).fetchall()
        return [r["name"] for r in rows]

    def _fetch_tags_bulk(self, conn: sqlite3.Connection, item_ids: List[str]) -> Dict[str, List[str]]:
        if not item_ids:
            return {}
        placeholders = ",".join("?" for _ in item_ids)
        rows = conn.execute(
            f"""
            SELECT cit.clipboard_item_id, t.name
            FROM clipboard_item_tags cit
            JOIN tags t ON t.id = cit.tag_id
            WHERE cit.clipboard_item_id IN ({placeholders})
            ORDER BY t.name ASC
            """,
            item_ids,
        ).fetchall()
        result: Dict[str, List[str]] = {}
        for r in rows:
            result.setdefault(r["clipboard_item_id"], []).append(r["name"])
        return result

    def add_tag_to_item(self, item_id: str, tag_name: str) -> bool:
        clean = tag_name.strip()
        if not clean:
            return False
        with self.db_manager.get_connection() as conn:
            conn.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (clean,))
            tag_row = conn.execute("SELECT id FROM tags WHERE name = ?", (clean,)).fetchone()
            if not tag_row:
                return False
            conn.execute(
                "INSERT OR IGNORE INTO clipboard_item_tags (clipboard_item_id, tag_id) VALUES (?, ?)",
                (item_id, tag_row["id"]),
            )
            conn.commit()
            return True

    def remove_tag_from_item(self, item_id: str, tag_name: str) -> bool:
        with self.db_manager.get_connection() as conn:
            cursor = conn.execute(
                """
                DELETE FROM clipboard_item_tags
                WHERE clipboard_item_id = ?
                  AND tag_id IN (SELECT id FROM tags WHERE name = ?)
                """,
                (item_id, tag_name.strip()),
            )
            conn.commit()
            return cursor.rowcount > 0

    def get_all_tags(self) -> List[TagModel]:
        with self.db_manager.get_connection() as conn:
            rows = conn.execute("SELECT id, name FROM tags ORDER BY name ASC").fetchall()
            return [TagModel(id=r["id"], name=r["name"]) for r in rows]

    # --- Counts & Categories ---

    def get_counts(self) -> Dict[str, int]:
        """Get aggregate counts for active non-vault items."""
        with self.db_manager.get_connection() as conn:
            cursor = conn.execute("""
                SELECT 
                    COUNT(*) as total,
                    SUM(CASE WHEN is_favorite = 1 THEN 1 ELSE 0 END) as favorites,
                    SUM(CASE WHEN content_type = 'image' THEN 1 ELSE 0 END) as images,
                    SUM(CASE WHEN content_type = 'code' THEN 1 ELSE 0 END) as code,
                    SUM(CASE WHEN content_type = 'url' THEN 1 ELSE 0 END) as urls,
                    SUM(CASE WHEN content_type = 'command' THEN 1 ELSE 0 END) as commands
                FROM clipboard_items
                WHERE deleted_at IS NULL AND is_encrypted = 0
            """)
            row = cursor.fetchone()
            trash_row = conn.execute(
                "SELECT COUNT(*) as c FROM clipboard_items WHERE deleted_at IS NOT NULL"
            ).fetchone()
            vault_row = conn.execute(
                "SELECT COUNT(*) as c FROM clipboard_items WHERE is_encrypted = 1 AND deleted_at IS NULL"
            ).fetchone()
            return {
                "total": row["total"] or 0,
                "favorites": row["favorites"] or 0,
                "images": row["images"] or 0,
                "code": row["code"] or 0,
                "urls": row["urls"] or 0,
                "commands": row["commands"] or 0,
                "trash": trash_row["c"] or 0,
                "vault": vault_row["c"] or 0,
            }

    def get_categories(self) -> List[CategoryModel]:
        with self.db_manager.get_connection() as conn:
            cursor = conn.execute("SELECT * FROM categories ORDER BY name ASC")
            return [
                CategoryModel(
                    id=row["id"],
                    name=row["name"],
                    color=row["color"],
                    icon=row["icon"],
                    created_at=row["created_at"],
                )
                for row in cursor.fetchall()
            ]

    def add_category(self, name: str, color: str = "#3B82F6") -> CategoryModel:
        with self.db_manager.get_connection() as conn:
            cursor = conn.execute(
                "INSERT INTO categories (name, color, created_at) VALUES (?, ?, datetime('now'))",
                (name, color),
            )
            conn.commit()
            return CategoryModel(id=cursor.lastrowid, name=name, color=color)

    def get_excluded_apps(self) -> List[str]:
        with self.db_manager.get_connection() as conn:
            cursor = conn.execute("SELECT application_name FROM excluded_applications")
            return [row["application_name"] for row in cursor.fetchall()]

    def add_excluded_app(self, app_name: str) -> None:
        with self.db_manager.get_connection() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO excluded_applications (application_name) VALUES (?)",
                (app_name,),
            )
            conn.commit()

    def remove_excluded_app(self, app_name: str) -> None:
        with self.db_manager.get_connection() as conn:
            conn.execute("DELETE FROM excluded_applications WHERE application_name = ?", (app_name,))
            conn.commit()

    def cleanup_old_items(self, max_items: int = 5000, retention_days: Optional[int] = 30) -> int:
        """Prune old items, expired trash items (30 days), and enforce max_items limit."""
        deleted_count = 0
        with self.db_manager.get_connection() as conn:
            # Purge trash older than 30 days
            cursor = conn.execute(
                "DELETE FROM clipboard_items WHERE deleted_at IS NOT NULL AND deleted_at < datetime('now', '-30 days')"
            )
            deleted_count += cursor.rowcount

            if retention_days is not None and retention_days > 0:
                cursor = conn.execute(
                    """
                    DELETE FROM clipboard_items
                    WHERE is_favorite = 0 AND is_pinned = 0 AND is_encrypted = 0 AND deleted_at IS NULL
                      AND created_at < datetime('now', ? || ' days')
                    """,
                    (f"-{retention_days}",),
                )
                deleted_count += cursor.rowcount

            if max_items > 0:
                cursor = conn.execute(
                    """
                    DELETE FROM clipboard_items
                    WHERE id IN (
                        SELECT id FROM clipboard_items
                        WHERE is_favorite = 0 AND is_pinned = 0 AND is_encrypted = 0 AND deleted_at IS NULL
                        ORDER BY last_used_at DESC
                        LIMIT -1 OFFSET ?
                    )
                    """,
                    (max_items,),
                )
                deleted_count += cursor.rowcount

            conn.commit()
        return deleted_count

    # --- Dynamic Snippet Templates ---

    def get_templates(self, query: Optional[str] = None) -> List[SnippetTemplate]:
        """Fetch all dynamic snippet templates, optionally filtered by title/content."""
        with self.db_manager.get_connection() as conn:
            if query and query.strip():
                like = f"%{query.strip()}%"
                rows = conn.execute(
                    """
                    SELECT * FROM templates
                    WHERE title LIKE ? OR content LIKE ? OR category LIKE ?
                    ORDER BY usage_count DESC, created_at DESC
                    """,
                    (like, like, like),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM templates ORDER BY usage_count DESC, created_at DESC"
                ).fetchall()
            return [
                SnippetTemplate(
                    id=r["id"],
                    title=r["title"],
                    content=r["content"],
                    category=r["category"],
                    created_at=r["created_at"],
                    usage_count=r["usage_count"],
                )
                for r in rows
            ]

    def add_template(self, tpl: SnippetTemplate) -> SnippetTemplate:
        with self.db_manager.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO templates (id, title, content, category, created_at, usage_count)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (tpl.id, tpl.title, tpl.content, tpl.category, tpl.created_at, tpl.usage_count),
            )
            conn.commit()
        return tpl

    def update_template(self, tpl: SnippetTemplate) -> bool:
        with self.db_manager.get_connection() as conn:
            cursor = conn.execute(
                "UPDATE templates SET title = ?, content = ?, category = ? WHERE id = ?",
                (tpl.title, tpl.content, tpl.category, tpl.id),
            )
            conn.commit()
            return cursor.rowcount > 0

    def delete_template(self, tpl_id: str) -> bool:
        with self.db_manager.get_connection() as conn:
            cursor = conn.execute("DELETE FROM templates WHERE id = ?", (tpl_id,))
            conn.commit()
            return cursor.rowcount > 0

    def increment_template_usage(self, tpl_id: str) -> None:
        with self.db_manager.get_connection() as conn:
            conn.execute("UPDATE templates SET usage_count = usage_count + 1 WHERE id = ?", (tpl_id,))
            conn.commit()

    # --- Settings & Vault Passphrase Verification ---

    def get_setting(self, key: str) -> Optional[str]:
        with self.db_manager.get_connection() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
            return str(row["value"]) if row else None

    def set_setting(self, key: str, value: str) -> None:
        with self.db_manager.get_connection() as conn:
            conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
            conn.commit()

    # --- Multi-Vault Management & Verification ---

    def get_vaults(self) -> List[VaultModel]:
        with self.db_manager.get_connection() as conn:
            rows = conn.execute(
                "SELECT id, name, created_at FROM vaults ORDER BY created_at ASC"
            ).fetchall()
            return [
                VaultModel(id=r["id"], name=r["name"], created_at=r["created_at"])
                for r in rows
            ]

    def create_vault(self, name: str, passphrase: str) -> VaultModel:
        clean_name = name.strip()
        if not clean_name or not passphrase:
            raise ValueError("Vault name and passphrase are required")
        vault = VaultModel(name=clean_name)
        verifier = VaultCrypto.encrypt(VAULT_VERIFIER_TOKEN, passphrase)
        with self.db_manager.get_connection() as conn:
            conn.execute(
                "INSERT INTO vaults (id, name, verifier, created_at) VALUES (?, ?, ?, ?)",
                (vault.id, vault.name, verifier, vault.created_at),
            )
            conn.commit()
        return vault

    def verify_vault_passphrase(self, vault_id: str, passphrase: str) -> bool:
        if not passphrase or not vault_id:
            return False
        with self.db_manager.get_connection() as conn:
            row = conn.execute("SELECT verifier FROM vaults WHERE id = ?", (vault_id,)).fetchone()
        if not row:
            return False
        try:
            return VaultCrypto.decrypt(row["verifier"], passphrase) == VAULT_VERIFIER_TOKEN
        except Exception:
            return False

    def delete_vault(self, vault_id: str) -> bool:
        with self.db_manager.get_connection() as conn:
            conn.execute("DELETE FROM clipboard_items WHERE vault_id = ? AND is_encrypted = 1", (vault_id,))
            cursor = conn.execute("DELETE FROM vaults WHERE id = ?", (vault_id,))
            conn.commit()
            return cursor.rowcount > 0

    def is_vault_initialized(self) -> bool:
        """Return True if at least one named vault or legacy encrypted item exists."""
        if len(self.get_vaults()) > 0:
            return True
        if self.get_setting("vault_verifier") is not None:
            return True
        return len(self.search_items(SearchFilter(only_vault=True, limit=1))) > 0

    def verify_or_initialize_vault(self, passphrase: str) -> bool:
        """Verify passphrase against the first/default vault (or initialize Default Vault)."""
        if not passphrase:
            return False

        vaults = self.get_vaults()
        if vaults:
            return self.verify_vault_passphrase(vaults[0].id, passphrase)

        # Legacy fallback: if encrypted items exist without a vault row
        existing_vault_items = self.search_items(SearchFilter(only_vault=True, limit=1))
        if existing_vault_items and existing_vault_items[0].encrypted_payload:
            try:
                VaultCrypto.decrypt(existing_vault_items[0].encrypted_payload, passphrase)
                v = self.create_vault("Default Vault", passphrase)
                with self.db_manager.get_connection() as conn:
                    conn.execute(
                        "UPDATE clipboard_items SET vault_id = ? WHERE is_encrypted = 1 AND vault_id IS NULL",
                        (v.id,),
                    )
                    conn.commit()
                return True
            except Exception:
                return False

        self.create_vault("Default Vault", passphrase)
        return True
