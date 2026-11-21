"""Image storage manager on the filesystem."""

import io
import logging
from pathlib import Path
from typing import Optional, Tuple
from PIL import Image

logger = logging.getLogger(__name__)


class ImageStorageManager:
    """Manages saving, retrieving, and generating thumbnails for clipboard images."""

    def __init__(self, base_dir: Path):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.thumbnails_dir = self.base_dir / "thumbnails"
        self.thumbnails_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_safe_path(self, filename: str) -> Path:
        if ".." in filename or "/" in filename or "\\" in filename:
            raise ValueError(f"Path traversal detected: {filename}")
        target = (self.base_dir / filename).resolve()
        if not str(target).startswith(str(self.base_dir.resolve())):
            raise ValueError(f"Path traversal detected: {filename}")
        return target

    def save_image_bytes(
        self, item_id: str, image_bytes: bytes, original_format: str = "PNG"
    ) -> Tuple[str, int, int, int]:
        fmt = (original_format or "PNG").upper()
        ext = "jpg" if fmt in ("JPEG", "JPG") else "png"
        filename = f"{item_id}.{ext}"
        filepath = self.base_dir / filename

        with Image.open(io.BytesIO(image_bytes)) as img:
            width, height = img.size
            if ext == "jpg" and img.mode in ("RGBA", "LA", "P"):
                img = img.convert("RGB")
            img.save(filepath, format=fmt)

            thumb = img.copy()
            thumb.thumbnail((250, 160))
            thumb_path = self.thumbnails_dir / f"thumb_{item_id}.png"
            thumb.save(thumb_path, format="PNG")

        byte_size = filepath.stat().st_size
        return filename, width, height, byte_size

    def get_image_path(self, filename: str) -> Optional[Path]:
        if not filename:
            return None
        try:
            target = self._resolve_safe_path(filename)
            return target if target.exists() else None
        except ValueError:
            return None

    def get_thumbnail_path(self, item_id: str) -> Optional[Path]:
        thumb_path = self.thumbnails_dir / f"thumb_{item_id}.png"
        return thumb_path if thumb_path.exists() else None

    def delete_image(self, filename: str) -> bool:
        if not filename:
            return False
        try:
            target = self._resolve_safe_path(filename)
            if target.exists():
                target.unlink()
            item_id = Path(filename).stem
            thumb_path = self.thumbnails_dir / f"thumb_{item_id}.png"
            if thumb_path.exists():
                thumb_path.unlink()
            return True
        except Exception as e:
            logger.error("Error deleting image file %s: %s", filename, e)
            return False
