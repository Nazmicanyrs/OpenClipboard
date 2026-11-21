"""Settings dialog with full English/Turkish localization, startup sync, and backup tools."""

import logging
from pathlib import Path
from typing import Optional
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from openclipboard.config import AppSettings
from openclipboard.constants import RetentionPeriod
from openclipboard.database.repository import ClipboardRepository
from openclipboard.platform import get_platform_adapter
from openclipboard.services.i18n import tr
from openclipboard.storage.backup_manager import BackupManager
from openclipboard.ui.styles.theme import get_stylesheet

logger = logging.getLogger(__name__)


class SettingsDialog(QDialog):
    """Complete localized application settings dialog."""

    settings_updated = Signal()

    def __init__(
        self,
        settings: AppSettings,
        repository: ClipboardRepository,
        backup_manager: BackupManager,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.settings = settings
        self.repository = repository
        self.backup_manager = backup_manager
        self.platform_adapter = get_platform_adapter()
        self.lang = settings.language

        self.setWindowTitle(tr("settings_title", self.lang))
        self.resize(620, 540)
        self.setStyleSheet(get_stylesheet(self.settings.theme))
        self._init_ui()

    def _t(self, key: str) -> str:
        return tr(key, self.lang)

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        self.tabs = QTabWidget()

        self.tabs.addTab(self._create_general_tab(), self._t("tab_general"))
        self.tabs.addTab(self._create_history_tab(), self._t("tab_history"))
        self.tabs.addTab(self._create_privacy_tab(), self._t("tab_privacy"))
        self.tabs.addTab(self._create_shortcuts_tab(), self._t("tab_shortcuts"))
        self.tabs.addTab(self._create_storage_tab(), self._t("tab_storage"))
        self.tabs.addTab(self._create_advanced_tab(), self._t("tab_advanced"))

        layout.addWidget(self.tabs)

        btn_row = QHBoxLayout()
        btn_row.addStretch()

        save_btn = QPushButton(self._t("save_close"))
        save_btn.setProperty("class", "primary_btn")
        save_btn.clicked.connect(self._save_and_close)
        btn_row.addWidget(save_btn)

        cancel_btn = QPushButton(self._t("cancel"))
        cancel_btn.setProperty("class", "secondary_btn")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        layout.addLayout(btn_row)

    def _create_general_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        form = QFormLayout()
        form.setSpacing(12)

        self.theme_combo = QComboBox()
        self.theme_combo.addItem(self._t("theme_light"), "light")
        self.theme_combo.addItem(self._t("theme_dark"), "dark")
        t_idx = self.theme_combo.findData(self.settings.theme if self.settings.theme in ("light", "dark") else "light")
        if t_idx >= 0:
            self.theme_combo.setCurrentIndex(t_idx)
        form.addRow(self._t("lbl_theme"), self.theme_combo)

        self.lang_combo = QComboBox()
        self.lang_combo.addItem("English (en)", "en")
        self.lang_combo.addItem("Türkçe (tr)", "tr")
        idx = self.lang_combo.findData(self.settings.language)
        if idx >= 0:
            self.lang_combo.setCurrentIndex(idx)
        form.addRow(self._t("lbl_lang"), self.lang_combo)

        self.tray_check = QCheckBox(self._t("chk_tray"))
        self.tray_check.setChecked(self.settings.close_to_tray)
        form.addRow("", self.tray_check)

        self.startup_check = QCheckBox(self._t("chk_startup"))
        self.startup_check.setChecked(self.settings.startup_with_system)
        form.addRow("", self.startup_check)

        layout.addLayout(form)
        layout.addStretch()
        return widget

    def _create_history_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        form = QFormLayout()
        form.setSpacing(12)

        self.max_items_spin = QSpinBox()
        self.max_items_spin.setRange(100, 100000)
        self.max_items_spin.setValue(self.settings.max_history_items)
        form.addRow(self._t("lbl_max_items"), self.max_items_spin)

        self.retention_combo = QComboBox()
        for r in RetentionPeriod:
            self.retention_combo.addItem(self._t(f"ret_{r.value}"), r.value)
        idx = self.retention_combo.findData(self.settings.retention_period.value)
        if idx >= 0:
            self.retention_combo.setCurrentIndex(idx)
        form.addRow(self._t("lbl_retention"), self.retention_combo)

        self.dup_check = QCheckBox(self._t("chk_dups"))
        self.dup_check.setChecked(self.settings.ignore_duplicates)
        form.addRow("", self.dup_check)

        self.save_images_check = QCheckBox(self._t("chk_save_imgs"))
        self.save_images_check.setChecked(self.settings.save_images)
        form.addRow("", self.save_images_check)

        self.max_img_size_spin = QSpinBox()
        self.max_img_size_spin.setRange(1, 100)
        self.max_img_size_spin.setValue(self.settings.max_image_size_mb)
        self.max_img_size_spin.setSuffix(" MB")
        form.addRow(self._t("lbl_max_img"), self.max_img_size_spin)

        layout.addLayout(form)
        layout.addStretch()
        return widget

    def _create_privacy_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(10)

        self.sensitive_check = QCheckBox(self._t("chk_sensitive"))
        self.sensitive_check.setChecked(self.settings.detect_sensitive_data)
        layout.addWidget(self.sensitive_check)

        self.block_sensitive_check = QCheckBox(self._t("chk_block_sensitive"))
        self.block_sensitive_check.setChecked(self.settings.block_sensitive_data)
        layout.addWidget(self.block_sensitive_check)

        ttl_form = QFormLayout()
        self.sensitive_ttl_spin = QSpinBox()
        self.sensitive_ttl_spin.setRange(0, 86400)
        self.sensitive_ttl_spin.setValue(self.settings.auto_delete_sensitive_seconds)
        self.sensitive_ttl_spin.setSuffix(self._t("ttl_suffix"))
        ttl_form.addRow(self._t("lbl_ttl"), self.sensitive_ttl_spin)
        layout.addLayout(ttl_form)

        self.private_mode_check = QCheckBox(self._t("chk_private"))
        self.private_mode_check.setChecked(self.settings.private_mode)
        layout.addWidget(self.private_mode_check)

        app_group = QGroupBox(self._t("grp_excluded"))
        app_layout = QVBoxLayout(app_group)

        self.excluded_list = QListWidget()
        for app in self.settings.excluded_apps:
            self.excluded_list.addItem(app)
        app_layout.addWidget(self.excluded_list)

        btn_row = QHBoxLayout()
        add_app_btn = QPushButton(self._t("btn_add_app"))
        add_app_btn.setProperty("class", "secondary_btn")
        add_app_btn.clicked.connect(self._add_excluded_app)
        btn_row.addWidget(add_app_btn)

        remove_app_btn = QPushButton(self._t("btn_rem_app"))
        remove_app_btn.setProperty("class", "secondary_btn")
        remove_app_btn.clicked.connect(self._remove_excluded_app)
        btn_row.addWidget(remove_app_btn)
        btn_row.addStretch()

        app_layout.addLayout(btn_row)
        layout.addWidget(app_group)

        return widget

    def _create_shortcuts_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        form = QFormLayout()

        self.quick_paste_edit = QLineEdit(self.settings.quick_paste_shortcut)
        self.quick_paste_edit.setReadOnly(True)
        form.addRow(self._t("lbl_sc_qp"), self.quick_paste_edit)

        self.search_shortcut_edit = QLineEdit("Ctrl+K / Ctrl+F")
        self.search_shortcut_edit.setReadOnly(True)
        form.addRow(self._t("lbl_sc_search"), self.search_shortcut_edit)

        quick_num = QLineEdit("Ctrl+1 .. Ctrl+9")
        quick_num.setReadOnly(True)
        form.addRow(self._t("lbl_sc_top9"), quick_num)

        layout.addLayout(form)
        layout.addStretch()
        return widget

    def _create_storage_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(12)

        form = QFormLayout()
        db_label = QLabel(str(self.settings.db_path))
        db_label.setStyleSheet("color: #6B7280; font-family: monospace;")
        form.addRow(self._t("lbl_db_path"), db_label)

        img_label = QLabel(str(self.settings.images_dir))
        img_label.setStyleSheet("color: #6B7280; font-family: monospace;")
        form.addRow(self._t("lbl_img_path"), img_label)
        layout.addLayout(form)

        btn_layout = QVBoxLayout()
        btn_layout.setSpacing(8)

        backup_btn = QPushButton(self._t("btn_backup"))
        backup_btn.setProperty("class", "secondary_btn")
        backup_btn.clicked.connect(self._create_backup)
        btn_layout.addWidget(backup_btn)

        restore_btn = QPushButton(self._t("btn_restore"))
        restore_btn.setProperty("class", "secondary_btn")
        restore_btn.clicked.connect(self._restore_backup)
        btn_layout.addWidget(restore_btn)

        export_btn = QPushButton(self._t("btn_export"))
        export_btn.setProperty("class", "secondary_btn")
        export_btn.clicked.connect(self._export_json)
        btn_layout.addWidget(export_btn)

        import_btn = QPushButton(self._t("btn_import"))
        import_btn.setProperty("class", "secondary_btn")
        import_btn.clicked.connect(self._import_json)
        btn_layout.addWidget(import_btn)

        layout.addLayout(btn_layout)
        layout.addStretch()
        return widget

    def _create_advanced_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(12)

        vacuum_btn = QPushButton(self._t("btn_vacuum"))
        vacuum_btn.setProperty("class", "secondary_btn")
        vacuum_btn.clicked.connect(self._vacuum_db)
        layout.addWidget(vacuum_btn)

        reset_btn = QPushButton(self._t("btn_reset"))
        reset_btn.setProperty("class", "danger_btn")
        reset_btn.clicked.connect(self._reset_defaults)
        layout.addWidget(reset_btn)

        layout.addStretch()
        return widget

    def _add_excluded_app(self) -> None:
        name, ok = QInputDialog.getText(self, self._t("dlg_add_app_title"), self._t("dlg_add_app_body"))
        if ok and name.strip():
            clean_name = name.strip()
            self.excluded_list.addItem(clean_name)
            self.repository.add_excluded_app(clean_name)

    def _remove_excluded_app(self) -> None:
        selected = self.excluded_list.currentItem()
        if selected:
            app_name = selected.text()
            self.excluded_list.takeItem(self.excluded_list.row(selected))
            self.repository.remove_excluded_app(app_name)

    def _create_backup(self) -> None:
        try:
            zip_path = self.backup_manager.create_full_backup()
            QMessageBox.information(
                self,
                self._t("dlg_backup_ok_title"),
                self._t("dlg_backup_ok_body").format(path=zip_path),
            )
        except Exception as e:
            QMessageBox.critical(
                self,
                self._t("dlg_backup_err_title"),
                self._t("dlg_backup_err_body").format(err=e),
            )

    def _restore_backup(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, self._t("dlg_restore_select"), "", "ZIP (*.zip)")
        if path:
            try:
                success = self.backup_manager.restore_from_backup(Path(path))
                if success:
                    QMessageBox.information(self, self._t("dlg_restore_ok_title"), self._t("dlg_restore_ok_body"))
                else:
                    QMessageBox.warning(self, self._t("dlg_restore_fail_title"), self._t("dlg_restore_fail_body"))
            except Exception as e:
                QMessageBox.critical(
                    self,
                    self._t("dlg_restore_err_title"),
                    self._t("dlg_restore_err_body").format(err=e),
                )

    def _export_json(self) -> None:
        dest, _ = QFileDialog.getSaveFileName(self, self._t("dlg_export_title"), "openclipboard_export.json", "JSON (*.json)")
        if dest:
            pwd, ok = QInputDialog.getText(
                self, self._t("dlg_export_pwd_title"), self._t("dlg_export_pwd_body"),
                QLineEdit.Password
            )
            passphrase = pwd if ok and pwd.strip() else None
            try:
                count = self.backup_manager.export_to_json(Path(dest), passphrase=passphrase)
                QMessageBox.information(
                    self,
                    self._t("dlg_export_ok_title"),
                    self._t("dlg_export_ok_body").format(count=count, dest=dest),
                )
            except Exception as e:
                QMessageBox.critical(
                    self,
                    self._t("dlg_export_err_title"),
                    self._t("dlg_export_err_body").format(err=e),
                )

    def _import_json(self) -> None:
        src, _ = QFileDialog.getOpenFileName(self, self._t("dlg_import_title"), "", "JSON (*.json)")
        if src:
            pwd, ok = QInputDialog.getText(
                self, self._t("dlg_import_pwd_title"), self._t("dlg_import_pwd_body"),
                QLineEdit.Password
            )
            passphrase = pwd if ok and pwd.strip() else None
            try:
                count = self.backup_manager.import_from_json(Path(src), passphrase=passphrase)
                QMessageBox.information(
                    self,
                    self._t("dlg_import_ok_title"),
                    self._t("dlg_import_ok_body").format(count=count),
                )
                self.settings_updated.emit()
            except Exception as e:
                QMessageBox.critical(
                    self,
                    self._t("dlg_import_err_title"),
                    self._t("dlg_import_err_body").format(err=e),
                )

    def _vacuum_db(self) -> None:
        try:
            with self.repository.db_manager.get_connection() as conn:
                conn.execute("VACUUM;")
            QMessageBox.information(self, self._t("dlg_vacuum_ok_title"), self._t("dlg_vacuum_ok_body"))
        except Exception as e:
            QMessageBox.critical(
                self,
                self._t("dlg_vacuum_err_title"),
                self._t("dlg_vacuum_err_body").format(err=e),
            )

    def _reset_defaults(self) -> None:
        reply = QMessageBox.question(
            self, self._t("dlg_reset_title"), self._t("dlg_reset_confirm"),
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            defaults = AppSettings(data_dir=self.settings.data_dir)
            for field_name in AppSettings.model_fields:
                setattr(self.settings, field_name, getattr(defaults, field_name))
            self.settings.save()
            self.settings_updated.emit()
            QMessageBox.information(self, self._t("dlg_reset_title"), self._t("dlg_reset_done"))
            self.accept()

    def _save_and_close(self) -> None:
        self.settings.theme = self.theme_combo.currentData() or "light"
        self.settings.language = self.lang_combo.currentData() or "en"
        self.settings.close_to_tray = self.tray_check.isChecked()

        new_startup = self.startup_check.isChecked()
        if new_startup != self.settings.startup_with_system:
            self.platform_adapter.set_startup_enabled(new_startup)
        self.settings.startup_with_system = new_startup

        self.settings.max_history_items = self.max_items_spin.value()
        self.settings.retention_period = RetentionPeriod(self.retention_combo.currentData())
        self.settings.ignore_duplicates = self.dup_check.isChecked()
        self.settings.save_images = self.save_images_check.isChecked()
        self.settings.max_image_size_mb = self.max_img_size_spin.value()
        self.settings.detect_sensitive_data = self.sensitive_check.isChecked()
        self.settings.block_sensitive_data = self.block_sensitive_check.isChecked()
        self.settings.auto_delete_sensitive_seconds = self.sensitive_ttl_spin.value()
        self.settings.private_mode = self.private_mode_check.isChecked()

        apps = [self.excluded_list.item(i).text() for i in range(self.excluded_list.count())]
        self.settings.excluded_apps = apps

        self.settings.save()
        self.settings_updated.emit()
        self.accept()
