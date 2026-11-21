"""Custom titlebar with draggable window support and Windows 11 style buttons."""

from typing import Optional
from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
)


class CustomTitleBar(QWidget):
    """Custom transparent window titlebar supporting dragging and controls."""

    mini_mode_requested = Signal()

    def __init__(self, parent_window: QWidget):
        super().__init__(parent_window)
        self.window = parent_window
        self.setObjectName("title_bar")
        self.setFixedHeight(38)
        self._drag_pos = QPoint()

        self._init_ui()

    def _init_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 4, 12, 0)
        layout.setSpacing(6)

        # Empty drag area in center
        layout.addStretch()

        # Mini Always-on-Top button
        self.mini_btn = QPushButton("📌")
        self.mini_btn.setProperty("class", "win_control_btn")
        self.mini_btn.setToolTip("Always-on-Top Mini Window")
        self.mini_btn.clicked.connect(self.mini_mode_requested.emit)
        layout.addWidget(self.mini_btn)

        # Window controls
        self.min_btn = QPushButton("─")
        self.min_btn.setProperty("class", "win_control_btn")
        self.min_btn.clicked.connect(self.window.showMinimized)
        layout.addWidget(self.min_btn)

        self.max_btn = QPushButton("□")
        self.max_btn.setProperty("class", "win_control_btn")
        self.max_btn.clicked.connect(self._toggle_maximize)
        layout.addWidget(self.max_btn)

        self.close_btn = QPushButton("✕")
        self.close_btn.setProperty("class", "win_control_btn win_close_btn")
        self.close_btn.clicked.connect(self.window.close)
        layout.addWidget(self.close_btn)

    def _toggle_maximize(self) -> None:
        if self.window.isMaximized():
            self.window.showNormal()
            self.max_btn.setText("□")
        else:
            self.window.showMaximized()
            self.max_btn.setText("❐")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.window.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and not self.window.isMaximized():
            self.window.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()
