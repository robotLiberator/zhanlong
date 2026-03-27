from __future__ import annotations

DARK_STYLE = """\
* {
    font-family: "Segoe UI", "Microsoft YaHei", sans-serif;
    font-size: 10pt;
}
QMainWindow, QWidget {
    background-color: #1e1e2e;
    color: #cdd6f4;
}
QMenuBar {
    background-color: #181825;
    color: #cdd6f4;
    border-bottom: 1px solid #313244;
    padding: 2px 0;
}
QMenuBar::item {
    padding: 4px 12px;
    border-radius: 4px;
}
QMenuBar::item:selected { background-color: #313244; }
QMenu {
    background-color: #1e1e2e;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 4px;
}
QMenu::item { padding: 6px 24px 6px 12px; border-radius: 4px; }
QMenu::item:selected { background-color: #313244; }
QMenu::separator { height: 1px; background: #45475a; margin: 4px 8px; }
QTabWidget::pane {
    border: 1px solid #313244;
    border-radius: 8px;
    background-color: #1e1e2e;
    top: -1px;
}
QTabBar::tab {
    background-color: #181825;
    color: #a6adc8;
    padding: 8px 20px;
    border: 1px solid #313244;
    border-bottom: none;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    margin-right: 2px;
    font-weight: bold;
}
QTabBar::tab:selected {
    background-color: #1e1e2e;
    color: #cdd6f4;
    border-bottom: 2px solid #89b4fa;
}
QTabBar::tab:hover:!selected { background-color: #242436; }
QStatusBar {
    background-color: #181825;
    color: #6c7086;
    border-top: 1px solid #313244;
    font-size: 9pt;
}
QStatusBar QLabel { color: #6c7086; padding: 0 8px; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #313244;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 6px 10px;
    color: #cdd6f4;
    selection-background-color: #585b70;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border-color: #89b4fa;
}
QComboBox::drop-down { border: none; padding-right: 8px; }
QComboBox QAbstractItemView {
    background-color: #313244;
    color: #cdd6f4;
    selection-background-color: #45475a;
    border: 1px solid #585b70;
}
QPushButton {
    background-color: #45475a;
    color: #cdd6f4;
    border: none;
    border-radius: 6px;
    padding: 7px 14px;
    font-weight: bold;
}
QPushButton:hover { background-color: #585b70; }
QPushButton:pressed { background-color: #313244; }
QPushButton:disabled { background-color: #313244; color: #6c7086; }
QPushButton#btn_save {
    background-color: #a6e3a1; color: #1e1e2e;
    padding: 9px 24px; font-size: 10pt;
}
QPushButton#btn_save:hover { background-color: #94e2d5; }
QPushButton#btn_listen {
    background-color: #89b4fa; color: #1e1e2e;
    padding: 9px 24px; font-size: 10pt;
}
QPushButton#btn_listen:hover { background-color: #74c7ec; }
QPushButton#btn_listen_active {
    background-color: #f38ba8; color: #1e1e2e;
    padding: 9px 24px; font-size: 10pt;
}
QPushButton#btn_listen_active:hover { background-color: #eba0ac; }
QPushButton#btn_rec {
    background-color: #45475a; color: #f38ba8;
    border: 2px solid #585b70; border-radius: 14px;
    font-size: 14pt; font-weight: bold;
    min-width: 28px; min-height: 28px;
    max-width: 28px; max-height: 28px;
    padding: 0;
}
QPushButton#btn_rec:hover { border-color: #f38ba8; }
QPushButton#btn_rec[active="true"] {
    background-color: #f38ba8; color: #1e1e2e; border-color: #f38ba8;
}
QPushButton#btn_new {
    background-color: #89b4fa; color: #1e1e2e; padding: 5px 10px;
}
QPushButton#btn_new:hover { background-color: #74c7ec; }
QPushButton#btn_del_profile {
    background-color: #f38ba8; color: #1e1e2e; padding: 5px 10px;
}
QPushButton#btn_del_profile:hover { background-color: #eba0ac; }
QPushButton#btn_settings { background-color: #45475a; padding: 5px 10px; }
QPushButton#btn_icon {
    background: transparent; border: none; padding: 4px;
    border-radius: 4px; min-width: 28px; max-width: 28px;
}
QPushButton#btn_icon:hover { background-color: #313244; }
QCheckBox { spacing: 6px; color: #cdd6f4; }
QCheckBox::indicator {
    width: 16px; height: 16px; border-radius: 3px;
    border: 2px solid #585b70; background-color: #313244;
}
QCheckBox::indicator:checked { background-color: #89b4fa; border-color: #89b4fa; }
QGroupBox {
    border: 1px solid #45475a; border-radius: 8px;
    margin-top: 14px; padding: 16px 12px 12px 12px;
    font-weight: bold; color: #a6adc8;
}
QGroupBox::title {
    subcontrol-origin: margin; left: 16px; padding: 0 8px;
    color: #89b4fa;
}
QTableWidget {
    background-color: #1e1e2e;
    alternate-background-color: #242436;
    gridline-color: #313244;
    border: 1px solid #45475a;
    border-radius: 6px;
    selection-background-color: #313244;
    color: #cdd6f4;
}
QTableWidget::item { padding: 4px 6px; border: none; }
QTableWidget::item:focus { background-color: #313244; }
QHeaderView::section {
    background-color: #181825; color: #a6adc8;
    padding: 6px; border: none;
    border-bottom: 2px solid #89b4fa;
    font-weight: bold;
}
QScrollBar:vertical {
    background: #1e1e2e; width: 8px; border: none;
}
QScrollBar::handle:vertical {
    background: #45475a; border-radius: 4px; min-height: 20px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QLabel#section_label {
    color: #a6adc8; font-weight: bold; font-size: 10pt;
}
QLabel#title_label {
    color: #cdd6f4; font-size: 13pt; font-weight: bold;
}
QFrame#separator {
    background-color: #313244; max-height: 1px;
}
"""

LIGHT_STYLE = """\
* {
    font-family: "Segoe UI", "Microsoft YaHei", sans-serif;
    font-size: 10pt;
}
QMainWindow, QWidget {
    background-color: #f8fafc;
    color: #0f172a;
}
QMenuBar {
    background-color: #ffffff;
    color: #0f172a;
    border-bottom: 1px solid #e2e8f0;
    padding: 2px 0;
}
QMenuBar::item { padding: 4px 12px; border-radius: 4px; }
QMenuBar::item:selected { background-color: #f1f5f9; }
QMenu {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #e2e8f0;
    border-radius: 6px;
    padding: 4px;
}
QMenu::item { padding: 6px 24px 6px 12px; border-radius: 4px; }
QMenu::item:selected { background-color: #f1f5f9; }
QMenu::separator { height: 1px; background: #e2e8f0; margin: 4px 8px; }
QTabWidget::pane {
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    background-color: #f8fafc;
    top: -1px;
}
QTabBar::tab {
    background-color: #ffffff;
    color: #64748b;
    padding: 8px 20px;
    border: 1px solid #e2e8f0;
    border-bottom: none;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    margin-right: 2px;
    font-weight: bold;
}
QTabBar::tab:selected {
    background-color: #f8fafc;
    color: #0f172a;
    border-bottom: 2px solid #3b82f6;
}
QTabBar::tab:hover:!selected { background-color: #f1f5f9; }
QStatusBar {
    background-color: #ffffff;
    color: #94a3b8;
    border-top: 1px solid #e2e8f0;
    font-size: 9pt;
}
QStatusBar QLabel { color: #94a3b8; padding: 0 8px; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #ffffff;
    border: 1px solid #d0d7e2;
    border-radius: 6px;
    padding: 6px 10px;
    color: #0f172a;
    selection-background-color: #bfdbfe;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border-color: #3b82f6;
}
QComboBox::drop-down { border: none; padding-right: 8px; }
QComboBox QAbstractItemView {
    background-color: #ffffff; color: #0f172a;
    selection-background-color: #dbeafe; border: 1px solid #cbd5e1;
}
QPushButton {
    background-color: #e5e7eb; color: #0f172a;
    border: 1px solid #d1d5db; border-radius: 6px;
    padding: 7px 14px; font-weight: bold;
}
QPushButton:hover { background-color: #dbe3ee; }
QPushButton:pressed { background-color: #cbd5e1; }
QPushButton:disabled { background-color: #edf2f7; color: #94a3b8; }
QPushButton#btn_save {
    background-color: #d1fae5; color: #166534; border-color: #86efac;
    padding: 9px 24px; font-size: 10pt;
}
QPushButton#btn_save:hover { background-color: #bbf7d0; }
QPushButton#btn_listen {
    background-color: #dbeafe; color: #1d4ed8; border-color: #93c5fd;
    padding: 9px 24px; font-size: 10pt;
}
QPushButton#btn_listen:hover { background-color: #bfdbfe; }
QPushButton#btn_listen_active {
    background-color: #fee2e2; color: #b91c1c; border-color: #fca5a5;
    padding: 9px 24px; font-size: 10pt;
}
QPushButton#btn_listen_active:hover { background-color: #fecaca; }
QPushButton#btn_rec {
    background-color: #ffffff; color: #ef4444;
    border: 2px solid #cbd5e1; border-radius: 14px;
    font-size: 14pt; font-weight: bold;
    min-width: 28px; min-height: 28px;
    max-width: 28px; max-height: 28px;
    padding: 0;
}
QPushButton#btn_rec:hover { border-color: #ef4444; }
QPushButton#btn_rec[active="true"] {
    background-color: #ef4444; color: #ffffff; border-color: #ef4444;
}
QPushButton#btn_new {
    background-color: #dbeafe; color: #1d4ed8; border-color: #93c5fd;
    padding: 5px 10px;
}
QPushButton#btn_new:hover { background-color: #bfdbfe; }
QPushButton#btn_del_profile {
    background-color: #fee2e2; color: #b91c1c; border-color: #fca5a5;
    padding: 5px 10px;
}
QPushButton#btn_del_profile:hover { background-color: #fecaca; }
QPushButton#btn_settings {
    background-color: #e2e8f0; border-color: #cbd5e1; padding: 5px 10px;
}
QPushButton#btn_icon {
    background: transparent; border: none; padding: 4px;
    border-radius: 4px; min-width: 28px; max-width: 28px;
}
QPushButton#btn_icon:hover { background-color: #f1f5f9; }
QCheckBox { spacing: 6px; color: #0f172a; }
QCheckBox::indicator {
    width: 16px; height: 16px; border-radius: 3px;
    border: 2px solid #94a3b8; background-color: #ffffff;
}
QCheckBox::indicator:checked { background-color: #3b82f6; border-color: #3b82f6; }
QGroupBox {
    border: 1px solid #d0d7e2; border-radius: 8px;
    margin-top: 14px; padding: 16px 12px 12px 12px;
    font-weight: bold; color: #475569;
}
QGroupBox::title {
    subcontrol-origin: margin; left: 16px; padding: 0 8px;
    color: #3b82f6;
}
QTableWidget {
    background-color: #ffffff;
    alternate-background-color: #f8fafc;
    gridline-color: #e2e8f0;
    border: 1px solid #d0d7e2;
    border-radius: 6px;
    selection-background-color: #dbeafe;
    color: #0f172a;
}
QTableWidget::item { padding: 4px 6px; border: none; }
QTableWidget::item:focus { background-color: #dbeafe; }
QHeaderView::section {
    background-color: #ffffff; color: #475569;
    padding: 6px; border: none;
    border-bottom: 2px solid #3b82f6;
    font-weight: bold;
}
QScrollBar:vertical { background: #f8fafc; width: 8px; border: none; }
QScrollBar::handle:vertical { background: #cbd5e1; border-radius: 4px; min-height: 20px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QLabel#section_label { color: #475569; font-weight: bold; font-size: 10pt; }
QLabel#title_label { color: #0f172a; font-size: 13pt; font-weight: bold; }
QFrame#separator { background-color: #e2e8f0; max-height: 1px; }
"""

_CURRENT_THEME = "dark"
_STYLES = {"dark": DARK_STYLE, "light": LIGHT_STYLE}


def set_theme(name: str) -> str:
    global _CURRENT_THEME
    if name not in _STYLES:
        return _STYLES[_CURRENT_THEME]
    _CURRENT_THEME = name
    return _STYLES[_CURRENT_THEME]


def current_theme() -> str:
    return _CURRENT_THEME


def get_style() -> str:
    return _STYLES[_CURRENT_THEME]


def theme_color(key: str) -> str:
    colors = {
        "dark": {
            "vad_active": "#a6e3a1",
            "vad_idle": "#89b4fa",
            "recording": "#f38ba8",
            "success": "#a6e3a1",
            "muted": "#6c7086",
            "elevation_warn": "#f9e2af",
            "elevation_ok": "#a6e3a1",
            "banner_bg": "#f9e2af",
            "banner_fg": "#1e1e2e",
            "row_save_bg": "#a6e3a1",
            "row_save_hover": "#94e2d5",
            "row_del_bg": "#f38ba8",
            "row_del_hover": "#eba0ac",
            "row_fg": "#1e1e2e",
            "hw_label": "#6c7086",
            "accent": "#89b4fa",
        },
        "light": {
            "vad_active": "#16a34a",
            "vad_idle": "#2563eb",
            "recording": "#ef4444",
            "success": "#16a34a",
            "muted": "#94a3b8",
            "elevation_warn": "#d97706",
            "elevation_ok": "#16a34a",
            "banner_bg": "#fef3c7",
            "banner_fg": "#78350f",
            "row_save_bg": "#d1fae5",
            "row_save_hover": "#bbf7d0",
            "row_del_bg": "#fee2e2",
            "row_del_hover": "#fecaca",
            "row_fg": "#1e1e2e",
            "hw_label": "#64748b",
            "accent": "#3b82f6",
        },
    }
    return colors.get(_CURRENT_THEME, colors["dark"]).get(key, "")
