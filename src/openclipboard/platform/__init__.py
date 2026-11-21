"""Platform adapter factory."""

import sys
from openclipboard.platform.base import PlatformAdapter
from openclipboard.platform.windows import WindowsPlatformAdapter
from openclipboard.platform.linux import LinuxPlatformAdapter
from openclipboard.platform.macos import MacOSPlatformAdapter


def get_platform_adapter() -> PlatformAdapter:
    """Return appropriate platform adapter for current operating system."""
    if sys.platform == "win32":
        return WindowsPlatformAdapter()
    elif sys.platform == "darwin":
        return MacOSPlatformAdapter()
    return LinuxPlatformAdapter()
