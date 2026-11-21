"""Main window with minimalist design, date grouping, Vault, Trash+Undo, keyboard nav, and fast selection."""

from datetime import datetime
import hashlib
import logging
from typing import Dict, List, Optional
from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizeGrip,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from openclipboard.config import AppSettings
from openclipboard.constants import ContentType
from openclipboard.core.cleanup_manager import CleanupManager
from openclipboard.core.clipboard_monitor import ClipboardMonitor
from openclipboard.core.template_engine import TemplateEngine
from openclipboard.database.models import ClipboardItem, SearchFilter, SnippetTemplate
from openclipboard.database.repository import ClipboardRepository
from openclipboard.security.encryption import VaultCrypto
from openclipboard.services.i18n import tr
from openclipboard.storage.backup_manager import BackupManager
from openclipboard.storage.image_storage import ImageStorageManager
from openclipboard.ui.clipboard_card import ClipboardCardWidget
from openclipboard.ui.detail_panel import DetailPanelWidget
from openclipboard.ui.mini_window import MiniFloatingWindow
from openclipboard.ui.quick_paste import QuickPasteDialog
from openclipboard.ui.settings_window import SettingsDialog
from openclipboard.ui.sidebar import SidebarWidget
from openclipboard.ui.styles.theme import get_stylesheet
from openclipboard.ui.template_dialogs import TemplateEditorDialog, TemplateFillDialog
from openclipboard.ui.title_bar import CustomTitleBar

logger = logging.getLogger(__name__)


def classify_date_bucket(iso_str: str, lang: str = "en") -> str:
    """Group timestamps into Today, Yesterday, This Week, or Older."""
    try:
        dt = datetime.fromisoformat(iso_str)
        now = datetime.now(dt.tzinfo)
        delta_days = (now.date() - dt.date()).days
        if delta_days <= 0:
            return tr("today", lang)
        if delta_days == 1:
            return tr("yesterday", lang)
        if delta_days <= 7:
            return tr("this_week", lang)
        return tr("older", lang)
    except Exception:
        return tr("older", lang)


class MainWindow(QMainWindow):
    """Ultra-clean minimalist clipboard window with full feature set."""

    def __init__(
        self,
        repository: ClipboardRepository,
        image_storage: ImageStorageManager,
        clipboard_monitor: ClipboardMonitor,
        cleanup_manager: CleanupManager,
        backup_manager: BackupManager,
        settings: AppSettings,
    ):
        super().__init__()
        self.repository = repository
        self.image_storage = image_storage
        self.clipboard_monitor = clipboard_monitor
        self.cleanup_manager = cleanup_manager
        self.backup_manager = backup_manager
        self.settings = settings

        self.current_filter_category = "All History"
        self.current_type_filter: Optional[ContentType] = None
        self.current_search_query: str = ""
        self.current_selected_id: Optional[str] = None
        self._last_deleted_item_id: Optional[str] = None
        self._current_vault_id: Optional[str] = None
        self._unlocked_vault_passphrases: Dict[str, str] = {}  # Kept only in RAM while unlocked

        # Fast lookup caches for in-place selection without full rebuild
        self._cards_by_id: Dict[str, ClipboardCardWidget] = {}
        self._items_by_id: Dict[str, ClipboardItem] = {}
        self._ordered_item_ids: List[str] = []
        self._multi_selected_ids: List[str] = []
        self._templates_by_id: Dict[str, SnippetTemplate] = {}

        self.setWindowTitle("OpenClipboard")
        self.resize(1040, 580)
        self.setMinimumSize(880, 480)

        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.setInterval(5000)
        self._toast_timer.timeout.connect(self._hide_toast)

        self._init_ui()
        self._setup_shortcuts()
        self._connect_monitor()
        self.apply_theme()
        self.refresh_items()

    def _init_ui(self) -> None:
        outer_container = QWidget(self)
        self.setCentralWidget(outer_container)

        outer_layout = QVBoxLayout(outer_container)
        outer_layout.setContentsMargins(12, 12, 12, 12)

        self.root_frame = QWidget()
        self.root_frame.setObjectName("root_container")

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(25)
        shadow.setColor(QColor(100, 100, 140, 35))
        shadow.setOffset(0, 6)
        self.root_frame.setGraphicsEffect(shadow)

        frame_vbox = QVBoxLayout(self.root_frame)
        frame_vbox.setContentsMargins(0, 0, 0, 0)
        frame_vbox.setSpacing(0)

        # 1. Custom Frameless Title Bar
        self.title_bar = CustomTitleBar(self)
        self.title_bar.mini_mode_requested.connect(self.toggle_mini_mode)
        frame_vbox.addWidget(self.title_bar)

        # 2. Main Row: [Narrow Sidebar Dock] | [Center List] | [Right Preview Panel]
        content_row = QHBoxLayout()
        content_row.setContentsMargins(0, 0, 0, 0)
        content_row.setSpacing(0)

        # Left Icon Dock Sidebar (64px)
        self.sidebar = SidebarWidget(lang=self.settings.language)
        self.sidebar.navigation_changed.connect(self._on_navigation_changed)
        self.sidebar.settings_requested.connect(self._open_settings)
        content_row.addWidget(self.sidebar)

        # Center Column
        center_widget = QWidget()
        center_layout = QVBoxLayout(center_widget)
        center_layout.setContentsMargins(24, 6, 20, 12)
        center_layout.setSpacing(12)

        # Top header row (Title + context action button for Trash/Vault)
        top_header = QHBoxLayout()
        self.app_title = QLabel("OpenClipboard")
        self.app_title.setObjectName("app_header_title")
        top_header.addWidget(self.app_title)
        top_header.addStretch()

        self.empty_trash_btn = QPushButton(tr("empty_trash", self.settings.language))
        self.empty_trash_btn.setProperty("class", "danger_btn")
        self.empty_trash_btn.setCursor(Qt.PointingHandCursor)
        self.empty_trash_btn.clicked.connect(self._on_empty_trash)
        self.empty_trash_btn.hide()
        top_header.addWidget(self.empty_trash_btn)

        self.vault_action_btn = QPushButton(tr("vault_add", self.settings.language))
        self.vault_action_btn.setProperty("class", "primary_btn")
        self.vault_action_btn.setCursor(Qt.PointingHandCursor)
        self.vault_action_btn.clicked.connect(self._on_add_vault_secret)
        self.vault_action_btn.hide()
        top_header.addWidget(self.vault_action_btn)

        self.vault_lock_btn = QPushButton(tr("vault_lock", self.settings.language))
        self.vault_lock_btn.setProperty("class", "secondary_btn")
        self.vault_lock_btn.setCursor(Qt.PointingHandCursor)
        self.vault_lock_btn.clicked.connect(self._lock_vault)
        self.vault_lock_btn.hide()
        top_header.addWidget(self.vault_lock_btn)

        self.new_template_btn = QPushButton(tr("new_template", self.settings.language))
        self.new_template_btn.setProperty("class", "primary_btn")
        self.new_template_btn.setCursor(Qt.PointingHandCursor)
        self.new_template_btn.clicked.connect(self._on_new_template)
        self.new_template_btn.hide()
        top_header.addWidget(self.new_template_btn)

        self.clear_history_btn = QPushButton(f"🗑️  {tr('clear_history', self.settings.language)}")
        self.clear_history_btn.setProperty("class", "secondary_btn")
        self.clear_history_btn.setCursor(Qt.PointingHandCursor)
        self.clear_history_btn.clicked.connect(self._on_clear_history)
        top_header.addWidget(self.clear_history_btn)

        center_layout.addLayout(top_header)

        # Search Bar
        search_box = QFrame()
        search_box.setObjectName("search_box")
        search_box_layout = QHBoxLayout(search_box)
        search_box_layout.setContentsMargins(10, 4, 10, 4)
        search_box_layout.setSpacing(8)

        search_icon = QLabel("🔍")
        search_icon.setStyleSheet("color: #9CA3AF; font-size: 13px;")
        search_box_layout.addWidget(search_icon)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("search_input")
        self.search_input.setPlaceholderText(tr("search_placeholder", self.settings.language))
        self.search_input.textChanged.connect(self._on_search_changed)
        self.search_input.installEventFilter(self)
        search_box_layout.addWidget(self.search_input, stretch=1)

        shortcut_pill = QLabel("Ctrl  K")
        shortcut_pill.setObjectName("shortcut_pill")
        search_box_layout.addWidget(shortcut_pill)

        center_layout.addWidget(search_box)

        # Multi-Vault Selector Bar (shown only in Vault view)
        self.vault_bar = QFrame()
        self.vault_bar.setObjectName("search_box")
        vault_bar_layout = QHBoxLayout(self.vault_bar)
        vault_bar_layout.setContentsMargins(10, 4, 10, 4)
        vault_bar_layout.setSpacing(8)
        self.vault_combo = QComboBox()
        self.vault_combo.currentIndexChanged.connect(self._on_vault_changed)
        vault_bar_layout.addWidget(self.vault_combo, stretch=1)

        self.new_vault_btn = QPushButton(tr("vault_new", self.settings.language))
        self.new_vault_btn.setProperty("class", "primary_btn")
        self.new_vault_btn.setCursor(Qt.PointingHandCursor)
        self.new_vault_btn.clicked.connect(self._on_create_vault)
        vault_bar_layout.addWidget(self.new_vault_btn)

        self.del_vault_btn = QPushButton("🗑️")
        self.del_vault_btn.setProperty("class", "header_action_btn")
        self.del_vault_btn.setFixedSize(28, 28)
        self.del_vault_btn.setToolTip(tr("vault_delete", self.settings.language))
        self.del_vault_btn.setCursor(Qt.PointingHandCursor)
        self.del_vault_btn.clicked.connect(self._on_delete_vault)
        vault_bar_layout.addWidget(self.del_vault_btn)
        center_layout.addWidget(self.vault_bar)
        self.vault_bar.hide()

        # Vault Locked Placeholder
        self.vault_locked_box = QFrame()
        vault_locked_layout = QVBoxLayout(self.vault_locked_box)
        vault_locked_layout.setAlignment(Qt.AlignCenter)
        vault_locked_layout.setSpacing(10)
        self.vault_locked_lbl = QLabel(f"🔒  {tr('vault_locked', self.settings.language)}")
        self.vault_locked_lbl.setStyleSheet("font-size: 15px; font-weight: 600;")
        vault_locked_layout.addWidget(self.vault_locked_lbl, alignment=Qt.AlignCenter)
        self.vault_unlock_btn = QPushButton(tr("vault_unlock", self.settings.language))
        self.vault_unlock_btn.setProperty("class", "primary_btn")
        self.vault_unlock_btn.setCursor(Qt.PointingHandCursor)
        self.vault_unlock_btn.clicked.connect(self._unlock_vault)
        vault_locked_layout.addWidget(self.vault_unlock_btn, alignment=Qt.AlignCenter)
        center_layout.addWidget(self.vault_locked_box, stretch=1)
        self.vault_locked_box.hide()

        # Cards list (grouped by Today / Yesterday / This Week / Older)
        self.list_widget = QListWidget()
        self.list_widget.setObjectName("clipboard_list")
        self.list_widget.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.list_widget.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        center_layout.addWidget(self.list_widget, stretch=1)

        # Multi-Select Merge Bar (shown when 2+ items selected via Ctrl+Click)
        self.merge_bar = QFrame()
        self.merge_bar.setObjectName("search_box")
        merge_layout = QHBoxLayout(self.merge_bar)
        merge_layout.setContentsMargins(10, 6, 10, 6)
        merge_layout.setSpacing(8)
        self.merge_count_lbl = QLabel("")
        self.merge_count_lbl.setStyleSheet("font-weight: 600; font-size: 12px;")
        merge_layout.addWidget(self.merge_count_lbl)
        merge_layout.addStretch()

        self.merge_sep_combo = QComboBox()
        self.merge_sep_combo.addItem(tr("sep_newline", self.settings.language), "\n")
        self.merge_sep_combo.addItem(tr("sep_blank", self.settings.language), "\n\n")
        self.merge_sep_combo.addItem(tr("sep_space", self.settings.language), " ")
        self.merge_sep_combo.addItem(tr("sep_comma", self.settings.language), ", ")
        merge_layout.addWidget(self.merge_sep_combo)

        self.merge_btn = QPushButton(tr("merge_btn", self.settings.language))
        self.merge_btn.setProperty("class", "primary_btn")
        self.merge_btn.setCursor(Qt.PointingHandCursor)
        self.merge_btn.clicked.connect(self._on_merge_clicked)
        merge_layout.addWidget(self.merge_btn)

        self.merge_del_btn = QPushButton(tr("delete_selected", self.settings.language))
        self.merge_del_btn.setProperty("class", "danger_btn")
        self.merge_del_btn.setCursor(Qt.PointingHandCursor)
        self.merge_del_btn.clicked.connect(self.delete_multi_selected_items)
        merge_layout.addWidget(self.merge_del_btn)

        self.merge_clear_btn = QPushButton(tr("clear_sel", self.settings.language))
        self.merge_clear_btn.setProperty("class", "secondary_btn")
        self.merge_clear_btn.setCursor(Qt.PointingHandCursor)
        self.merge_clear_btn.clicked.connect(self._clear_multi_selection)
        merge_layout.addWidget(self.merge_clear_btn)
        center_layout.addWidget(self.merge_bar)
        self.merge_bar.hide()

        # Inline Toast Bar (Copy feedback / Delete Undo / Sensitive alert)
        self.toast_bar = QFrame()
        self.toast_bar.setObjectName("toast_bar")
        toast_layout = QHBoxLayout(self.toast_bar)
        toast_layout.setContentsMargins(10, 4, 10, 4)
        self.toast_label = QLabel("")
        self.toast_label.setObjectName("toast_label")
        toast_layout.addWidget(self.toast_label)
        toast_layout.addStretch()
        self.toast_undo_btn = QPushButton(tr("undo", self.settings.language))
        self.toast_undo_btn.setObjectName("toast_undo_btn")
        self.toast_undo_btn.setCursor(Qt.PointingHandCursor)
        self.toast_undo_btn.clicked.connect(self._on_undo_delete)
        self.toast_undo_btn.hide()
        toast_layout.addWidget(self.toast_undo_btn)
        center_layout.addWidget(self.toast_bar)
        self.toast_bar.hide()

        content_row.addWidget(center_widget, stretch=1)

        # Right Preview Panel + bottom-right resize grip
        right_col_wrapper = QWidget()
        right_vbox = QVBoxLayout(right_col_wrapper)
        right_vbox.setContentsMargins(0, 0, 0, 0)
        right_vbox.setSpacing(0)

        self.detail_panel = DetailPanelWidget(
            image_storage=self.image_storage, lang=self.settings.language
        )
        self.detail_panel.copy_requested.connect(self._copy_item)
        self.detail_panel.copy_plain_requested.connect(lambda item: self._copy_item(item, plain_only=True))
        self.detail_panel.favorite_toggled.connect(self._toggle_favorite)
        self.detail_panel.delete_requested.connect(self._soft_delete_item)
        self.detail_panel.permanent_delete_requested.connect(self._permanent_delete_item)
        self.detail_panel.restore_requested.connect(self._restore_item)
        self.detail_panel.text_edited.connect(self._on_text_edited)
        self.detail_panel.tag_added.connect(self._on_tag_added)
        self.detail_panel.tag_removed.connect(self._on_tag_removed)
        right_vbox.addWidget(self.detail_panel, stretch=1)

        grip_row = QHBoxLayout()
        grip_row.setContentsMargins(0, 0, 6, 4)
        grip_row.addStretch()
        self.size_grip = QSizeGrip(self)
        self.size_grip.setFixedSize(14, 14)
        grip_row.addWidget(self.size_grip)
        right_vbox.addLayout(grip_row)

        content_row.addWidget(right_col_wrapper)

        frame_vbox.addLayout(content_row)
        outer_layout.addWidget(self.root_frame)

        # Quick paste popup
        self.quick_paste_dialog = QuickPasteDialog(
            repository=self.repository,
            theme=self.settings.theme,
            lang=self.settings.language,
            parent=self,
        )
        self.quick_paste_dialog.item_selected.connect(self._copy_and_paste_item)

        # Always-on-Top Mini Floating Window
        self.mini_window = MiniFloatingWindow(
            repository=self.repository,
            theme=self.settings.theme,
            lang=self.settings.language,
            parent=self,
        )
        self.mini_window.item_copy_requested.connect(self._copy_item)
        self.mini_window.open_main_requested.connect(self._restore_from_mini)

    def _setup_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+K"), self).activated.connect(self.search_input.setFocus)
        QShortcut(QKeySequence("Ctrl+F"), self).activated.connect(self.search_input.setFocus)
        QShortcut(QKeySequence("Ctrl+Shift+V"), self).activated.connect(self.quick_paste_dialog.show_centered)
        QShortcut(QKeySequence("Ctrl+Shift+Delete"), self).activated.connect(self._on_clear_history)
        QShortcut(QKeySequence("Delete"), self).activated.connect(self._delete_current_selection)
        QShortcut(QKeySequence("Return"), self).activated.connect(self._copy_current_selection)
        QShortcut(QKeySequence("Down"), self).activated.connect(lambda: self._move_selection(1))
        QShortcut(QKeySequence("Up"), self).activated.connect(lambda: self._move_selection(-1))

        for idx in range(1, 10):
            QShortcut(QKeySequence(f"Ctrl+{idx}"), self).activated.connect(
                lambda i=idx - 1: self._quick_copy_by_index(i)
            )

    def eventFilter(self, obj, event):
        if obj is self.search_input and event.type() == QEvent.KeyPress:
            if event.key() == Qt.Key_Down:
                self._move_selection(1)
                return True
            if event.key() == Qt.Key_Up:
                self._move_selection(-1)
                return True
        return super().eventFilter(obj, event)

    def _connect_monitor(self) -> None:
        self.clipboard_monitor.item_added.connect(self._on_item_captured)
        self.clipboard_monitor.item_updated.connect(self._on_item_updated)
        self.clipboard_monitor.item_auto_deleted.connect(lambda _: self.refresh_items())
        self.clipboard_monitor.sensitive_data_blocked.connect(self._on_sensitive_blocked)

    def apply_theme(self) -> None:
        self.setStyleSheet(get_stylesheet(self.settings.theme))
        self.quick_paste_dialog.apply_theme(self.settings.theme)
        self.mini_window.apply_theme(self.settings.theme)

    def apply_language(self) -> None:
        lang = self.settings.language
        self.sidebar.update_language(lang)
        self.detail_panel.update_language(lang)
        self.search_input.setPlaceholderText(tr("search_placeholder", lang))
        self.empty_trash_btn.setText(tr("empty_trash", lang))
        self.vault_action_btn.setText(tr("vault_add", lang))
        self.vault_lock_btn.setText(tr("vault_lock", lang))
        self.vault_locked_lbl.setText(f"🔒  {tr('vault_locked', lang)}")
        self.vault_unlock_btn.setText(tr("vault_unlock", lang))
        self.new_vault_btn.setText(tr("vault_new", lang))
        self.del_vault_btn.setToolTip(tr("vault_delete", lang))
        self.toast_undo_btn.setText(tr("undo", lang))
        self.new_template_btn.setText(tr("new_template", lang))
        self.clear_history_btn.setText(f"🗑️  {tr('clear_history', lang)}")
        self.merge_btn.setText(tr("merge_btn", lang))
        self.merge_del_btn.setText(tr("delete_selected", lang))
        self.merge_clear_btn.setText(tr("clear_sel", lang))
        self.merge_sep_combo.setItemText(0, tr("sep_newline", lang))
        self.merge_sep_combo.setItemText(1, tr("sep_blank", lang))
        self.merge_sep_combo.setItemText(2, tr("sep_space", lang))
        self.merge_sep_combo.setItemText(3, tr("sep_comma", lang))
        self.quick_paste_dialog.update_language(lang)
        self.mini_window.lang = lang
        self.mini_window.expand_btn.setToolTip(tr("back_to_main", lang))
        self.title_bar.mini_btn.setToolTip(tr("mini_window", lang))

    def show_toast(self, message: str, allow_undo: bool = False) -> None:
        self.toast_label.setText(message)
        self.toast_undo_btn.setVisible(allow_undo)
        self.toast_bar.show()
        self._toast_timer.start()

    def _hide_toast(self) -> None:
        self.toast_bar.hide()

    def refresh_items(self) -> None:
        self.list_widget.clear()
        self._cards_by_id.clear()
        self._items_by_id.clear()
        self._ordered_item_ids.clear()
        self._templates_by_id.clear()

        is_trash = self.current_filter_category == "Trash"
        is_vault = self.current_filter_category == "Vault"
        is_templates = self.current_filter_category == "Templates"

        self.vault_bar.setVisible(is_vault)
        if is_vault:
            self._sync_vault_combo()

        active_vault_pass = (
            self._unlocked_vault_passphrases.get(self._current_vault_id)
            if self._current_vault_id
            else None
        )

        self.empty_trash_btn.setVisible(is_trash)
        self.vault_action_btn.setVisible(is_vault and active_vault_pass is not None)
        self.vault_lock_btn.setVisible(is_vault and active_vault_pass is not None)
        self.new_template_btn.setVisible(is_templates)
        self.clear_history_btn.setVisible(not is_trash and not is_vault and not is_templates)
        if is_templates:
            self._clear_multi_selection()

        if is_templates:
            self.vault_locked_box.hide()
            self.list_widget.show()
            self._populate_templates_list()
            return

        if is_vault and active_vault_pass is None:
            self.list_widget.hide()
            if self._current_vault_id is None:
                self.vault_locked_lbl.setText(f"🔒  {tr('vault_none', self.settings.language)}")
                self.vault_unlock_btn.setText(tr("vault_new", self.settings.language))
            else:
                self.vault_locked_lbl.setText(f"🔒  {tr('vault_locked', self.settings.language)}")
                self.vault_unlock_btn.setText(tr("vault_unlock", self.settings.language))
            self.vault_locked_box.show()
            self.detail_panel.display_item(None)
            return

        self.vault_locked_box.hide()
        self.list_widget.show()

        is_fav = True if self.current_filter_category == "Favorites" else None
        cat_name = None
        if self.current_filter_category not in ("All History", "Favorites", "Trash", "Vault"):
            cat_name = self.current_filter_category

        filters = SearchFilter(
            query=self.current_search_query,
            content_type=self.current_type_filter,
            category_name=cat_name,
            is_favorite=is_fav,
            only_trash=is_trash,
            only_vault=is_vault,
            vault_id=self._current_vault_id if is_vault else None,
            limit=200,
        )
        items = self.repository.search_items(filters)

        if is_vault and active_vault_pass:
            decrypted_items: List[ClipboardItem] = []
            for item in items:
                if item.encrypted_payload:
                    try:
                        plain = VaultCrypto.decrypt(item.encrypted_payload, active_vault_pass)
                        item.text_content = plain
                    except Exception:
                        item.text_content = "[Cannot decrypt with current passphrase]"
                decrypted_items.append(item)
            items = decrypted_items

        # Group items by date bucket
        selected_item: Optional[ClipboardItem] = None
        last_bucket: Optional[str] = None

        for item in items:
            bucket = classify_date_bucket(item.last_used_at, self.settings.language)
            if bucket != last_bucket:
                last_bucket = bucket
                hdr_item = QListWidgetItem()
                hdr_item.setFlags(Qt.NoItemFlags)
                hdr_label = QLabel(bucket)
                hdr_label.setProperty("class", "date_group_header")
                hdr_item.setSizeHint(hdr_label.sizeHint())
                self.list_widget.addItem(hdr_item)
                self.list_widget.setItemWidget(hdr_item, hdr_label)

            is_selected = item.id == self.current_selected_id
            if self.current_selected_id is None and selected_item is None:
                is_selected = True
                self.current_selected_id = item.id

            if is_selected:
                selected_item = item

            card = ClipboardCardWidget(
                item=item,
                image_storage=self.image_storage,
                is_selected=is_selected or (item.id in self._multi_selected_ids),
                lang=self.settings.language,
            )
            card.card_clicked.connect(self._on_card_clicked)
            card.favorite_toggled.connect(self._toggle_favorite)

            list_item = QListWidgetItem()
            list_item.setSizeHint(card.sizeHint())
            list_item.setData(Qt.UserRole, item.id)

            self.list_widget.addItem(list_item)
            self.list_widget.setItemWidget(list_item, card)

            self._cards_by_id[item.id] = card
            self._items_by_id[item.id] = item
            self._ordered_item_ids.append(item.id)

        if selected_item is None and items:
            selected_item = items[0]
            self.current_selected_id = selected_item.id
            if selected_item.id in self._cards_by_id:
                self._cards_by_id[selected_item.id].set_selected(True)

        self.detail_panel.display_item(selected_item)
        if self.mini_window.isVisible():
            self.mini_window.refresh()

    def _on_card_clicked(self, item: ClipboardItem, ctrl_pressed: bool) -> None:
        if ctrl_pressed:
            self._toggle_multi_select(item)
        else:
            self._clear_multi_selection()
            self._select_item(item)

    def _toggle_multi_select(self, item: ClipboardItem) -> None:
        if not self._multi_selected_ids and self.current_selected_id and self.current_selected_id != item.id:
            self._multi_selected_ids.append(self.current_selected_id)

        if item.id in self._multi_selected_ids:
            self._multi_selected_ids.remove(item.id)
        else:
            self._multi_selected_ids.append(item.id)

        for iid, card in self._cards_by_id.items():
            card.set_selected(iid in self._multi_selected_ids)

        self.current_selected_id = item.id
        self.detail_panel.display_item(item)
        self._update_merge_bar()

    def _update_merge_bar(self) -> None:
        count = len(self._multi_selected_ids)
        if count >= 2:
            self.merge_count_lbl.setText(
                tr("merge_selected", self.settings.language).format(count=count)
            )
            self.merge_bar.show()
        else:
            self.merge_bar.hide()

    def _clear_multi_selection(self) -> None:
        if not self._multi_selected_ids:
            return
        self._multi_selected_ids.clear()
        self.merge_bar.hide()
        for iid, card in self._cards_by_id.items():
            card.set_selected(iid == self.current_selected_id)

    def merge_selected_items(self, separator: str = "\n") -> Optional[str]:
        """Merge selected text items in list order and copy result to clipboard."""
        ordered = [
            self._items_by_id[iid].text_content
            for iid in self._ordered_item_ids
            if iid in self._multi_selected_ids and self._items_by_id[iid].text_content
        ]
        if len(ordered) < 2:
            return None
        merged = separator.join(ordered)
        self.clipboard_monitor.copy_raw_text(merged)
        self.show_toast(f"✓  {tr('copied_toast', self.settings.language)}")
        self._clear_multi_selection()
        return merged

    def _on_merge_clicked(self) -> None:
        sep = self.merge_sep_combo.currentData() or "\n"
        self.merge_selected_items(sep)

    def delete_multi_selected_items(self) -> int:
        """Move all multi-selected items to Trash."""
        ids = list(self._multi_selected_ids)
        count = 0
        for iid in ids:
            if self.repository.soft_delete_item(iid):
                count += 1
        self._multi_selected_ids.clear()
        self.merge_bar.hide()
        if self.current_selected_id in ids:
            self.current_selected_id = None
        self.refresh_items()
        if count:
            self.show_toast(f"🗑️  {tr('cleared_toast', self.settings.language).format(count=count)}")
        return count

    def _on_clear_history(self) -> None:
        lang = self.settings.language
        box = QMessageBox(self)
        box.setWindowTitle(tr("clear_history_title", lang))
        box.setText(tr("clear_history_msg", lang))
        box.setIcon(QMessageBox.Warning)

        keep_fav_btn = box.addButton(tr("clear_keep_favs", lang), QMessageBox.AcceptRole)
        delete_all_btn = box.addButton(tr("clear_everything", lang), QMessageBox.DestructiveRole)
        cancel_btn = box.addButton(tr("cancel", lang), QMessageBox.RejectRole)
        box.setDefaultButton(cancel_btn)
        box.exec()

        clicked = box.clickedButton()
        if clicked == keep_fav_btn:
            self.clear_history(keep_favorites=True)
        elif clicked == delete_all_btn:
            self.clear_history(keep_favorites=False)

    def clear_history(self, keep_favorites: bool = True) -> int:
        """Clear clipboard history and remove orphaned images."""
        count = self.repository.clear_all(keep_favorites=keep_favorites)
        self.cleanup_manager.cleanup_orphan_images()
        self._multi_selected_ids.clear()
        self.merge_bar.hide()
        self.current_selected_id = None
        self.refresh_items()
        self.show_toast(f"🗑️  {tr('cleared_toast', self.settings.language).format(count=count)}")
        return count

    # --- Dynamic Snippet Templates ---

    def _populate_templates_list(self) -> None:
        templates = self.repository.get_templates(self.current_search_query)
        for idx, tpl in enumerate(templates):
            self._templates_by_id[tpl.id] = tpl
            row_widget = QFrame()
            row_widget.setProperty("class", "clean_card_selected" if idx == 0 else "clean_card")
            row_widget.setStyleSheet("padding: 0px;")
            row_widget.setFixedHeight(50)
            row_widget.setCursor(Qt.PointingHandCursor)

            row_layout = QHBoxLayout(row_widget)
            row_layout.setContentsMargins(12, 8, 12, 8)
            row_layout.setSpacing(10)

            icon = QLabel("📝")
            icon.setFixedSize(24, 24)
            icon.setAlignment(Qt.AlignCenter)
            row_layout.addWidget(icon)

            title_lbl = QLabel(tpl.title)
            title_lbl.setProperty("class", "card_text")
            row_layout.addWidget(title_lbl, stretch=1)

            use_btn = QPushButton(tr("use_template", self.settings.language))
            use_btn.setProperty("class", "primary_btn")
            use_btn.setFixedHeight(30)
            use_btn.setStyleSheet("padding: 4px 12px; font-size: 12px;")
            use_btn.setCursor(Qt.PointingHandCursor)
            use_btn.clicked.connect(lambda checked=False, t=tpl: self.use_template(t))
            row_layout.addWidget(use_btn)

            edit_btn = QPushButton("✏️")
            edit_btn.setProperty("class", "header_action_btn")
            edit_btn.setFixedSize(30, 30)
            edit_btn.setToolTip(tr("edit", self.settings.language))
            edit_btn.setCursor(Qt.PointingHandCursor)
            edit_btn.clicked.connect(lambda checked=False, t=tpl: self._on_edit_template(t))
            row_layout.addWidget(edit_btn)

            del_btn = QPushButton("🗑️")
            del_btn.setProperty("class", "header_action_btn")
            del_btn.setFixedSize(30, 30)
            del_btn.setToolTip(tr("delete_item", self.settings.language))
            del_btn.setCursor(Qt.PointingHandCursor)
            del_btn.clicked.connect(lambda checked=False, tid=tpl.id: self._on_delete_template(tid))
            row_layout.addWidget(del_btn)

            def _make_click_handler(selected_tpl: SnippetTemplate, selected_frame: QFrame):
                def _on_press(event):
                    if event.button() == Qt.LeftButton:
                        for i in range(self.list_widget.count()):
                            w = self.list_widget.itemWidget(self.list_widget.item(i))
                            if w:
                                w.setProperty("class", "clean_card_selected" if w is selected_frame else "clean_card")
                                w.style().unpolish(w)
                                w.style().polish(w)
                        self._preview_template(selected_tpl)
                return _on_press

            row_widget.mousePressEvent = _make_click_handler(tpl, row_widget)

            li = QListWidgetItem()
            li.setSizeHint(QSize(0, 54))
            self.list_widget.addItem(li)
            self.list_widget.setItemWidget(li, row_widget)

        if templates:
            self._preview_template(templates[0])
        else:
            self.detail_panel.display_item(None)

    def _preview_template(self, tpl: SnippetTemplate) -> None:
        preview_item = ClipboardItem(
            id=tpl.id,
            content_type=ContentType.PLAIN_TEXT,
            text_content=tpl.content,
            content_hash="tpl",
            category_name=tpl.category,
        )
        self.detail_panel.display_item(preview_item)

    def _on_new_template(self) -> None:
        dlg = TemplateEditorDialog(lang=self.settings.language, parent=self)
        if dlg.exec():
            tpl = dlg.get_template()
            if tpl:
                self.repository.add_template(tpl)
                self.refresh_items()

    def _on_edit_template(self, tpl: SnippetTemplate) -> None:
        dlg = TemplateEditorDialog(template=tpl, lang=self.settings.language, parent=self)
        if dlg.exec():
            updated = dlg.get_template()
            if updated:
                self.repository.update_template(updated)
                self.refresh_items()

    def _on_delete_template(self, tpl_id: str) -> None:
        self.repository.delete_template(tpl_id)
        self.refresh_items()

    def use_template(self, tpl: SnippetTemplate) -> Optional[str]:
        """Render template placeholders (prompting for {{vars}} if present) and copy to clipboard."""
        clipboard = QApplication.clipboard()
        clip_text = clipboard.text() if clipboard else ""
        custom_vars = TemplateEngine.extract_variables(tpl.content)

        if custom_vars:
            dlg = TemplateFillDialog(
                tpl, custom_vars, clipboard_text=clip_text, lang=self.settings.language, parent=self
            )
            if not dlg.exec():
                return None
            rendered = dlg.get_rendered_text()
        else:
            rendered = TemplateEngine.render(tpl.content, {}, clipboard_text=clip_text)

        self.repository.increment_template_usage(tpl.id)
        self.clipboard_monitor.copy_raw_text(rendered)
        self.show_toast(f"✓  {tr('copied_toast', self.settings.language)}")
        return rendered

    # --- Always-on-Top Mini Window ---

    def toggle_mini_mode(self) -> None:
        if self.mini_window.isVisible():
            self._restore_from_mini()
        else:
            self.hide()
            self.mini_window.show_mini()

    def _restore_from_mini(self) -> None:
        self.mini_window.hide()
        self.show()
        self.raise_()
        self.activateWindow()

    def _select_item(self, item: ClipboardItem) -> None:
        """O(1) in-place selection update without rebuilding list widgets."""
        old_id = self.current_selected_id
        if old_id and old_id in self._cards_by_id:
            self._cards_by_id[old_id].set_selected(False)

        self.current_selected_id = item.id
        if item.id in self._cards_by_id:
            self._cards_by_id[item.id].set_selected(True)

        self.detail_panel.display_item(item)

    def _move_selection(self, delta: int) -> None:
        if not self._ordered_item_ids:
            return
        if self.current_selected_id not in self._ordered_item_ids:
            idx = 0
        else:
            idx = self._ordered_item_ids.index(self.current_selected_id) + delta
            idx = max(0, min(idx, len(self._ordered_item_ids) - 1))
        target_id = self._ordered_item_ids[idx]
        self._select_item(self._items_by_id[target_id])

    def _copy_current_selection(self) -> None:
        if self.current_selected_id and self.current_selected_id in self._items_by_id:
            self._copy_item(self._items_by_id[self.current_selected_id])

    def _quick_copy_by_index(self, index: int) -> None:
        if 0 <= index < len(self._ordered_item_ids):
            item_id = self._ordered_item_ids[index]
            item = self._items_by_id[item_id]
            self._select_item(item)
            self._copy_item(item)

    def _delete_current_selection(self) -> None:
        if not self.current_selected_id or self.current_selected_id not in self._items_by_id:
            return
        item = self._items_by_id[self.current_selected_id]
        if item.deleted_at:
            self._permanent_delete_item(item.id)
        else:
            self._soft_delete_item(item.id)

    def _copy_item(self, item: ClipboardItem, plain_only: bool = False) -> None:
        if item.is_encrypted and item.text_content:
            self.clipboard_monitor.copy_raw_text(item.text_content)
        else:
            self.clipboard_monitor.copy_item_to_clipboard(item, plain_text_only=plain_only)
        self.show_toast(f"✓  {tr('copied_toast', self.settings.language)}")

    def _copy_and_paste_item(self, item: ClipboardItem) -> None:
        self._copy_item(item)
        QTimer.singleShot(100, self.clipboard_monitor.platform_adapter.trigger_system_paste)

    def _toggle_favorite(self, item_id: str) -> None:
        self.repository.toggle_favorite(item_id)
        self.refresh_items()

    def _soft_delete_item(self, item_id: str) -> None:
        if self.repository.soft_delete_item(item_id):
            self._last_deleted_item_id = item_id
            if self.current_selected_id == item_id:
                self.current_selected_id = None
            self.refresh_items()
            self.show_toast(f"🗑️  {tr('deleted_toast', self.settings.language)}", allow_undo=True)

    def _on_undo_delete(self) -> None:
        if self._last_deleted_item_id:
            self.repository.restore_item(self._last_deleted_item_id)
            self._last_deleted_item_id = None
            self._hide_toast()
            self.refresh_items()

    def _restore_item(self, item_id: str) -> None:
        self.repository.restore_item(item_id)
        self.current_selected_id = None
        self.refresh_items()

    def _permanent_delete_item(self, item_id: str) -> None:
        item = self.repository.get_item_by_id(item_id)
        if item and item.content_type == ContentType.IMAGE and item.image_path:
            self.image_storage.delete_image(item.image_path)
        self.repository.delete_item(item_id)
        self.current_selected_id = None
        self.refresh_items()

    def _on_empty_trash(self) -> None:
        reply = QMessageBox.question(
            self,
            tr("empty_trash", self.settings.language),
            tr("empty_trash_confirm", self.settings.language),
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            img_paths = self.repository.empty_trash()
            for p in img_paths:
                self.image_storage.delete_image(p)
            self.current_selected_id = None
            self.refresh_items()

    def _on_text_edited(self, item_id: str, new_text: str) -> None:
        item = self._items_by_id.get(item_id)
        active_pass = (
            self._unlocked_vault_passphrases.get(self._current_vault_id)
            if self._current_vault_id
            else None
        )
        if item and item.is_encrypted and active_pass:
            item.encrypted_payload = VaultCrypto.encrypt(new_text, active_pass)
            item.text_content = None
            self.repository.update_item(item)
        else:
            self.repository.update_text_content(item_id, new_text)
        self.refresh_items()

    def _on_tag_added(self, item_id: str, tag_name: str) -> None:
        self.repository.add_tag_to_item(item_id, tag_name)
        self.refresh_items()

    def _on_tag_removed(self, item_id: str, tag_name: str) -> None:
        self.repository.remove_tag_from_item(item_id, tag_name)
        self.refresh_items()

    # --- Secure Multi-Vault Actions ---

    def _sync_vault_combo(self) -> None:
        vaults = self.repository.get_vaults()
        self.vault_combo.blockSignals(True)
        self.vault_combo.clear()
        for v in vaults:
            self.vault_combo.addItem(f"🔒 {v.name}", v.id)
        if vaults:
            if self._current_vault_id:
                idx = self.vault_combo.findData(self._current_vault_id)
                if idx >= 0:
                    self.vault_combo.setCurrentIndex(idx)
                else:
                    self._current_vault_id = vaults[0].id
                    self.vault_combo.setCurrentIndex(0)
            else:
                self._current_vault_id = vaults[0].id
                self.vault_combo.setCurrentIndex(0)
        else:
            self._current_vault_id = None
        self.del_vault_btn.setVisible(len(vaults) > 0)
        self.vault_combo.blockSignals(False)

    def _on_vault_changed(self) -> None:
        self._current_vault_id = self.vault_combo.currentData()
        self.current_selected_id = None
        self.refresh_items()

    def _on_create_vault(self) -> None:
        lang = self.settings.language
        name, ok = QInputDialog.getText(
            self, tr("vault_new", lang), tr("vault_name_prompt", lang)
        )
        if not ok or not name.strip():
            return
        pwd1, ok1 = QInputDialog.getText(
            self, tr("vault_setup_title", lang), tr("vault_setup_prompt", lang), QLineEdit.Password
        )
        if not ok1 or not pwd1.strip():
            return
        pwd2, ok2 = QInputDialog.getText(
            self, tr("vault_setup_title", lang), tr("vault_confirm_prompt", lang), QLineEdit.Password
        )
        if not ok2 or pwd1.strip() != pwd2.strip():
            QMessageBox.warning(self, tr("vault_setup_title", lang), tr("vault_mismatch", lang))
            return
        try:
            vault = self.repository.create_vault(name.strip(), pwd1.strip())
            self._current_vault_id = vault.id
            self._unlocked_vault_passphrases[vault.id] = pwd1.strip()
            self.refresh_items()
        except Exception as e:
            QMessageBox.warning(self, tr("vault_new", lang), str(e))

    def _on_delete_vault(self) -> None:
        if not self._current_vault_id:
            return
        lang = self.settings.language
        v_name = self.vault_combo.currentText().replace("🔒 ", "")
        reply = QMessageBox.question(
            self,
            tr("vault_delete", lang),
            tr("vault_delete_confirm", lang).format(name=v_name),
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self._unlocked_vault_passphrases.pop(self._current_vault_id, None)
            self.repository.delete_vault(self._current_vault_id)
            self._current_vault_id = None
            self.current_selected_id = None
            self.refresh_items()

    def _unlock_vault(self) -> None:
        if self._current_vault_id is None:
            self._on_create_vault()
            return

        lang = self.settings.language
        pwd_in, ok = QInputDialog.getText(
            self,
            tr("vault_unlock", lang),
            tr("vault_unlock_prompt", lang),
            QLineEdit.Password,
        )
        if not ok or not pwd_in.strip():
            return
        pwd = pwd_in.strip()

        if self.repository.verify_vault_passphrase(self._current_vault_id, pwd):
            self._unlocked_vault_passphrases[self._current_vault_id] = pwd
            self.refresh_items()
        else:
            self._unlocked_vault_passphrases.pop(self._current_vault_id, None)
            QMessageBox.warning(self, tr("vault_unlock", lang), tr("vault_wrong_passphrase", lang))

    def _lock_vault(self) -> None:
        if self._current_vault_id:
            self._unlocked_vault_passphrases.pop(self._current_vault_id, None)
        self.current_selected_id = None
        self.refresh_items()

    def _on_add_vault_secret(self) -> None:
        if not self._current_vault_id:
            return
        active_pass = self._unlocked_vault_passphrases.get(self._current_vault_id)
        if not active_pass:
            return
        title, ok1 = QInputDialog.getText(
            self,
            tr("vault_add", self.settings.language),
            tr("vault_add_title", self.settings.language),
        )
        if not ok1 or not title.strip():
            return
        secret, ok2 = QInputDialog.getMultiLineText(
            self,
            tr("vault_add", self.settings.language),
            tr("vault_add_secret", self.settings.language),
        )
        if not ok2 or not secret.strip():
            return

        encrypted_payload = VaultCrypto.encrypt(secret, active_pass)
        item = ClipboardItem(
            content_type=ContentType.PLAIN_TEXT,
            text_content=None,
            content_hash=hashlib.sha256(encrypted_payload.encode("utf-8")).hexdigest(),
            category_name="General",
            is_sensitive=True,
            is_encrypted=True,
            encrypted_payload=encrypted_payload,
            vault_id=self._current_vault_id,
            byte_size=len(secret.encode("utf-8")),
            extra_metadata={"vault_title": title.strip()},
        )
        self.repository.add_item(item)
        self.refresh_items()

    # --- Navigation & Monitor Callbacks ---

    def _on_navigation_changed(self, filter_key: str) -> None:
        self.current_filter_category = filter_key
        self.current_type_filter = None
        self.current_selected_id = None
        self.refresh_items()

    def _on_search_changed(self, text: str) -> None:
        self.current_search_query = text
        self.refresh_items()

    def _on_item_captured(self, item: ClipboardItem) -> None:
        self.refresh_items()

    def _on_item_updated(self, item: ClipboardItem) -> None:
        self.refresh_items()

    def _on_sensitive_blocked(self, s_type: str, description: str) -> None:
        if self.settings.warn_on_sensitive_data:
            self.show_toast(f"🛡️  {tr('sensitive_blocked_body', self.settings.language)}: {description}")

    def _open_settings(self) -> None:
        dlg = SettingsDialog(
            settings=self.settings,
            repository=self.repository,
            backup_manager=self.backup_manager,
            parent=self,
        )
        dlg.settings_updated.connect(self._on_settings_updated)
        dlg.exec()

    def _on_settings_updated(self) -> None:
        self.apply_theme()
        self.apply_language()
        self.refresh_items()

    def closeEvent(self, event) -> None:
        if self.settings.close_to_tray and QSystemTrayIcon.isSystemTrayAvailable():
            event.ignore()
            self.hide()
        else:
            event.accept()
