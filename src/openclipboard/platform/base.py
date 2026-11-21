"""Abstract base adapter for platform-specific capabilities."""

from abc import ABC, abstractmethod
from typing import Optional


class PlatformAdapter(ABC):
    """Abstract interface for OS-specific clipboard, startup, and window interactions."""

    @abstractmethod
    def get_active_window_title(self) -> Optional[str]:
        pass

    @abstractmethod
    def get_active_process_name(self) -> Optional[str]:
        pass

    @abstractmethod
    def trigger_system_paste(self) -> bool:
        pass

    @abstractmethod
    def set_startup_enabled(self, enabled: bool) -> bool:
        """Register or unregister application launch at OS login."""
        pass
