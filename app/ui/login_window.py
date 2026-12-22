"""Split-screen modern fintech Login / Register / Demo Access window."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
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
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.auth import evaluate_password_strength
from app.config import APP_NAME, APP_TAGLINE, DEMO_EMAIL, DEMO_NAME, DEMO_PASSWORD
from app.database import load_prefs, save_prefs
from app.money import MoneyParseError, parse_amount_to_paise
from app.repository import FinanceRepository, RepositoryError
from app.seed import ensure_demo_user
from app.ui.icons import app_logo_pixmap, svg_icon, svg_pixmap
from app.ui.theme import build_stylesheet, get_palette


class _HeroBrandPanel(QWidget):
    """Left visual hero panel with custom gradient art and fintech preview card."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(440)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        w, h = float(self.width()), float(self.height())

        # Deep indigo-to-midnight gradient
        bg = QLinearGradient(0, 0, w, h)
        bg.setColorAt(0.0, QColor("#0E152B"))
        bg.setColorAt(0.55, QColor("#171E45"))
        bg.setColorAt(1.0, QColor("#0B1020"))
        p.fillRect(0, 0, int(w), int(h), bg)

        # Ambient radial glows
        g1 = QRadialGradient(QPointF(w * 0.22, h * 0.22), w * 0.55)
        g1.setColorAt(0.0, QColor(99, 102, 241, 95))
        g1.setColorAt(1.0, QColor(99, 102, 241, 0))
        p.fillRect(0, 0, int(w), int(h), g1)

        g2 = QRadialGradient(QPointF(w * 0.85, h * 0.80), w * 0.52)
        g2.setColorAt(0.0, QColor(16, 185, 129, 70))
        g2.setColorAt(1.0, QColor(16, 185, 129, 0))
        p.fillRect(0, 0, int(w), int(h), g2)

        # Subtle dot grid
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 18))
        for gx in range(28, int(w), 32):
            for gy in range(28, int(h), 32):
                p.drawEllipse(QPointF(gx, gy), 1.1, 1.1)

        pad_x = 48.0
        content_w = max(260.0, w - pad_x * 2)

        # Brand emblem top-left (custom gradient FinVault shield-vault mark)
        logo_pm = app_logo_pixmap(48)
        p.drawPixmap(QRectF(pad_x, 40, 48, 48), logo_pm, QRectF(0, 0, logo_pm.width(), logo_pm.height()))

        f_brand = QFont("Segoe UI", 18, QFont.Weight.Bold)
        fm_brand = QFontMetrics(f_brand)
        p.setPen(QColor("#FFFFFF"))
        p.setFont(f_brand)
        p.drawText(
            QRectF(pad_x + 60, 40, content_w - 60, fm_brand.height() + 4),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextDontClip,
            APP_NAME,
        )
        f_sub_brand = QFont("Segoe UI", 9, QFont.Weight.DemiBold)
        fm_sub_brand = QFontMetrics(f_sub_brand)
        p.setPen(QColor("#A5B4FC"))
        p.setFont(f_sub_brand)
        p.drawText(
            QRectF(pad_x + 60, 40 + fm_brand.height() - 2, content_w - 60, fm_sub_brand.height() + 4),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextDontClip,
            "PERSONAL FINANCE SUITE",
        )

        # Main headline — measure exact wrapped height dynamically so p/y descenders never clip
        y = max(108.0, 40 + fm_brand.height() + fm_sub_brand.height() + 24)
        headline = "Master every rupee\nwith crystal clarity."
        f_head = QFont("Segoe UI", 26, QFont.Weight.Bold)
        fm_head = QFontMetrics(f_head)
        head_rect = fm_head.boundingRect(
            0, 0, int(content_w), 400,
            Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap,
            headline,
        )
        head_h = head_rect.height() + fm_head.descent() + 6
        p.setPen(QColor("#FFFFFF"))
        p.setFont(f_head)
        p.drawText(
            QRectF(pad_x, y, content_w, head_h),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap | Qt.TextFlag.TextDontClip,
            headline,
        )
        y += head_h + 4

        # Subtitle — dynamically sized
        subtitle = (
            "Track accounts, control budgets, automate bills, forecast spending "
            "with ML, and export audit-ready INR reports — 100% offline & private."
        )
        f_sub = QFont("Segoe UI", 11)
        fm_sub = QFontMetrics(f_sub)
        sub_rect = fm_sub.boundingRect(
            0, 0, int(content_w), 300,
            Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap,
            subtitle,
        )
        sub_h = sub_rect.height() + fm_sub.descent() + 6
        p.setPen(QColor("#CBD5E1"))
        p.setFont(f_sub)
        p.drawText(
            QRectF(pad_x, y, content_w, sub_h),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap | Qt.TextFlag.TextDontClip,
            subtitle,
        )
        y += sub_h + 16

        # Glassmorphism preview dashboard card
        f_nw = QFont("Segoe UI", 25, QFont.Weight.Bold)
        fm_nw = QFontMetrics(f_nw)
        nw_h = fm_nw.height() + 6

        card_y = y
        card_pad = 20.0
        sp_h = 48.0
        card_h = 16.0 + 20.0 + nw_h + sp_h + 36.0
        card_r = QRectF(pad_x, card_y, content_w, card_h)
        p.setPen(QPen(QColor(255, 255, 255, 36), 1.2))
        p.setBrush(QColor(15, 23, 42, 175))
        p.drawRoundedRect(card_r, 16, 16)

        f_label = QFont("Segoe UI", 9, QFont.Weight.Bold)
        p.setPen(QColor("#94A3B8"))
        p.setFont(f_label)
        p.drawText(
            QRectF(pad_x + card_pad, card_y + 14, content_w * 0.6, 20),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextDontClip,
            "NET WORTH OVERVIEW",
        )
        p.setPen(QColor("#10B981"))
        p.drawText(
            QRectF(pad_x + content_w * 0.55, card_y + 14, content_w * 0.45 - card_pad, 20),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextDontClip,
            "▲ 14.8% YoY",
        )

        # Full-height box for ₹15,48,274 so comma tails are NEVER chopped into dots!
        nw_y = card_y + 36.0
        p.setPen(QColor("#FFFFFF"))
        p.setFont(f_nw)
        p.drawText(
            QRectF(pad_x + card_pad, nw_y, content_w - card_pad * 2, nw_h),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextDontClip,
            "₹15,48,274",
        )

        # Mini sparkline inside preview card
        sp_left = pad_x + card_pad
        sp_right = pad_x + content_w - card_pad
        sp_w = sp_right - sp_left
        sp_top = nw_y + nw_h + 4.0
        sp_bot = sp_top + sp_h
        pts = [
            QPointF(sp_left, sp_bot - 8),
            QPointF(sp_left + sp_w * 0.18, sp_bot - 15),
            QPointF(sp_left + sp_w * 0.36, sp_bot - 24),
            QPointF(sp_left + sp_w * 0.55, sp_bot - 20),
            QPointF(sp_left + sp_w * 0.74, sp_bot - 34),
            QPointF(sp_left + sp_w * 0.88, sp_bot - 41),
            QPointF(sp_right, sp_bot - 46),
        ]
        line = QPainterPath(pts[0])
        for i in range(len(pts) - 1):
            cx = (pts[i].x() + pts[i + 1].x()) / 2
            line.cubicTo(QPointF(cx, pts[i].y()), QPointF(cx, pts[i + 1].y()), pts[i + 1])
        area = QPainterPath(line)
        area.lineTo(pts[-1].x(), sp_bot)
        area.lineTo(pts[0].x(), sp_bot)
        area.closeSubpath()
        ag = QLinearGradient(0, sp_top, 0, sp_bot)
        ag.setColorAt(0.0, QColor(16, 185, 129, 95))
        ag.setColorAt(1.0, QColor(16, 185, 129, 0))
        p.fillPath(area, ag)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#10B981"), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(line)

        # Mini stat chips at bottom of preview card
        chip_y = sp_bot + 6.0
        f_chip = QFont("Segoe UI", 9, QFont.Weight.DemiBold)
        p.setFont(f_chip)
        p.setPen(QColor("#94A3B8"))
        p.drawText(
            QRectF(sp_left, chip_y, sp_w * 0.5, 22),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextDontClip,
            "Savings Rate: 38.4%",
        )
        p.setPen(QColor("#A5B4FC"))
        p.drawText(
            QRectF(sp_left + sp_w * 0.45, chip_y, sp_w * 0.55, 22),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextDontClip,
            "Health Score: 92 / 100",
        )

        # Feature bullet pills bottom
        features = [
            ("shield", "Exact Paise Ledger & Scrypt Security"),
            ("sparkles", "ML Spending Forecast & Smart Insights"),
            ("file_text", "Vector PDF & Formula-Driven Excel Reports"),
        ]
        f_feat = QFont("Segoe UI", 10, QFont.Weight.DemiBold)
        fm_feat = QFontMetrics(f_feat)
        feat_h = max(22, fm_feat.height() + 2)
        fy = card_y + card_h + 18.0
        for ic, text in features:
            p.drawPixmap(QRectF(pad_x + 2, fy + (feat_h - 18) / 2.0, 18, 18), svg_pixmap(ic, "#818CF8", 18), QRectF(0, 0, 36, 36))
            p.setPen(QColor("#E2E8F0"))
            p.setFont(f_feat)
            p.drawText(
                QRectF(pad_x + 30, fy, content_w - 30, feat_h),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextDontClip,
                text,
            )
            fy += feat_h + 6.0

        # Bottom subtle badge (only if clear vertical room below feature bullets)
        f_foot = QFont("Segoe UI", 8)
        fm_foot = QFontMetrics(f_foot)
        foot_y = h - fm_foot.height() - 16
        if foot_y >= fy + 8:
            p.setPen(QColor("#64748B"))
            p.setFont(f_foot)
            p.drawText(
                QRectF(pad_x, foot_y, content_w, fm_foot.height() + 6),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextDontClip,
                f"{APP_TAGLINE}  •  INR (₹)  •  SQLite Local Vault",
            )


class _PasswordInput(QWidget):
    """Password line edit with integrated show/hide eye toggle button."""

    textChanged = Signal(str)
    returnPressed = Signal()

    def __init__(self, placeholder: str, palette: dict[str, str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._p = palette
        self._visible = False
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self.edit = QLineEdit()
        self.edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.edit.setPlaceholderText(placeholder)
        self.edit.setMinimumHeight(40)
        self.edit.textChanged.connect(self.textChanged.emit)
        self.edit.returnPressed.connect(self.returnPressed.emit)

        self.toggle_btn = QPushButton()
        self.toggle_btn.setProperty("variant", "icon")
        self.toggle_btn.setFixedSize(40, 40)
        self.toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle_btn.setIcon(svg_icon("eye", palette["text_secondary"], 18))
        self.toggle_btn.setIconSize(QSize(18, 18))
        self.toggle_btn.clicked.connect(self._toggle)

        lay.addWidget(self.edit, 1)
        lay.addWidget(self.toggle_btn)

    def _toggle(self) -> None:
        self._visible = not self._visible
        self.edit.setEchoMode(
            QLineEdit.EchoMode.Normal if self._visible else QLineEdit.EchoMode.Password
        )
        self.toggle_btn.setIcon(
            svg_icon("eye_off" if self._visible else "eye", self._p["text_secondary"], 18)
        )

    def set_theme(self, palette: dict[str, str]) -> None:
        self._p = palette
        self.toggle_btn.setIcon(
            svg_icon("eye_off" if self._visible else "eye", palette["text_secondary"], 18)
        )

    def text(self) -> str:
        return self.edit.text()

    def setText(self, val: str) -> None:  # noqa: N802
        self.edit.setText(val)


class LoginWindow(QWidget):
    """Main entry window handling Sign In, Register, and one-click Demo Access."""

    authenticated = Signal(dict)  # emits public user dict

    def __init__(self, repo: FinanceRepository, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        prefs = load_prefs()
        self._mode = prefs.get("theme", "dark")
        self._p = get_palette(self._mode)
        self.setObjectName("AppRoot")
        self.setWindowTitle(f"{APP_NAME} — Sign In")
        self.resize(1080, 720)
        self.setMinimumSize(980, 680)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Left Brand Hero
        self.hero = _HeroBrandPanel()
        root.addWidget(self.hero, 5)

        # Right Auth Container
        right = QWidget()
        right_lay = QVBoxLayout(right)
        right_lay.setContentsMargins(46, 26, 46, 26)
        right_lay.setSpacing(0)

        # Top row with theme switcher
        top_row = QHBoxLayout()
        top_row.addStretch()
        self.theme_btn = QPushButton()
        self.theme_btn.setProperty("variant", "icon")
        self.theme_btn.setFixedSize(36, 36)
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_btn.setToolTip("Toggle Dark / Light Mode")
        self.theme_btn.clicked.connect(self._toggle_theme)
        top_row.addWidget(self.theme_btn)
        right_lay.addLayout(top_row)

        right_lay.addStretch(1)

        # Form card wrapper
        form_wrap = QWidget()
        form_wrap.setMaximumWidth(400)
        fw = QVBoxLayout(form_wrap)
        fw.setContentsMargins(0, 0, 0, 0)
        fw.setSpacing(14)

        self.heading = QLabel("Welcome back")
        self.heading.setStyleSheet("font-size: 24px; font-weight: 800;")
        self.subheading = QLabel("Sign in to access your INR financial dashboard.")
        self.subheading.setProperty("role", "muted")
        self.subheading.setStyleSheet("font-size: 13px;")
        fw.addWidget(self.heading)
        fw.addWidget(self.subheading)

        # Segmented tabs
        seg_box = QFrame()
        seg_box.setObjectName("CardAlt")
        seg_lay = QHBoxLayout(seg_box)
        seg_lay.setContentsMargins(4, 4, 4, 4)
        seg_lay.setSpacing(4)
        self.tab_login = QPushButton("Sign In")
        self.tab_login.setProperty("seg", "true")
        self.tab_login.setCursor(Qt.CursorShape.PointingHandCursor)
        self.tab_register = QPushButton("Create Account")
        self.tab_register.setProperty("seg", "true")
        self.tab_register.setCursor(Qt.CursorShape.PointingHandCursor)
        self.tab_login.clicked.connect(lambda: self._switch_tab(0))
        self.tab_register.clicked.connect(lambda: self._switch_tab(1))
        seg_lay.addWidget(self.tab_login, 1)
        seg_lay.addWidget(self.tab_register, 1)
        fw.addWidget(seg_box)

        # Error / info banner
        self.error_lbl = QLabel()
        self.error_lbl.setWordWrap(True)
        self.error_lbl.hide()
        fw.addWidget(self.error_lbl)

        # Stacked forms
        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_login_form(prefs.get("last_email", "")))
        self.stack.addWidget(self._build_register_form())
        fw.addWidget(self.stack)

        # Divider + Demo button
        or_row = QHBoxLayout()
        line1, line2 = QFrame(), QFrame()
        line1.setObjectName("Divider")
        line2.setObjectName("Divider")
        or_lbl = QLabel("OR")
        or_lbl.setProperty("role", "subtle")
        or_lbl.setStyleSheet("font-size: 11px; font-weight: 700; padding: 0 8px;")
        or_row.addWidget(line1, 1)
        or_row.addWidget(or_lbl)
        or_row.addWidget(line2, 1)
        fw.addLayout(or_row)

        self.demo_btn = QPushButton(f"  Try Demo Account ({DEMO_NAME})")
        self.demo_btn.setProperty("variant", "secondary")
        self.demo_btn.setMinimumHeight(42)
        self.demo_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.demo_btn.clicked.connect(self._login_demo)
        fw.addWidget(self.demo_btn)

        demo_hint = QLabel(f"Demo login: {DEMO_EMAIL}  •  12 months of realistic ₹ INR data")
        demo_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        demo_hint.setProperty("role", "subtle")
        demo_hint.setStyleSheet("font-size: 11px;")
        fw.addWidget(demo_hint)

        right_lay.addWidget(form_wrap, alignment=Qt.AlignmentFlag.AlignHCenter)
        right_lay.addStretch(2)
        root.addWidget(right, 5)

        self._apply_theme()
        self._switch_tab(0)

    def _build_login_form(self, remembered_email: str) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 6, 0, 0)
        lay.setSpacing(10)

        lbl_e = QLabel("Email Address")
        lbl_e.setStyleSheet("font-size: 12px; font-weight: 600;")
        self.login_email = QLineEdit()
        self.login_email.setPlaceholderText("you@example.com")
        self.login_email.setMinimumHeight(40)
        self.login_email.setText(remembered_email)

        lbl_p = QLabel("Password")
        lbl_p.setStyleSheet("font-size: 12px; font-weight: 600;")
        self.login_password = _PasswordInput("Enter your password", self._p)
        self.login_password.returnPressed.connect(self._handle_login)
        self.login_email.returnPressed.connect(lambda: self.login_password.edit.setFocus())

        self.remember_chk = QCheckBox("Remember my email address")
        self.remember_chk.setChecked(bool(remembered_email))

        self.login_btn = QPushButton("Sign In to Dashboard")
        self.login_btn.setProperty("variant", "primary")
        self.login_btn.setMinimumHeight(42)
        self.login_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.login_btn.clicked.connect(self._handle_login)

        lay.addWidget(lbl_e)
        lay.addWidget(self.login_email)
        lay.addSpacing(2)
        lay.addWidget(lbl_p)
        lay.addWidget(self.login_password)
        lay.addWidget(self.remember_chk)
        lay.addSpacing(4)
        lay.addWidget(self.login_btn)
        return w

    def _build_register_form(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(8)

        self.reg_name = QLineEdit()
        self.reg_name.setPlaceholderText("Full name (e.g. Priya Sharma)")
        self.reg_name.setMinimumHeight(38)

        self.reg_email = QLineEdit()
        self.reg_email.setPlaceholderText("Email address")
        self.reg_email.setMinimumHeight(38)

        self.reg_pw = _PasswordInput("Password (min 8 chars, letter + number)", self._p)
        self.reg_pw.textChanged.connect(self._update_strength)

        # Strength meter bar
        s_row = QHBoxLayout()
        self.strength_bars = [QFrame() for _ in range(4)]
        for bar in self.strength_bars:
            bar.setFixedHeight(4)
            bar.setStyleSheet("background-color: #1E293B; border-radius: 2px;")
            s_row.addWidget(bar, 1)
        self.strength_lbl = QLabel("")
        self.strength_lbl.setStyleSheet("font-size: 11px; font-weight: 700; min-width: 58px;")
        self.strength_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        s_row.addWidget(self.strength_lbl)

        self.reg_confirm = _PasswordInput("Confirm password", self._p)
        self.reg_confirm.returnPressed.connect(self._handle_register)

        self.reg_income = QLineEdit()
        self.reg_income.setPlaceholderText("Optional monthly income goal (₹, e.g. 80000)")
        self.reg_income.setMinimumHeight(38)

        self.reg_btn = QPushButton("Create Secure Account")
        self.reg_btn.setProperty("variant", "primary")
        self.reg_btn.setMinimumHeight(42)
        self.reg_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reg_btn.clicked.connect(self._handle_register)

        lay.addWidget(self.reg_name)
        lay.addWidget(self.reg_email)
        lay.addWidget(self.reg_pw)
        lay.addLayout(s_row)
        lay.addWidget(self.reg_confirm)
        lay.addWidget(self.reg_income)
        lay.addSpacing(4)
        lay.addWidget(self.reg_btn)
        return w

    def _update_strength(self, text: str) -> None:
        score, label, color = evaluate_password_strength(text)
        inactive = self._p["border"]
        for i, bar in enumerate(self.strength_bars):
            c = color if i < score else inactive
            bar.setStyleSheet(f"background-color: {c}; border-radius: 2px;")
        self.strength_lbl.setText(label)
        self.strength_lbl.setStyleSheet(f"color: {color}; font-size: 11px; font-weight: 700; min-width: 58px;")

    def _switch_tab(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        self.tab_login.setProperty("active", "true" if index == 0 else "false")
        self.tab_register.setProperty("active", "true" if index == 1 else "false")
        for btn in (self.tab_login, self.tab_register):
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self.error_lbl.hide()
        if index == 0:
            self.heading.setText("Welcome back")
            self.subheading.setText("Sign in to access your INR financial dashboard.")
        else:
            self.heading.setText("Create your vault")
            self.subheading.setText("Start tracking your money securely in seconds.")

    def _show_error(self, msg: str) -> None:
        self.error_lbl.setText(msg)
        self.error_lbl.setStyleSheet(
            f"background-color: {self._p['danger_soft']}; color: {self._p['danger']}; "
            f"border: 1px solid {self._p['danger']}; border-radius: 8px; "
            "padding: 8px 12px; font-size: 12px; font-weight: 600;"
        )
        self.error_lbl.show()

    def _toggle_theme(self) -> None:
        self._mode = "light" if self._mode == "dark" else "dark"
        self._p = get_palette(self._mode)
        prefs = load_prefs()
        prefs["theme"] = self._mode
        save_prefs(prefs)
        self._apply_theme()

    def _apply_theme(self) -> None:
        self.setStyleSheet(build_stylesheet(self._p))
        ic = "sun" if self._mode == "dark" else "moon"
        self.theme_btn.setIcon(svg_icon(ic, self._p["text_secondary"], 18))
        self.theme_btn.setIconSize(QSize(18, 18))
        self.demo_btn.setIcon(svg_icon("sparkles", self._p["primary"], 17))
        self.demo_btn.setIconSize(QSize(17, 17))
        self.login_password.set_theme(self._p)
        self.reg_pw.set_theme(self._p)
        self.reg_confirm.set_theme(self._p)

    def _persist_email(self, email: str) -> None:
        prefs = load_prefs()
        prefs["last_email"] = email if self.remember_chk.isChecked() else ""
        prefs["theme"] = self._mode
        save_prefs(prefs)

    def _handle_login(self) -> None:
        self.error_lbl.hide()
        email = self.login_email.text().strip()
        pw = self.login_password.text()
        try:
            user = self.repo.authenticate_user(email, pw)
        except RepositoryError as exc:
            self._show_error(str(exc))
            return
        self._persist_email(user["email"])
        self.authenticated.emit(user)

    def _handle_register(self) -> None:
        self.error_lbl.hide()
        name = self.reg_name.text().strip()
        email = self.reg_email.text().strip()
        pw = self.reg_pw.text()
        confirm = self.reg_confirm.text()
        if pw != confirm:
            self._show_error("Passwords do not match.")
            return
        income_paise = 0
        raw_inc = self.reg_income.text().strip()
        if raw_inc:
            try:
                income_paise = parse_amount_to_paise(raw_inc, allow_zero=True)
            except MoneyParseError as exc:
                self._show_error(f"Monthly income goal: {exc}")
                return
        try:
            user = self.repo.register_user(
                name, email, pw, monthly_income_target_paise=income_paise
            )
            self.repo.update_user_theme(user["id"], self._mode)
            user["theme"] = self._mode
        except RepositoryError as exc:
            self._show_error(str(exc))
            return
        prefs = load_prefs()
        prefs["last_email"] = user["email"]
        prefs["theme"] = self._mode
        save_prefs(prefs)
        self.authenticated.emit(user)

    def _login_demo(self) -> None:
        self.error_lbl.hide()
        try:
            ensure_demo_user(self.repo)
            user = self.repo.authenticate_user(DEMO_EMAIL, DEMO_PASSWORD)
        except RepositoryError as exc:
            self._show_error(str(exc))
            return
        self.authenticated.emit(user)
