"""Windows-specific platform adapter using standard ctypes and winreg."""

import ctypes
import ctypes.wintypes
import logging
import os
import sys
from pathlib import Path
from typing import Optional

from openclipboard.platform.base import PlatformAdapter

logger = logging.getLogger(__name__)


class WindowsPlatformAdapter(PlatformAdapter):
    """Windows API integration for foreground process, startup registry, and keystroke dispatch."""

    RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
    APP_REG_NAME = "OpenClipboard"

    def __init__(self):
        self.user32 = getattr(ctypes.windll, "user32", None)
        self.kernel32 = getattr(ctypes.windll, "kernel32", None)

    def get_active_window_title(self) -> Optional[str]:
        if not self.user32:
            return None
        try:
            hwnd = self.user32.GetForegroundWindow()
            if not hwnd:
                return None
            length = self.user32.GetWindowTextLengthW(hwnd)
            if length == 0:
                return None
            buffer = ctypes.create_unicode_buffer(length + 1)
            self.user32.GetWindowTextW(hwnd, buffer, length + 1)
            return buffer.value
        except Exception as e:
            logger.debug("Failed getting active window title: %s", e)
            return None

    def get_active_process_name(self) -> Optional[str]:
        if not self.user32 or not self.kernel32:
            return None
        try:
            hwnd = self.user32.GetForegroundWindow()
            if not hwnd:
                return None
            pid = ctypes.wintypes.DWORD()
            self.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if not pid.value:
                return None

            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            h_process = self.kernel32.OpenProcess(
                PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value
            )
            if not h_process:
                return None

            try:
                buffer = ctypes.create_unicode_buffer(1024)
                size = ctypes.wintypes.DWORD(1024)
                success = self.kernel32.QueryFullProcessImageNameW(
                    h_process, 0, buffer, ctypes.byref(size)
                )
                if success:
                    return os.path.basename(buffer.value)
            finally:
                self.kernel32.CloseHandle(h_process)
        except Exception as e:
            logger.debug("Failed retrieving process name: %s", e)
        return None

    def trigger_system_paste(self) -> bool:
        if not self.user32:
            return False
        try:
            VK_CONTROL = 0x11
            VK_V = 0x56
            KEYEVENTF_KEYUP = 0x0002

            self.user32.keybd_event(VK_CONTROL, 0, 0, 0)
            self.user32.keybd_event(VK_V, 0, 0, 0)
            self.user32.keybd_event(VK_V, 0, KEYEVENTF_KEYUP, 0)
            self.user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
            return True
        except Exception as e:
            logger.error("Failed simulating Windows paste: %s", e)
            return False

    def set_startup_enabled(self, enabled: bool) -> bool:
        """Configure HKCU Run key for Windows login startup."""
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, self.RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE
            ) as key:
                if enabled:
                    if getattr(sys, "frozen", False):
                        cmd = f'"{sys.executable}"'
                    else:
                        run_script = Path(__file__).resolve().parents[3] / "run.py"
                        pythonw = Path(sys.executable).with_name("pythonw.exe")
                        exe = str(pythonw) if pythonw.exists() else sys.executable
                        cmd = f'"{exe}" "{run_script}"'
                    winreg.SetValueEx(key, self.APP_REG_NAME, 0, winreg.REG_SZ, cmd)
                else:
                    try:
                        winreg.DeleteValue(key, self.APP_REG_NAME)
                    except FileNotFoundError:
                        pass
            return True
        except Exception as e:
            logger.warning("Failed updating Windows startup registry: %s", e)
            return False
