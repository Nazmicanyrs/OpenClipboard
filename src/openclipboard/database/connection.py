"""Database connection, versioned migrations, and FTS5 schema setup."""

import logging
import sqlite3
from pathlib import Path
from typing import Optional, Union

from openclipboard.constants import DEFAULT_EXCLUDED_APPS, Category

logger = logging.getLogger(__name__)

CURRENT_SCHEMA_VERSION = 4

BASE_TABLES_SQL = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;

CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    color TEXT NOT NULL DEFAULT '#3B82F6',
    icon TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS clipboard_items (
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
    extra_metadata TEXT,
    deleted_at TEXT DEFAULT NULL,
    is_encrypted INTEGER NOT NULL DEFAULT 0,
    encrypted_payload TEXT DEFAULT NULL,
    vault_id TEXT DEFAULT NULL,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS tags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS clipboard_item_tags (
    clipboard_item_id TEXT NOT NULL,
    tag_id INTEGER NOT NULL,
    PRIMARY KEY (clipboard_item_id, tag_id),
    FOREIGN KEY (clipboard_item_id) REFERENCES clipboard_items(id) ON DELETE CASCADE,
    FOREIGN KEY (tag_id) REFERENCES tags(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS excluded_applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS templates (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'General',
    created_at TEXT NOT NULL,
    usage_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS vaults (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    verifier TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE VIRTUAL TABLE IF NOT EXISTS clipboard_fts USING fts5(
    id UNINDEXED,
    text_content,
    category_name
);
"""

INDEXES_AND_TRIGGERS_SQL = """
CREATE INDEX IF NOT EXISTS idx_items_hash ON clipboard_items(content_hash);
CREATE INDEX IF NOT EXISTS idx_items_last_used ON clipboard_items(last_used_at DESC);
CREATE INDEX IF NOT EXISTS idx_items_content_type ON clipboard_items(content_type);
CREATE INDEX IF NOT EXISTS idx_items_category ON clipboard_items(category_name);
CREATE INDEX IF NOT EXISTS idx_items_favorite ON clipboard_items(is_favorite);
CREATE INDEX IF NOT EXISTS idx_items_deleted ON clipboard_items(deleted_at);
CREATE INDEX IF NOT EXISTS idx_items_encrypted ON clipboard_items(is_encrypted);
CREATE INDEX IF NOT EXISTS idx_items_vault_id ON clipboard_items(vault_id);

DROP TRIGGER IF EXISTS trg_clipboard_insert;
DROP TRIGGER IF EXISTS trg_clipboard_delete;
DROP TRIGGER IF EXISTS trg_clipboard_update;

CREATE TRIGGER trg_clipboard_insert AFTER INSERT ON clipboard_items
WHEN new.text_content IS NOT NULL AND new.is_encrypted = 0 BEGIN
    INSERT INTO clipboard_fts(id, text_content, category_name)
    VALUES (new.id, new.text_content, new.category_name);
END;

CREATE TRIGGER trg_clipboard_delete AFTER DELETE ON clipboard_items BEGIN
    DELETE FROM clipboard_fts WHERE id = old.id;
END;

CREATE TRIGGER trg_clipboard_update AFTER UPDATE ON clipboard_items BEGIN
    DELETE FROM clipboard_fts WHERE id = old.id;
    INSERT INTO clipboard_fts(id, text_content, category_name)
    SELECT new.id, coalesce(new.text_content, ''), new.category_name
    WHERE new.is_encrypted = 0 AND new.deleted_at IS NULL;
END;
"""

DEFAULT_CATEGORY_COLORS = {
    Category.GENERAL.value: "#64748B",
    Category.CODE.value: "#10B981",
    Category.URLS.value: "#3B82F6",
    Category.EMAILS.value: "#8B5CF6",
    Category.PHONE_NUMBERS.value: "#EC4899",
    Category.IMAGES.value: "#F59E0B",
    Category.DOCUMENTS.value: "#6366F1",
    Category.COMMANDS.value: "#14B8A6",
    Category.NOTES.value: "#F97316",
}


class DatabaseManager:
    """Manages SQLite database connections, migrations, and life-cycle."""

    def __init__(self, db_path: Union[str, Path] = ":memory:"):
        self.db_path = str(db_path)
        self._shared_memory_conn: Optional[sqlite3.Connection] = None
        if self.db_path == ":memory:":
            self._shared_memory_conn = sqlite3.connect(":memory:", check_same_thread=False)
            self._shared_memory_conn.row_factory = sqlite3.Row
            self._shared_memory_conn.execute("PRAGMA foreign_keys = ON;")
        self._init_db()

    def get_connection(self) -> sqlite3.Connection:
        """Create or return an SQLite connection."""
        if self._shared_memory_conn is not None:
            return self._shared_memory_conn

        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        return conn

    def _init_db(self) -> None:
        """Run schema initialization and incremental migrations."""
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

        with self.get_connection() as conn:
            conn.executescript(BASE_TABLES_SQL)
            self._run_migrations(conn)
            conn.executescript(INDEXES_AND_TRIGGERS_SQL)
            self._seed_defaults(conn)
            conn.commit()
            logger.info("Database initialized successfully at %s (schema v%d)", self.db_path, CURRENT_SCHEMA_VERSION)

    def _run_migrations(self, conn: sqlite3.Connection) -> None:
        """Safely migrate existing databases to CURRENT_SCHEMA_VERSION."""
        cursor = conn.execute("PRAGMA table_info(clipboard_items)")
        existing_cols = {row["name"] for row in cursor.fetchall()}

        if "deleted_at" not in existing_cols:
            conn.execute("ALTER TABLE clipboard_items ADD COLUMN deleted_at TEXT DEFAULT NULL")
        if "is_encrypted" not in existing_cols:
            conn.execute("ALTER TABLE clipboard_items ADD COLUMN is_encrypted INTEGER NOT NULL DEFAULT 0")
        if "encrypted_payload" not in existing_cols:
            conn.execute("ALTER TABLE clipboard_items ADD COLUMN encrypted_payload TEXT DEFAULT NULL")
        if "vault_id" not in existing_cols:
            conn.execute("ALTER TABLE clipboard_items ADD COLUMN vault_id TEXT DEFAULT NULL")

        # Migrate legacy single vault_verifier into named 'Default Vault' if present
        legacy_verifier = conn.execute(
            "SELECT value FROM settings WHERE key = 'vault_verifier'"
        ).fetchone()
        if legacy_verifier:
            conn.execute(
                "INSERT OR IGNORE INTO vaults (id, name, verifier, created_at) VALUES (?, ?, ?, datetime('now'))",
                ("default-vault", "Default Vault", legacy_verifier["value"]),
            )
            conn.execute(
                "UPDATE clipboard_items SET vault_id = 'default-vault' WHERE is_encrypted = 1 AND vault_id IS NULL"
            )
            conn.execute("DELETE FROM settings WHERE key = 'vault_verifier'")

        conn.execute(
            "INSERT OR IGNORE INTO schema_version (version, applied_at) VALUES (?, datetime('now'))",
            (CURRENT_SCHEMA_VERSION,),
        )

    def get_schema_version(self) -> int:
        """Return highest applied schema version."""
        with self.get_connection() as conn:
            row = conn.execute("SELECT MAX(version) as v FROM schema_version").fetchone()
            return int(row["v"]) if row and row["v"] is not None else 0

    def _seed_defaults(self, conn: sqlite3.Connection) -> None:
        """Seed default categories and excluded apps if not present."""
        cursor = conn.cursor()

        for cat in Category:
            color = DEFAULT_CATEGORY_COLORS.get(cat.value, "#3B82F6")
            cursor.execute(
                "INSERT OR IGNORE INTO categories (name, color, created_at) VALUES (?, ?, datetime('now'))",
                (cat.value, color),
            )

        for app in DEFAULT_EXCLUDED_APPS:
            cursor.execute(
                "INSERT OR IGNORE INTO excluded_applications (application_name) VALUES (?)",
                (app,),
            )

        # Seed initial sample items and templates ONLY ONCE ever (tracked via settings.initial_seed_done)
        if self.db_path != ":memory:":
            seed_row = cursor.execute(
                "SELECT value FROM settings WHERE key = 'initial_seed_done'"
            ).fetchone()
            if seed_row is None:
                cursor.execute("SELECT COUNT(*) as count FROM templates")
                if cursor.fetchone()["count"] == 0:
                    sample_templates = [
                        (
                            "tpl-1",
                            "Toplantı Notu / Meeting Note",
                            "📅 Tarih: {datetime}\n👥 Katılımcılar: {{katilimcilar}}\n📝 Konu: {{konu}}\n\nNotlar:\n- {clipboard}",
                            "Notes",
                            "2026-11-21T10:00:00",
                            0,
                        ),
                        (
                            "tpl-2",
                            "Hızlı E-posta Yanıtı",
                            "Merhaba {{isim}},\n\nMesajınız için teşekkürler. {{konu}} hakkında dönüş yapıyorum.\n\nİyi günler dilerim.",
                            "General",
                            "2026-11-21T10:00:00",
                            0,
                        ),
                        (
                            "tpl-3",
                            "Adres & İletişim Kartı",
                            "Ad Soyad: {{ad_soyad}}\nTelefon: {{telefon}}\nAdres: {{adres}}",
                            "General",
                            "2026-11-21T10:00:00",
                            0,
                        ),
                    ]
                    cursor.executemany(
                        "INSERT INTO templates (id, title, content, category, created_at, usage_count) VALUES (?, ?, ?, ?, ?, ?)",
                        sample_templates,
                    )

                cursor.execute("SELECT COUNT(*) as count FROM clipboard_items")
                if cursor.fetchone()["count"] == 0:
                    import hashlib
                    from datetime import datetime, timedelta, timezone

                    now = datetime.now(timezone.utc)
                    t1 = (now - timedelta(minutes=2)).isoformat()
                    t2 = (now - timedelta(minutes=15)).isoformat()
                    t3 = (now - timedelta(hours=1)).isoformat()
                    t4 = (now - timedelta(hours=3)).isoformat()

                    sample_items = [
                        (
                            "sample-1",
                            "code",
                            "def calculate_total(items):\n    return sum(item[\"price\"])\n        for item in items",
                            None,
                            None,
                            hashlib.sha256(b"sample1").hexdigest(),
                            None,
                            "Code",
                            t1,
                            t1,
                            3,
                            0,
                            1,
                            0,
                            "none",
                            "VS Code",
                            87,
                            '{"language": "Python"}',
                        ),
                        (
                            "sample-2",
                            "url",
                            "https://github.com/Nazmicanyrs/OpenClipboard",
                            None,
                            None,
                            hashlib.sha256(b"sample2").hexdigest(),
                            None,
                            "URLs",
                            t2,
                            t2,
                            1,
                            0,
                            0,
                            0,
                            "none",
                            "Browser",
                            32,
                            "{}",
                        ),
                        (
                            "sample-3",
                            "text",
                            "#7C3AED",
                            None,
                            None,
                            hashlib.sha256(b"sample3").hexdigest(),
                            None,
                            "General",
                            t3,
                            t3,
                            1,
                            1,
                            0,
                            0,
                            "none",
                            "Design",
                            7,
                            "{}",
                        ),
                        (
                            "sample-4",
                            "text",
                            "Meeting notes\nDiscuss architecture, sprint goals, and roadmap for Q4.",
                            None,
                            None,
                            hashlib.sha256(b"sample4").hexdigest(),
                            None,
                            "Notes",
                            t4,
                            t4,
                            1,
                            0,
                            0,
                            0,
                            "none",
                            "Notes App",
                            64,
                            "{}",
                        ),
                    ]
                    cursor.executemany(
                        """
                        INSERT INTO clipboard_items (
                            id, content_type, text_content, html_content, image_path,
                            content_hash, category_id, category_name, created_at,
                            last_used_at, usage_count, is_favorite, is_pinned,
                            is_sensitive, sensitive_type, source_app, byte_size, extra_metadata
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        sample_items,
                    )

                cursor.execute(
                    "INSERT OR REPLACE INTO settings (key, value) VALUES ('initial_seed_done', '1')"
                )
