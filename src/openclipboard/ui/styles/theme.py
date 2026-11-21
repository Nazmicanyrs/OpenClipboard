"""Minimalist Light and Dark themes for OpenClipboard."""

MINIMAL_LIGHT_QSS = """
* {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    color: #111827;
    font-size: 13px;
}

QWidget#root_container {
    background: #FFFFFF;
    border-radius: 20px;
    border: 1px solid #F1F5F9;
}

QDialog {
    background: #FFFFFF;
    color: #111827;
}

QWidget#title_bar {
    background: transparent;
}

QPushButton.win_control_btn {
    background: transparent;
    border: none;
    border-radius: 6px;
    font-size: 11px;
    color: #6B7280;
    padding: 6px 12px;
}

QPushButton.win_control_btn:hover {
    background: #F3F4F6;
    color: #111827;
}

QPushButton.win_close_btn:hover {
    background: #EF4444;
    color: #FFFFFF;
}

QWidget#icon_sidebar {
    background: transparent;
    border-right: 1px solid #F1F5F9;
}

QPushButton.dock_btn {
    background: transparent;
    border: none;
    border-radius: 10px;
    color: #6B7280;
    font-size: 16px;
    font-weight: 500;
}

QPushButton.dock_btn:hover {
    background: #F8FAFC;
    color: #7C3AED;
}

QPushButton.dock_btn:checked {
    background: #EDE9FE;
    color: #7C3AED;
}

QLabel#app_header_title {
    font-size: 20px;
    font-weight: 700;
    color: #111827;
}

QLabel.date_group_header {
    font-size: 12px;
    font-weight: 700;
    color: #6B7280;
    padding: 8px 4px 4px 4px;
}

QFrame#search_box {
    background: #F8FAFC;
    border: 1px solid #F1F5F9;
    border-radius: 12px;
    padding: 2px 10px;
}

QLineEdit#search_input {
    background: transparent;
    border: none;
    font-size: 13px;
    color: #111827;
    padding: 6px 4px;
}

QLabel#shortcut_pill {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 6px;
    padding: 2px 6px;
    font-size: 10px;
    color: #64748B;
    font-weight: 600;
}

QListWidget#clipboard_list {
    background: transparent;
    border: none;
    outline: none;
}

QListWidget#clipboard_list::item {
    background: transparent;
    border: none;
    padding: 2px 0px;
}

QFrame.clean_card {
    background: transparent;
    border-radius: 10px;
    padding: 6px 10px;
}

QFrame.clean_card:hover {
    background: #F8FAFC;
}

QFrame.clean_card_selected {
    background: #F5F3FF;
    border-radius: 10px;
    padding: 6px 10px;
}

QLabel.card_text {
    font-size: 13px;
    color: #1E293B;
}

QLabel.card_time {
    font-size: 11px;
    color: #94A3B8;
}

QWidget#detail_container {
    background: transparent;
    border-left: 1px solid #F1F5F9;
}

QLabel#type_badge {
    background: #EDE9FE;
    color: #7C3AED;
    border-radius: 8px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 600;
}

QPushButton.header_action_btn {
    background: transparent;
    border: none;
    border-radius: 6px;
    color: #64748B;
    font-size: 15px;
    padding: 4px;
}

QPushButton.header_action_btn:hover {
    background: #F1F5F9;
    color: #1E293B;
}

QFrame#code_preview_card {
    background: #F8FAFC;
    border: 1px solid #F1F5F9;
    border-radius: 12px;
    padding: 12px;
}

QPlainTextEdit#clean_editor {
    background: transparent;
    border: none;
    font-family: "Cascadia Code", "Fira Code", Consolas, monospace;
    font-size: 12px;
    color: #334155;
}

QPushButton.tag_pill {
    background: #F3F4F6;
    border: 1px solid #E5E7EB;
    border-radius: 10px;
    padding: 2px 8px;
    font-size: 11px;
    color: #4B5563;
}

QPushButton.tag_pill:hover {
    background: #FEE2E2;
    color: #DC2626;
    border-color: #FECACA;
}

QPushButton.primary_btn {
    background-color: #7C3AED;
    border: none;
    border-radius: 8px;
    padding: 7px 14px;
    color: #FFFFFF;
    font-weight: 600;
}

QPushButton.primary_btn:hover {
    background-color: #6D28D9;
}

QPushButton.secondary_btn {
    background-color: #F3F4F6;
    border: 1px solid #E5E7EB;
    border-radius: 8px;
    padding: 6px 12px;
    color: #374151;
    font-weight: 500;
}

QPushButton.secondary_btn:hover {
    background-color: #E5E7EB;
}

QPushButton.danger_btn {
    background-color: #EF4444;
    border: none;
    border-radius: 8px;
    padding: 6px 12px;
    color: #FFFFFF;
    font-weight: 600;
}

QFrame#toast_bar {
    background: #1E1B4B;
    border-radius: 10px;
    padding: 6px 12px;
}

QLabel#toast_label {
    color: #FFFFFF;
    font-size: 12px;
}

QPushButton#toast_undo_btn {
    background: #7C3AED;
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 600;
}

QScrollBar:vertical {
    border: none;
    background: transparent;
    width: 5px;
    margin: 0px;
}
QScrollBar::handle:vertical {
    background: #E2E8F0;
    min-height: 20px;
    border-radius: 2px;
}
QScrollBar::handle:vertical:hover {
    background: #CBD5E1;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
"""

MINIMAL_DARK_QSS = """
* {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    color: #F1F5F9;
    font-size: 13px;
}

QWidget#root_container {
    background: #111827;
    border-radius: 20px;
    border: 1px solid #1F2937;
}

QDialog {
    background: #111827;
    color: #F1F5F9;
}

QWidget#title_bar {
    background: transparent;
}

QPushButton.win_control_btn {
    background: transparent;
    border: none;
    border-radius: 6px;
    font-size: 11px;
    color: #9CA3AF;
    padding: 6px 12px;
}

QPushButton.win_control_btn:hover {
    background: #1F2937;
    color: #F9FAFB;
}

QPushButton.win_close_btn:hover {
    background: #EF4444;
    color: #FFFFFF;
}

QWidget#icon_sidebar {
    background: transparent;
    border-right: 1px solid #1F2937;
}

QPushButton.dock_btn {
    background: transparent;
    border: none;
    border-radius: 10px;
    color: #9CA3AF;
    font-size: 16px;
    font-weight: 500;
}

QPushButton.dock_btn:hover {
    background: #1F2937;
    color: #A78BFA;
}

QPushButton.dock_btn:checked {
    background: #2E1065;
    color: #C4B5FD;
}

QLabel#app_header_title {
    font-size: 20px;
    font-weight: 700;
    color: #F9FAFB;
}

QLabel.date_group_header {
    font-size: 12px;
    font-weight: 700;
    color: #9CA3AF;
    padding: 8px 4px 4px 4px;
}

QFrame#search_box {
    background: #1F2937;
    border: 1px solid #374151;
    border-radius: 12px;
    padding: 2px 10px;
}

QLineEdit#search_input {
    background: transparent;
    border: none;
    font-size: 13px;
    color: #F9FAFB;
    padding: 6px 4px;
}

QLabel#shortcut_pill {
    background: #111827;
    border: 1px solid #374151;
    border-radius: 6px;
    padding: 2px 6px;
    font-size: 10px;
    color: #9CA3AF;
    font-weight: 600;
}

QListWidget#clipboard_list {
    background: transparent;
    border: none;
    outline: none;
}

QListWidget#clipboard_list::item {
    background: transparent;
    border: none;
    padding: 2px 0px;
}

QFrame.clean_card {
    background: transparent;
    border-radius: 10px;
    padding: 6px 10px;
}

QFrame.clean_card:hover {
    background: #1F2937;
}

QFrame.clean_card_selected {
    background: #2E1065;
    border-radius: 10px;
    padding: 6px 10px;
}

QLabel.card_text {
    font-size: 13px;
    color: #F3F4F6;
}

QLabel.card_time {
    font-size: 11px;
    color: #6B7280;
}

QWidget#detail_container {
    background: transparent;
    border-left: 1px solid #1F2937;
}

QLabel#type_badge {
    background: #2E1065;
    color: #C4B5FD;
    border-radius: 8px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 600;
}

QPushButton.header_action_btn {
    background: transparent;
    border: none;
    border-radius: 6px;
    color: #9CA3AF;
    font-size: 15px;
    padding: 4px;
}

QPushButton.header_action_btn:hover {
    background: #1F2937;
    color: #F9FAFB;
}

QFrame#code_preview_card {
    background: #0B1120;
    border: 1px solid #1F2937;
    border-radius: 12px;
    padding: 12px;
}

QPlainTextEdit#clean_editor {
    background: transparent;
    border: none;
    font-family: "Cascadia Code", "Fira Code", Consolas, monospace;
    font-size: 12px;
    color: #E2E8F0;
}

QPushButton.tag_pill {
    background: #1F2937;
    border: 1px solid #374151;
    border-radius: 10px;
    padding: 2px 8px;
    font-size: 11px;
    color: #D1D5DB;
}

QPushButton.tag_pill:hover {
    background: #7F1D1D;
    color: #FCA5A5;
    border-color: #991B1B;
}

QPushButton.primary_btn {
    background-color: #7C3AED;
    border: none;
    border-radius: 8px;
    padding: 7px 14px;
    color: #FFFFFF;
    font-weight: 600;
}

QPushButton.primary_btn:hover {
    background-color: #6D28D9;
}

QPushButton.secondary_btn {
    background-color: #1F2937;
    border: 1px solid #374151;
    border-radius: 8px;
    padding: 6px 12px;
    color: #E5E7EB;
    font-weight: 500;
}

QPushButton.secondary_btn:hover {
    background-color: #374151;
}

QPushButton.danger_btn {
    background-color: #DC2626;
    border: none;
    border-radius: 8px;
    padding: 6px 12px;
    color: #FFFFFF;
    font-weight: 600;
}

QFrame#toast_bar {
    background: #2E1065;
    border: 1px solid #5B21B6;
    border-radius: 10px;
    padding: 6px 12px;
}

QLabel#toast_label {
    color: #F5F3FF;
    font-size: 12px;
}

QPushButton#toast_undo_btn {
    background: #7C3AED;
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 600;
}

QScrollBar:vertical {
    border: none;
    background: transparent;
    width: 5px;
    margin: 0px;
}
QScrollBar::handle:vertical {
    background: #374151;
    min-height: 20px;
    border-radius: 2px;
}
QScrollBar::handle:vertical:hover {
    background: #4B5563;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QTabWidget::pane {
    border: 1px solid #374151;
    background: #1F2937;
    border-radius: 8px;
}

QTabBar::tab {
    background: #111827;
    color: #9CA3AF;
    padding: 8px 14px;
    margin-right: 4px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
}

QTabBar::tab:selected {
    background: #1F2937;
    color: #F9FAFB;
    font-weight: 600;
}

QLineEdit, QComboBox, QSpinBox, QListWidget {
    background-color: #1F2937;
    color: #F9FAFB;
    border: 1px solid #374151;
    border-radius: 6px;
    padding: 4px 8px;
}
"""


def get_stylesheet(theme: str = "light") -> str:
    """Return Minimalist Light or Dark stylesheet."""
    return MINIMAL_DARK_QSS if theme == "dark" else MINIMAL_LIGHT_QSS


def get_quick_paste_stylesheet(theme: str = "light") -> str:
    """Return theme-consistent stylesheet for QuickPasteDialog."""
    if theme == "dark":
        return """
            QDialog {
                background-color: #111827;
                border: 1.5px solid #7C3AED;
                border-radius: 14px;
            }
            QLabel { color: #F9FAFB; }
            QLineEdit {
                background-color: #1F2937;
                border: 1px solid #374151;
                border-radius: 10px;
                padding: 10px 14px;
                color: #F9FAFB;
                font-size: 13px;
            }
            QListWidget {
                background-color: transparent;
                border: none;
                outline: none;
            }
            QListWidget::item {
                background-color: transparent;
                border-radius: 8px;
                margin-bottom: 4px;
                padding: 9px 10px;
                color: #E5E7EB;
            }
            QListWidget::item:selected {
                background-color: #2E1065;
                color: #FFFFFF;
            }
        """
    return """
        QDialog {
            background-color: #FFFFFF;
            border: 1.5px solid #8B5CF6;
            border-radius: 14px;
        }
        QLabel { color: #111827; }
        QLineEdit {
            background-color: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 10px 14px;
            color: #111827;
            font-size: 13px;
        }
        QListWidget {
            background-color: transparent;
            border: none;
            outline: none;
        }
        QListWidget::item {
            background-color: transparent;
            border-radius: 8px;
            margin-bottom: 4px;
            padding: 9px 10px;
            color: #1E293B;
        }
        QListWidget::item:selected {
            background-color: #F5F3FF;
            color: #6D28D9;
        }
    """
