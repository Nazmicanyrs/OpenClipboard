"""Narrow icon-only dock sidebar matching the minimalist design."""

from typing import Dict, Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from openclipboard.constants import Category
from openclipboard.services.i18n import tr


class SidebarWidget(QWidget):
    """Icon-only dock sidebar (width: 64px) with History, Favorites, Images, Code, Vault, Trash, Settings."""

    navigation_changed = Signal(str)
    settings_requested = Signal()

    def __init__(self, lang: str = "en", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.lang = lang
        self.setObjectName("icon_sidebar")
        self.setFixedWidth(64)
        self._buttons: Dict[str, QPushButton] = {}
        self._button_group = QButtonGroup(self)
        self._button_group.setExclusive(True)
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 16, 12, 16)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignHCenter)

        # Top App Logo: Purple outline clipboard
        logo_box = QLabel("📋")
        logo_box.setAlignment(Qt.AlignCenter)
        logo_box.setFixedSize(36, 36)
        logo_box.setStyleSheet(
            "background: transparent; color: #7C3AED; font-size: 18px; "
            "border: 2px solid #7C3AED; border-radius: 10px;"
        )
        layout.addWidget(logo_box)

        layout.addSpacing(12)

        nav_items = [
            ("All History", "🕒", "history"),
            ("Favorites", "⭐", "favorites"),
            (Category.IMAGES.value, "🖼️", "images"),
            (Category.CODE.value, "</>", "code"),
            ("Templates", "📝", "templates"),
            ("Vault", "🔒", "vault"),
            ("Trash", "🗑️", "trash"),
        ]

        self._tooltip_keys: Dict[str, str] = {}
        for filter_key, icon, i18n_key in nav_items:
            btn = QPushButton(icon)
            btn.setProperty("class", "dock_btn")
            btn.setFixedSize(38, 38)
            btn.setToolTip(tr(i18n_key, self.lang))
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, k=filter_key: self.navigation_changed.emit(k))
            self._button_group.addButton(btn)
            self._buttons[filter_key] = btn
            self._tooltip_keys[filter_key] = i18n_key
            layout.addWidget(btn)

        if "All History" in self._buttons:
            self._buttons["All History"].setChecked(True)

        layout.addStretch()

        self.settings_btn = QPushButton("⚙️")
        self.settings_btn.setProperty("class", "dock_btn")
        self.settings_btn.setFixedSize(38, 38)
        self.settings_btn.setToolTip(tr("settings", self.lang))
        self.settings_btn.setCursor(Qt.PointingHandCursor)
        self.settings_btn.clicked.connect(self.settings_requested.emit)
        layout.addWidget(self.settings_btn)

    def update_language(self, lang: str) -> None:
        self.lang = lang
        for key, btn in self._buttons.items():
            btn.setToolTip(tr(self._tooltip_keys[key], lang))
        self.settings_btn.setToolTip(tr("settings", lang))

    def select_filter(self, filter_key: str) -> None:
        if filter_key in self._buttons:
            self._buttons[filter_key].setChecked(True)
