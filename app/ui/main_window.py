"""Main Application Shell: Sidebar, Top Header Bar, Month Picker, Notifications & Page Stack."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from app.config import APP_NAME
from app.database import load_prefs, save_prefs
from app.repository import FinanceRepository, RepositoryError
from app.services.analytics import month_label, shift_month
from app.ui.dialogs import TransactionDialog
from app.ui.icons import app_logo_pixmap, svg_icon
from app.ui.pages.accounts_page import AccountsPage
from app.ui.pages.analytics_page import AnalyticsPage
from app.ui.pages.bills_page import BillsPage
from app.ui.pages.budgets_page import BudgetsPage
from app.ui.pages.dashboard_page import DashboardPage
from app.ui.pages.goals_page import GoalsPage
from app.ui.pages.reports_page import ReportsPage
from app.ui.pages.settings_page import SettingsPage
from app.ui.pages.transactions_page import TransactionsPage
from app.ui.theme import build_stylesheet, get_palette
from app.ui.widgets import ToastNotification

NAV_ITEMS = [
    ("dashboard", "Dashboard", "layout_dashboard"),
    ("transactions", "Transactions", "arrow_left_right"),
    ("accounts", "Accounts", "wallet"),
    ("budgets", "Budgets", "pie_chart"),
    ("goals", "Savings Goals", "target"),
    ("bills", "Recurring Bills", "calendar_clock"),
    ("analytics", "Analytics", "bar_chart"),
    ("reports", "Reports", "file_text"),
    ("settings", "Settings", "settings"),
]


class MainWindow(QMainWindow):
    logout_requested = Signal()

    def __init__(self, repo: FinanceRepository, user: dict, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.user = user
        self.user_id = user["id"]
        self._mode = user.get("theme", "dark")
        self._p = get_palette(self._mode)
        self._month_year = date.today().strftime("%Y-%m")
        self._active_key = "dashboard"

        self.setWindowTitle(f"{APP_NAME} — Personal Finance Dashboard")
        self.resize(1380, 840)
        self.setMinimumSize(1120, 680)

        root_widget = QWidget()
        root_widget.setObjectName("AppRoot")
        self.setCentralWidget(root_widget)
        shell = QHBoxLayout(root_widget)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        # ---- Left Sidebar ----
        self.sidebar = QFrame()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(232)
        sb = QVBoxLayout(self.sidebar)
        sb.setContentsMargins(14, 18, 14, 16)
        sb.setSpacing(6)

        brand = QHBoxLayout()
        brand.setSpacing(10)
        logo_box = QLabel()
        logo_box.setFixedSize(38, 38)
        logo_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_box.setPixmap(app_logo_pixmap(38))
        b_col = QVBoxLayout()
        b_col.setSpacing(0)
        bn = QLabel(APP_NAME)
        bn.setStyleSheet("font-size: 16px; font-weight: 800;")
        bt = QLabel("INR FINANCE VAULT")
        bt.setStyleSheet("font-size: 9px; font-weight: 700; color: #818CF8; letter-spacing: 0.5px;")
        b_col.addWidget(bn)
        b_col.addWidget(bt)
        brand.addWidget(logo_box)
        brand.addLayout(b_col, 1)
        sb.addLayout(brand)
        sb.addSpacing(14)

        self._nav_btns: dict[str, QPushButton] = {}
        self._nav_icons: dict[str, str] = {}
        for key, label, ic in NAV_ITEMS:
            btn = QPushButton(f"  {label}")
            btn.setProperty("nav", "true")
            btn.setIconSize(QSize(18, 18))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, k=key: self.navigate(k))
            sb.addWidget(btn)
            self._nav_btns[key] = btn
            self._nav_icons[key] = ic

        sb.addStretch()

        # User profile card bottom sidebar
        div = QFrame()
        div.setObjectName("Divider")
        sb.addWidget(div)
        sb.addSpacing(6)
        prof = QHBoxLayout()
        prof.setSpacing(10)
        self.avatar = QLabel(self._initials(user["full_name"]))
        self.avatar.setFixedSize(36, 36)
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.avatar.setStyleSheet("background-color: #6366F1; color: #FFFFFF; border-radius: 18px; font-weight: 800; font-size: 13px;")
        p_info = QVBoxLayout()
        p_info.setSpacing(0)
        self.user_name_lbl = QLabel(user["full_name"])
        self.user_name_lbl.setStyleSheet("font-size: 12px; font-weight: 700;")
        self.user_email_lbl = QLabel(user["email"])
        self.user_email_lbl.setProperty("role", "subtle")
        self.user_email_lbl.setStyleSheet("font-size: 10px;")
        p_info.addWidget(self.user_name_lbl)
        p_info.addWidget(self.user_email_lbl)
        self.logout_btn = QPushButton()
        self.logout_btn.setProperty("variant", "ghost")
        self.logout_btn.setFixedSize(30, 30)
        self.logout_btn.setToolTip("Sign Out")
        self.logout_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.logout_btn.clicked.connect(self._do_logout)
        prof.addWidget(self.avatar)
        prof.addLayout(p_info, 1)
        prof.addWidget(self.logout_btn)
        sb.addLayout(prof)

        shell.addWidget(self.sidebar)

        # ---- Right Area (TopBar + Page Stack) ----
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)

        self.topbar = QFrame()
        self.topbar.setObjectName("TopBar")
        self.topbar.setFixedHeight(64)
        tb = QHBoxLayout(self.topbar)
        tb.setContentsMargins(24, 0, 24, 0)
        tb.setSpacing(12)

        self.page_title_lbl = QLabel("Dashboard")
        self.page_title_lbl.setStyleSheet("font-size: 17px; font-weight: 800;")
        tb.addWidget(self.page_title_lbl)
        tb.addStretch()

        # Month Picker (< December 2026 >)
        mp = QFrame()
        mp.setObjectName("CardAlt")
        mp.setFixedHeight(36)
        mpl = QHBoxLayout(mp)
        mpl.setContentsMargins(4, 2, 4, 2)
        mpl.setSpacing(2)
        self.prev_m_btn = QPushButton()
        self.prev_m_btn.setProperty("variant", "ghost")
        self.prev_m_btn.setFixedSize(28, 28)
        self.prev_m_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.prev_m_btn.clicked.connect(lambda: self._shift_month(-1))
        self.month_lbl = QLabel()
        self.month_lbl.setStyleSheet("font-size: 12px; font-weight: 700; min-width: 112px;")
        self.month_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.next_m_btn = QPushButton()
        self.next_m_btn.setProperty("variant", "ghost")
        self.next_m_btn.setFixedSize(28, 28)
        self.next_m_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.next_m_btn.clicked.connect(lambda: self._shift_month(+1))
        mpl.addWidget(self.prev_m_btn)
        mpl.addWidget(self.month_lbl)
        mpl.addWidget(self.next_m_btn)
        tb.addWidget(mp)

        # Quick Search shortcut button
        self.search_btn = QPushButton()
        self.search_btn.setProperty("variant", "icon")
        self.search_btn.setFixedSize(36, 36)
        self.search_btn.setToolTip("Search Transactions (Ctrl+F)")
        self.search_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.search_btn.clicked.connect(self._jump_search)
        tb.addWidget(self.search_btn)

        # Notification Bell with unread count
        self.bell_btn = QPushButton()
        self.bell_btn.setProperty("variant", "icon")
        self.bell_btn.setFixedHeight(36)
        self.bell_btn.setMinimumWidth(36)
        self.bell_btn.setToolTip("Budget & Bill Alerts")
        self.bell_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.bell_btn.clicked.connect(self._show_alerts_menu)
        tb.addWidget(self.bell_btn)

        # Theme toggle
        self.theme_btn = QPushButton()
        self.theme_btn.setProperty("variant", "icon")
        self.theme_btn.setFixedSize(36, 36)
        self.theme_btn.setToolTip("Toggle Dark / Light Mode (Ctrl+T)")
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_btn.clicked.connect(self.toggle_theme)
        tb.addWidget(self.theme_btn)

        # Global Quick Add button
        self.quick_add_btn = QPushButton("  Add Transaction")
        self.quick_add_btn.setProperty("variant", "primary")
        self.quick_add_btn.setFixedHeight(36)
        self.quick_add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.quick_add_btn.clicked.connect(lambda: self.open_add_tx("expense"))
        tb.addWidget(self.quick_add_btn)

        right.addWidget(self.topbar)

        # ---- Pages Stack ----
        self.stack = QStackedWidget()
        self.pages: dict[str, QWidget] = {
            "dashboard": DashboardPage(repo, self.user_id, self._p),
            "transactions": TransactionsPage(repo, self.user_id, self._p),
            "accounts": AccountsPage(repo, self.user_id, self._p),
            "budgets": BudgetsPage(repo, self.user_id, self._p),
            "goals": GoalsPage(repo, self.user_id, self._p),
            "bills": BillsPage(repo, self.user_id, self._p),
            "analytics": AnalyticsPage(repo, self.user_id, self._p),
            "reports": ReportsPage(repo, self.user_id, self._p),
            "settings": SettingsPage(repo, user, self._p),
        }
        for key, _, _ in NAV_ITEMS:
            self.stack.addWidget(self.pages[key])
        right.addWidget(self.stack, 1)
        shell.addLayout(right, 1)

        # Toast overlay
        self.toast = ToastNotification(self)

        # Connect signals
        dash: DashboardPage = self.pages["dashboard"]  # type: ignore[assignment]
        dash.navigate_requested.connect(self.navigate)
        dash.add_tx_requested.connect(self.open_add_tx)
        dash.edit_tx_requested.connect(self.open_edit_tx)
        dash.filter_category_requested.connect(self._jump_category)
        dash.mark_bill_paid_requested.connect(self._mark_bill_paid)

        txp: TransactionsPage = self.pages["transactions"]  # type: ignore[assignment]
        txp.data_changed.connect(self.refresh_all)
        txp.toast_requested.connect(self._show_toast_action)

        for k in ("accounts", "budgets", "goals", "bills", "reports"):
            pg = self.pages[k]
            pg.data_changed.connect(self.refresh_all)  # type: ignore[attr-defined]
            pg.toast_requested.connect(lambda msg, lvl: self.toast.show_message(msg, level=lvl))  # type: ignore[attr-defined]
        self.pages["reports"].logout_requested.connect(self._do_logout)  # type: ignore[attr-defined]

        sp: SettingsPage = self.pages["settings"]  # type: ignore[assignment]
        sp.data_changed.connect(self.refresh_all)
        sp.user_updated.connect(self._on_user_updated)
        sp.theme_toggle_requested.connect(self.toggle_theme)
        sp.logout_requested.connect(self._do_logout)
        sp.toast_requested.connect(lambda msg, lvl: self.toast.show_message(msg, level=lvl))

        # Keyboard shortcuts
        QShortcut(QKeySequence("Ctrl+N"), self, activated=lambda: self.open_add_tx("expense"))
        QShortcut(QKeySequence("Ctrl+F"), self, activated=self._jump_search)
        QShortcut(QKeySequence("Ctrl+T"), self, activated=self.toggle_theme)
        for idx, (key, _, _) in enumerate(NAV_ITEMS, start=1):
            QShortcut(QKeySequence(f"Ctrl+{idx}"), self, activated=lambda k=key: self.navigate(k))

        self._apply_theme()
        self.month_lbl.setText(month_label(self._month_year))
        self.repo.refresh_alerts(self.user_id, month_year=self._month_year)
        self._update_bell()
        self.navigate("dashboard")

    @staticmethod
    def _initials(name: str) -> str:
        parts = [p for p in name.strip().split() if p]
        if not parts:
            return "U"
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()

    def _show_toast_action(self, msg: str, level: str, action_text: str, cb) -> None:
        self.toast.show_message(msg, level=level, duration_ms=5200 if action_text else 3400, action_text=action_text, callback=cb)

    def _shift_month(self, delta: int) -> None:
        self._month_year = shift_month(self._month_year, delta)
        self.refresh_all()

    def navigate(self, key: str) -> None:
        if key not in self.pages:
            return
        self._active_key = key
        self.stack.setCurrentWidget(self.pages[key])
        title = dict((k, lbl) for k, lbl, _ in NAV_ITEMS).get(key, APP_NAME)
        self.page_title_lbl.setText(title)
        self._update_nav_styles()
        self.pages[key].refresh(self._month_year)  # type: ignore[attr-defined]

    def _update_nav_styles(self) -> None:
        for key, btn in self._nav_btns.items():
            active = key == self._active_key
            btn.setProperty("active", "true" if active else "false")
            col = self._p["primary_text"] if active else self._p["text_secondary"]
            btn.setIcon(svg_icon(self._nav_icons[key], col, 18))
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _apply_theme(self) -> None:
        self.setStyleSheet(build_stylesheet(self._p))
        self._update_nav_styles()
        self.prev_m_btn.setIcon(svg_icon("chevron_left", self._p["text_secondary"], 16))
        self.next_m_btn.setIcon(svg_icon("chevron_right", self._p["text_secondary"], 16))
        self.search_btn.setIcon(svg_icon("search", self._p["text_secondary"], 16))
        self.logout_btn.setIcon(svg_icon("logout", self._p["text_muted"], 16))
        self.theme_btn.setIcon(svg_icon("sun" if self._mode == "dark" else "moon", self._p["text_secondary"], 17))
        self.quick_add_btn.setIcon(svg_icon("plus", "#FFFFFF", 16))
        self._update_bell()
        for pg in self.pages.values():
            pg.set_theme(self._p)  # type: ignore[attr-defined]

    def toggle_theme(self) -> None:
        self._mode = "light" if self._mode == "dark" else "dark"
        self._p = get_palette(self._mode)
        self.repo.update_user_theme(self.user_id, self._mode)
        prefs = load_prefs()
        prefs["theme"] = self._mode
        save_prefs(prefs)
        self._apply_theme()

    def _update_bell(self) -> None:
        unread = self.repo.unread_alert_count(self.user_id)
        if unread > 0:
            self.bell_btn.setIcon(svg_icon("bell", self._p["warning"], 16))
            self.bell_btn.setText(f" {unread}")
            self.bell_btn.setStyleSheet(f"color: {self._p['warning']}; font-weight: 800; font-size: 11px; padding: 0 8px;")
        else:
            self.bell_btn.setIcon(svg_icon("bell", self._p["text_secondary"], 16))
            self.bell_btn.setText("")
            self.bell_btn.setStyleSheet("")

    def _show_alerts_menu(self) -> None:
        self.repo.refresh_alerts(self.user_id, month_year=self._month_year)
        alerts = self.repo.list_alerts(self.user_id, limit=8)
        menu = QMenu(self)
        menu.setMinimumWidth(340)

        header = QWidget()
        hl = QHBoxLayout(header)
        hl.setContentsMargins(12, 8, 12, 6)
        ht = QLabel("Alerts & Reminders")
        ht.setStyleSheet("font-weight: 800; font-size: 13px;")
        mark_btn = QPushButton("Mark all read")
        mark_btn.setProperty("variant", "ghost")
        mark_btn.clicked.connect(lambda: (self.repo.mark_all_alerts_read(self.user_id), self._update_bell(), menu.close()))
        hl.addWidget(ht)
        hl.addStretch()
        hl.addWidget(mark_btn)
        wa = QWidgetAction(menu)
        wa.setDefaultWidget(header)
        menu.addAction(wa)
        menu.addSeparator()

        if not alerts:
            empty = QLabel("All caught up — no active alerts!")
            empty.setProperty("role", "muted")
            empty.setContentsMargins(14, 14, 14, 14)
            ew = QWidgetAction(menu)
            ew.setDefaultWidget(empty)
            menu.addAction(ew)
        else:
            for a in alerts:
                row = QFrame()
                rl = QVBoxLayout(row)
                rl.setContentsMargins(12, 6, 12, 6)
                rl.setSpacing(2)
                col = self._p["danger"] if a["level"] == "danger" else (self._p["warning"] if a["level"] == "warning" else self._p["primary"])
                tl = QLabel(a["title"])
                tl.setStyleSheet(f"color: {col}; font-size: 12px; font-weight: 700;")
                ml = QLabel(a["message"])
                ml.setWordWrap(True)
                ml.setProperty("role", "muted")
                ml.setStyleSheet("font-size: 11px;")
                rl.addWidget(tl)
                rl.addWidget(ml)
                act = QWidgetAction(menu)
                act.setDefaultWidget(row)
                act.triggered.connect(lambda _=False, aid=a["id"]: (self.repo.mark_alert_read(self.user_id, aid), self._update_bell()))
                menu.addAction(act)
                menu.addSeparator()

        pos = self.bell_btn.mapToGlobal(self.bell_btn.rect().bottomLeft())
        menu.exec(pos)
        self._update_bell()

    def refresh_all(self) -> None:
        self.month_lbl.setText(month_label(self._month_year))
        self.repo.refresh_alerts(self.user_id, month_year=self._month_year)
        self._update_bell()
        self.pages[self._active_key].refresh(self._month_year)  # type: ignore[attr-defined]

    def open_add_tx(self, default_type: str = "expense") -> None:
        dlg = TransactionDialog(self.repo, self.user_id, self._p, self, default_type=default_type)
        if dlg.exec():
            self.toast.show_message("Transaction saved accurately.", level="success")
            self.refresh_all()

    def open_edit_tx(self, tx_id: int) -> None:
        existing = self.repo.get_transaction(self.user_id, tx_id)
        dlg = TransactionDialog(self.repo, self.user_id, self._p, self, existing=existing)
        if dlg.exec():
            self.toast.show_message("Transaction updated.", level="success")
            self.refresh_all()

    def _jump_search(self) -> None:
        self.navigate("transactions")
        txp: TransactionsPage = self.pages["transactions"]  # type: ignore[assignment]
        txp.focus_search()

    def _jump_category(self, category_id: int) -> None:
        self.navigate("transactions")
        txp: TransactionsPage = self.pages["transactions"]  # type: ignore[assignment]
        txp.apply_category_filter(category_id)

    def _mark_bill_paid(self, bill_id: int) -> None:
        try:
            _, next_due = self.repo.mark_bill_paid(self.user_id, bill_id)
        except RepositoryError as exc:
            self.toast.show_message(str(exc), level="error")
            return
        self.toast.show_message(f"Bill marked paid & logged! Next due: {next_due}", level="success")
        self.refresh_all()

    def _on_user_updated(self, user: dict) -> None:
        self.user = user
        self.user_name_lbl.setText(user["full_name"])
        self.user_email_lbl.setText(user["email"])
        self.avatar.setText(self._initials(user["full_name"]))

    def _do_logout(self) -> None:
        self.logout_requested.emit()
