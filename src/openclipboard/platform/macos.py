"""macOS platform adapter using osascript and LaunchAgents."""

import logging
import subprocess
import sys
from pathlib import Path
from typing import Optional

from openclipboard.platform.base import PlatformAdapter

logger = logging.getLogger(__name__)


class MacOSPlatformAdapter(PlatformAdapter):
    """macOS platform adapter."""

    def get_active_window_title(self) -> Optional[str]:
        cmd = 'tell application "System Events" to get name of first application process whose frontmost is true'
        try:
            res = subprocess.run(["osascript", "-e", cmd], capture_output=True, text=True, timeout=1)
            if res.returncode == 0:
                return res.stdout.strip()
        except Exception:
            pass
        return None

    def get_active_process_name(self) -> Optional[str]:
        return self.get_active_window_title()

    def trigger_system_paste(self) -> bool:
        cmd = 'tell application "System Events" to keystroke "v" using command down'
        try:
            subprocess.run(["osascript", "-e", cmd], check=True, timeout=1)
            return True
        except Exception as e:
            logger.debug("AppleScript paste failed: %s", e)
            return False

    def set_startup_enabled(self, enabled: bool) -> bool:
        """Create or remove LaunchAgent plist on macOS."""
        try:
            agents_dir = Path.home() / "Library" / "LaunchAgents"
            plist_file = agents_dir / "com.openclipboard.app.plist"
            if enabled:
                agents_dir.mkdir(parents=True, exist_ok=True)
                run_script = Path(__file__).resolve().parents[3] / "run.py"
                plist = (
                    '<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
                    '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
                    '<plist version="1.0"><dict>\n'
                    "<key>Label</key><string>com.openclipboard.app</string>\n"
                    "<key>ProgramArguments</key><array>"
                    f"<string>{sys.executable}</string><string>{run_script}</string>"
                    "</array>\n"
                    "<key>RunAtLoad</key><true/>\n"
                    "</dict></plist>\n"
                )
                plist_file.write_text(plist, encoding="utf-8")
            else:
                if plist_file.exists():
                    plist_file.unlink()
            return True
        except Exception as e:
            logger.warning("Failed updating macOS LaunchAgent: %s", e)
            return False
