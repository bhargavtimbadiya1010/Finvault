"""Recurring Bills & Subscriptions Page with one-click Mark Paid automation."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.config import FREQUENCY_LABELS
from app.money import format_inr
from app.repository import FinanceRepository, RepositoryError
from app.ui.dialogs import BillDialog
from app.ui.icons import svg_icon
from app.ui.widgets import Card, EmptyState, PillBadge, confirm_action


class BillsPage(QScrollArea):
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
        t = QLabel("Recurring Bills & Subscriptions")
        t.setProperty("role", "pageTitle")
        self.add_btn = QPushButton("  Add Bill / SIP")
        self.add_btn.setProperty("variant", "primary")
        self.add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_btn.clicked.connect(self._add_bill)
        hdr.addWidget(t)
        hdr.addStretch()
        hdr.addWidget(self.add_btn)
        self.lay.addLayout(hdr)

        # Summary strip
        sum_card = Card(padding=16)
        sl = QHBoxLayout()
        self.s_monthly = self._stat("MONTHLY COMMITMENT", palette["primary"])
        self.s_yearly = self._stat("ANNUALIZED COST", palette["info"])
        self.s_overdue = self._stat("OVERDUE BILLS", palette["danger"])
        self.s_soon = self._stat("DUE SOON", palette["warning"])
        for s in (self.s_monthly, self.s_yearly, self.s_overdue, self.s_soon):
            sl.addWidget(s, 1)
        sum_card.main_layout.addLayout(sl)
        self.lay.addWidget(sum_card)

        self.bills_card = Card(padding=16)
        bt = QLabel("Scheduled Bills & Auto-Debits")
        bt.setProperty("role", "sectionTitle")
        self.bills_card.main_layout.addWidget(bt)
        self.bills_lay = QVBoxLayout()
        self.bills_lay.setSpacing(8)
        self.bills_card.main_layout.addLayout(self.bills_lay)
        self.lay.addWidget(self.bills_card)

        # Recent bill payment audit log
        hist_card = Card(padding=16)
        ht = QLabel("Recent Payment History")
        ht.setProperty("role", "sectionTitle")
        hist_card.main_layout.addWidget(ht)
        self.hist_table = QTableWidget(0, 4)
        self.hist_table.setHorizontalHeaderLabels(["Paid Date", "Bill", "Frequency", "Amount"])
        self.hist_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.hist_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.hist_table.verticalHeader().setVisible(False)
        self.hist_table.setShowGrid(False)
        self.hist_table.setMinimumHeight(180)
        hist_card.main_layout.addWidget(self.hist_table)
        self.lay.addWidget(hist_card)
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
        self.add_btn.setIcon(svg_icon("plus", "#FFFFFF", 15))

    def set_theme(self, palette: dict[str, str]) -> None:
        self._p = palette
        self._apply_icons()
        self.refresh("")

    def refresh(self, _month_year: str = "") -> None:
        p = self._p
        bills = self.repo.list_bills(self.user_id, include_inactive=True)
        active = [b for b in bills if b["is_active"]]
        monthly_eq = sum(int(b["monthly_equiv_paise"]) for b in active)
        overdue = sum(1 for b in active if b["status"] == "overdue")
        soon = sum(1 for b in active if b["status"] == "due_soon")

        self.s_monthly._val.setText(format_inr(monthly_eq, show_paise=False))  # type: ignore[attr-defined]
        self.s_yearly._val.setText(format_inr(monthly_eq * 12, show_paise=False))  # type: ignore[attr-defined]
        self.s_overdue._val.setText(str(overdue))  # type: ignore[attr-defined]
        self.s_soon._val.setText(str(soon))  # type: ignore[attr-defined]

        while self.bills_lay.count():
            it = self.bills_lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()

        if not bills:
            es = EmptyState("calendar_clock", "No recurring bills yet", "Add rent, electricity, EMIs, SIPs, and OTT subscriptions.", "Add First Bill")
            es.action_clicked.connect(self._add_bill)
            self.bills_lay.addWidget(es)
        else:
            for b in bills:
                row = QFrame()
                row.setObjectName("CardAlt")
                rl = QHBoxLayout(row)
                rl.setContentsMargins(14, 12, 14, 12)
                rl.setSpacing(14)

                status_map = {
                    "overdue": ("OVERDUE", p["danger"]),
                    "due_soon": ("DUE SOON", p["warning"]),
                    "upcoming": ("UPCOMING", p["primary"]),
                    "paused": ("PAUSED", p["text_muted"]),
                }
                st_lbl, st_col = status_map[b["status"]]
                info = QVBoxLayout()
                info.setSpacing(2)
                top_l = QHBoxLayout()
                tl = QLabel(b["title"])
                tl.setStyleSheet("font-size: 14px; font-weight: 700;")
                top_l.addWidget(tl)
                top_l.addWidget(PillBadge(st_lbl, st_col))
                top_l.addWidget(PillBadge(FREQUENCY_LABELS.get(b["frequency"], b["frequency"]), p["text_secondary"]))
                top_l.addStretch()
                days = b["days_until_due"]
                due_desc = (
                    f"{abs(days)} day(s) overdue"
                    if days < 0
                    else ("Due today" if days == 0 else f"Due in {days} day(s)")
                )
                sub = QLabel(
                    f"Next due: {b['next_due_date']} ({due_desc})  •  {b.get('category_name') or 'Uncategorized'}  •  {b.get('account_name') or 'Any Account'}"
                )
                sub.setProperty("role", "muted")
                sub.setStyleSheet("font-size: 11px;")
                info.addLayout(top_l)
                info.addWidget(sub)

                amt = QLabel(format_inr(b["amount_paise"], show_paise=False))
                amt.setStyleSheet("font-size: 16px; font-weight: 800; min-width: 95px;")
                amt.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

                pay_btn = QPushButton(" Mark Paid")
                pay_btn.setProperty("variant", "success")
                pay_btn.setIcon(svg_icon("check", p["success"], 14))
                pay_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                pay_btn.setEnabled(bool(b["is_active"]))
                pay_btn.clicked.connect(lambda _=False, x=b: self._mark_paid(x))

                ed = QPushButton()
                ed.setProperty("variant", "ghost")
                ed.setIcon(svg_icon("edit", p["text_secondary"], 14))
                ed.setFixedSize(30, 30)
                ed.clicked.connect(lambda _=False, x=b: self._edit_bill(x))

                dl = QPushButton()
                dl.setProperty("variant", "ghost")
                dl.setIcon(svg_icon("trash", p["danger"], 14))
                dl.setFixedSize(30, 30)
                dl.clicked.connect(lambda _=False, x=b: self._delete_bill(x))

                rl.addLayout(info, 1)
                rl.addWidget(amt)
                rl.addWidget(pay_btn)
                rl.addWidget(ed)
                rl.addWidget(dl)
                self.bills_lay.addWidget(row)

        # Payment history
        payments = self.repo.list_bill_payments(self.user_id, limit=25)
        self.hist_table.setRowCount(len(payments))
        for i, pay in enumerate(payments):
            self.hist_table.setRowHeight(i, 36)
            self.hist_table.setItem(i, 0, QTableWidgetItem(pay["paid_date"]))
            self.hist_table.setItem(i, 1, QTableWidgetItem(pay["bill_title"]))
            self.hist_table.setItem(i, 2, QTableWidgetItem(FREQUENCY_LABELS.get(pay["frequency"], pay["frequency"])))
            am = QTableWidgetItem(format_inr(pay["amount_paise"]))
            am.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            am.setForeground(QColor(p["danger"]))
            self.hist_table.setItem(i, 3, am)

    def _add_bill(self) -> None:
        dlg = BillDialog(self.repo, self.user_id, self._p, self)
        if dlg.exec():
            self.toast_requested.emit("Recurring bill added.", "success")
            self.data_changed.emit()

    def _edit_bill(self, bill: dict) -> None:
        dlg = BillDialog(self.repo, self.user_id, self._p, self, existing=bill)
        if dlg.exec():
            self.toast_requested.emit("Bill updated.", "success")
            self.data_changed.emit()

    def _mark_paid(self, bill: dict) -> None:
        try:
            _, next_due = self.repo.mark_bill_paid(self.user_id, bill["id"])
        except RepositoryError as exc:
            self.toast_requested.emit(str(exc), "error")
            return
        self.toast_requested.emit(f"Paid '{bill['title']}' & logged expense! Next due: {next_due}", "success")
        self.data_changed.emit()

    def _delete_bill(self, bill: dict) -> None:
        if not confirm_action(self, "Delete Bill", f"Delete recurring bill '{bill['title']}'?"):
            return
        self.repo.delete_bill(self.user_id, bill["id"])
        self.toast_requested.emit("Recurring bill deleted.", "info")
        self.data_changed.emit()
