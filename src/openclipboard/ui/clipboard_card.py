"""Clean, single-line clipboard item card with Drag & Drop, multi-select, and color swatches."""

from datetime import datetime
from pathlib import Path
from typing import Optional
from PySide6.QtCore import QMimeData, QPoint, Qt, QUrl, Signal
from PySide6.QtGui import QDrag, QImage
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
)

from openclipboard.constants import ContentType
from openclipboard.core.text_transforms import extract_color_hex
from openclipboard.database.models import ClipboardItem
from openclipboard.services.i18n import tr
from openclipboard.storage.image_storage import ImageStorageManager


def format_short_time(iso_str: str, lang: str = "en") -> str:
    try:
        dt = datetime.fromisoformat(iso_str)
        now = datetime.now(dt.tzinfo)
        diff = now - dt
        seconds = max(0.0, diff.total_seconds())
        if seconds < 60:
            return tr("just_now", lang)
        elif seconds < 3600:
            mins = int(seconds // 60)
            return tr("mins_ago", lang).format(m=mins)
        elif seconds < 86400:
            hrs = int(seconds // 3600)
            return tr("hours_ago", lang).format(h=hrs)
        return dt.strftime("%b %d")
    except Exception:
        return iso_str[:10]


class ClipboardCardWidget(QFrame):
    """Minimalist single-line clipboard card supporting Drag & Drop and Ctrl+Click multi-select."""

    favorite_toggled = Signal(str)
    card_clicked = Signal(object, bool)  # (ClipboardItem, ctrl_pressed)

    def __init__(
        self,
        item: ClipboardItem,
        image_storage: ImageStorageManager,
        is_selected: bool = False,
        lang: str = "en",
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.item = item
        self.image_storage = image_storage
        self.is_selected = is_selected
        self.lang = lang
        self._drag_start_pos: Optional[QPoint] = None
        self._did_drag = False

        self.setProperty("class", "clean_card_selected" if is_selected else "clean_card")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(44)

        self._init_ui()

    def set_selected(self, selected: bool) -> None:
        """Toggle selected visual state in-place without recreating list widgets."""
        if self.is_selected == selected:
            return
        self.is_selected = selected
        self.setProperty("class", "clean_card_selected" if selected else "clean_card")
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def _init_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 5, 10, 5)
        layout.setSpacing(10)

        color_hex = extract_color_hex(self.item.text_content) if not self.item.is_encrypted else None
        if color_hex:
            swatch = QLabel()
            swatch.setFixedSize(18, 18)
            swatch.setStyleSheet(
                f"background-color: {color_hex}; border: 1px solid rgba(0,0,0,0.15); border-radius: 5px;"
            )
            layout.addWidget(swatch)
        else:
            icon_label = QLabel(self._get_type_icon())
            icon_label.setFixedWidth(24)
            icon_label.setAlignment(Qt.AlignCenter)
            if self.item.is_encrypted:
                icon_label.setStyleSheet("color: #7C3AED; font-size: 14px;")
            elif self.item.content_type == ContentType.CODE:
                icon_label.setStyleSheet("color: #7C3AED; font-weight: 700; font-size: 13px;")
            else:
                icon_label.setStyleSheet("color: #6B7280; font-size: 14px;")
            layout.addWidget(icon_label)

        text = self._compute_display_text()
        text_label = QLabel(text)
        text_label.setProperty("class", "card_text")
        if self.item.content_type == ContentType.CODE and not self.item.is_encrypted:
            text_label.setStyleSheet("font-family: 'Cascadia Code', Consolas, monospace; font-size: 12px;")
        layout.addWidget(text_label, stretch=1)

        time_label = QLabel(format_short_time(self.item.last_used_at, self.lang))
        time_label.setProperty("class", "card_time")
        layout.addWidget(time_label)

        if not self.item.deleted_at and not self.item.is_encrypted:
            self.fav_btn = QPushButton("★" if self.item.is_favorite else "☆")
            star_color = "#F59E0B" if self.item.is_favorite else "#CBD5E1"
            self.fav_btn.setStyleSheet(
                f"background: transparent; border: none; font-size: 15px; color: {star_color}; padding: 0px;"
            )
            self.fav_btn.setCursor(Qt.PointingHandCursor)
            self.fav_btn.clicked.connect(lambda: self.favorite_toggled.emit(self.item.id))
            layout.addWidget(self.fav_btn)

    def _get_type_icon(self) -> str:
        if self.item.is_encrypted:
            return "🔒"
        if self.item.content_type == ContentType.CODE:
            return "</>"
        elif self.item.content_type == ContentType.URL:
            return "🔗"
        elif self.item.content_type == ContentType.IMAGE:
            return "🖼️"
        elif self.item.content_type == ContentType.COMMAND:
            return ">_"
        elif self.item.content_type in (ContentType.FILE_PATH, ContentType.FILE_LIST):
            return "📁"
        return "📄"

    def _compute_display_text(self) -> str:
        if self.item.is_encrypted:
            title = self.item.extra_metadata.get("vault_title", "Encrypted Secret")
            return f"{title} (AES-256-GCM)"
        if self.item.content_type == ContentType.IMAGE:
            return self.item.image_path or "Screenshot.png"
        if self.item.content_type == ContentType.FILE_LIST:
            count = self.item.extra_metadata.get("file_count", 0)
            first = (self.item.text_content or "").splitlines()[0] if self.item.text_content else ""
            name = Path(first).name if first else "Files"
            return f"{name} (+{count - 1} files)" if count > 1 else name
        if self.item.content_type == ContentType.FILE_PATH:
            raw = (self.item.text_content or "").strip()
            return Path(raw).name or raw
        if self.item.content_type == ContentType.URL:
            raw = (self.item.text_content or "").strip()
            return (raw[:55] + "...") if len(raw) > 55 else raw

        lines = (self.item.text_content or "").strip().splitlines()
        first_line = lines[0] if lines else "Clipboard Item"
        return (first_line[:52] + "...") if len(first_line) > 52 else first_line

    def build_mime_data(self) -> QMimeData:
        """Create QMimeData payload for Drag & Drop into external applications."""
        mime = QMimeData()
        if self.item.content_type == ContentType.IMAGE and self.item.image_path:
            img_path = self.image_storage.get_image_path(self.item.image_path)
            if img_path and img_path.exists():
                mime.setImageData(QImage(str(img_path)))
                mime.setUrls([QUrl.fromLocalFile(str(img_path))])
        elif self.item.content_type in (ContentType.FILE_PATH, ContentType.FILE_LIST) and self.item.text_content:
            paths = [p.strip() for p in self.item.text_content.splitlines() if p.strip()]
            urls = [QUrl.fromLocalFile(p) for p in paths if Path(p).exists()]
            if urls:
                mime.setUrls(urls)
            mime.setText(self.item.text_content)
        elif self.item.content_type == ContentType.URL and self.item.text_content:
            url_str = self.item.text_content.strip()
            mime.setUrls([QUrl(url_str)])
            mime.setText(url_str)
        elif self.item.text_content is not None:
            mime.setText(self.item.text_content)
        return mime

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_start_pos = event.position().toPoint()
            self._did_drag = False
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if not (event.buttons() & Qt.LeftButton) or self._drag_start_pos is None:
            return
        if self.item.is_encrypted and not self.item.text_content:
            return
        dist = (event.position().toPoint() - self._drag_start_pos).manhattanLength()
        if dist >= QApplication.startDragDistance():
            self._did_drag = True
            drag = QDrag(self)
            drag.setMimeData(self.build_mime_data())
            drag.exec(Qt.CopyAction)
            self._drag_start_pos = None

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and not self._did_drag:
            ctrl_pressed = bool(event.modifiers() & Qt.ControlModifier)
            self.card_clicked.emit(self.item, ctrl_pressed)
        self._drag_start_pos = None
        super().mouseReleaseEvent(event)
