"""Global system-wide hotkey listener using native OS APIs."""

import ctypes
import ctypes.wintypes
import logging
import sys
from typing import Callable, Optional
from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Signal
from PySide6.QtWidgets import QApplication

logger = logging.getLogger(__name__)

WM_HOTKEY = 0x0312
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_NOREPEAT = 0x4000
VK_V = 0x56
HOTKEY_ID_QUICK_PASTE = 1001


class _WinHotkeyEventFilter(QAbstractNativeEventFilter):
    """Intercepts Windows WM_HOTKEY messages from the Qt event loop."""

    def __init__(self, on_hotkey: Callable[[int], None]):
        super().__init__()
        self._on_hotkey = on_hotkey

    def nativeEventFilter(self, eventType, message):
        if eventType in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            try:
                msg = ctypes.wintypes.MSG.from_address(int(message))
                if msg.message == WM_HOTKEY:
                    self._on_hotkey(int(msg.wParam))
                    return True, 0
            except Exception as e:
                logger.debug("Native hotkey event parse error: %s", e)
        return False, 0


class ShortcutService(QObject):
    """Manages global OS hotkeys (Ctrl+Shift+V) so Quick Paste works from any app."""

    quick_paste_triggered = Signal()

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._event_filter: Optional[_WinHotkeyEventFilter] = None
        self._is_registered = False

    def register_quick_paste(self, callback: Callable) -> bool:
        """Connect callback and register OS-level global shortcut (Ctrl+Shift+V)."""
        self.quick_paste_triggered.connect(callback)

        if sys.platform == "win32":
            return self._register_windows_hotkey()
        logger.info("Global OS hotkey registration relies on window/DE shortcuts on %s.", sys.platform)
        return False

    def _register_windows_hotkey(self) -> bool:
        try:
            user32 = ctypes.windll.user32
            mods = MOD_CONTROL | MOD_SHIFT | MOD_NOREPEAT
            ok = user32.RegisterHotKey(None, HOTKEY_ID_QUICK_PASTE, mods, VK_V)
            if ok:
                app = QApplication.instance()
                if app:
                    self._event_filter = _WinHotkeyEventFilter(self._handle_hotkey_id)
                    app.installNativeEventFilter(self._event_filter)
                self._is_registered = True
                logger.info("Registered Windows global hotkey: Ctrl+Shift+V")
                return True
            logger.warning("Could not register Windows global hotkey Ctrl+Shift+V (may be in use).")
        except Exception as e:
            logger.warning("Windows global hotkey setup error: %s", e)
        return False

    def _handle_hotkey_id(self, hotkey_id: int) -> None:
        if hotkey_id == HOTKEY_ID_QUICK_PASTE:
            self.quick_paste_triggered.emit()

    def unregister_all(self) -> None:
        """Unregister global hotkeys cleanly on exit."""
        if sys.platform == "win32" and self._is_registered:
            try:
                ctypes.windll.user32.UnregisterHotKey(None, HOTKEY_ID_QUICK_PASTE)
                app = QApplication.instance()
                if app and self._event_filter:
                    app.removeNativeEventFilter(self._event_filter)
                self._is_registered = False
                logger.info("Unregistered Windows global hotkey.")
            except Exception as e:
                logger.debug("Error unregistering Windows hotkey: %s", e)
