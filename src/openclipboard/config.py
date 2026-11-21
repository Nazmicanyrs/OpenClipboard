"""Configuration management for OpenClipboard."""

import json
import os
import sys
from pathlib import Path
from typing import List, Optional
from pydantic import BaseModel, Field

from openclipboard.constants import DEFAULT_EXCLUDED_APPS, RetentionPeriod


def get_default_data_dir() -> Path:
    """Resolve OS-appropriate data directory for OpenClipboard."""
    if sys.platform == "win32":
        app_data = os.environ.get("APPDATA")
        base = Path(app_data) if app_data else Path.home() / "AppData" / "Roaming"
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        xdg_data = os.environ.get("XDG_DATA_HOME")
        base = Path(xdg_data) if xdg_data else Path.home() / ".local" / "share"

    target = base / "OpenClipboard"
    target.mkdir(parents=True, exist_ok=True)
    return target


class AppSettings(BaseModel):
    """Application settings schema."""
    # General
    startup_with_system: bool = False
    theme: str = "light"
    language: str = "en"
    close_to_tray: bool = True

    # History
    max_history_items: int = 5000
    retention_period: RetentionPeriod = RetentionPeriod.THIRTY_DAYS
    ignore_duplicates: bool = False
    save_images: bool = True
    max_image_size_mb: int = 15

    # Privacy & Security
    detect_sensitive_data: bool = True
    block_sensitive_data: bool = True
    warn_on_sensitive_data: bool = True
    auto_delete_sensitive_seconds: int = 0
    private_mode: bool = False
    vault_enabled: bool = False
    excluded_apps: List[str] = Field(default_factory=lambda: list(DEFAULT_EXCLUDED_APPS))

    # Shortcuts
    quick_paste_shortcut: str = "Ctrl+Shift+V"
    search_shortcut: str = "Ctrl+F"
    clear_history_shortcut: str = "Ctrl+Shift+Delete"

    # Storage Paths
    data_dir: str = Field(default_factory=lambda: str(get_default_data_dir()))

    @property
    def db_path(self) -> Path:
        return Path(self.data_dir) / "openclipboard.db"

    @property
    def images_dir(self) -> Path:
        p = Path(self.data_dir) / "images"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def backups_dir(self) -> Path:
        p = Path(self.data_dir) / "backups"
        p.mkdir(parents=True, exist_ok=True)
        return p

    def save(self, filepath: Optional[Path] = None) -> None:
        """Persist settings to disk as JSON."""
        path = filepath or (Path(self.data_dir) / "settings.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.model_dump_json(indent=2))

    @classmethod
    def load(cls, filepath: Optional[Path] = None) -> "AppSettings":
        """Load settings from disk or return default."""
        default_dir = get_default_data_dir()
        path = filepath or (default_dir / "settings.json")
        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return cls(**data)
            except Exception:
                return cls(data_dir=str(default_dir))
        return cls(data_dir=str(default_dir))
