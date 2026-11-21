"""Core clipboard listener, debounce mechanism, file list support, and capture manager."""

import logging
from pathlib import Path
from typing import List, Optional
from PySide6.QtCore import QBuffer, QIODevice, QMimeData, QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from openclipboard.config import AppSettings
from openclipboard.constants import Category, ContentType, SensitiveType
from openclipboard.core.content_detector import ContentDetector
from openclipboard.core.duplicate_detector import DuplicateDetector
from openclipboard.database.models import ClipboardItem
from openclipboard.database.repository import ClipboardRepository
from openclipboard.platform import get_platform_adapter
from openclipboard.security.sensitive_detector import SensitiveDetector
from openclipboard.storage.image_storage import ImageStorageManager

logger = logging.getLogger(__name__)


class ClipboardMonitor(QObject):
    """Monitors system clipboard, filters sensitive data, captures files/images/text."""

    item_added = Signal(ClipboardItem)
    item_updated = Signal(ClipboardItem)
    item_auto_deleted = Signal(str)
    sensitive_data_blocked = Signal(str, str)

    def __init__(
        self,
        repository: ClipboardRepository,
        image_storage: ImageStorageManager,
        settings: AppSettings,
        parent: Optional[QObject] = None,
    ):
        super().__init__(parent)
        self.repository = repository
        self.image_storage = image_storage
        self.settings = settings
        self.platform_adapter = get_platform_adapter()

        self._is_self_copy = False
        self._last_processed_hash: Optional[str] = None

        self._debounce_timer = QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.setInterval(200)
        self._debounce_timer.timeout.connect(self._on_clipboard_changed_debounced)

    def start(self) -> None:
        clipboard = QApplication.clipboard()
        if clipboard:
            clipboard.dataChanged.connect(self._on_clipboard_changed)
            logger.info("Clipboard monitor started listening.")

    def stop(self) -> None:
        clipboard = QApplication.clipboard()
        if clipboard:
            try:
                clipboard.dataChanged.disconnect(self._on_clipboard_changed)
            except Exception:
                pass
            logger.info("Clipboard monitor stopped listening.")

    def _on_clipboard_changed(self) -> None:
        if self._is_self_copy:
            return
        self._debounce_timer.start()

    def _on_clipboard_changed_debounced(self) -> None:
        if self._is_self_copy or self.settings.private_mode:
            return

        clipboard = QApplication.clipboard()
        if not clipboard:
            return

        mime_data = clipboard.mimeData()
        if not mime_data:
            return

        source_process = self.platform_adapter.get_active_process_name()
        if source_process:
            for excluded in self.settings.excluded_apps:
                if excluded.lower() in source_process.lower():
                    logger.debug("Clipboard change ignored from excluded app: %s", source_process)
                    return

        # 1. File list payload (Explorer / Finder copies)
        if mime_data.hasUrls():
            local_files = [u.toLocalFile() for u in mime_data.urls() if u.isLocalFile()]
            if local_files:
                self._handle_files_payload(local_files, source_process)
                return

        # 2. Image payload
        if mime_data.hasImage() and self.settings.save_images:
            self._handle_image_payload(clipboard.image(), source_process)
            return

        # 3. Text / HTML payload
        if mime_data.hasText():
            text = mime_data.text()
            html = mime_data.html() if mime_data.hasHtml() else None
            self._handle_text_payload(text, html, source_process)

    def _handle_files_payload(
        self, file_paths: List[str], source_process: Optional[str]
    ) -> None:
        """Store copied file paths/list as a FILE_LIST or FILE_PATH record."""
        joined = "\n".join(file_paths)
        content_hash = DuplicateDetector.compute_text_hash(f"FILES::{joined}")
        if content_hash == self._last_processed_hash:
            return

        is_dup, existing_item = DuplicateDetector.check_duplicate(self.repository, content_hash)
        if is_dup and existing_item and not self.settings.ignore_duplicates:
            self.repository.increment_usage(existing_item.id)
            existing_item.usage_count += 1
            self._last_processed_hash = content_hash
            self.item_updated.emit(existing_item)
            return

        c_type = ContentType.FILE_PATH if len(file_paths) == 1 else ContentType.FILE_LIST
        item = ClipboardItem(
            content_type=c_type,
            text_content=joined,
            content_hash=content_hash,
            category_name=Category.DOCUMENTS.value,
            source_app=source_process,
            byte_size=len(joined.encode("utf-8")),
            extra_metadata={"file_count": len(file_paths), "files": file_paths[:20]},
        )
        saved = self.repository.add_item(item)
        self._last_processed_hash = content_hash
        self.item_added.emit(saved)

    def _handle_text_payload(
        self, text: str, html: Optional[str], source_process: Optional[str]
    ) -> None:
        if not text or not text.strip():
            return

        is_sensitive = False
        sensitive_type = SensitiveType.NONE

        if self.settings.detect_sensitive_data:
            detection = SensitiveDetector.detect(text)
            if detection.is_sensitive:
                is_sensitive = True
                sensitive_type = detection.sensitive_type
                self.sensitive_data_blocked.emit(
                    detection.sensitive_type.value, detection.description
                )
                if self.settings.block_sensitive_data:
                    logger.info("Blocked sensitive data: %s", detection.description)
                    return

        content_hash = DuplicateDetector.compute_text_hash(text)
        if content_hash == self._last_processed_hash:
            return

        is_dup, existing_item = DuplicateDetector.check_duplicate(
            self.repository, content_hash
        )
        if is_dup and existing_item and not self.settings.ignore_duplicates:
            self.repository.increment_usage(existing_item.id)
            existing_item.usage_count += 1
            self._last_processed_hash = content_hash
            self.item_updated.emit(existing_item)
            return

        classification = ContentDetector.detect_text_content(text)
        byte_size = len(text.encode("utf-8"))

        item = ClipboardItem(
            content_type=classification.content_type,
            text_content=text,
            html_content=html,
            content_hash=content_hash,
            category_name=classification.category_name,
            is_sensitive=is_sensitive,
            sensitive_type=sensitive_type,
            source_app=source_process,
            byte_size=byte_size,
            extra_metadata=classification.metadata,
        )

        saved = self.repository.add_item(item)
        self._last_processed_hash = content_hash
        self.item_added.emit(saved)

        # Schedule auto-delete for sensitive items if allowed and TTL configured
        if is_sensitive and self.settings.auto_delete_sensitive_seconds > 0:
            delay_ms = self.settings.auto_delete_sensitive_seconds * 1000
            QTimer.singleShot(delay_ms, lambda item_id=saved.id: self._auto_delete_item(item_id))

    def _auto_delete_item(self, item_id: str) -> None:
        if self.repository.delete_item(item_id):
            logger.info("Auto-deleted sensitive item %s after TTL", item_id)
            self.item_auto_deleted.emit(item_id)

    def _handle_image_payload(self, qimage: QImage, source_process: Optional[str]) -> None:
        if qimage.isNull():
            return

        buffer = QBuffer()
        buffer.open(QIODevice.WriteOnly)
        qimage.save(buffer, "PNG")
        image_bytes = buffer.data().data()

        max_bytes = self.settings.max_image_size_mb * 1024 * 1024
        if len(image_bytes) > max_bytes:
            logger.warning("Image exceeds max size threshold (%d MB)", self.settings.max_image_size_mb)
            return

        content_hash = DuplicateDetector.compute_bytes_hash(image_bytes)
        if content_hash == self._last_processed_hash:
            return

        is_dup, existing_item = DuplicateDetector.check_duplicate(
            self.repository, content_hash
        )
        if is_dup and existing_item and not self.settings.ignore_duplicates:
            self.repository.increment_usage(existing_item.id)
            existing_item.usage_count += 1
            self._last_processed_hash = content_hash
            self.item_updated.emit(existing_item)
            return

        import uuid
        item_id = str(uuid.uuid4())
        filename, width, height, byte_size = self.image_storage.save_image_bytes(
            item_id=item_id, image_bytes=image_bytes, original_format="PNG"
        )

        item = ClipboardItem(
            id=item_id,
            content_type=ContentType.IMAGE,
            image_path=filename,
            content_hash=content_hash,
            category_name=Category.IMAGES.value,
            source_app=source_process,
            byte_size=byte_size,
            extra_metadata={"width": width, "height": height, "format": "PNG"},
        )

        saved = self.repository.add_item(item)
        self._last_processed_hash = content_hash
        self.item_added.emit(saved)

    def copy_item_to_clipboard(self, item: ClipboardItem, plain_text_only: bool = False) -> bool:
        clipboard = QApplication.clipboard()
        if not clipboard:
            return False

        self._is_self_copy = True
        try:
            if item.content_type == ContentType.IMAGE and item.image_path:
                img_path = self.image_storage.get_image_path(item.image_path)
                if img_path and img_path.exists():
                    qimg = QImage(str(img_path))
                    clipboard.setImage(qimg)
                    self.repository.increment_usage(item.id)
                    return True
            elif item.content_type in (ContentType.FILE_PATH, ContentType.FILE_LIST) and item.text_content and not plain_text_only:
                paths = [p.strip() for p in item.text_content.splitlines() if p.strip()]
                existing_urls = [QUrl.fromLocalFile(p) for p in paths if Path(p).exists()]
                if existing_urls:
                    mime = QMimeData()
                    mime.setUrls(existing_urls)
                    mime.setText(item.text_content)
                    clipboard.setMimeData(mime)
                    self.repository.increment_usage(item.id)
                    return True
                clipboard.setText(item.text_content)
                self.repository.increment_usage(item.id)
                return True
            elif item.text_content is not None:
                clipboard.setText(item.text_content)
                self.repository.increment_usage(item.id)
                return True
            return False
        finally:
            QTimer.singleShot(350, self._reset_self_copy)

    def copy_raw_text(self, text: str) -> bool:
        """Copy arbitrary text (e.g., decrypted vault secret) without recording it."""
        clipboard = QApplication.clipboard()
        if not clipboard:
            return False
        self._is_self_copy = True
        try:
            clipboard.setText(text)
            return True
        finally:
            QTimer.singleShot(350, self._reset_self_copy)

    def _reset_self_copy(self) -> None:
        self._is_self_copy = False
