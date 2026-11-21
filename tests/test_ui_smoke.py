"""Smoke tests for PySide6 UI components instantiation, theming, and signals."""

from PySide6.QtWidgets import QApplication
import pytest

from openclipboard.config import AppSettings
from openclipboard.constants import ContentType
from openclipboard.core.cleanup_manager import CleanupManager
from openclipboard.core.clipboard_monitor import ClipboardMonitor
from openclipboard.database.connection import DatabaseManager
from openclipboard.database.models import ClipboardItem
from openclipboard.database.repository import ClipboardRepository
from openclipboard.main import create_app_icon
from openclipboard.storage.backup_manager import BackupManager
from openclipboard.storage.image_storage import ImageStorageManager
from openclipboard.ui.clipboard_card import ClipboardCardWidget
from openclipboard.ui.detail_panel import DetailPanelWidget
from openclipboard.ui.main_window import MainWindow
from openclipboard.ui.quick_paste import QuickPasteDialog
from openclipboard.ui.settings_window import SettingsDialog
from openclipboard.ui.sidebar import SidebarWidget


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if not app:
        app = QApplication([])
    return app


@pytest.fixture
def app_context(tmp_path, qapp):
    db_mgr = DatabaseManager(":memory:")
    repo = ClipboardRepository(db_mgr)
    img_storage = ImageStorageManager(tmp_path / "images")
    settings = AppSettings(data_dir=str(tmp_path))
    monitor = ClipboardMonitor(repo, img_storage, settings)
    cleanup = CleanupManager(repo, img_storage, settings)
    backup = BackupManager(repo, tmp_path / "images", tmp_path / "backups")
    return repo, img_storage, monitor, cleanup, backup, settings


def test_vector_app_icon(qapp):
    icon = create_app_icon()
    assert not icon.isNull()


def test_sidebar_instantiation(qapp):
    sidebar = SidebarWidget()
    assert sidebar.width() == 64
    sidebar.update_language("tr")
    assert sidebar.settings_btn.toolTip() == "Ayarlar"


def test_card_instantiation_and_selection(app_context):
    repo, img_storage, _, _, _, _ = app_context
    item = ClipboardItem(
        content_type=ContentType.PLAIN_TEXT,
        text_content="#7C3AED",
        content_hash="card_hash_1",
    )
    card = ClipboardCardWidget(item=item, image_storage=img_storage, is_selected=False)
    assert card.is_selected is False
    card.set_selected(True)
    assert card.is_selected is True


def test_detail_panel_and_color_banner(app_context):
    repo, img_storage, _, _, _, _ = app_context
    detail = DetailPanelWidget(image_storage=img_storage)
    code_item = ClipboardItem(
        content_type=ContentType.CODE,
        text_content="def foo():\n    return 42",
        content_hash="code_hash_1",
        extra_metadata={"language": "Python"},
        tags=["python", "util"],
    )
    detail.display_item(code_item)
    assert detail.editor.toPlainText() == code_item.text_content
    assert detail.color_banner.isHidden()

    color_item = ClipboardItem(
        content_type=ContentType.PLAIN_TEXT,
        text_content="#7C3AED",
        content_hash="color_hash_1",
    )
    detail.display_item(color_item)
    assert not detail.color_banner.isHidden()


def test_quick_paste_dialog(app_context):
    repo, _, _, _, _, _ = app_context
    dlg = QuickPasteDialog(repository=repo, theme="dark")
    assert dlg.width() == 580
    assert dlg.height() == 420
    dlg.apply_theme("light")


def test_settings_dialog(app_context):
    repo, _, _, _, backup, settings = app_context
    settings.language = "tr"
    dlg = SettingsDialog(settings=settings, repository=repo, backup_manager=backup)
    assert dlg.tabs.count() == 6
    assert dlg.windowTitle() == "OpenClipboard - Ayarlar"
    assert dlg.tabs.tabText(0) == "Genel"


def test_main_window_instantiation_and_themes(app_context):
    repo, img_storage, monitor, cleanup, backup, settings = app_context
    win = MainWindow(
        repository=repo,
        image_storage=img_storage,
        clipboard_monitor=monitor,
        cleanup_manager=cleanup,
        backup_manager=backup,
        settings=settings,
    )
    assert win.windowTitle().startswith("OpenClipboard")

    # Test switching theme and language cleanly
    settings.theme = "dark"
    settings.language = "tr"
    win.apply_theme()
    win.apply_language()
    assert win.search_input.placeholderText() == "Panoda ara..."
