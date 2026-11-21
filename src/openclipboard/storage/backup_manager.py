"""Backup, restore, import, and export utilities for OpenClipboard."""

import json
import logging
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from openclipboard.database.models import ClipboardItem, SearchFilter
from openclipboard.database.repository import ClipboardRepository
from openclipboard.security.encryption import VaultCrypto

logger = logging.getLogger(__name__)


class BackupManager:
    """Handles full data archive backups and JSON exports."""

    def __init__(self, repository: ClipboardRepository, images_dir: Path, backups_dir: Path):
        self.repository = repository
        self.images_dir = Path(images_dir)
        self.backups_dir = Path(backups_dir)
        self.backups_dir.mkdir(parents=True, exist_ok=True)

    def export_to_json(
        self,
        output_path: Path,
        include_sensitive: bool = False,
        passphrase: Optional[str] = None,
    ) -> int:
        filters = SearchFilter(limit=100000)
        items = self.repository.search_items(filters)
        if not include_sensitive:
            items = [item for item in items if not item.is_sensitive]

        items_data = [item.model_dump() for item in items]
        payload = {
            "version": "1.0.0",
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "count": len(items_data),
            "items": items_data,
        }
        json_str = json.dumps(payload, indent=2)

        if passphrase:
            encrypted_payload = VaultCrypto.encrypt(json_str, passphrase)
            final_content = json.dumps({"encrypted": True, "payload": encrypted_payload}, indent=2)
        else:
            final_content = json_str

        Path(output_path).write_text(final_content, encoding="utf-8")
        return len(items_data)

    def import_from_json(self, input_path: Path, passphrase: Optional[str] = None) -> int:
        content = Path(input_path).read_text(encoding="utf-8")
        data = json.loads(content)

        if data.get("encrypted"):
            if not passphrase:
                raise ValueError("Encrypted export requires passphrase for import")
            decrypted_str = VaultCrypto.decrypt(data["payload"], passphrase)
            data = json.loads(decrypted_str)

        imported_count = 0
        for item_dict in data.get("items", []):
            try:
                item = ClipboardItem(**item_dict)
                existing = self.repository.get_item_by_hash(item.content_hash)
                if not existing:
                    self.repository.add_item(item)
                    imported_count += 1
            except Exception as e:
                logger.warning("Failed importing item: %s", e)

        return imported_count

    def create_full_backup(self, backup_name: Optional[str] = None) -> Path:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        name = backup_name or f"openclipboard_backup_{timestamp}.zip"
        zip_path = self.backups_dir / name

        db_file = Path(self.repository.db_manager.db_path)

        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
            if db_file.exists():
                zipf.write(db_file, arcname="openclipboard.db")
            if self.images_dir.exists():
                for img in self.images_dir.glob("*.*"):
                    zipf.write(img, arcname=f"images/{img.name}")

        return zip_path

    def restore_from_backup(self, backup_zip_path: Path) -> bool:
        if not Path(backup_zip_path).exists():
            return False

        temp_dir = self.backups_dir / "_temp_restore"
        if temp_dir.exists():
            shutil.rmtree(temp_dir)
        temp_dir.mkdir(parents=True, exist_ok=True)

        try:
            with zipfile.ZipFile(backup_zip_path, "r") as zipf:
                zipf.extractall(temp_dir)

            restored_db = temp_dir / "openclipboard.db"
            if restored_db.exists():
                db_file = Path(self.repository.db_manager.db_path)
                shutil.copy2(restored_db, db_file)

            restored_images = temp_dir / "images"
            if restored_images.exists():
                for img in restored_images.glob("*.*"):
                    shutil.copy2(img, self.images_dir / img.name)

            return True
        finally:
            if temp_dir.exists():
                shutil.rmtree(temp_dir)
