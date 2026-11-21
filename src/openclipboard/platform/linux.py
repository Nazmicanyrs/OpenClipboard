"""Linux platform adapter with X11, Wayland, and XDG autostart support."""

import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

from openclipboard.platform.base import PlatformAdapter

logger = logging.getLogger(__name__)


class LinuxPlatformAdapter(PlatformAdapter):
    """Linux platform adapter with xdotool / ydotool fallback."""

    def __init__(self):
        self.is_wayland = bool(os.environ.get("WAYLAND_DISPLAY"))
        self.has_xdotool = bool(shutil.which("xdotool"))
        self.has_ydotool = bool(shutil.which("ydotool"))

    def get_active_window_title(self) -> Optional[str]:
        if not self.is_wayland and self.has_xdotool:
            try:
                res = subprocess.run(
                    ["xdotool", "getactivewindow", "getwindowname"],
                    capture_output=True,
                    text=True,
                    timeout=1,
                )
                if res.returncode == 0:
                    return res.stdout.strip()
            except Exception:
                pass
        return None

    def get_active_process_name(self) -> Optional[str]:
        return None

    def trigger_system_paste(self) -> bool:
        if not self.is_wayland and self.has_xdotool:
            try:
                subprocess.run(
                    ["xdotool", "key", "--clearmodifiers", "ctrl+v"],
                    check=True,
                    timeout=1,
                )
                return True
            except Exception as e:
                logger.debug("xdotool paste failed: %s", e)
        elif self.has_ydotool:
            try:
                subprocess.run(["ydotool", "key", "29:1", "47:1", "47:0", "29:0"], timeout=1)
                return True
            except Exception:
                pass
        return False

    def set_startup_enabled(self, enabled: bool) -> bool:
        """Create or remove XDG autostart .desktop entry."""
        try:
            autostart_dir = Path.home() / ".config" / "autostart"
            desktop_file = autostart_dir / "openclipboard.desktop"
            if enabled:
                autostart_dir.mkdir(parents=True, exist_ok=True)
                run_script = Path(__file__).resolve().parents[3] / "run.py"
                exec_cmd = f'"{sys.executable}" "{run_script}"'
                content = (
                    "[Desktop Entry]\n"
                    "Type=Application\n"
                    "Name=OpenClipboard\n"
                    f"Exec={exec_cmd}\n"
                    "X-GNOME-Autostart-enabled=true\n"
                )
                desktop_file.write_text(content, encoding="utf-8")
            else:
                if desktop_file.exists():
                    desktop_file.unlink()
            return True
        except Exception as e:
            logger.warning("Failed updating Linux autostart: %s", e)
            return False
