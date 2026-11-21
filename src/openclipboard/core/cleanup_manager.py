"""Automated retention cleanup and orphan file garbage collection."""

import logging
from typing import Optional

from openclipboard.config import AppSettings
from openclipboard.constants import RetentionPeriod
from openclipboard.database.repository import ClipboardRepository
from openclipboard.storage.image_storage import ImageStorageManager

logger = logging.getLogger(__name__)

RETENTION_DAYS_MAP = {
    RetentionPeriod.ONE_DAY: 1,
    RetentionPeriod.SEVEN_DAYS: 7,
    RetentionPeriod.THIRTY_DAYS: 30,
    RetentionPeriod.NINETY_DAYS: 90,
    RetentionPeriod.FOREVER: None,
}


class CleanupManager:
    """Manages history retention enforcement and storage cleanup."""

    def __init__(
        self,
        repository: ClipboardRepository,
        image_storage: ImageStorageManager,
        settings: AppSettings,
    ):
        self.repository = repository
        self.image_storage = image_storage
        self.settings = settings

    def run_cleanup(self) -> int:
        retention_days = RETENTION_DAYS_MAP.get(self.settings.retention_period, 30)
        max_items = self.settings.max_history_items

        deleted = self.repository.cleanup_old_items(
            max_items=max_items, retention_days=retention_days
        )
        self.cleanup_orphan_images()
        return deleted

    def cleanup_orphan_images(self) -> int:
        orphan_count = 0
        try:
            with self.repository.db_manager.get_connection() as conn:
                cursor = conn.execute(
                    "SELECT image_path FROM clipboard_items WHERE image_path IS NOT NULL"
                )
                active_images = {row["image_path"] for row in cursor.fetchall()}

            for img_file in self.image_storage.base_dir.glob("*.*"):
                if img_file.name not in active_images:
                    self.image_storage.delete_image(img_file.name)
                    orphan_count += 1
        except Exception as e:
            logger.error("Error during orphan image cleanup: %s", e)

        return orphan_count
