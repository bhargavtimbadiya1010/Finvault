"""Categories, Profile, Security, Theme & Ledger Integrity Audit Settings Page."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.config import APP_NAME, APP_VERSION, DB_PATH
from app.money import MoneyParseError, format_inr, paise_to_decimal, parse_amount_to_paise
from app.repository import FinanceRepository, RepositoryError
from app.ui.dialogs import CategoryDialog
from app.ui.icons import svg_icon
from app.ui.widgets import Card, IconBadge, PillBadge, confirm_action


class SettingsPage(QScrollArea):
    data_changed = Signal()
    user_updated = Signal(dict)
    theme_toggle_requested = Signal()
    logout_requested = Signal()
    toast_requested = Signal(str, str)

    def __init__(self, repo: FinanceRepository, user: dict, palette: dict[str, str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.user = user
        self.user_id = user["id"]
        self._p = palette
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        root = QVBoxLayout(container)
        root.setContentsMargins(24, 20, 24, 28)
        root.setSpacing(16)

        t = QLabel("Settings & Categories")
        t.setProperty("role", "pageTitle")
        root.addWidget(t)

        tabs = QTabWidget()
        tabs.addTab(self._build_categories_tab(), "Categories")
        tabs.addTab(self._build_profile_tab(), "Profile && Appearance")
        tabs.addTab(self._build_security_tab(), "Security && Vault Audit")
        root.addWidget(tabs, 1)

        self.setWidget(container)

    def _build_categories_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(18, 18, 18, 18)
        lay.setSpacing(14)

        hdr = QHBoxLayout()
        info = QLabel("Customize your Income and Expense categories with icons and colors.")
        info.setProperty("role", "muted")
        add_b = QPushButton("  New Category")
        add_b.setProperty("variant", "primary")
        add_b.setIcon(svg_icon("plus", "#FFFFFF", 15))
        add_b.setCursor(Qt.CursorShape.PointingHandCursor)
        add_b.clicked.connect(self._add_cat)
        hdr.addWidget(info)
        hdr.addStretch()
        hdr.addWidget(add_b)
        lay.addLayout(hdr)

        self.cat_grid_host = QWidget()
        self.cat_grid = QGridLayout(self.cat_grid_host)
        self.cat_grid.setContentsMargins(0, 0, 0, 0)
        self.cat_grid.setSpacing(10)
        lay.addWidget(self.cat_grid_host)
        lay.addStretch()
        return w

    def _build_profile_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(16)

        pcard = Card(padding=18)
        pt = QLabel("Account Profile")
        pt.setProperty("role", "sectionTitle")
        pcard.main_layout.addWidget(pt)
        form = QFormLayout()
        form.setSpacing(10)
        self.name_edit = QLineEdit(self.user["full_name"])
        self.email_edit = QLineEdit(self.user["email"])
        self.target_edit = QLineEdit(str(paise_to_decimal(self.user.get("monthly_income_target_paise", 0))))
        form.addRow("Full Name *", self.name_edit)
        form.addRow("Email Address *", self.email_edit)
        form.addRow("Monthly Income Goal (₹)", self.target_edit)
        pcard.main_layout.addLayout(form)
        save_p = QPushButton("Save Profile Changes")
        save_p.setProperty("variant", "primary")
        save_p.setCursor(Qt.CursorShape.PointingHandCursor)
        save_p.clicked.connect(self._save_profile)
        pcard.main_layout.addWidget(save_p, alignment=Qt.AlignmentFlag.AlignLeft)
        lay.addWidget(pcard)

        tcard = Card(padding=18)
        th = QHBoxLayout()
        ti = QVBoxLayout()
        tl = QLabel("Appearance Theme")
        tl.setProperty("role", "sectionTitle")
        self.theme_desc = QLabel("")
        self.theme_desc.setProperty("role", "muted")
        ti.addWidget(tl)
        ti.addWidget(self.theme_desc)
        th.addLayout(ti, 1)
        sw = QPushButton("Toggle Dark / Light Mode")
        sw.setProperty("variant", "secondary")
        sw.setCursor(Qt.CursorShape.PointingHandCursor)
        sw.clicked.connect(self.theme_toggle_requested.emit)
        th.addWidget(sw)
        tcard.main_layout.addLayout(th)
        lay.addWidget(tcard)
        lay.addStretch()
        return w

    def _build_security_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(16)

        # Change Password
        pw_card = Card(padding=18)
        pt = QLabel("Change Password")
        pt.setProperty("role", "sectionTitle")
        pw_card.main_layout.addWidget(pt)
        pf = QFormLayout()
        pf.setSpacing(10)
        self.cur_pw = QLineEdit()
        self.cur_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.new_pw = QLineEdit()
        self.new_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.cnf_pw = QLineEdit()
        self.cnf_pw.setEchoMode(QLineEdit.EchoMode.Password)
        pf.addRow("Current Password", self.cur_pw)
        pf.addRow("New Password", self.new_pw)
        pf.addRow("Confirm New Password", self.cnf_pw)
        pw_card.main_layout.addLayout(pf)
        cp_btn = QPushButton("Update Password")
        cp_btn.setProperty("variant", "primary")
        cp_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cp_btn.clicked.connect(self._change_password)
        pw_card.main_layout.addWidget(cp_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        lay.addWidget(pw_card)

        # Ledger Integrity Audit Card (Huge Viva Wow Factor!)
        audit_card = Card(padding=18)
        ah = QHBoxLayout()
        ai = QVBoxLayout()
        at = QLabel("Database & Double-Entry Ledger Audit")
        at.setProperty("role", "sectionTitle")
        self.audit_lbl = QLabel(f"{APP_NAME} v{APP_VERSION}  •  SQLite Vault: {DB_PATH}")
        self.audit_lbl.setWordWrap(True)
        self.audit_lbl.setProperty("role", "muted")
        self.audit_lbl.setStyleSheet("font-size: 12px;")
        ai.addWidget(at)
        ai.addWidget(self.audit_lbl)
        ah.addLayout(ai, 1)
        run_aud = QPushButton("Run Integrity Audit")
        run_aud.setProperty("variant", "success")
        run_aud.setCursor(Qt.CursorShape.PointingHandCursor)
        run_aud.clicked.connect(self._run_audit)
        ah.addWidget(run_aud)
        audit_card.main_layout.addLayout(ah)
        lay.addWidget(audit_card)

        # Danger zone
        danger = Card(padding=18)
        dt = QLabel("Account Data Controls")
        dt.setProperty("role", "sectionTitle")
        danger.main_layout.addWidget(dt)
        dr = QHBoxLayout()
        reset_btn = QPushButton("Reset All Financial Data")
        reset_btn.setProperty("variant", "danger")
        reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        reset_btn.clicked.connect(self._reset_data)
        del_btn = QPushButton("Delete Account Permanently")
        del_btn.setProperty("variant", "danger")
        del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        del_btn.clicked.connect(self._delete_account)
        dr.addWidget(reset_btn)
        dr.addWidget(del_btn)
        dr.addStretch()
        danger.main_layout.addLayout(dr)
        lay.addWidget(danger)
        lay.addStretch()
        return w

    def set_theme(self, palette: dict[str, str]) -> None:
        self._p = palette
        self.theme_desc.setText(f"Currently using {palette['mode'].title()} Mode.")
        self.refresh("")

    def refresh(self, _month_year: str = "") -> None:
        self.user = self.repo.get_user(self.user_id)
        self.theme_desc.setText(f"Currently using {self._p['mode'].title()} Mode.")
        while self.cat_grid.count():
            it = self.cat_grid.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()

        cats = self.repo.list_categories(self.user_id)
        for idx, c in enumerate(cats):
            card = QFrame()
            card.setObjectName("CardAlt")
            rl = QHBoxLayout(card)
            rl.setContentsMargins(12, 9, 10, 9)
            rl.setSpacing(10)
            rl.addWidget(IconBadge(c["icon"], c["color"], size=32, icon_size=15))
            info = QVBoxLayout()
            info.setSpacing(0)
            nm = QLabel(c["name"])
            nm.setStyleSheet("font-size: 13px; font-weight: 700;")
            sub = QLabel(f"{c['cat_type'].title()}  •  {c['tx_count']} tx")
            sub.setProperty("role", "subtle")
            sub.setStyleSheet("font-size: 11px;")
            info.addWidget(nm)
            info.addWidget(sub)
            rl.addLayout(info, 1)
            ed = QPushButton()
            ed.setProperty("variant", "ghost")
            ed.setIcon(svg_icon("edit", self._p["text_secondary"], 14))
            ed.setFixedSize(26, 26)
            ed.clicked.connect(lambda _=False, x=c: self._edit_cat(x))
            dl = QPushButton()
            dl.setProperty("variant", "ghost")
            dl.setIcon(svg_icon("trash", self._p["danger"], 14))
            dl.setFixedSize(26, 26)
            dl.clicked.connect(lambda _=False, x=c: self._delete_cat(x))
            rl.addWidget(ed)
            rl.addWidget(dl)
            self.cat_grid.addWidget(card, idx // 3, idx % 3)
        for c_i in range(3):
            self.cat_grid.setColumnStretch(c_i, 1)

    def _add_cat(self) -> None:
        dlg = CategoryDialog(self.repo, self.user_id, self._p, self)
        if dlg.exec():
            self.toast_requested.emit("Category created.", "success")
            self.data_changed.emit()

    def _edit_cat(self, cat: dict) -> None:
        dlg = CategoryDialog(self.repo, self.user_id, self._p, self, existing=cat)
        if dlg.exec():
            self.toast_requested.emit("Category updated.", "success")
            self.data_changed.emit()

    def _delete_cat(self, cat: dict) -> None:
        same_type = [x for x in self.repo.list_categories(self.user_id, cat["cat_type"]) if x["id"] != cat["id"]]
        reassign_id = same_type[0]["id"] if same_type else None
        msg = f"Delete category '{cat['name']}'?"
        if cat["tx_count"] > 0 and reassign_id is not None:
            rep_name = same_type[0]["name"]
            msg += f"\nIts {cat['tx_count']} transaction(s) will be reassigned to '{rep_name}'."
        if not confirm_action(self, "Delete Category", msg):
            return
        self.repo.delete_category(self.user_id, cat["id"], reassign_to_id=reassign_id)
        self.toast_requested.emit("Category deleted cleanly.", "info")
        self.data_changed.emit()

    def _save_profile(self) -> None:
        try:
            tgt = parse_amount_to_paise(self.target_edit.text() or "0", allow_zero=True)
            updated = self.repo.update_user_profile(
                self.user_id, self.name_edit.text(), self.email_edit.text(), tgt
            )
        except (MoneyParseError, RepositoryError) as exc:
            self.toast_requested.emit(str(exc), "error")
            return
        self.user = updated
        self.user_updated.emit(updated)
        self.toast_requested.emit("Profile saved.", "success")

    def _change_password(self) -> None:
        if self.new_pw.text() != self.cnf_pw.text():
            self.toast_requested.emit("New passwords do not match.", "error")
            return
        try:
            self.repo.change_password(self.user_id, self.cur_pw.text(), self.new_pw.text())
        except RepositoryError as exc:
            self.toast_requested.emit(str(exc), "error")
            return
        self.cur_pw.clear()
        self.new_pw.clear()
        self.cnf_pw.clear()
        self.toast_requested.emit("Password updated securely with scrypt!", "success")

    def _run_audit(self) -> None:
        db_ok, db_msg = self.repo.db.integrity_check()
        led = self.repo.audit_ledger_integrity(self.user_id)
        if db_ok and led["ok"]:
            self.audit_lbl.setText(
                f"PASSED  •  {db_msg}\nChecked {led['accounts_checked']} account(s) & {led['transactions_checked']} transaction(s) — ₹0.00 discrepancy!"
            )
            self.audit_lbl.setStyleSheet(f"color: {self._p['success']}; font-size: 12px; font-weight: 700;")
            self.toast_requested.emit("Integrity Audit PASSED (₹0.00 drift)!", "success")
        else:
            if not led["ok"]:
                self.repo.recompute_all_balances(self.user_id)
            self.audit_lbl.setText(f"Notice: {db_msg} • Repaired {len(led['mismatches'])} balance mismatch(es).")
            self.audit_lbl.setStyleSheet(f"color: {self._p['warning']}; font-size: 12px; font-weight: 700;")
            self.data_changed.emit()

    def _reset_data(self) -> None:
        if not confirm_action(
            self,
            "Reset Financial Data",
            "This will clear ALL transactions, accounts, budgets, goals, and bills for your profile and start fresh. Continue?",
        ):
            return
        self.repo.reset_user_data(self.user_id)
        self.toast_requested.emit("Account data reset to clean defaults.", "info")
        self.data_changed.emit()

    def _delete_account(self) -> None:
        if not confirm_action(
            self,
            "Delete Account Permanently",
            "Permanently delete your login profile and ALL associated data? This cannot be undone.",
        ):
            return
        self.repo.delete_user(self.user_id)
        self.logout_requested.emit()
