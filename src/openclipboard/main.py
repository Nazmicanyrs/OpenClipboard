"""Application entry point with single-instance guard, vector tray icon, and global hotkeys."""

import logging
from pathlib import Path
import sys

# Ensure src/ directory is on sys.path when executed directly
_src_dir = Path(__file__).resolve().parent.parent
if str(_src_dir) not in sys.path:
    sys.path.insert(0, str(_src_dir))

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from openclipboard import __app_name__, __version__
from openclipboard.config import AppSettings
from openclipboard.core.cleanup_manager import CleanupManager
from openclipboard.core.clipboard_monitor import ClipboardMonitor
from openclipboard.database.connection import DatabaseManager
from openclipboard.database.repository import ClipboardRepository
from openclipboard.services.i18n import tr
from openclipboard.services.shortcut_service import ShortcutService
from openclipboard.storage.backup_manager import BackupManager
from openclipboard.storage.image_storage import ImageStorageManager
from openclipboard.ui.main_window import MainWindow

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("OpenClipboard")

SINGLE_INSTANCE_KEY = "OpenClipboard_SingleInstance_v1"


def create_app_icon() -> QIcon:
    """Draw a crisp vector purple clipboard icon for taskbar and system tray."""
    pix = QPixmap(64, 64)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)

    # Rounded purple background
    painter.setBrush(QColor("#7C3AED"))
    painter.setPen(Qt.NoPen)
    painter.drawRoundedRect(QRectF(4, 4, 56, 56), 14, 14)

    # White clipboard outline
    pen = QPen(QColor("#FFFFFF"), 4)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    painter.drawRoundedRect(QRectF(18, 18, 28, 32), 5, 5)
    painter.drawRoundedRect(QRectF(25, 13, 14, 8), 3, 3)

    painter.end()
    return QIcon(pix)


def notify_running_instance() -> bool:
    """Return True if another OpenClipboard instance is already running and was signaled."""
    socket = QLocalSocket()
    socket.connectToServer(SINGLE_INSTANCE_KEY)
    if socket.waitForConnected(200):
        socket.write(b"SHOW")
        socket.flush()
        socket.waitForBytesWritten(200)
        socket.disconnectFromServer()
        return True
    return False


def start_single_instance_server(window: MainWindow) -> QLocalServer:
    """Listen for secondary launches and bring existing window to front."""
    QLocalServer.removeServer(SINGLE_INSTANCE_KEY)
    server = QLocalServer(window)
    server.listen(SINGLE_INSTANCE_KEY)

    def _on_new_connection():
        conn = server.nextPendingConnection()
        if conn and conn.waitForReadyRead(200):
            _ = conn.readAll()
            window.show()
            window.raise_()
            window.activateWindow()
        if conn:
            conn.close()

    server.newConnection.connect(_on_new_connection)
    return server


def create_tray_icon(app: QApplication, window: MainWindow, app_icon: QIcon) -> QSystemTrayIcon:
    """Create localized system tray icon and context menu."""
    lang = window.settings.language
    tray = QSystemTrayIcon(window)
    tray.setIcon(app_icon)
    tray.setToolTip("OpenClipboard — Your History. Your Control.")

    menu = QMenu()

    show_act = QAction(tr("tray_open", lang), window)
    show_act.triggered.connect(lambda: (window.show(), window.raise_(), window.activateWindow()))
    menu.addAction(show_act)

    quick_act = QAction(tr("tray_quick", lang), window)
    quick_act.triggered.connect(window.quick_paste_dialog.show_centered)
    menu.addAction(quick_act)

    mini_act = QAction(tr("tray_mini", lang), window)
    mini_act.triggered.connect(window.toggle_mini_mode)
    menu.addAction(mini_act)

    menu.addSeparator()

    private_act = QAction(tr("tray_private", lang), window)
    private_act.setCheckable(True)
    private_act.setChecked(window.settings.private_mode)

    def _toggle_private(checked: bool):
        window.settings.private_mode = checked
        window.settings.save()
        logger.info("Private mode set to: %s", checked)

    private_act.toggled.connect(_toggle_private)
    menu.addAction(private_act)

    menu.addSeparator()

    quit_act = QAction(tr("tray_quit", lang), window)
    quit_act.triggered.connect(app.quit)
    menu.addAction(quit_act)

    tray.setContextMenu(menu)
    tray.activated.connect(
        lambda reason: (
            (window.show(), window.raise_(), window.activateWindow())
            if reason == QSystemTrayIcon.DoubleClick
            else None
        )
    )
    return tray


def main() -> int:
    """Initialize application context and launch main window loop."""
    app = QApplication(sys.argv)
    app.setApplicationName(__app_name__)
    app.setApplicationVersion(__version__)
    app.setQuitOnLastWindowClosed(False)

    # Single-instance check
    if notify_running_instance():
        logger.info("Existing OpenClipboard instance detected; brought to front.")
        return 0

    app_icon = create_app_icon()
    app.setWindowIcon(app_icon)

    # 1. Load settings
    settings = AppSettings.load()

    # 2. Initialize database and storage
    db_manager = DatabaseManager(settings.db_path)
    repository = ClipboardRepository(db_manager)
    image_storage = ImageStorageManager(settings.images_dir)
    backup_manager = BackupManager(repository, settings.images_dir, settings.backups_dir)

    # 3. Core processing
    cleanup_manager = CleanupManager(repository, image_storage, settings)
    clipboard_monitor = ClipboardMonitor(repository, image_storage, settings)

    # 4. Main UI
    window = MainWindow(
        repository=repository,
        image_storage=image_storage,
        clipboard_monitor=clipboard_monitor,
        cleanup_manager=cleanup_manager,
        backup_manager=backup_manager,
        settings=settings,
    )
    window.setWindowIcon(app_icon)

    # Keep reference to single-instance server
    _instance_server = start_single_instance_server(window)

    # 5. System Tray + Sensitive Data Notifications
    tray = create_tray_icon(app, window, app_icon)
    tray.show()

    def _notify_sensitive(s_type: str, description: str):
        if settings.warn_on_sensitive_data and tray.isSystemTrayAvailable():
            tray.showMessage(
                tr("sensitive_blocked_title", settings.language),
                f"{tr('sensitive_blocked_body', settings.language)}: {description}",
                QSystemTrayIcon.Warning,
                3500,
            )

    clipboard_monitor.sensitive_data_blocked.connect(_notify_sensitive)

    # 6. Global System-Wide Hotkey (Ctrl+Shift+V)
    shortcut_service = ShortcutService(window)
    shortcut_service.register_quick_paste(window.quick_paste_dialog.show_centered)
    app.aboutToQuit.connect(shortcut_service.unregister_all)

    # 7. Start monitoring and scheduled cleanup
    clipboard_monitor.start()

    cleanup_manager.run_cleanup()
    cleanup_timer = QTimer()
    cleanup_timer.setInterval(4 * 60 * 60 * 1000)
    cleanup_timer.timeout.connect(cleanup_manager.run_cleanup)
    cleanup_timer.start()

    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
