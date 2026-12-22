"""Custom high-DPI interactive fintech charts rendered with Qt QPainter."""

from __future__ import annotations

import math
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QToolTip, QWidget

from app.money import format_inr, format_inr_compact
from app.ui.theme import DARK_PALETTE


def _smooth_path(points: list[QPointF]) -> QPainterPath:
    path = QPainterPath()
    if not points:
        return path
    path.moveTo(points[0])
    if len(points) == 1:
        return path
    for i in range(len(points) - 1):
        p0 = points[i]
        p1 = points[i + 1]
        cx = (p0.x() + p1.x()) / 2.0
        path.cubicTo(QPointF(cx, p0.y()), QPointF(cx, p1.y()), p1)
    return path


def _draw_tooltip_card(
    painter: QPainter,
    anchor: QPointF,
    bounds: QRectF,
    lines: list[tuple[str, str, str]],
    palette: dict[str, str],
    header: str = "",
) -> None:
    """Draw a sleek floating chart tooltip pill clamped cleanly inside widget bounds."""
    f_head = QFont("Segoe UI", 9, QFont.Weight.Bold)
    f_row = QFont("Segoe UI", 8)
    f_val = QFont("Segoe UI", 8, QFont.Weight.Bold)
    fm_h = QFontMetrics(f_head)
    fm_r = QFontMetrics(f_row)
    fm_v = QFontMetrics(f_val)

    w = fm_h.horizontalAdvance(header) + 28 if header else 120
    for lbl, val, _ in lines:
        rw = fm_r.horizontalAdvance(lbl) + fm_v.horizontalAdvance(val) + 46
        w = max(w, rw)
    h = 16 + (20 if header else 0) + len(lines) * 18

    x = anchor.x() + 14
    if x + w > bounds.right() - 6:
        x = anchor.x() - w - 14
    x = max(bounds.left() + 4, min(x, bounds.right() - w - 4))
    y = max(bounds.top() + 4, min(anchor.y() - h / 2.0, bounds.bottom() - h - 4))

    rect = QRectF(x, y, w, h)
    painter.save()
    painter.setPen(QPen(QColor(palette["tooltip_border"]), 1))
    painter.setBrush(QColor(palette["tooltip_bg"]))
    painter.drawRoundedRect(rect, 9, 9)

    cy = y + 9
    if header:
        painter.setFont(f_head)
        painter.setPen(QColor(palette["text"]))
        painter.drawText(QRectF(x + 12, cy, w - 24, 16), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, header)
        cy += 20
    for lbl, val, dot_color in lines:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(dot_color))
        painter.drawEllipse(QPointF(x + 15, cy + 8), 3.5, 3.5)
        painter.setFont(f_row)
        painter.setPen(QColor(palette["text_secondary"]))
        painter.drawText(QRectF(x + 24, cy, w - 36, 16), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, lbl)
        painter.setFont(f_val)
        painter.setPen(QColor(palette["text"]))
        painter.drawText(QRectF(x + 24, cy, w - 36, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, val)
        cy += 18
    painter.restore()


class SparklineWidget(QWidget):
    """Minimal smooth gradient sparkline for KPI cards."""

    def __init__(self, color: str = "#6366F1", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._values: list[float] = []
        self._color = color
        self.setFixedHeight(36)
        self.setMinimumWidth(80)

    def set_data(self, values: list[int | float], color: str | None = None) -> None:
        self._values = [float(v) for v in values]
        if color:
            self._color = color
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        if len(self._values) < 2:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        pad = 3.0
        lo, hi = min(self._values), max(self._values)
        span = (hi - lo) if hi != lo else 1.0
        step = (w - pad * 2) / (len(self._values) - 1)
        pts = [
            QPointF(pad + i * step, h - pad - ((v - lo) / span) * (h - pad * 2))
            for i, v in enumerate(self._values)
        ]
        line = _smooth_path(pts)
        area = QPainterPath(line)
        area.lineTo(pts[-1].x(), h)
        area.lineTo(pts[0].x(), h)
        area.closeSubpath()

        c = QColor(self._color)
        grad = QLinearGradient(0, 0, 0, h)
        c_top = QColor(c)
        c_top.setAlpha(75)
        c_bot = QColor(c)
        c_bot.setAlpha(0)
        grad.setColorAt(0.0, c_top)
        grad.setColorAt(1.0, c_bot)
        painter.fillPath(area, grad)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(c, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPath(line)
        # End dot highlight
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(c)
        painter.drawEllipse(pts[-1], 3.0, 3.0)


class CashFlowAreaChart(QWidget):
    """Smooth Bezier dual-series area chart (Income vs Expense) with hover tooltip."""

    def __init__(self, palette: dict[str, str] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._p = palette or DARK_PALETTE
        self._data: list[dict[str, Any]] = []
        self._hover_idx: int = -1
        self.setMouseTracking(True)
        self.setMinimumHeight(230)

    def set_theme(self, palette: dict[str, str]) -> None:
        self._p = palette
        self.update()

    def set_data(self, items: list[dict[str, Any]]) -> None:
        self._data = list(items)
        self._hover_idx = -1
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover_idx = -1
        self.update()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if not self._data:
            return
        left, right = 58.0, 16.0
        cw = max(1.0, self.width() - left - right)
        x = event.position().x() - left
        if x < -10 or x > cw + 10:
            idx = -1
        elif len(self._data) == 1:
            idx = 0
        else:
            step = cw / (len(self._data) - 1)
            idx = max(0, min(len(self._data) - 1, int(round(x / step))))
        if idx != self._hover_idx:
            self._hover_idx = idx
            self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        w, h = float(self.width()), float(self.height())
        if not self._data or all(d["income_paise"] == 0 and d["expense_paise"] == 0 for d in self._data):
            painter.setPen(QColor(self._p["text_muted"]))
            painter.setFont(QFont("Segoe UI", 11))
            painter.drawText(QRectF(0, 0, w, h), Qt.AlignmentFlag.AlignCenter, "No cash flow data for this period yet.")
            return

        left, right, top, bottom = 60.0, 16.0, 26.0, 32.0
        plot = QRectF(left, top, max(10.0, w - left - right), max(10.0, h - top - bottom))

        max_val = max(
            max(d["income_paise"], d["expense_paise"]) for d in self._data
        )
        max_val = max(max_val * 1.15, 100_00)

        # Legend top-right
        painter.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        lx = plot.right() - 155
        for label, col in [("Income", self._p["success"]), ("Expense", self._p["danger"])]:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(col))
            painter.drawEllipse(QPointF(lx, 11), 4, 4)
            painter.setPen(QColor(self._p["text_secondary"]))
            painter.drawText(QRectF(lx + 9, 2, 65, 18), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, label)
            lx += 78

        # Horizontal gridlines & Y labels
        grid_pen = QPen(QColor(self._p["grid"]), 1, Qt.PenStyle.DashLine)
        painter.setFont(QFont("Segoe UI", 8))
        for i in range(5):
            frac = i / 4.0
            gy = plot.bottom() - frac * plot.height()
            painter.setPen(grid_pen)
            painter.drawLine(QPointF(plot.left(), gy), QPointF(plot.right(), gy))
            painter.setPen(QColor(self._p["text_muted"]))
            lbl = format_inr_compact(int(round(max_val * frac)))
            painter.drawText(QRectF(0, gy - 9, left - 8, 18), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, lbl)

        n = len(self._data)
        step = plot.width() / (n - 1) if n > 1 else 0
        inc_pts, exp_pts = [], []
        for i, d in enumerate(self._data):
            px = plot.left() + i * step if n > 1 else plot.center().x()
            iy = plot.bottom() - (d["income_paise"] / max_val) * plot.height()
            ey = plot.bottom() - (d["expense_paise"] / max_val) * plot.height()
            inc_pts.append(QPointF(px, iy))
            exp_pts.append(QPointF(px, ey))

        def draw_series(pts: list[QPointF], color_hex: str, fill_alpha: int) -> None:
            col = QColor(color_hex)
            path = _smooth_path(pts)
            area = QPainterPath(path)
            area.lineTo(pts[-1].x(), plot.bottom())
            area.lineTo(pts[0].x(), plot.bottom())
            area.closeSubpath()
            grad = QLinearGradient(0, plot.top(), 0, plot.bottom())
            c_top = QColor(col)
            c_top.setAlpha(fill_alpha)
            c_bot = QColor(col)
            c_bot.setAlpha(4)
            grad.setColorAt(0.0, c_top)
            grad.setColorAt(1.0, c_bot)
            painter.fillPath(area, grad)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(col, 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawPath(path)

        draw_series(inc_pts, self._p["success"], 62)
        draw_series(exp_pts, self._p["danger"], 48)

        # X-axis labels
        painter.setFont(QFont("Segoe UI", 8))
        for i, d in enumerate(self._data):
            px = inc_pts[i].x()
            painter.setPen(QColor(self._p["text"] if i == self._hover_idx else self._p["text_muted"]))
            painter.drawText(QRectF(px - 22, plot.bottom() + 6, 44, 18), Qt.AlignmentFlag.AlignCenter, d["label"])

        # Hover crosshair & tooltip
        if 0 <= self._hover_idx < n:
            hi = self._hover_idx
            d = self._data[hi]
            hx = inc_pts[hi].x()
            painter.setPen(QPen(QColor(self._p["primary"]), 1.2, Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(hx, plot.top()), QPointF(hx, plot.bottom()))

            for pt, col in ((inc_pts[hi], self._p["success"]), (exp_pts[hi], self._p["danger"])):
                painter.setPen(QPen(QColor(self._p["surface"]), 2))
                painter.setBrush(QColor(col))
                painter.drawEllipse(pt, 5, 5)

            _draw_tooltip_card(
                painter,
                QPointF(hx, min(inc_pts[hi].y(), exp_pts[hi].y())),
                QRectF(0, 0, w, h),
                [
                    ("Income", format_inr(d["income_paise"], show_paise=False), self._p["success"]),
                    ("Expense", format_inr(d["expense_paise"], show_paise=False), self._p["danger"]),
                    ("Net", format_inr(d["net_paise"], show_paise=False, show_sign=True), self._p["primary"]),
                    ("Savings", f"{d['savings_rate_pct']:.1f}%", self._p["info"]),
                ],
                self._p,
                header=d["full_label"],
            )


class GroupedCashFlowBarChart(QWidget):
    """Grouped rounded bar chart (Income vs Expense) with Net Savings trend line."""

    def __init__(self, palette: dict[str, str] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._p = palette or DARK_PALETTE
        self._data: list[dict[str, Any]] = []
        self._hover_idx = -1
        self.setMouseTracking(True)
        self.setMinimumHeight(250)

    def set_theme(self, palette: dict[str, str]) -> None:
        self._p = palette
        self.update()

    def set_data(self, items: list[dict[str, Any]]) -> None:
        self._data = list(items)
        self._hover_idx = -1
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover_idx = -1
        self.update()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if not self._data:
            return
        left, right = 60.0, 16.0
        cw = max(1.0, self.width() - left - right)
        x = event.position().x() - left
        if 0 <= x <= cw:
            idx = int(x / (cw / len(self._data)))
            idx = max(0, min(len(self._data) - 1, idx))
        else:
            idx = -1
        if idx != self._hover_idx:
            self._hover_idx = idx
            self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        if not self._data:
            return
        left, right, top, bottom = 60.0, 16.0, 28.0, 32.0
        plot = QRectF(left, top, max(10.0, w - left - right), max(10.0, h - top - bottom))
        max_val = max(
            max(d["income_paise"], d["expense_paise"], abs(d["net_paise"])) for d in self._data
        )
        max_val = max(max_val * 1.15, 100_00)

        # Legend
        lx = plot.right() - 220
        painter.setFont(QFont("Segoe UI", 8, QFont.Weight.DemiBold))
        for txt, col in [("Income", self._p["success"]), ("Expense", self._p["danger"]), ("Net", self._p["primary"])]:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(col))
            painter.drawRoundedRect(QRectF(lx, 7, 10, 10), 3, 3)
            painter.setPen(QColor(self._p["text_secondary"]))
            painter.drawText(QRectF(lx + 14, 3, 55, 18), Qt.AlignmentFlag.AlignVCenter, txt)
            lx += 74

        grid_pen = QPen(QColor(self._p["grid"]), 1, Qt.PenStyle.DashLine)
        painter.setFont(QFont("Segoe UI", 8))
        for i in range(5):
            frac = i / 4.0
            gy = plot.bottom() - frac * plot.height()
            painter.setPen(grid_pen)
            painter.drawLine(QPointF(plot.left(), gy), QPointF(plot.right(), gy))
            painter.setPen(QColor(self._p["text_muted"]))
            painter.drawText(QRectF(0, gy - 9, left - 8, 18), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, format_inr_compact(int(max_val * frac)))

        n = len(self._data)
        slot = plot.width() / n
        bar_w = max(5.0, min(20.0, slot * 0.28))
        net_pts: list[QPointF] = []

        for i, d in enumerate(self._data):
            cx = plot.left() + slot * (i + 0.5)
            if i == self._hover_idx:
                painter.setPen(Qt.PenStyle.NoPen)
                hov = QColor(self._p["primary"])
                hov.setAlpha(20)
                painter.setBrush(hov)
                painter.drawRoundedRect(QRectF(plot.left() + slot * i + 2, plot.top(), slot - 4, plot.height()), 6, 6)

            ih = (d["income_paise"] / max_val) * plot.height()
            eh = (d["expense_paise"] / max_val) * plot.height()
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(self._p["success"]))
            if ih > 0:
                painter.drawRoundedRect(QRectF(cx - bar_w - 1.5, plot.bottom() - ih, bar_w, max(3.0, ih)), 4, 4)
            painter.setBrush(QColor(self._p["danger"]))
            if eh > 0:
                painter.drawRoundedRect(QRectF(cx + 1.5, plot.bottom() - eh, bar_w, max(3.0, eh)), 4, 4)

            ny = plot.bottom() - (max(0, d["net_paise"]) / max_val) * plot.height()
            net_pts.append(QPointF(cx, ny))

            painter.setPen(QColor(self._p["text"] if i == self._hover_idx else self._p["text_muted"]))
            painter.setFont(QFont("Segoe UI", 8))
            painter.drawText(QRectF(cx - 24, plot.bottom() + 6, 48, 18), Qt.AlignmentFlag.AlignCenter, d["label"])

        if len(net_pts) >= 2:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(self._p["primary"]), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawPath(_smooth_path(net_pts))
        for pt in net_pts:
            painter.setPen(QPen(QColor(self._p["surface"]), 1.5))
            painter.setBrush(QColor(self._p["primary"]))
            painter.drawEllipse(pt, 3.5, 3.5)

        if 0 <= self._hover_idx < n:
            d = self._data[self._hover_idx]
            cx = plot.left() + slot * (self._hover_idx + 0.5)
            _draw_tooltip_card(
                painter,
                QPointF(cx, plot.center().y()),
                QRectF(0, 0, w, h),
                [
                    ("Income", format_inr(d["income_paise"], show_paise=False), self._p["success"]),
                    ("Expense", format_inr(d["expense_paise"], show_paise=False), self._p["danger"]),
                    ("Net", format_inr(d["net_paise"], show_paise=False, show_sign=True), self._p["primary"]),
                ],
                self._p,
                header=d["full_label"],
            )


class DonutChartWidget(QWidget):
    """Interactive donut chart with hover slice pop-out and click signal."""

    slice_clicked = Signal(object)  # emits category_id

    def __init__(self, palette: dict[str, str] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._p = palette or DARK_PALETTE
        self._items: list[dict[str, Any]] = []
        self._center_label = "Total Spent"
        self._hover_idx = -1
        self._slices: list[tuple[float, float]] = []  # start_deg, span_deg
        self.setMouseTracking(True)
        self.setMinimumHeight(210)

    def set_theme(self, palette: dict[str, str]) -> None:
        self._p = palette
        self.update()

    def set_data(self, items: list[dict[str, Any]], center_label: str = "Total Spent") -> None:
        # Show top 6 explicitly, group remainder into 'Others'
        self._center_label = center_label
        if len(items) > 6:
            top = list(items[:6])
            rest_amt = sum(x["amount_paise"] for x in items[6:])
            total = sum(x["amount_paise"] for x in items)
            top.append(
                {
                    "category_id": None,
                    "name": "Others",
                    "color": "#64748B",
                    "amount_paise": rest_amt,
                    "pct": round(rest_amt * 100.0 / total, 1) if total else 0.0,
                }
            )
            self._items = top
        else:
            self._items = list(items)
        self._hover_idx = -1
        self.update()

    def _hit_test(self, pos: QPointF) -> int:
        if not self._items:
            return -1
        ring_rect, outer_r, inner_r = self._geometry()
        c = ring_rect.center()
        dx, dy = pos.x() - c.x(), c.y() - pos.y()
        dist = math.hypot(dx, dy)
        if not (inner_r <= dist <= outer_r + 8):
            return -1
        angle = math.degrees(math.atan2(dy, dx))
        if angle < 0:
            angle += 360.0
        # Qt angles start at 3 o'clock CCW; our slices start at 90 (12 o'clock) going CW (negative)
        cw_from_top = (90.0 - angle) % 360.0
        acc = 0.0
        total = sum(x["amount_paise"] for x in self._items)
        for i, item in enumerate(self._items):
            span = (item["amount_paise"] / max(1, total)) * 360.0
            if acc <= cw_from_top < acc + span:
                return i
            acc += span
        return -1

    def _geometry(self) -> tuple[QRectF, float, float]:
        w, h = float(self.width()), float(self.height())
        ring_zone = min(h - 18, w * 0.41)
        d = max(108.0, ring_zone)
        x = 6.0
        y = (h - d) / 2.0
        return QRectF(x, y, d, d), d / 2.0, d * 0.34

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover_idx = -1
        self.update()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        idx = self._hit_test(event.position())
        if idx != self._hover_idx:
            self._hover_idx = idx
            self.setCursor(Qt.CursorShape.PointingHandCursor if idx >= 0 else Qt.CursorShape.ArrowCursor)
            self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        idx = self._hit_test(event.position())
        if idx >= 0 and self._items[idx].get("category_id") is not None:
            self.slice_clicked.emit(self._items[idx]["category_id"])

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        total = sum(x["amount_paise"] for x in self._items)
        if not self._items or total <= 0:
            painter.setPen(QColor(self._p["text_muted"]))
            painter.setFont(QFont("Segoe UI", 10))
            painter.drawText(QRectF(0, 0, w, h), Qt.AlignmentFlag.AlignCenter, "No expenses in this period.")
            return

        ring_rect, outer_r, inner_r = self._geometry()
        thickness = outer_r - inner_r
        base_rect = ring_rect.adjusted(thickness / 2 + 5, thickness / 2 + 5, -(thickness / 2 + 5), -(thickness / 2 + 5))

        start_deg = 90.0
        for i, item in enumerate(self._items):
            span = (item["amount_paise"] / total) * 360.0
            is_hov = i == self._hover_idx
            pen_w = thickness + (6 if is_hov else 0)
            col = QColor(item["color"])
            if self._hover_idx >= 0 and not is_hov:
                col.setAlpha(135)
            pen = QPen(col, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap)
            painter.setPen(pen)
            gap = 1.5 if len(self._items) > 1 else 0.0
            painter.drawArc(base_rect, int(round((start_deg - gap / 2) * 16)), int(round(-(max(1.0, span - gap)) * 16)))
            start_deg -= span

        # Center text
        center = ring_rect.center()
        inner_box = QRectF(center.x() - inner_r + 4, center.y() - 30, (inner_r - 4) * 2, 60)
        if 0 <= self._hover_idx < len(self._items):
            it = self._items[self._hover_idx]
            painter.setPen(QColor(self._p["text_secondary"]))
            painter.setFont(QFont("Segoe UI", 8, QFont.Weight.DemiBold))
            painter.drawText(QRectF(inner_box.x(), inner_box.y(), inner_box.width(), 20), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextDontClip, it["name"][:14])
            painter.setPen(QColor(it["color"]))
            painter.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
            painter.drawText(QRectF(inner_box.x(), inner_box.y() + 18, inner_box.width(), 26), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextDontClip, format_inr_compact(it["amount_paise"]))
            painter.setPen(QColor(self._p["text_muted"]))
            painter.setFont(QFont("Segoe UI", 8))
            painter.drawText(QRectF(inner_box.x(), inner_box.y() + 42, inner_box.width(), 18), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextDontClip, f"{it['pct']:.1f}%")
        else:
            painter.setPen(QColor(self._p["text_muted"]))
            painter.setFont(QFont("Segoe UI", 8))
            painter.drawText(QRectF(inner_box.x(), inner_box.y() + 6, inner_box.width(), 18), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextDontClip, self._center_label)
            painter.setPen(QColor(self._p["text"]))
            painter.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
            painter.drawText(QRectF(inner_box.x(), inner_box.y() + 24, inner_box.width(), 28), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextDontClip, format_inr_compact(total))

        # Right-side crisp legend
        leg_x = ring_rect.right() + 18
        leg_w = max(80.0, w - leg_x - 6)
        row_h = 25.0
        leg_y = max(8.0, (h - len(self._items) * row_h) / 2.0)
        for i, item in enumerate(self._items):
            if self._hover_idx == i:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(self._p["surface_hover"]))
                painter.drawRoundedRect(QRectF(leg_x - 6, leg_y, leg_w + 6, row_h - 2), 6, 6)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(item["color"]))
            painter.drawRoundedRect(QRectF(leg_x, leg_y + 7, 9, 9), 3, 3)
            painter.setPen(QColor(self._p["text"] if i == self._hover_idx else self._p["text_secondary"]))
            lbl_font = QFont("Segoe UI", 9, QFont.Weight.DemiBold if i == self._hover_idx else QFont.Weight.Normal)
            painter.setFont(lbl_font)
            name_avail = max(36.0, leg_w - 54.0)
            name_txt = QFontMetrics(lbl_font).elidedText(item["name"], Qt.TextElideMode.ElideRight, int(name_avail))
            painter.drawText(QRectF(leg_x + 15, leg_y, name_avail, row_h - 2), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, name_txt)
            painter.setPen(QColor(self._p["text"]))
            painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
            painter.drawText(QRectF(leg_x + leg_w - 38.0, leg_y, 38.0, row_h - 2), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{item['pct']:.0f}%")
            leg_y += row_h


class RadialGaugeWidget(QWidget):
    """Circular radial progress ring for Financial Health Score & Savings Goals."""

    def __init__(
        self,
        *,
        size: int = 120,
        stroke: int = 11,
        palette: dict[str, str] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._p = palette or DARK_PALETTE
        self._value = 0.0
        self._max_value = 100.0
        self._color = "#10B981"
        self._center_text = "0"
        self._sub_text = ""
        self._stroke = stroke
        self.setFixedSize(size, size)

    def set_theme(self, palette: dict[str, str]) -> None:
        self._p = palette
        self.update()

    def set_value(
        self,
        value: float,
        max_value: float = 100.0,
        *,
        color: str = "#10B981",
        center_text: str | None = None,
        sub_text: str = "",
    ) -> None:
        self._value = max(0.0, float(value))
        self._max_value = max(0.001, float(max_value))
        self._color = color
        self._center_text = center_text if center_text is not None else f"{int(round(self._value))}"
        self._sub_text = sub_text
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pad = self._stroke / 2.0 + 4.0
        rect = QRectF(pad, pad, self.width() - pad * 2, self.height() - pad * 2)

        # Background track
        track_pen = QPen(QColor(self._p["surface_hover"]), self._stroke, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(track_pen)
        painter.drawArc(rect, 0, 360 * 16)

        # Active arc
        pct = min(1.0, self._value / self._max_value)
        if pct > 0:
            arc_pen = QPen(QColor(self._color), self._stroke, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(arc_pen)
            painter.drawArc(rect, 90 * 16, int(round(-pct * 360 * 16)))

        # Center text
        f_sz = max(11, int(self.width() * 0.19))
        painter.setPen(QColor(self._p["text"]))
        painter.setFont(QFont("Segoe UI", f_sz, QFont.Weight.Bold))
        if self._sub_text:
            f_main = QFont("Segoe UI", f_sz, QFont.Weight.Bold)
            fm_main = QFontMetrics(f_main)
            f_sub = QFont("Segoe UI", max(7, int(self.width() * 0.085)), QFont.Weight.DemiBold)
            fm_sub = QFontMetrics(f_sub)
            total_h = fm_main.height() + fm_sub.height()
            top_y = (self.height() - total_h) / 2.0
            painter.setFont(f_main)
            painter.drawText(
                QRectF(0, top_y, self.width(), fm_main.height()),
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextDontClip,
                self._center_text,
            )
            painter.setPen(QColor(self._p["text_secondary"]))
            painter.setFont(f_sub)
            painter.drawText(
                QRectF(0, top_y + fm_main.height() - 2, self.width(), fm_sub.height() + 2),
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextDontClip,
                self._sub_text,
            )
        else:
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextDontClip, self._center_text)


class NetWorthLineChart(QWidget):
    """Cumulative Net Worth area chart with smooth gradient and crosshair hover."""

    def __init__(self, palette: dict[str, str] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._p = palette or DARK_PALETTE
        self._data: list[dict[str, Any]] = []
        self._hover_idx = -1
        self.setMouseTracking(True)
        self.setMinimumHeight(210)

    def set_theme(self, palette: dict[str, str]) -> None:
        self._p = palette
        self.update()

    def set_data(self, items: list[dict[str, Any]]) -> None:
        self._data = list(items)
        self._hover_idx = -1
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover_idx = -1
        self.update()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if not self._data:
            return
        left, right = 64.0, 16.0
        cw = max(1.0, self.width() - left - right)
        x = event.position().x() - left
        if -10 <= x <= cw + 10 and len(self._data) > 1:
            idx = max(0, min(len(self._data) - 1, int(round(x / (cw / (len(self._data) - 1))))))
        elif len(self._data) == 1:
            idx = 0
        else:
            idx = -1
        if idx != self._hover_idx:
            self._hover_idx = idx
            self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        if not self._data:
            return
        left, right, top, bottom = 64.0, 16.0, 18.0, 30.0
        plot = QRectF(left, top, max(10.0, w - left - right), max(10.0, h - top - bottom))
        vals = [d["net_worth_paise"] for d in self._data]
        lo, hi = min(vals), max(vals)
        pad = max(1000_00, int((hi - lo) * 0.18))
        lo_y, hi_y = lo - pad, hi + pad
        span = max(1, hi_y - lo_y)

        grid_pen = QPen(QColor(self._p["grid"]), 1, Qt.PenStyle.DashLine)
        painter.setFont(QFont("Segoe UI", 8))
        for i in range(4):
            frac = i / 3.0
            gy = plot.bottom() - frac * plot.height()
            painter.setPen(grid_pen)
            painter.drawLine(QPointF(plot.left(), gy), QPointF(plot.right(), gy))
            painter.setPen(QColor(self._p["text_muted"]))
            painter.drawText(QRectF(0, gy - 9, left - 8, 18), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, format_inr_compact(int(lo_y + span * frac)))

        n = len(self._data)
        step = plot.width() / (n - 1) if n > 1 else 0
        pts = [
            QPointF(
                plot.left() + i * step if n > 1 else plot.center().x(),
                plot.bottom() - ((d["net_worth_paise"] - lo_y) / span) * plot.height(),
            )
            for i, d in enumerate(self._data)
        ]
        line = _smooth_path(pts)
        area = QPainterPath(line)
        area.lineTo(pts[-1].x(), plot.bottom())
        area.lineTo(pts[0].x(), plot.bottom())
        area.closeSubpath()

        col = QColor(self._p["primary"])
        grad = QLinearGradient(0, plot.top(), 0, plot.bottom())
        c1, c2 = QColor(col), QColor(col)
        c1.setAlpha(70)
        c2.setAlpha(5)
        grad.setColorAt(0.0, c1)
        grad.setColorAt(1.0, c2)
        painter.fillPath(area, grad)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(col, 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPath(line)

        for i, d in enumerate(self._data):
            painter.setPen(QColor(self._p["text"] if i == self._hover_idx else self._p["text_muted"]))
            painter.drawText(QRectF(pts[i].x() - 22, plot.bottom() + 6, 44, 18), Qt.AlignmentFlag.AlignCenter, d["label"])

        if 0 <= self._hover_idx < n:
            d = self._data[self._hover_idx]
            pt = pts[self._hover_idx]
            painter.setPen(QPen(col, 1.2, Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(pt.x(), plot.top()), QPointF(pt.x(), plot.bottom()))
            painter.setPen(QPen(QColor(self._p["surface"]), 2))
            painter.setBrush(col)
            painter.drawEllipse(pt, 5, 5)
            _draw_tooltip_card(
                painter,
                pt,
                QRectF(0, 0, w, h),
                [
                    ("Net Worth", format_inr(d["net_worth_paise"], show_paise=False), self._p["primary"]),
                    ("Net Saved", format_inr(d["net_paise"], show_paise=False, show_sign=True), self._p["success"]),
                ],
                self._p,
                header=d["full_label"],
            )


class CalendarHeatmapWidget(QWidget):
    """GitHub-style monthly calendar daily spending heatmap with hover tooltip."""

    def __init__(self, palette: dict[str, str] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._p = palette or DARK_PALETTE
        self._heatmap: dict[str, Any] = {}
        self._cell_rects: list[tuple[QRectF, dict[str, Any]]] = []
        self.setMouseTracking(True)
        self.setMinimumHeight(215)

    def set_theme(self, palette: dict[str, str]) -> None:
        self._p = palette
        self.update()

    def set_data(self, heatmap: dict[str, Any]) -> None:
        self._heatmap = heatmap
        self.update()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        for rect, day_info in self._cell_rects:
            if rect.contains(event.position()):
                tip = (
                    f"{day_info['iso_date']}\n"
                    f"Spent: {format_inr(day_info['amount_paise'], show_paise=False)}\n"
                    f"Transactions: {day_info['tx_count']}"
                )
                QToolTip.showText(event.globalPosition().toPoint(), tip, self)
                return
        QToolTip.hideText()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._cell_rects.clear()
        days = self._heatmap.get("days", [])
        if not days:
            return
        w, h = float(self.width()), float(self.height())
        first_wd = int(self._heatmap.get("first_weekday", 0))
        max_amt = max(1, int(self._heatmap.get("max_day_paise", 0)))

        headers = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        pad_x, top_y = 6.0, 22.0
        gap = 5.0
        cols = 7
        rows = math.ceil((first_wd + len(days)) / 7.0)
        cell_w = (w - pad_x * 2 - gap * (cols - 1)) / cols
        cell_h = max(24.0, min(36.0, (h - top_y - 26 - gap * (rows - 1)) / max(1, rows)))

        painter.setFont(QFont("Segoe UI", 8, QFont.Weight.DemiBold))
        painter.setPen(QColor(self._p["text_muted"]))
        for c, name in enumerate(headers):
            cx = pad_x + c * (cell_w + gap)
            painter.drawText(QRectF(cx, 0, cell_w, 18), Qt.AlignmentFlag.AlignCenter, name)

        is_dark = self._p["mode"] == "dark"
        levels = (
            ["#162033", "#312E81", "#4F46E5", "#A21CAF", "#F43F5E"]
            if is_dark
            else ["#EEF2F7", "#C7D2FE", "#818CF8", "#F472B6", "#E11D48"]
        )

        for d in days:
            slot = first_wd + d["day"] - 1
            r_i, c_i = divmod(slot, 7)
            rx = pad_x + c_i * (cell_w + gap)
            ry = top_y + r_i * (cell_h + gap)
            rect = QRectF(rx, ry, cell_w, cell_h)
            amt = int(d["amount_paise"])
            if amt <= 0:
                lvl = 0
            else:
                ratio = amt / max_amt
                lvl = 1 if ratio <= 0.25 else (2 if ratio <= 0.5 else (3 if ratio <= 0.78 else 4))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(levels[lvl]))
            painter.drawRoundedRect(rect, 7, 7)
            text_col = "#FFFFFF" if (lvl >= 2 or (is_dark and lvl >= 1)) else self._p["text_secondary"]
            painter.setPen(QColor(text_col))
            painter.setFont(QFont("Segoe UI", 8, QFont.Weight.DemiBold))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(d["day"]))
            self._cell_rects.append((rect, d))

        # Legend bottom
        ly = h - 18
        painter.setFont(QFont("Segoe UI", 8))
        painter.setPen(QColor(self._p["text_muted"]))
        painter.drawText(QRectF(pad_x, ly, 36, 16), Qt.AlignmentFlag.AlignVCenter, "Less")
        lx = pad_x + 34
        for c in levels:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(c))
            painter.drawRoundedRect(QRectF(lx, ly + 3, 11, 11), 3, 3)
            lx += 15
        painter.setPen(QColor(self._p["text_muted"]))
        painter.drawText(QRectF(lx + 4, ly, 40, 16), Qt.AlignmentFlag.AlignVCenter, "More")


class HorizontalBarChartWidget(QWidget):
    """Clean horizontal rounded bar chart (for Weekday Spend, Category Rank, ML Forecast)."""

    def __init__(self, palette: dict[str, str] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._p = palette or DARK_PALETTE
        self._items: list[dict[str, Any]] = []
        self._value_formatter = lambda v: format_inr(v, show_paise=False)
        self.setMinimumHeight(190)

    def set_theme(self, palette: dict[str, str]) -> None:
        self._p = palette
        self.update()

    def set_data(self, items: list[dict[str, Any]]) -> None:
        """Each item: {'label': str, 'value': int, 'color': str, 'meta': str (optional)}."""
        self._items = list(items)
        self.setMinimumHeight(max(120, len(self._items) * 34 + 12))
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        if not self._items:
            painter.setPen(QColor(self._p["text_muted"]))
            painter.setFont(QFont("Segoe UI", 10))
            painter.drawText(QRectF(0, 0, w, h), Qt.AlignmentFlag.AlignCenter, "No data available.")
            return
        max_v = max(1, max(int(it["value"]) for it in self._items))
        lbl_w = min(135.0, w * 0.32)
        val_w = 88.0
        bar_x = lbl_w + 8
        bar_max = max(30.0, w - bar_x - val_w - 8)
        row_h = min(36.0, max(28.0, (h - 8) / len(self._items)))
        y = 4.0

        for it in self._items:
            painter.setPen(QColor(self._p["text"]))
            painter.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
            lbl = it["label"] if len(it["label"]) <= 20 else it["label"][:18] + "…"
            painter.drawText(QRectF(0, y, lbl_w, row_h), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, lbl)

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(self._p["surface_hover"]))
            bh = 10.0
            by = y + (row_h - bh) / 2.0
            painter.drawRoundedRect(QRectF(bar_x, by, bar_max, bh), 5, 5)
            fw = (int(it["value"]) / max_v) * bar_max
            if fw > 0:
                painter.setBrush(QColor(it.get("color", self._p["primary"])))
                painter.drawRoundedRect(QRectF(bar_x, by, max(6.0, fw), bh), 5, 5)

            painter.setPen(QColor(self._p["text"]))
            painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
            painter.drawText(QRectF(w - val_w, y, val_w, row_h), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, self._value_formatter(int(it["value"])))
            y += row_h
