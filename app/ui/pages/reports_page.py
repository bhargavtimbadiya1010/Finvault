"""Reports, Exports (PDF / Excel / CSV) & SQLite Database Backup/Restore Page."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDateEdit,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.config import DB_PATH
from app.money import format_inr
from app.repository import FinanceRepository
from app.services.analytics import get_dashboard_kpis, get_month_bounds, month_label
from app.services.exports import (
    export_excel_workbook,
    export_pdf_report,
    export_transactions_csv,
)
from app.ui.widgets import Card, IconBadge, configure_date_edit, confirm_action


class ReportsPage(QScrollArea):
    data_changed = Signal()
    logout_requested = Signal()
    toast_requested = Signal(str, str)

    def __init__(self, repo: FinanceRepository, user_id: int, palette: dict[str, str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.user_id = user_id
        self._p = palette
        self._month_year = date.today().strftime("%Y-%m")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        self.lay = QVBoxLayout(container)
        self.lay.setContentsMargins(24, 20, 24, 28)
        self.lay.setSpacing(16)

        t = QLabel("Reports & Data Center")
        t.setProperty("role", "pageTitle")
        self.lay.addWidget(t)

        # Period selection bar
        pcard = Card(padding=16)
        pr = QHBoxLayout()
        pr.setSpacing(12)
        self.period_lbl = QLabel("")
        self.period_lbl.setStyleSheet("font-size: 14px; font-weight: 700;")
        self.custom_chk = QCheckBox("Use custom date range")
        self.from_dt = configure_date_edit(QDateEdit(QDate.currentDate().addMonths(-1)))
        self.from_dt.setEnabled(False)
        self.to_dt = configure_date_edit(QDateEdit(QDate.currentDate()))
        self.to_dt.setEnabled(False)
        self.custom_chk.toggled.connect(lambda c: (self.from_dt.setEnabled(c), self.to_dt.setEnabled(c), self._update_preview()))
        self.from_dt.dateChanged.connect(lambda: self._update_preview())
        self.to_dt.dateChanged.connect(lambda: self._update_preview())

        pr.addWidget(self.period_lbl)
        pr.addStretch()
        pr.addWidget(self.custom_chk)
        pr.addWidget(self.from_dt)
        pr.addWidget(QLabel("to"))
        pr.addWidget(self.to_dt)
        pcard.main_layout.addLayout(pr)

        self.preview_lbl = QLabel("")
        self.preview_lbl.setProperty("role", "muted")
        self.preview_lbl.setStyleSheet("font-size: 12px;")
        pcard.main_layout.addWidget(self.preview_lbl)
        self.lay.addWidget(pcard)

        # Export action cards
        grid = QGridLayout()
        grid.setSpacing(14)

        pdf_card = self._build_action_card(
            "file_text", palette["danger"],
            "Executive PDF Report",
            "Generates a crisp, print-ready A4 vector PDF with KPI summary boxes, Health Score, expense category bars, budget table, smart insights, and transaction ledger.",
            "Download PDF Report", "primary", self._export_pdf,
        )
        xlsx_card = self._build_action_card(
            "bar_chart", palette["success"],
            "Excel Workbook (.xlsx)",
            "Multi-sheet styled Excel workbook (Summary, Transactions, Budgets, Goals, Accounts) featuring live SUM/SUMIF formulas and Indian ₹ formatting.",
            "Export Excel Workbook", "primary", self._export_excel,
        )
        csv_card = self._build_action_card(
            "download", palette["info"],
            "Transactions CSV",
            "Clean UTF-8 BOM CSV export of all transactions in the selected period — ready for Excel, Google Sheets, pandas, or tax preparation.",
            "Export CSV File", "secondary", self._export_csv,
        )
        grid.addWidget(pdf_card, 0, 0)
        grid.addWidget(xlsx_card, 0, 1)
        grid.addWidget(csv_card, 0, 2)
        for c in range(3):
            grid.setColumnStretch(c, 1)
        self.lay.addLayout(grid)

        # Backup & Restore section
        bcard = Card(padding=20)
        bh = QHBoxLayout()
        bh.addWidget(IconBadge("database", palette["primary"], size=42, icon_size=20))
        binfo = QVBoxLayout()
        binfo.setSpacing(2)
        bt = QLabel("SQLite Local Vault — Backup & Restore")
        bt.setStyleSheet("font-size: 15px; font-weight: 700;")
        bp = QLabel(f"Live database location: {DB_PATH}")
        bp.setProperty("role", "muted")
        bp.setStyleSheet("font-size: 11px;")
        binfo.addWidget(bt)
        binfo.addWidget(bp)
        bh.addLayout(binfo, 1)

        bk_btn = QPushButton("Create Backup (.db)")
        bk_btn.setProperty("variant", "secondary")
        bk_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        bk_btn.clicked.connect(self._backup_db)

        rs_btn = QPushButton("Restore Backup...")
        rs_btn.setProperty("variant", "danger")
        rs_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        rs_btn.clicked.connect(self._restore_db)

        bh.addWidget(bk_btn)
        bh.addWidget(rs_btn)
        bcard.main_layout.addLayout(bh)
        self.lay.addWidget(bcard)
        self.lay.addStretch()

        self.setWidget(container)

    def _build_action_card(self, icon: str, color: str, title: str, desc: str, btn_text: str, variant: str, slot) -> Card:
        c = Card(padding=20)
        c.main_layout.addWidget(IconBadge(icon, color, size=46, icon_size=22))
        tl = QLabel(title)
        tl.setStyleSheet("font-size: 16px; font-weight: 800;")
        dl = QLabel(desc)
        dl.setWordWrap(True)
        dl.setProperty("role", "muted")
        dl.setStyleSheet("font-size: 12px;")
        btn = QPushButton(btn_text)
        btn.setProperty("variant", variant)
        btn.setMinimumHeight(38)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(slot)
        c.main_layout.addWidget(tl)
        c.main_layout.addWidget(dl, 1)
        c.main_layout.addWidget(btn)
        return c

    def _bounds(self) -> tuple[str, str]:
        if self.custom_chk.isChecked():
            return self.from_dt.date().toString("yyyy-MM-dd"), self.to_dt.date().toString("yyyy-MM-dd")
        return get_month_bounds(self._month_year)[:2]

    def _update_preview(self) -> None:
        s, e = self._bounds()
        _, cnt, totals = self.repo.query_transactions(self.user_id, date_from=s, date_to=e, limit=1)
        self.preview_lbl.setText(
            f"Report covers {s} to {e}  •  {cnt:,} transaction(s)  •  Income: {format_inr(totals['income_paise'], show_paise=False)}  •  Expense: {format_inr(totals['expense_paise'], show_paise=False)}  •  Net: {format_inr(totals['net_paise'], show_paise=False, show_sign=True)}"
        )

    def set_theme(self, palette: dict[str, str]) -> None:
        self._p = palette

    def refresh(self, month_year: str) -> None:
        self._month_year = month_year
        self.period_lbl.setText(f"Active Report Month: {month_label(month_year)}")
        self._update_preview()

    def _export_pdf(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save PDF Financial Report", f"FinVault_Report_{self._month_year}.pdf", "PDF Files (*.pdf)")
        if not path:
            return
        s, e = self._bounds()
        try:
            export_pdf_report(self.repo, self.user_id, self._month_year, path, date_from=s, date_to=e)
        except Exception as exc:
            self.toast_requested.emit(f"PDF export failed: {exc}", "error")
            return
        self.toast_requested.emit("PDF financial report generated successfully!", "success")

    def _export_excel(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save Excel Workbook", f"FinVault_Report_{self._month_year}.xlsx", "Excel Workbook (*.xlsx)")
        if not path:
            return
        s, e = self._bounds()
        try:
            export_excel_workbook(self.repo, self.user_id, self._month_year, path, date_from=s, date_to=e)
        except Exception as exc:
            self.toast_requested.emit(f"Excel export failed: {exc}", "error")
            return
        self.toast_requested.emit("Excel workbook exported with live formulas!", "success")

    def _export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save Transactions CSV", f"FinVault_Transactions_{self._month_year}.csv", "CSV Files (*.csv)")
        if not path:
            return
        s, e = self._bounds()
        cnt = export_transactions_csv(self.repo, self.user_id, path, date_from=s, date_to=e)
        self.toast_requested.emit(f"Exported {cnt} transaction(s) to CSV.", "success")

    def _backup_db(self) -> None:
        stamp = date.today().isoformat()
        path, _ = QFileDialog.getSaveFileName(self, "Backup SQLite Database", f"finvault_backup_{stamp}.db", "SQLite Database (*.db)")
        if not path:
            return
        try:
            self.repo.db.backup_to(path)
        except Exception as exc:
            self.toast_requested.emit(f"Backup failed: {exc}", "error")
            return
        self.toast_requested.emit("Database backup saved securely!", "success")

    def _restore_db(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Restore SQLite Backup", "", "SQLite Database (*.db)")
        if not path:
            return
        if not confirm_action(
            self,
            "Restore Database Backup",
            "Restoring a backup replaces the current local database after verifying its integrity.\nDo you want to continue?",
        ):
            return
        try:
            self.repo.db.restore_from(path)
        except Exception as exc:
            self.toast_requested.emit(f"Restore failed: {exc}", "error")
            return
        self.toast_requested.emit("Database restored & verified successfully!", "success")
        try:
            self.repo.get_user(self.user_id)
        except Exception:
            self.toast_requested.emit("Restored backup does not contain your active account — returning to sign in.", "info")
            self.logout_requested.emit()
            return
        self.data_changed.emit()
