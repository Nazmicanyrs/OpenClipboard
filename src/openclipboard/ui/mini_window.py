"""Always-on-Top floating mini clipboard window."""

from typing import List, Optional
from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from openclipboard.constants import ContentType
from openclipboard.database.models import ClipboardItem, SearchFilter
from openclipboard.database.repository import ClipboardRepository
from openclipboard.services.i18n import tr


class MiniFloatingWindow(QDialog):
    """Compact Always-on-Top mini bar showing recent clips for 1-click copying."""

    item_copy_requested = Signal(object)
    open_main_requested = Signal()

    def __init__(
        self,
        repository: ClipboardRepository,
        theme: str = "light",
        lang: str = "en",
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent, Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.repository = repository
        self.lang = lang
        self._items: List[ClipboardItem] = []
        self._drag_pos = QPoint()

        self.setFixedSize(310, 340)
        self._init_ui()
        self.apply_theme(theme)

    def apply_theme(self, theme: str) -> None:
        if theme == "dark":
            self.setStyleSheet("""
                QDialog { background-color: #111827; border: 1.5px solid #7C3AED; border-radius: 14px; }
                QLabel { color: #F9FAFB; font-weight: 700; font-size: 12px; }
                QPushButton { background: transparent; border: none; color: #9CA3AF; font-size: 13px; padding: 2px 6px; border-radius: 6px; }
                QPushButton:hover { background: #1F2937; color: #FFFFFF; }
                QListWidget { background: transparent; border: none; outline: none; }
                QListWidget::item { background: #1F2937; border-radius: 8px; padding: 8px 10px; margin-bottom: 4px; color: #E5E7EB; font-size: 12px; }
                QListWidget::item:hover, QListWidget::item:selected { background: #2E1065; color: #FFFFFF; }
            """)
        else:
            self.setStyleSheet("""
                QDialog { background-color: #FFFFFF; border: 1.5px solid #8B5CF6; border-radius: 14px; }
                QLabel { color: #111827; font-weight: 700; font-size: 12px; }
                QPushButton { background: transparent; border: none; color: #6B7280; font-size: 13px; padding: 2px 6px; border-radius: 6px; }
                QPushButton:hover { background: #F3F4F6; color: #111827; }
                QListWidget { background: transparent; border: none; outline: none; }
                QListWidget::item { background: #F8FAFC; border-radius: 8px; padding: 8px 10px; margin-bottom: 4px; color: #1E293B; font-size: 12px; }
                QListWidget::item:hover, QListWidget::item:selected { background: #EDE9FE; color: #6D28D9; }
            """)

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 12)
        layout.setSpacing(8)

        # Draggable header bar
        header = QHBoxLayout()
        header.setContentsMargins(2, 0, 0, 0)
        title = QLabel("📌 OpenClipboard Mini")
        header.addWidget(title)
        header.addStretch()

        self.expand_btn = QPushButton("⤢")
        self.expand_btn.setToolTip(tr("back_to_main", self.lang))
        self.expand_btn.setCursor(Qt.PointingHandCursor)
        self.expand_btn.clicked.connect(self._on_expand)
        header.addWidget(self.expand_btn)

        close_btn = QPushButton("✕")
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.clicked.connect(self.hide)
        header.addWidget(close_btn)
        layout.addLayout(header)

        self.list_widget = QListWidget()
        self.list_widget.itemClicked.connect(self._on_item_clicked)
        layout.addWidget(self.list_widget)

    def refresh(self) -> None:
        self.list_widget.clear()
        self._items = self.repository.search_items(SearchFilter(limit=10))
        for item in self._items:
            icon = "🖼️" if item.content_type == ContentType.IMAGE else "📋"
            text = (item.text_content or item.image_path or "").replace("\n", " ").strip()
            short = (text[:36] + "...") if len(text) > 36 else text
            li = QListWidgetItem(f"{icon}  {short}")
            li.setData(Qt.UserRole, item.id)
            self.list_widget.addItem(li)

    def show_mini(self) -> None:
        self.refresh()
        self.show()
        self.raise_()

    def _on_item_clicked(self, list_item: QListWidgetItem) -> None:
        item_id = list_item.data(Qt.UserRole)
        for item in self._items:
            if item.id == item_id:
                self.item_copy_requested.emit(item)
                break

    def _on_expand(self) -> None:
        self.hide()
        self.open_main_requested.emit()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()
