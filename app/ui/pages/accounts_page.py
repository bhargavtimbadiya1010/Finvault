"""Accounts & Wallets Page with virtual cards, credit utilization & reconciliation."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.config import ACCOUNT_TYPE_LABELS
from app.money import format_inr, safe_pct
from app.repository import FinanceRepository, RepositoryError
from app.services.analytics import get_account_summary
from app.ui.dialogs import AccountDialog, ReconcileDialog, TransactionDialog
from app.ui.icons import svg_icon
from app.ui.widgets import Card, ColorProgressBar, EmptyState, IconBadge, PillBadge, confirm_action


class AccountsPage(QScrollArea):
    data_changed = Signal()
    toast_requested = Signal(str, str)

    def __init__(self, repo: FinanceRepository, user_id: int, palette: dict[str, str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.user_id = user_id
        self._p = palette
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        self.lay = QVBoxLayout(container)
        self.lay.setContentsMargins(24, 20, 24, 28)
        self.lay.setSpacing(16)

        hdr = QHBoxLayout()
        t = QLabel("Accounts & Wallets")
        t.setProperty("role", "pageTitle")
        self.show_archived = QCheckBox("Show archived")
        self.show_archived.toggled.connect(lambda: self.refresh(""))
        self.trf_btn = QPushButton("  Transfer Funds")
        self.trf_btn.setProperty("variant", "secondary")
        self.trf_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.trf_btn.clicked.connect(self._open_transfer)
        self.add_btn = QPushButton("  Add Account")
        self.add_btn.setProperty("variant", "primary")
        self.add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_btn.clicked.connect(self._add_account)
        hdr.addWidget(t)
        hdr.addStretch()
        hdr.addWidget(self.show_archived)
        hdr.addSpacing(10)
        hdr.addWidget(self.trf_btn)
        hdr.addWidget(self.add_btn)
        self.lay.addLayout(hdr)

        # Summary Banner
        sum_card = Card(padding=16)
        sl = QHBoxLayout()
        self.s_nw = self._stat("NET WORTH", palette["primary"])
        self.s_liq = self._stat("LIQUID CASH", palette["success"])
        self.s_inv = self._stat("INVESTMENTS / FD", "#8B5CF6")
        self.s_debt = self._stat("CREDIT CARD DEBT", palette["danger"])
        for s in (self.s_nw, self.s_liq, self.s_inv, self.s_debt):
            sl.addWidget(s, 1)
        sum_card.main_layout.addLayout(sl)
        self.lay.addWidget(sum_card)

        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(14)
        self.lay.addWidget(self.grid_host)
        self.lay.addStretch()

        self.setWidget(container)
        self._apply_icons()

    def _stat(self, lbl: str, color: str) -> QWidget:
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(0, 0, 0, 0)
        l.setSpacing(2)
        t = QLabel(lbl)
        t.setProperty("role", "kpiLabel")
        v = QLabel("₹0")
        v.setStyleSheet(f"font-size: 20px; font-weight: 800; color: {color};")
        l.addWidget(t)
        l.addWidget(v)
        w._val = v  # type: ignore[attr-defined]
        return w

    def _apply_icons(self) -> None:
        self.trf_btn.setIcon(svg_icon("arrow_left_right", self._p["text_secondary"], 15))
        self.add_btn.setIcon(svg_icon("plus", "#FFFFFF", 15))

    def set_theme(self, palette: dict[str, str]) -> None:
        self._p = palette
        self._apply_icons()
        self.refresh("")

    def refresh(self, _month_year: str = "") -> None:
        p = self._p
        summary = get_account_summary(self.repo, self.user_id)
        self.s_nw._val.setText(format_inr(summary["net_worth_paise"], show_paise=False))  # type: ignore[attr-defined]
        self.s_liq._val.setText(format_inr(summary["liquid_paise"], show_paise=False))  # type: ignore[attr-defined]
        self.s_inv._val.setText(format_inr(summary["investments_paise"], show_paise=False))  # type: ignore[attr-defined]
        self.s_debt._val.setText(format_inr(summary["debt_paise"], show_paise=False))  # type: ignore[attr-defined]

        while self.grid.count():
            it = self.grid.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()

        accounts = self.repo.list_accounts(self.user_id, include_archived=self.show_archived.isChecked())
        if not accounts:
            es = EmptyState("wallet", "No accounts found", "Add your bank accounts, UPI wallets, credit cards, or cash.", "Add Account")
            es.action_clicked.connect(self._add_account)
            self.grid.addWidget(es, 0, 0, 1, 3)
            return

        icon_map = {
            "bank": "bank",
            "savings": "shield",
            "upi": "smartphone",
            "cash": "wallet",
            "credit_card": "credit_card",
            "investment": "trending_up",
        }
        for idx, acc in enumerate(accounts):
            card = Card(padding=18)
            accent = acc["color"] if acc["is_active"] else p["text_muted"]
            # Accent top bar strip
            strip = QFrame()
            strip.setFixedHeight(4)
            strip.setStyleSheet(f"background-color: {accent}; border-radius: 2px;")
            card.main_layout.addWidget(strip)

            top = QHBoxLayout()
            ib = IconBadge(icon_map.get(acc["account_type"], "wallet"), accent, size=40, icon_size=19)
            info = QVBoxLayout()
            info.setSpacing(1)
            nm = QLabel(acc["name"])
            nm.setStyleSheet("font-size: 15px; font-weight: 700;")
            meta = ACCOUNT_TYPE_LABELS.get(acc["account_type"], acc["account_type"])
            if acc.get("institution"):
                meta += f" • {acc['institution']}"
            if acc.get("last4"):
                meta += f" •••• {acc['last4']}"
            ml = QLabel(meta)
            ml.setProperty("role", "muted")
            ml.setStyleSheet("font-size: 11px;")
            info.addWidget(nm)
            info.addWidget(ml)
            top.addWidget(ib)
            top.addLayout(info, 1)
            if not acc["is_active"]:
                top.addWidget(PillBadge("ARCHIVED", p["text_muted"]))
            card.main_layout.addLayout(top)

            bal_lbl = QLabel(format_inr(acc["balance_paise"]))
            bal_col = p["danger"] if acc["balance_paise"] < 0 else p["text"]
            bal_lbl.setStyleSheet(f"font-size: 22px; font-weight: 800; color: {bal_col};")
            card.main_layout.addWidget(bal_lbl)

            if acc["account_type"] == "credit_card" and acc["credit_limit_paise"] > 0:
                used = abs(min(0, acc["balance_paise"]))
                util = safe_pct(used, acc["credit_limit_paise"])
                u_col = p["danger"] if util >= 60 else (p["warning"] if util >= 30 else p["success"])
                ul = QLabel(f"Credit Utilization: {util:.1f}%  ({format_inr(used, show_paise=False)} / {format_inr(acc['credit_limit_paise'], show_paise=False)})")
                ul.setStyleSheet(f"font-size: 11px; color: {u_col}; font-weight: 600;")
                pb = ColorProgressBar(6, p)
                pb.set_progress(util, u_col)
                card.main_layout.addWidget(ul)
                card.main_layout.addWidget(pb)
            else:
                tl = QLabel(f"{acc['tx_count']} ledger transaction(s) • Opening {format_inr(acc['opening_balance_paise'], show_paise=False)}")
                tl.setProperty("role", "subtle")
                tl.setStyleSheet("font-size: 11px;")
                card.main_layout.addWidget(tl)

            card.main_layout.addStretch()

            # Actions row
            ar = QHBoxLayout()
            ar.setSpacing(6)
            rec = QPushButton("Reconcile")
            rec.setProperty("variant", "secondary")
            rec.setCursor(Qt.CursorShape.PointingHandCursor)
            rec.clicked.connect(lambda _=False, a=acc: self._reconcile(a))
            ed = QPushButton("Edit")
            ed.setProperty("variant", "ghost")
            ed.setCursor(Qt.CursorShape.PointingHandCursor)
            ed.clicked.connect(lambda _=False, a=acc: self._edit_account(a))
            tog = QPushButton("Archive" if acc["is_active"] else "Restore")
            tog.setProperty("variant", "ghost")
            tog.setCursor(Qt.CursorShape.PointingHandCursor)
            tog.clicked.connect(lambda _=False, a=acc: self._toggle_active(a))
            dl = QPushButton()
            dl.setProperty("variant", "ghost")
            dl.setIcon(svg_icon("trash", p["danger"], 14))
            dl.setFixedSize(30, 30)
            dl.setCursor(Qt.CursorShape.PointingHandCursor)
            dl.clicked.connect(lambda _=False, a=acc: self._delete_account(a))
            ar.addWidget(rec)
            ar.addStretch()
            ar.addWidget(ed)
            ar.addWidget(tog)
            ar.addWidget(dl)
            card.main_layout.addLayout(ar)

            self.grid.addWidget(card, idx // 3, idx % 3)

        for c in range(3):
            self.grid.setColumnStretch(c, 1)

    def _open_transfer(self) -> None:
        dlg = TransactionDialog(self.repo, self.user_id, self._p, self, default_type="transfer")
        if dlg.exec():
            self.toast_requested.emit("Transfer recorded between accounts.", "success")
            self.data_changed.emit()

    def _add_account(self) -> None:
        dlg = AccountDialog(self.repo, self.user_id, self._p, self)
        if dlg.exec():
            self.toast_requested.emit("New account added.", "success")
            self.data_changed.emit()

    def _edit_account(self, acc: dict) -> None:
        dlg = AccountDialog(self.repo, self.user_id, self._p, self, existing=acc)
        if dlg.exec():
            self.toast_requested.emit("Account updated.", "success")
            self.data_changed.emit()

    def _reconcile(self, acc: dict) -> None:
        dlg = ReconcileDialog(self.repo, self.user_id, acc, self._p, self)
        if dlg.exec():
            self.toast_requested.emit(f"{acc['name']} reconciled accurately.", "success")
            self.data_changed.emit()

    def _toggle_active(self, acc: dict) -> None:
        self.repo.set_account_active(self.user_id, acc["id"], not bool(acc["is_active"]))
        state = "archived" if acc["is_active"] else "restored"
        self.toast_requested.emit(f"'{acc['name']}' {state}.", "info")
        self.data_changed.emit()

    def _delete_account(self, acc: dict) -> None:
        if not confirm_action(self, "Delete Account", f"Permanently delete '{acc['name']}'?"):
            return
        try:
            self.repo.delete_account(self.user_id, acc["id"])
        except RepositoryError as exc:
            self.toast_requested.emit(str(exc), "error")
            return
        self.toast_requested.emit(f"Deleted '{acc['name']}'.", "info")
        self.data_changed.emit()
