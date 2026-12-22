"""Design tokens and dynamic QSS stylesheet generator for Dark & Light modes."""

from __future__ import annotations

DARK_PALETTE = {
    "mode": "dark",
    "bg": "#090D16",
    "sidebar": "#0C1220",
    "topbar": "#0C1220",
    "surface": "#111827",
    "surface_alt": "#162033",
    "surface_hover": "#1B263B",
    "input_bg": "#0D1322",
    "border": "#1E293B",
    "border_strong": "#2C3B54",
    "text": "#F1F5F9",
    "text_secondary": "#94A3B8",
    "text_muted": "#64748B",
    "primary": "#6366F1",
    "primary_hover": "#818CF8",
    "primary_pressed": "#4F46E5",
    "primary_soft": "rgba(99, 102, 241, 0.16)",
    "primary_text": "#A5B4FC",
    "success": "#10B981",
    "success_soft": "rgba(16, 185, 129, 0.15)",
    "danger": "#F43F5E",
    "danger_soft": "rgba(244, 63, 94, 0.15)",
    "warning": "#F59E0B",
    "warning_soft": "rgba(245, 158, 11, 0.16)",
    "info": "#06B6D4",
    "info_soft": "rgba(6, 182, 212, 0.15)",
    "grid": "#1E293B",
    "tooltip_bg": "#0F172A",
    "tooltip_border": "#334155",
    "shadow": "rgba(0, 0, 0, 0.45)",
    "scrollbar": "#253349",
    "scrollbar_hover": "#3B4F6B",
}

LIGHT_PALETTE = {
    "mode": "light",
    "bg": "#F3F6FB",
    "sidebar": "#FFFFFF",
    "topbar": "#FFFFFF",
    "surface": "#FFFFFF",
    "surface_alt": "#F8FAFC",
    "surface_hover": "#EEF2F7",
    "input_bg": "#F8FAFC",
    "border": "#E2E8F0",
    "border_strong": "#CBD5E1",
    "text": "#0F172A",
    "text_secondary": "#475569",
    "text_muted": "#64748B",
    "primary": "#4F46E5",
    "primary_hover": "#6366F1",
    "primary_pressed": "#4338CA",
    "primary_soft": "rgba(79, 70, 229, 0.10)",
    "primary_text": "#4F46E5",
    "success": "#059669",
    "success_soft": "rgba(16, 185, 129, 0.12)",
    "danger": "#E11D48",
    "danger_soft": "rgba(244, 63, 94, 0.10)",
    "warning": "#D97706",
    "warning_soft": "rgba(245, 158, 11, 0.14)",
    "info": "#0284C7",
    "info_soft": "rgba(2, 132, 199, 0.10)",
    "grid": "#E2E8F0",
    "tooltip_bg": "#FFFFFF",
    "tooltip_border": "#CBD5E1",
    "shadow": "rgba(15, 23, 42, 0.08)",
    "scrollbar": "#CBD5E1",
    "scrollbar_hover": "#94A3B8",
}


from pathlib import Path

from app.config import DATA_DIR

_ICON_CACHE_DIR = DATA_DIR / "ui_icons"


def _ensure_control_icons(color_hex: str, mode: str) -> dict[str, str]:
    """Write crisp SVG icons for QComboBox, QDateEdit, and QCalendarWidget QSS."""
    _ICON_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    specs = {
        "chevron_down": (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" '
            f'fill="none" stroke="{color_hex}" stroke-width="2.4" stroke-linecap="round" '
            f'stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg>'
        ),
        "chevron_left": (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" '
            f'fill="none" stroke="{color_hex}" stroke-width="2.4" stroke-linecap="round" '
            f'stroke-linejoin="round"><path d="m15 18-6-6 6-6"/></svg>'
        ),
        "chevron_right": (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" '
            f'fill="none" stroke="{color_hex}" stroke-width="2.4" stroke-linecap="round" '
            f'stroke-linejoin="round"><path d="m9 18 6-6-6-6"/></svg>'
        ),
        "calendar": (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" '
            f'fill="none" stroke="{color_hex}" stroke-width="2" stroke-linecap="round" '
            f'stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2"/>'
            f'<line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/>'
            f'<line x1="3" y1="10" x2="21" y2="10"/></svg>'
        ),
    }
    urls: dict[str, str] = {}
    for name, svg in specs.items():
        path = _ICON_CACHE_DIR / f"{name}_{mode}.svg"
        if not path.exists() or path.read_text(encoding="utf-8") != svg:
            path.write_text(svg, encoding="utf-8")
        urls[name] = path.as_posix()
    return urls


def get_palette(mode: str = "dark") -> dict[str, str]:
    return LIGHT_PALETTE if mode == "light" else DARK_PALETTE


def build_stylesheet(p: dict[str, str]) -> str:
    icons = _ensure_control_icons(p["text_secondary"], p["mode"])
    chev_url = icons["chevron_down"]
    left_url = icons["chevron_left"]
    right_url = icons["chevron_right"]
    cal_url = icons["calendar"]
    return f"""
    * {{
        font-family: "Segoe UI", "Inter", Arial, sans-serif;
        outline: none;
    }}

    QMainWindow, QWidget#AppRoot, QDialog {{
        background-color: {p['bg']};
        color: {p['text']};
    }}

    QScrollArea, QScrollArea > QWidget > QWidget {{
        background-color: transparent;
        border: none;
    }}

    QLabel {{
        color: {p['text']};
        background-color: transparent;
    }}
    QLabel[role="muted"] {{
        color: {p['text_secondary']};
    }}
    QLabel[role="subtle"] {{
        color: {p['text_muted']};
    }}
    QLabel[role="pageTitle"] {{
        font-size: 20px;
        font-weight: 700;
        color: {p['text']};
    }}
    QLabel[role="sectionTitle"] {{
        font-size: 14px;
        font-weight: 700;
        color: {p['text']};
    }}
    QLabel[role="kpiLabel"] {{
        font-size: 11px;
        font-weight: 600;
        color: {p['text_secondary']};
    }}
    QLabel[role="kpiValue"] {{
        font-size: 22px;
        font-weight: 700;
        color: {p['text']};
    }}

    /* Sidebar & TopBar */
    QFrame#Sidebar {{
        background-color: {p['sidebar']};
        border-right: 1px solid {p['border']};
    }}
    QFrame#TopBar {{
        background-color: {p['topbar']};
        border-bottom: 1px solid {p['border']};
    }}

    /* Cards */
    QFrame#Card {{
        background-color: {p['surface']};
        border: 1px solid {p['border']};
        border-radius: 14px;
    }}
    QFrame#CardAlt {{
        background-color: {p['surface_alt']};
        border: 1px solid {p['border']};
        border-radius: 12px;
    }}
    QFrame#SoftBanner {{
        background-color: {p['primary_soft']};
        border: 1px solid {p['primary']};
        border-radius: 10px;
    }}
    QFrame#Divider {{
        background-color: {p['border']};
        max-height: 1px;
        min-height: 1px;
        border: none;
    }}

    /* Navigation buttons */
    QPushButton[nav="true"] {{
        text-align: left;
        padding: 10px 14px;
        border-radius: 10px;
        border: none;
        background-color: transparent;
        color: {p['text_secondary']};
        font-size: 13px;
        font-weight: 600;
    }}
    QPushButton[nav="true"]:hover {{
        background-color: {p['surface_hover']};
        color: {p['text']};
    }}
    QPushButton[nav="true"][active="true"] {{
        background-color: {p['primary_soft']};
        color: {p['primary_text']};
    }}

    /* Primary / Secondary / Ghost / Danger Buttons */
    QPushButton[variant="primary"] {{
        background-color: {p['primary']};
        color: #FFFFFF;
        border: none;
        border-radius: 9px;
        padding: 8px 16px;
        font-size: 13px;
        font-weight: 600;
    }}
    QPushButton[variant="primary"]:hover {{
        background-color: {p['primary_hover']};
    }}
    QPushButton[variant="primary"]:pressed {{
        background-color: {p['primary_pressed']};
    }}
    QPushButton[variant="primary"]:disabled {{
        background-color: {p['border_strong']};
        color: {p['text_muted']};
    }}

    QPushButton[variant="secondary"] {{
        background-color: {p['surface_alt']};
        color: {p['text']};
        border: 1px solid {p['border_strong']};
        border-radius: 9px;
        padding: 7px 14px;
        font-size: 13px;
        font-weight: 600;
    }}
    QPushButton[variant="secondary"]:hover {{
        background-color: {p['surface_hover']};
        border-color: {p['primary']};
    }}

    QPushButton[variant="ghost"] {{
        background-color: transparent;
        color: {p['text_secondary']};
        border: none;
        border-radius: 8px;
        padding: 6px 10px;
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton[variant="ghost"]:hover {{
        background-color: {p['surface_hover']};
        color: {p['text']};
    }}

    QPushButton[variant="danger"] {{
        background-color: {p['danger_soft']};
        color: {p['danger']};
        border: 1px solid {p['danger']};
        border-radius: 9px;
        padding: 7px 14px;
        font-size: 13px;
        font-weight: 600;
    }}
    QPushButton[variant="danger"]:hover {{
        background-color: {p['danger']};
        color: #FFFFFF;
    }}

    QPushButton[variant="success"] {{
        background-color: {p['success_soft']};
        color: {p['success']};
        border: 1px solid {p['success']};
        border-radius: 8px;
        padding: 6px 12px;
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton[variant="success"]:hover {{
        background-color: {p['success']};
        color: #FFFFFF;
    }}

    QPushButton[variant="icon"] {{
        background-color: {p['surface_alt']};
        border: 1px solid {p['border']};
        border-radius: 9px;
        padding: 6px;
    }}
    QPushButton[variant="icon"]:hover {{
        background-color: {p['surface_hover']};
        border-color: {p['border_strong']};
    }}

    QPushButton[seg="true"] {{
        background-color: transparent;
        border: none;
        border-radius: 7px;
        padding: 6px 12px;
        font-size: 12px;
        font-weight: 600;
        color: {p['text_secondary']};
    }}
    QPushButton[seg="true"]:hover {{
        color: {p['text']};
    }}
    QPushButton[seg="true"][active="true"] {{
        background-color: {p['primary']};
        color: #FFFFFF;
    }}

    /* Inputs */
    QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QDateEdit, QSpinBox, QDoubleSpinBox {{
        background-color: {p['input_bg']};
        color: {p['text']};
        border: 1px solid {p['border_strong']};
        border-radius: 9px;
        padding: 7px 11px;
        font-size: 13px;
        selection-background-color: {p['primary']};
        selection-color: #FFFFFF;
    }}
    QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus,
    QComboBox:focus, QDateEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
        border: 1px solid {p['primary']};
    }}
    QComboBox, QDateEdit {{
        padding-right: 32px;
    }}
    QComboBox::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: center right;
        border: none;
        width: 28px;
    }}
    QComboBox::down-arrow {{
        image: url("{chev_url}");
        width: 14px;
        height: 14px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {p['surface']};
        color: {p['text']};
        border: 1px solid {p['border_strong']};
        selection-background-color: {p['primary_soft']};
        selection-color: {p['primary_text']};
        padding: 4px;
        outline: none;
    }}
    QDateEdit::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: center right;
        border: none;
        width: 28px;
    }}
    QDateEdit::down-arrow {{
        image: url("{cal_url}");
        width: 15px;
        height: 15px;
    }}

    /* QCalendarWidget popup (strictly overrides global QTableView / QSpinBox padding!) */
    QCalendarWidget {{
        background-color: {p['surface']};
        border: 1px solid {p['border_strong']};
        border-radius: 10px;
    }}
    QCalendarWidget QWidget#qt_calendar_navigationbar {{
        background-color: {p['surface_alt']};
        border-bottom: 1px solid {p['border']};
        min-height: 40px;
        max-height: 42px;
        padding: 2px 6px;
    }}
    QCalendarWidget QToolButton {{
        background-color: transparent;
        color: {p['text']};
        border: none;
        border-radius: 7px;
        padding: 4px 10px;
        margin: 2px 2px;
        font-size: 13px;
        font-weight: 700;
    }}
    QCalendarWidget QToolButton:hover {{
        background-color: {p['surface_hover']};
    }}
    QCalendarWidget QToolButton#qt_calendar_monthbutton {{
        padding: 4px 22px 4px 10px;
        min-width: 92px;
    }}
    QCalendarWidget QToolButton#qt_calendar_monthbutton::menu-indicator {{
        image: url("{chev_url}");
        width: 12px;
        height: 12px;
        subcontrol-origin: padding;
        subcontrol-position: center right;
        right: 6px;
    }}
    QCalendarWidget QToolButton#qt_calendar_yearbutton {{
        padding: 4px 8px;
        min-width: 52px;
    }}
    QCalendarWidget QToolButton#qt_calendar_prevmonth {{
        qproperty-icon: url("{left_url}");
        qproperty-iconSize: 16px 16px;
        min-width: 28px;
        max-width: 28px;
        padding: 4px;
    }}
    QCalendarWidget QToolButton#qt_calendar_nextmonth {{
        qproperty-icon: url("{right_url}");
        qproperty-iconSize: 16px 16px;
        min-width: 28px;
        max-width: 28px;
        padding: 4px;
    }}
    QCalendarWidget QSpinBox#qt_calendar_yearedit {{
        background-color: {p['input_bg']};
        color: {p['text']};
        border: 1px solid {p['border_strong']};
        border-radius: 6px;
        padding: 2px 4px;
        min-width: 64px;
        font-size: 13px;
        font-weight: 700;
    }}
    QCalendarWidget QSpinBox#qt_calendar_yearedit::up-button,
    QCalendarWidget QSpinBox#qt_calendar_yearedit::down-button {{
        width: 16px;
        border: none;
        background: transparent;
    }}
    QCalendarWidget QMenu {{
        background-color: {p['surface']};
        color: {p['text']};
        border: 1px solid {p['border_strong']};
        border-radius: 8px;
        padding: 4px;
    }}
    QCalendarWidget QMenu::item {{
        padding: 5px 18px;
        border-radius: 5px;
        font-size: 12px;
    }}
    QCalendarWidget QMenu::item:selected {{
        background-color: {p['primary_soft']};
        color: {p['primary_text']};
    }}
    QCalendarWidget QTableView#qt_calendar_calendarview {{
        background-color: {p['surface']};
        alternate-background-color: {p['surface']};
        color: {p['text']};
        border: none;
        gridline-color: transparent;
        outline: none;
        font-size: 12px;
        selection-background-color: {p['primary']};
        selection-color: #FFFFFF;
    }}
    QCalendarWidget QTableView#qt_calendar_calendarview::item {{
        padding: 0px;
        margin: 0px;
        border: none;
        border-radius: 6px;
    }}
    QCalendarWidget QTableView#qt_calendar_calendarview::item:hover {{
        background-color: {p['surface_hover']};
    }}
    QCalendarWidget QTableView#qt_calendar_calendarview::item:selected {{
        background-color: {p['primary']};
        color: #FFFFFF;
        font-weight: 700;
    }}
    QCalendarWidget QHeaderView::section {{
        background-color: {p['surface']};
        color: {p['text_muted']};
        font-size: 11px;
        font-weight: 700;
        padding: 4px 0px;
        border: none;
        border-bottom: 1px solid {p['border']};
    }}

    /* Tables */
    QTableWidget, QTableView {{
        background-color: transparent;
        alternate-background-color: {p['surface_alt']};
        color: {p['text']};
        border: none;
        gridline-color: {p['border']};
        font-size: 12px;
        selection-background-color: {p['primary_soft']};
        selection-color: {p['text']};
    }}
    QTableWidget::item, QTableView::item {{
        padding: 8px 10px;
        border-bottom: 1px solid {p['border']};
    }}
    QHeaderView::section {{
        background-color: {p['surface_alt']};
        color: {p['text_secondary']};
        font-size: 11px;
        font-weight: 700;
        padding: 9px 10px;
        border: none;
        border-bottom: 1px solid {p['border']};
        text-transform: uppercase;
    }}

    /* Checkboxes */
    QCheckBox {{
        color: {p['text']};
        font-size: 13px;
        spacing: 8px;
        background-color: transparent;
    }}
    QCheckBox::indicator {{
        width: 17px;
        height: 17px;
        border-radius: 5px;
        border: 1px solid {p['border_strong']};
        background-color: {p['input_bg']};
    }}
    QCheckBox::indicator:checked {{
        background-color: {p['primary']};
        border-color: {p['primary']};
    }}

    /* Tabs */
    QTabWidget::pane {{
        border: 1px solid {p['border']};
        border-radius: 12px;
        background-color: {p['surface']};
        top: -1px;
    }}
    QTabBar::tab {{
        background-color: transparent;
        color: {p['text_secondary']};
        font-weight: 600;
        font-size: 13px;
        padding: 9px 18px;
        border-bottom: 2px solid transparent;
        margin-right: 4px;
    }}
    QTabBar::tab:selected {{
        color: {p['primary_text']};
        border-bottom: 2px solid {p['primary']};
    }}
    QTabBar::tab:hover {{
        color: {p['text']};
    }}

    /* Progress Bar */
    QProgressBar {{
        background-color: {p['surface_hover']};
        border: none;
        border-radius: 5px;
        text-align: center;
        color: transparent;
    }}
    QProgressBar::chunk {{
        background-color: {p['primary']};
        border-radius: 5px;
    }}

    /* Scrollbars */
    QScrollBar:vertical {{
        background-color: transparent;
        width: 8px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background-color: {p['scrollbar']};
        min-height: 28px;
        border-radius: 4px;
    }}
    QScrollBar::handle:vertical:hover {{
        background-color: {p['scrollbar_hover']};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: none;
        height: 0px;
    }}
    QScrollBar:horizontal {{
        background-color: transparent;
        height: 8px;
        margin: 2px;
    }}
    QScrollBar::handle:horizontal {{
        background-color: {p['scrollbar']};
        min-width: 28px;
        border-radius: 4px;
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
        background: none;
        width: 0px;
    }}

    /* ToolTip & Menu */
    QToolTip {{
        background-color: {p['tooltip_bg']};
        color: {p['text']};
        border: 1px solid {p['tooltip_border']};
        border-radius: 8px;
        padding: 6px 10px;
        font-size: 12px;
    }}
    QMenu {{
        background-color: {p['surface']};
        color: {p['text']};
        border: 1px solid {p['border_strong']};
        border-radius: 10px;
        padding: 6px;
    }}
    QMenu::item {{
        padding: 7px 18px;
        border-radius: 6px;
    }}
    QMenu::item:selected {{
        background-color: {p['primary_soft']};
        color: {p['primary_text']};
    }}
    """
