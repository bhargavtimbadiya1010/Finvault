"""Reusable modern fintech UI components for FinVault."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QTextCharFormat
from PySide6.QtWidgets import (
    QCalendarWidget,
    QDateEdit,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.ui.charts import SparklineWidget
from app.ui.icons import svg_pixmap
from app.ui.theme import DARK_PALETTE


class Card(QFrame):
    """Rounded bordered fintech surface card."""

    def __init__(self, parent: QWidget | None = None, *, alt: bool = False, padding: int = 18) -> None:
        super().__init__(parent)
        self.setObjectName("CardAlt" if alt else "Card")
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(padding, padding, padding, padding)
        self.main_layout.setSpacing(12)


class PillBadge(QLabel):
    """Compact colored status/delta pill badge."""

    def __init__(self, text: str = "", color: str = "#6366F1", bg: str | None = None, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(21)
        self.set_style(color, bg)

    def set_style(self, color: str, bg: str | None = None) -> None:
        c = QColor(color)
        bg_css = bg or f"rgba({c.red()}, {c.green()}, {c.blue()}, 0.16)"
        self.setStyleSheet(
            f"background-color: {bg_css}; color: {color}; "
            "border-radius: 6px; padding: 2px 8px; font-size: 11px; font-weight: 700;"
        )


class IconBadge(QLabel):
    """Rounded square icon container tinted with a soft accent background."""

    def __init__(self, icon_name: str, color: str = "#6366F1", size: int = 38, icon_size: int = 19, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._size = size
        self._icon_size = icon_size
        self.update_icon(icon_name, color)

    def update_icon(self, icon_name: str, color: str) -> None:
        c = QColor(color)
        self.setStyleSheet(
            f"background-color: rgba({c.red()}, {c.green()}, {c.blue()}, 0.16); "
            f"border-radius: {max(8, self._size // 4)}px;"
        )
        self.setPixmap(svg_pixmap(icon_name, color, self._icon_size))


class ColorProgressBar(QWidget):
    """Smooth rounded custom progress bar with dynamic threshold color."""

    def __init__(self, height: int = 8, palette: dict[str, str] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._p = palette or DARK_PALETTE
        self._pct = 0.0
        self._color = "#6366F1"
        self.setFixedHeight(height)

    def set_theme(self, palette: dict[str, str]) -> None:
        self._p = palette
        self.update()

    def set_progress(self, pct: float, color: str) -> None:
        self._pct = max(0.0, min(100.0, float(pct)))
        self._color = color
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        r = h / 2.0
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(self._p["surface_hover"]))
        painter.drawRoundedRect(0, 0, w, h, r, r)
        if self._pct > 0:
            fw = max(h, w * (self._pct / 100.0))
            painter.setBrush(QColor(self._color))
            painter.drawRoundedRect(0, 0, min(w, fw), h, r, r)


class KpiCard(Card):
    """Executive KPI card with icon, tabular figure, delta badge, and sparkline."""

    def __init__(self, title: str, icon_name: str, accent: str, parent: QWidget | None = None) -> None:
        super().__init__(parent, padding=16)
        self._accent = accent
        self.setMinimumHeight(148)
        self.main_layout.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(10)
        lbl = QLabel(title.upper())
        lbl.setProperty("role", "kpiLabel")
        self.icon_badge = IconBadge(icon_name, accent, size=34, icon_size=17)
        top.addWidget(lbl)
        top.addStretch()
        top.addWidget(self.icon_badge)
        self.main_layout.addLayout(top)

        self.value_label = QLabel("₹0")
        self.value_label.setProperty("role", "kpiValue")
        self.main_layout.addWidget(self.value_label)

        bot = QHBoxLayout()
        bot.setSpacing(8)
        left_col = QVBoxLayout()
        left_col.setSpacing(4)
        self.badge = PillBadge("", accent)
        self.sub_label = QLabel("")
        self.sub_label.setProperty("role", "subtle")
        self.sub_label.setStyleSheet("font-size: 11px;")
        left_col.addWidget(self.badge)
        left_col.addWidget(self.sub_label)
        bot.addLayout(left_col, 1)

        self.spark = SparklineWidget(accent)
        self.spark.setFixedWidth(96)
        bot.addWidget(self.spark)
        self.main_layout.addLayout(bot)

    def update_kpi(
        self,
        value_text: str,
        *,
        badge_text: str = "",
        badge_color: str | None = None,
        sub_text: str = "",
        spark_data: list[int | float] | None = None,
        accent: str | None = None,
    ) -> None:
        self.value_label.setText(value_text)
        if badge_text:
            self.badge.setText(badge_text)
            self.badge.set_style(badge_color or self._accent)
            self.badge.show()
        else:
            self.badge.hide()
        self.sub_label.setText(sub_text)
        if spark_data:
            self.spark.set_data(spark_data, accent or self._accent)
            self.spark.show()
        else:
            self.spark.hide()


class EmptyState(QWidget):
    """Polished empty state placeholder with icon, message, and optional CTA."""

    action_clicked = Signal()

    def __init__(self, icon_name: str, title: str, subtitle: str, button_text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.setContentsMargins(24, 36, 24, 36)
        lay.setSpacing(10)
        icon = IconBadge(icon_name, "#6366F1", size=54, icon_size=26)
        t = QLabel(title)
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t.setStyleSheet("font-size: 15px; font-weight: 700;")
        s = QLabel(subtitle)
        s.setAlignment(Qt.AlignmentFlag.AlignCenter)
        s.setWordWrap(True)
        s.setMaximumWidth(380)
        s.setProperty("role", "muted")
        lay.addWidget(icon, alignment=Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(t)
        lay.addWidget(s)
        if button_text:
            btn = QPushButton(button_text)
            btn.setProperty("variant", "primary")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(self.action_clicked.emit)
            lay.addSpacing(6)
            lay.addWidget(btn, alignment=Qt.AlignmentFlag.AlignCenter)


class ToastNotification(QFrame):
    """Non-blocking sleek floating toast message with optional action button (e.g., Undo)."""

    action_clicked = Signal()

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("Toast")
        self.hide()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(12)
        self.icon_lbl = QLabel()
        self.msg_lbl = QLabel()
        self.msg_lbl.setStyleSheet("color: #FFFFFF; font-size: 13px; font-weight: 600;")
        self.action_btn = QPushButton()
        self.action_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.action_btn.setStyleSheet(
            "background: rgba(255,255,255,0.22); color: #FFFFFF; border: none; "
            "border-radius: 6px; padding: 4px 10px; font-size: 12px; font-weight: 700;"
        )
        self.action_btn.clicked.connect(self._on_action)
        self.action_btn.hide()
        lay.addWidget(self.icon_lbl)
        lay.addWidget(self.msg_lbl)
        lay.addWidget(self.action_btn)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self._callback = None

    def _on_action(self) -> None:
        cb = self._callback
        self._callback = None
        self.hide()
        if cb:
            cb()
        self.action_clicked.emit()

    def show_message(
        self,
        message: str,
        *,
        level: str = "success",
        duration_ms: int = 3400,
        action_text: str = "",
        callback=None,
    ) -> None:
        colors = {
            "success": ("#059669", "check_circle"),
            "error": ("#E11D48", "alert_triangle"),
            "warning": ("#D97706", "alert_triangle"),
            "info": ("#4F46E5", "info"),
        }
        bg, ic = colors.get(level, colors["info"])
        self.setStyleSheet(f"QFrame#Toast {{ background-color: {bg}; border-radius: 10px; }}")
        self.icon_lbl.setPixmap(svg_pixmap(ic, "#FFFFFF", 18))
        self.msg_lbl.setText(message)
        if action_text and callback:
            self.action_btn.setText(action_text)
            self.action_btn.show()
            self._callback = callback
        else:
            self.action_btn.hide()
            self._callback = None
        self.adjustSize()
        pw = self.parentWidget()
        if pw:
            x = (pw.width() - self.width()) // 2
            y = pw.height() - self.height() - 26
            self.move(max(12, x), max(12, y))
        self.raise_()
        self.show()
        self._timer.start(duration_ms)


def make_divider() -> QFrame:
    d = QFrame()
    d.setObjectName("Divider")
    return d


def confirm_action(parent: QWidget, title: str, message: str) -> bool:
    ans = QMessageBox.question(
        parent,
        title,
        message,
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    return ans == QMessageBox.StandardButton.Yes


def configure_date_edit(dt: QDateEdit) -> QDateEdit:
    """Apply clean, spacious, cross-theme popup calendar geometry to any QDateEdit."""
    dt.setCalendarPopup(True)
    dt.setDisplayFormat("yyyy-MM-dd")
    cal = dt.calendarWidget()
    if cal is not None:
        cal.setMinimumSize(336, 276)
        cal.setGridVisible(False)
        cal.setNavigationBarVisible(True)
        cal.setFirstDayOfWeek(Qt.DayOfWeek.Monday)
        cal.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        cal.setHorizontalHeaderFormat(QCalendarWidget.HorizontalHeaderFormat.ShortDayNames)
        # Soft neutral weekday header & subtle rose Sunday indicator
        sun_fmt = QTextCharFormat()
        sun_fmt.setForeground(QColor("#F43F5E"))
        cal.setWeekdayTextFormat(Qt.DayOfWeek.Sunday, sun_fmt)
        sat_fmt = QTextCharFormat()
        sat_fmt.setForeground(QColor("#818CF8"))
        cal.setWeekdayTextFormat(Qt.DayOfWeek.Saturday, sat_fmt)
    return dt
