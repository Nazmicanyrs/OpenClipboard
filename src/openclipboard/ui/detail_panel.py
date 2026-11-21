"""Minimalist right-hand preview panel with inline edit, text transforms, color swatch, and tags."""

from pathlib import Path
from typing import Optional
from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from openclipboard.constants import ContentType
from openclipboard.core.text_transforms import TextTransforms, extract_color_hex
from openclipboard.database.models import ClipboardItem
from openclipboard.services.i18n import tr
from openclipboard.storage.image_storage import ImageStorageManager
from openclipboard.ui.syntax_highlighter import CodeSyntaxHighlighter


class DetailPanelWidget(QWidget):
    """Clean right preview panel with inline edit, transforms, tags, and trash restore."""

    copy_requested = Signal(object)
    copy_plain_requested = Signal(object)
    favorite_toggled = Signal(str)
    delete_requested = Signal(str)
    permanent_delete_requested = Signal(str)
    restore_requested = Signal(str)
    text_edited = Signal(str, str)  # (item_id, new_text)
    tag_added = Signal(str, str)  # (item_id, tag_name)
    tag_removed = Signal(str, str)  # (item_id, tag_name)

    def __init__(
        self,
        image_storage: ImageStorageManager,
        lang: str = "en",
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.image_storage = image_storage
        self.lang = lang
        self.current_item: Optional[ClipboardItem] = None
        self._is_editing = False
        self.setObjectName("detail_container")
        self.setMinimumWidth(340)

        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(12)

        # 1. Top Header Row
        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)

        self.type_badge = QLabel("</> Code")
        self.type_badge.setObjectName("type_badge")
        header_row.addWidget(self.type_badge)

        header_row.addStretch()

        self.edit_btn = QPushButton("✏️")
        self.edit_btn.setProperty("class", "header_action_btn")
        self.edit_btn.setFixedSize(28, 28)
        self.edit_btn.setToolTip(tr("edit", self.lang))
        self.edit_btn.setCursor(Qt.PointingHandCursor)
        self.edit_btn.clicked.connect(self._toggle_edit_mode)
        header_row.addWidget(self.edit_btn)

        self.fav_btn = QPushButton("☆")
        self.fav_btn.setProperty("class", "header_action_btn")
        self.fav_btn.setFixedSize(28, 28)
        self.fav_btn.setCursor(Qt.PointingHandCursor)
        self.fav_btn.clicked.connect(self._on_fav_clicked)
        header_row.addWidget(self.fav_btn)

        self.copy_btn = QPushButton("📋")
        self.copy_btn.setProperty("class", "header_action_btn")
        self.copy_btn.setFixedSize(28, 28)
        self.copy_btn.setCursor(Qt.PointingHandCursor)
        self.copy_btn.clicked.connect(self._on_copy_clicked)
        header_row.addWidget(self.copy_btn)

        self.more_btn = QPushButton("•••")
        self.more_btn.setProperty("class", "header_action_btn")
        self.more_btn.setFixedSize(28, 28)
        self.more_btn.setCursor(Qt.PointingHandCursor)
        self.more_btn.clicked.connect(self._show_more_menu)
        header_row.addWidget(self.more_btn)

        layout.addLayout(header_row)

        # 2. Color Swatch Banner (shown only when content is HEX/RGB color)
        self.color_banner = QFrame()
        self.color_banner.setFixedHeight(52)
        color_layout = QHBoxLayout(self.color_banner)
        color_layout.setContentsMargins(14, 6, 14, 6)
        self.color_hex_label = QLabel("")
        self.color_hex_label.setStyleSheet("font-weight: 700; font-size: 14px;")
        color_layout.addWidget(self.color_hex_label)
        color_layout.addStretch()
        layout.addWidget(self.color_banner)
        self.color_banner.hide()

        # 3. Main Preview Container (Code/Text Box or Image)
        self.preview_card = QFrame()
        self.preview_card.setObjectName("code_preview_card")
        card_layout = QHBoxLayout(self.preview_card)
        card_layout.setContentsMargins(12, 12, 12, 12)
        card_layout.setSpacing(12)

        self.line_numbers = QLabel("1")
        self.line_numbers.setAlignment(Qt.AlignTop | Qt.AlignRight)
        self.line_numbers.setStyleSheet("color: #94A3B8; font-family: monospace; font-size: 12px;")
        card_layout.addWidget(self.line_numbers)

        self.editor = QPlainTextEdit()
        self.editor.setObjectName("clean_editor")
        self.editor.setReadOnly(True)
        self.highlighter = CodeSyntaxHighlighter(self.editor.document(), language="Python")
        card_layout.addWidget(self.editor, stretch=1)

        layout.addWidget(self.preview_card, stretch=1)

        # Image view container
        self.image_container = QScrollArea()
        self.image_container.setWidgetResizable(True)
        self.image_container.setStyleSheet("background: transparent; border: 1px solid #E2E8F0; border-radius: 12px;")
        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_container.setWidget(self.image_label)
        layout.addWidget(self.image_container, stretch=1)
        self.image_container.hide()

        # 4. Trash Restore Bar (only shown for items in Trash)
        self.trash_bar = QWidget()
        trash_layout = QHBoxLayout(self.trash_bar)
        trash_layout.setContentsMargins(0, 0, 0, 0)
        trash_layout.setSpacing(8)
        self.restore_btn = QPushButton(tr("restore", self.lang))
        self.restore_btn.setProperty("class", "primary_btn")
        self.restore_btn.setCursor(Qt.PointingHandCursor)
        self.restore_btn.clicked.connect(self._on_restore_clicked)
        trash_layout.addWidget(self.restore_btn)

        self.perm_del_btn = QPushButton(tr("delete_perm", self.lang))
        self.perm_del_btn.setProperty("class", "danger_btn")
        self.perm_del_btn.setCursor(Qt.PointingHandCursor)
        self.perm_del_btn.clicked.connect(self._on_perm_delete_clicked)
        trash_layout.addWidget(self.perm_del_btn)
        trash_layout.addStretch()
        layout.addWidget(self.trash_bar)
        self.trash_bar.hide()

        # 5. Tags Row
        self.tags_widget = QWidget()
        self.tags_layout = QHBoxLayout(self.tags_widget)
        self.tags_layout.setContentsMargins(0, 0, 0, 0)
        self.tags_layout.setSpacing(6)
        layout.addWidget(self.tags_widget)

    def update_language(self, lang: str) -> None:
        self.lang = lang
        self.edit_btn.setToolTip(tr("save" if self._is_editing else "edit", lang))
        self.restore_btn.setText(tr("restore", lang))
        self.perm_del_btn.setText(tr("delete_perm", lang))
        if self.current_item:
            self._rebuild_tags(self.current_item)

    def display_item(self, item: Optional[ClipboardItem]) -> None:
        self._set_edit_mode(False)
        self.current_item = item
        if not item:
            self.type_badge.setText(tr("no_selection", self.lang))
            self.editor.clear()
            self.line_numbers.setText("")
            self.fav_btn.setText("☆")
            self.color_banner.hide()
            self.trash_bar.hide()
            self.tags_widget.hide()
            self.edit_btn.setEnabled(False)
            return

        self.edit_btn.setEnabled(item.content_type != ContentType.IMAGE and not item.deleted_at)
        self.trash_bar.setVisible(item.deleted_at is not None)
        self.tags_widget.setVisible(item.deleted_at is None and not item.is_encrypted)

        self.fav_btn.setText("★" if item.is_favorite else "☆")
        self.fav_btn.setStyleSheet(
            f"color: {'#F59E0B' if item.is_favorite else '#64748B'}; font-size: 15px;"
        )

        # Badge text
        if item.content_type == ContentType.CODE:
            lang = item.extra_metadata.get("language", "Code")
            self.type_badge.setText(f"</> {lang}")
        elif item.content_type == ContentType.URL:
            self.type_badge.setText("🔗 Link")
        elif item.content_type == ContentType.IMAGE:
            self.type_badge.setText("🖼️ Image")
        elif item.content_type == ContentType.COMMAND:
            self.type_badge.setText(">_ Command")
        elif item.content_type in (ContentType.FILE_PATH, ContentType.FILE_LIST):
            self.type_badge.setText("📁 Files")
        else:
            self.type_badge.setText(f"📄 {item.category_name}")

        # Color swatch banner
        color_hex = extract_color_hex(item.text_content)
        if color_hex:
            r, g, b = int(color_hex[1:3], 16), int(color_hex[3:5], 16), int(color_hex[5:7], 16)
            luminance = 0.299 * r + 0.587 * g + 0.114 * b
            fg = "#111827" if luminance > 150 else "#FFFFFF"
            self.color_banner.setStyleSheet(
                f"background-color: {color_hex}; border-radius: 12px; border: 1px solid rgba(0,0,0,0.1);"
            )
            self.color_hex_label.setText(f"Color • {color_hex}  (rgb({r}, {g}, {b}))")
            self.color_hex_label.setStyleSheet(f"color: {fg}; font-weight: 700; font-size: 13px;")
            self.color_banner.show()
        else:
            self.color_banner.hide()

        # Content display
        if item.content_type == ContentType.IMAGE and item.image_path:
            self.preview_card.hide()
            self.image_container.show()
            img_path = self.image_storage.get_image_path(item.image_path)
            if img_path and Path(img_path).exists():
                pix = QPixmap(str(img_path))
                self.image_label.setPixmap(pix.scaled(320, 260, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            else:
                self.image_label.setText(tr("img_missing", self.lang))
        else:
            self.image_container.hide()
            self.preview_card.show()
            text = item.text_content or ""
            self.editor.setPlainText(text)
            line_count = len(text.splitlines()) or 1
            self.line_numbers.setText("\n".join(str(i) for i in range(1, line_count + 1)))
            lang = item.extra_metadata.get("language", "Python")
            self.highlighter.set_language(lang)

        self._rebuild_tags(item)

    def _rebuild_tags(self, item: ClipboardItem) -> None:
        while self.tags_layout.count():
            child = self.tags_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        for tag in item.tags:
            pill = QPushButton(f"#{tag} ×")
            pill.setProperty("class", "tag_pill")
            pill.setCursor(Qt.PointingHandCursor)
            pill.clicked.connect(lambda checked=False, t=tag: self.tag_removed.emit(item.id, t))
            self.tags_layout.addWidget(pill)

        add_btn = QPushButton(tr("add_tag", self.lang))
        add_btn.setProperty("class", "tag_pill")
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.clicked.connect(self._prompt_add_tag)
        self.tags_layout.addWidget(add_btn)
        self.tags_layout.addStretch()

    def _prompt_add_tag(self) -> None:
        if not self.current_item:
            return
        name, ok = QInputDialog.getText(self, tr("add_tag", self.lang), tr("tag_prompt", self.lang))
        if ok and name.strip():
            self.tag_added.emit(self.current_item.id, name.strip())

    def _toggle_edit_mode(self) -> None:
        if not self.current_item or self.current_item.content_type == ContentType.IMAGE:
            return
        if self._is_editing:
            new_text = self.editor.toPlainText()
            self._set_edit_mode(False)
            if new_text != (self.current_item.text_content or ""):
                self.text_edited.emit(self.current_item.id, new_text)
        else:
            self._set_edit_mode(True)

    def _set_edit_mode(self, enabled: bool) -> None:
        self._is_editing = enabled
        self.editor.setReadOnly(not enabled)
        self.edit_btn.setText("💾" if enabled else "✏️")
        self.edit_btn.setToolTip(tr("save" if enabled else "edit", self.lang))
        if enabled:
            self.editor.setFocus()

    def _apply_transform(self, fn) -> None:
        if not self.current_item or not self.current_item.text_content:
            return
        try:
            transformed = fn(self.current_item.text_content)
            self.editor.setPlainText(transformed)
            self.text_edited.emit(self.current_item.id, transformed)
        except Exception as e:
            QMessageBox.warning(
                self,
                tr("transforms", self.lang),
                tr("transform_failed", self.lang).format(err=e),
            )

    def _on_copy_clicked(self) -> None:
        if self.current_item:
            self.copy_requested.emit(self.current_item)

    def _on_fav_clicked(self) -> None:
        if self.current_item:
            self.favorite_toggled.emit(self.current_item.id)

    def _on_restore_clicked(self) -> None:
        if self.current_item:
            self.restore_requested.emit(self.current_item.id)

    def _on_perm_delete_clicked(self) -> None:
        if self.current_item:
            self.permanent_delete_requested.emit(self.current_item.id)

    def _show_more_menu(self) -> None:
        if not self.current_item:
            return
        menu = QMenu(self)

        if self.current_item.content_type == ContentType.URL:
            open_url_act = menu.addAction(tr("open_browser", self.lang))
            open_url_act.triggered.connect(self._open_url)

        if self.current_item.content_type == ContentType.IMAGE:
            save_img_act = menu.addAction(tr("save_image_as", self.lang))
            save_img_act.triggered.connect(self._save_image)
        elif self.current_item.text_content and not self.current_item.deleted_at:
            copy_plain = menu.addAction(tr("copy_plain", self.lang))
            copy_plain.triggered.connect(lambda: self.copy_plain_requested.emit(self.current_item))

            transform_menu = menu.addMenu(f"✨ {tr('transforms', self.lang)}")
            transform_menu.addAction("UPPERCASE", lambda: self._apply_transform(TextTransforms.to_upper))
            transform_menu.addAction("lowercase", lambda: self._apply_transform(TextTransforms.to_lower))
            transform_menu.addAction("Title Case", lambda: self._apply_transform(TextTransforms.to_title))
            transform_menu.addAction("Trim Whitespace", lambda: self._apply_transform(TextTransforms.trim_whitespace))
            transform_menu.addSeparator()
            transform_menu.addAction("Pretty JSON", lambda: self._apply_transform(TextTransforms.pretty_json))
            transform_menu.addAction("Minify JSON", lambda: self._apply_transform(TextTransforms.minify_json))
            transform_menu.addSeparator()
            transform_menu.addAction("Base64 Encode", lambda: self._apply_transform(TextTransforms.base64_encode))
            transform_menu.addAction("Base64 Decode", lambda: self._apply_transform(TextTransforms.base64_decode))
            transform_menu.addAction("URL Encode", lambda: self._apply_transform(TextTransforms.url_encode))
            transform_menu.addAction("URL Decode", lambda: self._apply_transform(TextTransforms.url_decode))

        menu.addSeparator()
        if self.current_item.deleted_at:
            restore_act = menu.addAction(f"♻️ {tr('restore', self.lang)}")
            restore_act.triggered.connect(self._on_restore_clicked)
            del_act = menu.addAction(f"🗑️ {tr('delete_perm', self.lang)}")
            del_act.triggered.connect(self._on_perm_delete_clicked)
        else:
            del_act = menu.addAction(f"🗑️ {tr('delete_item', self.lang)}")
            del_act.triggered.connect(lambda: self.delete_requested.emit(self.current_item.id))

        menu.exec(self.more_btn.mapToGlobal(self.more_btn.rect().bottomLeft()))

    def _open_url(self) -> None:
        if self.current_item and self.current_item.text_content:
            url = self.current_item.text_content.strip()
            if not url.startswith(("http://", "https://")):
                url = "https://" + url
            QDesktopServices.openUrl(QUrl(url))

    def _save_image(self) -> None:
        if not self.current_item or not self.current_item.image_path:
            return
        img_path = self.image_storage.get_image_path(self.current_item.image_path)
        if not img_path:
            return
        dest, _ = QFileDialog.getSaveFileName(self, "Save Image", f"clip_{self.current_item.id[:8]}.png", "Images (*.png *.jpg)")
        if dest:
            import shutil
            shutil.copy2(img_path, dest)
