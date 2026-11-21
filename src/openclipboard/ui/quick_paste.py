"""Quick Paste floating launcher window synced with active theme and full keyboard navigation."""

from typing import List, Optional
from PySide6.QtCore import QEvent, QPoint, Qt, Signal
from PySide6.QtGui import QCursor, QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from openclipboard.constants import ContentType
from openclipboard.database.models import ClipboardItem, SearchFilter
from openclipboard.database.repository import ClipboardRepository
from openclipboard.platform import get_platform_adapter
from openclipboard.services.i18n import tr
from openclipboard.ui.styles.theme import get_quick_paste_stylesheet


class QuickPasteDialog(QDialog):
    """Modern floating Quick Paste window (Ctrl+Shift+V) with keyboard shortcuts."""

    item_selected = Signal(object)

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
        self.platform_adapter = get_platform_adapter()
        self._items: List[ClipboardItem] = []

        self.setFixedSize(580, 420)
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        self.apply_theme(theme)
        self._init_ui()

    def apply_theme(self, theme: str) -> None:
        self.setStyleSheet(get_quick_paste_stylesheet(theme))

    def update_language(self, lang: str) -> None:
        self.lang = lang
        self.esc_hint.setText(tr("qp_hint", lang))
        self.search_input.setPlaceholderText(tr("qp_placeholder", lang))

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        header_row = QHBoxLayout()
        title_label = QLabel("⚡ Quick Paste")
        title_label.setStyleSheet("font-size: 15px; font-weight: 700;")
        self.esc_hint = QLabel(tr("qp_hint", self.lang))
        self.esc_hint.setStyleSheet("font-size: 11px; color: #94A3B8;")
        header_row.addWidget(title_label)
        header_row.addStretch()
        header_row.addWidget(self.esc_hint)
        layout.addLayout(header_row)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(tr("qp_placeholder", self.lang))
        self.search_input.textChanged.connect(self._on_search)
        self.search_input.installEventFilter(self)
        layout.addWidget(self.search_input)

        self.list_widget = QListWidget()
        self.list_widget.itemDoubleClicked.connect(self._on_item_double_clicked)
        layout.addWidget(self.list_widget)

        QShortcut(QKeySequence("Escape"), self).activated.connect(self.hide)
        QShortcut(QKeySequence("Return"), self).activated.connect(self._on_enter_pressed)
        QShortcut(QKeySequence("Enter"), self).activated.connect(self._on_enter_pressed)

        # Ctrl+1 .. Ctrl+9 instant selection
        for idx in range(1, 10):
            sc = QShortcut(QKeySequence(f"Ctrl+{idx}"), self)
            sc.activated.connect(lambda i=idx - 1: self._select_by_index(i))

    def eventFilter(self, obj, event):
        if obj is self.search_input and event.type() == QEvent.KeyPress:
            key = event.key()
            if key == Qt.Key_Down and self.list_widget.count() > 0:
                nxt = min(self.list_widget.currentRow() + 1, self.list_widget.count() - 1)
                self.list_widget.setCurrentRow(nxt)
                return True
            if key == Qt.Key_Up and self.list_widget.count() > 0:
                prv = max(self.list_widget.currentRow() - 1, 0)
                self.list_widget.setCurrentRow(prv)
                return True
        return super().eventFilter(obj, event)

    def show_centered(self) -> None:
        self.search_input.clear()
        self.refresh_list()

        cursor_pos = QCursor.pos()
        screen = QGuiApplication.screenAt(cursor_pos) or QGuiApplication.primaryScreen()
        if screen:
            geo = screen.geometry()
            x = max(geo.left() + 20, min(cursor_pos.x() - self.width() // 2, geo.right() - self.width() - 20))
            y = max(geo.top() + 20, min(cursor_pos.y() - 100, geo.bottom() - self.height() - 20))
            self.move(QPoint(x, y))

        self.show()
        self.raise_()
        self.activateWindow()
        self.search_input.setFocus()

    def refresh_list(self, query: Optional[str] = None) -> None:
        self.list_widget.clear()
        filters = SearchFilter(query=query, limit=25)
        self._items = self.repository.search_items(filters)

        for idx, item in enumerate(self._items):
            icon = "🖼️" if item.content_type == ContentType.IMAGE else "📋"
            preview = item.text_content or f"[Image: {item.image_path}]"
            short_preview = preview.replace("\n", " ").strip()[:72]
            prefix = f"{idx + 1}. " if idx < 9 else "   "
            list_item = QListWidgetItem(f"{prefix}{icon}  [{item.category_name}] {short_preview}")
            list_item.setData(Qt.UserRole, item.id)
            self.list_widget.addItem(list_item)

        if self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(0)

    def _on_search(self, text: str) -> None:
        self.refresh_list(text)

    def _on_item_double_clicked(self, list_item: QListWidgetItem) -> None:
        self._select_and_paste(list_item)

    def _on_enter_pressed(self) -> None:
        current_item = self.list_widget.currentItem()
        if current_item:
            self._select_and_paste(current_item)

    def _select_by_index(self, index: int) -> None:
        if 0 <= index < self.list_widget.count():
            self._select_and_paste(self.list_widget.item(index))

    def _select_and_paste(self, list_item: QListWidgetItem) -> None:
        item_id = list_item.data(Qt.UserRole)
        for item in self._items:
            if item.id == item_id:
                self.hide()
                self.item_selected.emit(item)
                break
