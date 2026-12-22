"""Animated luxury-fintech Splash Screen shown before the Login window."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import QApplication, QWidget

from app.config import APP_NAME, APP_TAGLINE, APP_VERSION
from app.ui.icons import app_logo_pixmap


def _ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def _ease_out_back(t: float) -> float:
    t = max(0.0, min(1.0, t))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * (t - 1.0) ** 3 + c1 * (t - 1.0) ** 2


class SplashScreen(QWidget):
    """Frameless animated brand splash screen with smooth fade-out transition."""

    finished = Signal()

    def __init__(self, on_init=None, *, duration_ms: int = 2300, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._on_init = on_init
        self._init_done = False
        self._duration_ms = max(1200, int(duration_ms))
        self._fade_ms = 320
        self._elapsed_ms = 0
        self._status = "Initializing encrypted local vault..."
        self._logo_pm = app_logo_pixmap(120)

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.SplashScreen
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(560, 390)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Click to continue")

        screen = QApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            self.move(
                geo.x() + (geo.width() - self.width()) // 2,
                geo.y() + (geo.height() - self.height()) // 2,
            )

        self._timer = QTimer(self)
        self._timer.setInterval(16)  # ~60 fps
        self._timer.timeout.connect(self._tick)

    def start(self) -> None:
        self.show()
        self.raise_()
        QApplication.processEvents()
        self._timer.start()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        """Allow instant click-to-skip once DB initialization finishes."""
        if not self._init_done:
            self._run_init_step()
        if self._elapsed_ms < self._duration_ms:
            self._elapsed_ms = self._duration_ms
        super().mousePressEvent(event)

    def _run_init_step(self) -> None:
        if self._init_done:
            return
        self._init_done = True
        if self._on_init is not None:
            self._on_init()

    def _tick(self) -> None:
        self._elapsed_ms += 16
        progress = min(1.0, self._elapsed_ms / self._duration_ms)

        # Trigger real database/demo initialization right after initial splash frames paint
        if not self._init_done and self._elapsed_ms >= 220:
            self._status = "Verifying SQLite vault & double-entry ledger..."
            self.update()
            QApplication.processEvents()
            self._run_init_step()

        if progress < 0.30:
            self._status = "Initializing encrypted local vault..."
        elif progress < 0.60:
            self._status = "Verifying double-entry ledger integrity..."
        elif progress < 0.86:
            self._status = "Preparing charts & ML analytics engine..."
        else:
            self._status = "Ready — Welcome to FinVault"

        # Smooth fade-out tail
        if self._elapsed_ms > self._duration_ms:
            fade_t = (self._elapsed_ms - self._duration_ms) / self._fade_ms
            if fade_t >= 1.0:
                self._timer.stop()
                self.close()
                self.finished.emit()
                return
            self.setWindowOpacity(max(0.0, 1.0 - _ease_out_cubic(fade_t)))

        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        w, h = float(self.width()), float(self.height())
        margin = 14.0
        card = QRectF(margin, margin, w - margin * 2, h - margin * 2)
        radius = 24.0

        # Soft layered ambient shadow frame
        for i in range(4, 0, -1):
            sh = card.adjusted(-i * 2.2, -i * 1.4, i * 2.2, i * 2.8)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 26 - i * 4))
            p.drawRoundedRect(sh, radius + i * 2, radius + i * 2)

        # Clip content inside rounded card
        clip_path = QPainterPath()
        clip_path.addRoundedRect(card, radius, radius)
        p.save()
        p.setClipPath(clip_path)

        # Deep obsidian-to-indigo background gradient
        bg = QLinearGradient(card.topLeft(), card.bottomRight())
        bg.setColorAt(0.0, QColor("#0B1022"))
        bg.setColorAt(0.50, QColor("#12193A"))
        bg.setColorAt(1.0, QColor("#090E1C"))
        p.fillRect(card, bg)

        # Breathing aurora glows
        pulse = 0.5 + 0.5 * math.sin(self._elapsed_ms / 520.0)
        g_top = QRadialGradient(QPointF(w * 0.50, h * 0.34), w * (0.36 + 0.04 * pulse))
        g_top.setColorAt(0.0, QColor(124, 58, 237, 105))
        g_top.setColorAt(0.55, QColor(79, 70, 229, 36))
        g_top.setColorAt(1.0, QColor(79, 70, 229, 0))
        p.fillRect(card, g_top)

        g_bot = QRadialGradient(QPointF(w * 0.72, h * 0.76), w * 0.34)
        g_bot.setColorAt(0.0, QColor(16, 185, 129, 62))
        g_bot.setColorAt(1.0, QColor(16, 185, 129, 0))
        p.fillRect(card, g_bot)

        # Subtle dot matrix texture
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 15))
        for gx in range(int(card.left()) + 16, int(card.right()) - 8, 26):
            for gy in range(int(card.top()) + 16, int(card.bottom()) - 8, 26):
                p.drawEllipse(QPointF(gx, gy), 1.0, 1.0)

        # Progress timings
        logo_t = _ease_out_back(min(1.0, self._elapsed_ms / 620.0))
        logo_alpha = _ease_out_cubic(min(1.0, self._elapsed_ms / 380.0))
        text_t = _ease_out_cubic(min(1.0, max(0.0, (self._elapsed_ms - 260) / 520.0)))
        bar_t = _ease_out_cubic(min(1.0, self._elapsed_ms / self._duration_ms))

        # Orbital halo ring rotating smoothly around logo
        cx, cy = w / 2.0, card.top() + 124.0
        halo_r = 72.0
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(165, 180, 252, 34), 1.5))
        p.drawEllipse(QPointF(cx, cy), halo_r, halo_r)

        spin_deg = (self._elapsed_ms * 0.14) % 360.0
        arc_grad = QLinearGradient(cx - halo_r, cy, cx + halo_r, cy)
        arc_grad.setColorAt(0.0, QColor("#6366F1"))
        arc_grad.setColorAt(0.5, QColor("#10B981"))
        arc_grad.setColorAt(1.0, QColor("#06B6D4"))
        p.setPen(QPen(arc_grad, 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(
            QRectF(cx - halo_r, cy - halo_r, halo_r * 2, halo_r * 2),
            int(-spin_deg * 16),
            int(110 * 16),
        )

        # Custom FinVault Emblem with pop-in scale & glow
        p.save()
        p.setOpacity(logo_alpha)
        draw_size = 104.0 * (0.72 + 0.28 * logo_t)
        p.drawPixmap(
            QRectF(cx - draw_size / 2.0, cy - draw_size / 2.0, draw_size, draw_size),
            self._logo_pm,
            QRectF(0, 0, self._logo_pm.width(), self._logo_pm.height()),
        )
        p.restore()

        # Brand wordmark + tagline slide-up
        p.save()
        p.setOpacity(text_t)
        y_shift = (1.0 - text_t) * 14.0

        f_title = QFont("Segoe UI", 28, QFont.Weight.Bold)
        fm_title = QFontMetrics(f_title)
        ty = card.top() + 206.0 + y_shift
        p.setFont(f_title)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(
            QRectF(card.left(), ty, card.width(), fm_title.height() + 4),
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextDontClip,
            APP_NAME,
        )

        f_tag = QFont("Segoe UI", 9, QFont.Weight.Bold)
        f_tag.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.4)
        fm_tag = QFontMetrics(f_tag)
        p.setFont(f_tag)
        p.setPen(QColor("#A5B4FC"))
        p.drawText(
            QRectF(card.left(), ty + fm_title.height() + 2, card.width(), fm_tag.height() + 4),
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextDontClip,
            "SMART PERSONAL FINANCE VAULT",
        )
        p.restore()

        # Sleek loading progress bar
        bar_w = card.width() - 128.0
        bar_h = 5.0
        bar_x = card.left() + 64.0
        bar_y = card.bottom() - 62.0
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 24))
        p.drawRoundedRect(QRectF(bar_x, bar_y, bar_w, bar_h), 2.5, 2.5)

        fill_w = max(8.0, bar_w * bar_t)
        bar_grad = QLinearGradient(bar_x, 0, bar_x + bar_w, 0)
        bar_grad.setColorAt(0.0, QColor("#6366F1"))
        bar_grad.setColorAt(0.55, QColor("#8B5CF6"))
        bar_grad.setColorAt(1.0, QColor("#10B981"))
        p.setBrush(bar_grad)
        p.drawRoundedRect(QRectF(bar_x, bar_y, fill_w, bar_h), 2.5, 2.5)

        # Status text + version chip
        f_st = QFont("Segoe UI", 9)
        fm_st = QFontMetrics(f_st)
        p.setFont(f_st)
        p.setPen(QColor("#94A3B8"))
        p.drawText(
            QRectF(bar_x, bar_y + 12, bar_w * 0.78, fm_st.height() + 4),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextDontClip,
            self._status,
        )
        p.setPen(QColor("#64748B"))
        p.drawText(
            QRectF(bar_x + bar_w * 0.75, bar_y + 12, bar_w * 0.25, fm_st.height() + 4),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextDontClip,
            f"v{APP_VERSION} • INR ₹",
        )

        p.restore()

        # Crisp outer subtle bevel border
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(165, 180, 252, 65), 1.2))
        p.drawRoundedRect(card, radius, radius)
