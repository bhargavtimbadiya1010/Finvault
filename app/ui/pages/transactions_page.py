"""Transactions Ledger Page with live search, multi-filters, sorting, pagination & CSV import."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.money import format_inr
from app.repository import FinanceRepository
from app.services.analytics import get_month_bounds, shift_month
from app.services.exports import export_transactions_csv
from app.ui.dialogs import CsvImportDialog, TransactionDialog
from app.ui.icons import svg_icon
from app.ui.widgets import Card, EmptyState, configure_date_edit, confirm_action


class TransactionsPage(QWidget):
    """Full searchable, filterable, sortable, paginated transaction manager."""

    data_changed = Signal()
    toast_requested = Signal(str, str, str, object)  # msg, level, action_text, callback

    PAGE_SIZE = 25

    def __init__(self, repo: FinanceRepository, user_id: int, palette: dict[str, str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.user_id = user_id
        self._p = palette
        self._month_year = date.today().strftime("%Y-%m")
        self._page = 0
        self._total = 0
        self._sort_by = "tx_date"
        self._sort_dir = "DESC"
        self._rows: list[dict[str, Any]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 22)
        root.setSpacing(14)

        # ---- Top Action Bar ----
        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        self.title_lbl = QLabel("Transactions Ledger")
        self.title_lbl.setProperty("role", "pageTitle")
        hdr.addWidget(self.title_lbl)
        hdr.addStretch()

        self.import_btn = QPushButton("  Import CSV")
        self.import_btn.setProperty("variant", "secondary")
        self.import_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.import_btn.clicked.connect(self._open_import)

        self.export_btn = QPushButton("  Export CSV")
        self.export_btn.setProperty("variant", "secondary")
        self.export_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.export_btn.clicked.connect(self._export_csv)

        self.add_btn = QPushButton("  Add Transaction")
        self.add_btn.setProperty("variant", "primary")
        self.add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_btn.clicked.connect(self._add_tx)

        hdr.addWidget(self.import_btn)
        hdr.addWidget(self.export_btn)
        hdr.addWidget(self.add_btn)
        root.addLayout(hdr)

        # ---- Summary Strip ----
        sum_card = Card(padding=14)
        sl = QHBoxLayout()
        sl.setSpacing(24)
        self.sum_count = self._make_stat("MATCHING", "0", palette["text"])
        self.sum_inc = self._make_stat("TOTAL INFLOW", "₹0", palette["success"])
        self.sum_exp = self._make_stat("TOTAL OUTFLOW", "₹0", palette["danger"])
        self.sum_net = self._make_stat("NET CASH FLOW", "₹0", palette["primary"])
        self.sum_trf = self._make_stat("TRANSFERS", "₹0", palette["text_secondary"])
        for w in (self.sum_count, self.sum_inc, self.sum_exp, self.sum_net, self.sum_trf):
            sl.addWidget(w, 1)
        sum_card.main_layout.addLayout(sl)
        root.addWidget(sum_card)

        # ---- Multi-Filter Toolbar ----
        fcard = Card(padding=12)
        f_row = QHBoxLayout()
        f_row.setSpacing(8)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search title, notes, tags, category...")
        self.search_edit.textChanged.connect(self._on_filter_change)

        self.type_cb = QComboBox()
        self.type_cb.addItem("All Types", None)
        self.type_cb.addItem("Expense", "expense")
        self.type_cb.addItem("Income", "income")
        self.type_cb.addItem("Transfer", "transfer")
        self.type_cb.currentIndexChanged.connect(self._on_filter_change)

        self.cat_cb = QComboBox()
        self.cat_cb.setMinimumWidth(145)
        self.cat_cb.currentIndexChanged.connect(self._on_filter_change)

        self.acc_cb = QComboBox()
        self.acc_cb.setMinimumWidth(135)
        self.acc_cb.currentIndexChanged.connect(self._on_filter_change)

        self.range_cb = QComboBox()
        self.range_cb.addItem("All Time", "all")
        self.range_cb.addItem("Selected Month", "month")
        self.range_cb.addItem("Last Month", "prev_month")
        self.range_cb.addItem("Last 90 Days", "90d")
        self.range_cb.addItem("This Year", "ytd")
        self.range_cb.addItem("Custom Range", "custom")
        self.range_cb.setCurrentIndex(1)
        self.range_cb.currentIndexChanged.connect(self._on_range_change)

        self.from_edit = configure_date_edit(QDateEdit(QDate.currentDate().addMonths(-1)))
        self.from_edit.hide()
        self.from_edit.dateChanged.connect(self._on_filter_change)

        self.to_edit = configure_date_edit(QDateEdit(QDate.currentDate()))
        self.to_edit.hide()
        self.to_edit.dateChanged.connect(self._on_filter_change)

        reset_btn = QPushButton("Reset")
        reset_btn.setProperty("variant", "ghost")
        reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        reset_btn.clicked.connect(self._reset_filters)

        f_row.addWidget(self.search_edit, 2)
        f_row.addWidget(self.type_cb)
        f_row.addWidget(self.cat_cb)
        f_row.addWidget(self.acc_cb)
        f_row.addWidget(self.range_cb)
        f_row.addWidget(self.from_edit)
        f_row.addWidget(self.to_edit)
        f_row.addWidget(reset_btn)
        fcard.main_layout.addLayout(f_row)
        root.addWidget(fcard)

        # ---- Table Card ----
        tcard = Card(padding=0)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Date", "Description", "Category", "Account", "Type", "Amount", "Actions"])
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(6, 92)
        hh.sectionClicked.connect(self._on_header_sort)
        self.table.cellDoubleClicked.connect(self._on_double_click)
        tcard.main_layout.addWidget(self.table, 1)

        # Pagination footer
        pag = QFrame()
        pl = QHBoxLayout(pag)
        pl.setContentsMargins(16, 10, 16, 10)
        self.page_info = QLabel("Showing 0 of 0")
        self.page_info.setProperty("role", "muted")
        self.page_info.setStyleSheet("font-size: 12px;")
        self.prev_btn = QPushButton("← Previous")
        self.prev_btn.setProperty("variant", "secondary")
        self.prev_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.prev_btn.clicked.connect(lambda: self._goto_page(self._page - 1))
        self.next_btn = QPushButton("Next →")
        self.next_btn.setProperty("variant", "secondary")
        self.next_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.next_btn.clicked.connect(lambda: self._goto_page(self._page + 1))
        pl.addWidget(self.page_info)
        pl.addStretch()
        pl.addWidget(self.prev_btn)
        pl.addWidget(self.next_btn)
        tcard.main_layout.addWidget(pag)

        root.addWidget(tcard, 1)
        self._apply_icons()

    def _make_stat(self, label: str, val: str, color: str) -> QWidget:
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(0, 0, 0, 0)
        l.setSpacing(2)
        lbl = QLabel(label)
        lbl.setProperty("role", "kpiLabel")
        v = QLabel(val)
        v.setObjectName("statVal")
        v.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {color};")
        l.addWidget(lbl)
        l.addWidget(v)
        w._val_lbl = v  # type: ignore[attr-defined]
        return w

    def _apply_icons(self) -> None:
        self.import_btn.setIcon(svg_icon("upload", self._p["text_secondary"], 15))
        self.export_btn.setIcon(svg_icon("download", self._p["text_secondary"], 15))
        self.add_btn.setIcon(svg_icon("plus", "#FFFFFF", 15))

    def set_theme(self, palette: dict[str, str]) -> None:
        self._p = palette
        self._apply_icons()
        self._reload_table()

    def apply_category_filter(self, category_id: int) -> None:
        self._reload_combos()
        idx = self.cat_cb.findData(category_id)
        if idx >= 0:
            self.cat_cb.setCurrentIndex(idx)
        self.range_cb.setCurrentIndex(1)  # Selected Month
        self._page = 0
        self._reload_table()

    def focus_search(self) -> None:
        self.search_edit.setFocus()
        self.search_edit.selectAll()

    def _reload_combos(self) -> None:
        cur_cat = self.cat_cb.currentData()
        cur_acc = self.acc_cb.currentData()
        self.cat_cb.blockSignals(True)
        self.acc_cb.blockSignals(True)
        self.cat_cb.clear()
        self.cat_cb.addItem("All Categories", None)
        for c in self.repo.list_categories(self.user_id):
            self.cat_cb.addItem(f"{c['name']} ({c['cat_type'][0].upper()})", c["id"])
        self.acc_cb.clear()
        self.acc_cb.addItem("All Accounts", None)
        for a in self.repo.list_accounts(self.user_id, include_archived=True):
            self.acc_cb.addItem(a["name"], a["id"])
        if cur_cat is not None:
            ci = self.cat_cb.findData(cur_cat)
            if ci >= 0:
                self.cat_cb.setCurrentIndex(ci)
        if cur_acc is not None:
            ai = self.acc_cb.findData(cur_acc)
            if ai >= 0:
                self.acc_cb.setCurrentIndex(ai)
        self.cat_cb.blockSignals(False)
        self.acc_cb.blockSignals(False)

    def _date_bounds(self) -> tuple[str | None, str | None]:
        mode = self.range_cb.currentData()
        if mode == "all":
            return None, None
        if mode == "month":
            s, e, _ = get_month_bounds(self._month_year)
            return s, e
        if mode == "prev_month":
            s, e, _ = get_month_bounds(shift_month(self._month_year, -1))
            return s, e
        if mode == "90d":
            today = date.today()
            return (today - timedelta(days=90)).isoformat(), today.isoformat()
        if mode == "ytd":
            today = date.today()
            return f"{today.year}-01-01", today.isoformat()
        return self.from_edit.date().toString("yyyy-MM-dd"), self.to_edit.date().toString("yyyy-MM-dd")

    def _on_range_change(self) -> None:
        is_custom = self.range_cb.currentData() == "custom"
        self.from_edit.setVisible(is_custom)
        self.to_edit.setVisible(is_custom)
        self._page = 0
        self._reload_table()

    def _on_filter_change(self) -> None:
        self._page = 0
        self._reload_table()

    def _reset_filters(self) -> None:
        self.search_edit.blockSignals(True)
        self.type_cb.blockSignals(True)
        self.cat_cb.blockSignals(True)
        self.acc_cb.blockSignals(True)
        self.range_cb.blockSignals(True)
        self.search_edit.clear()
        self.type_cb.setCurrentIndex(0)
        self.cat_cb.setCurrentIndex(0)
        self.acc_cb.setCurrentIndex(0)
        self.range_cb.setCurrentIndex(1)
        self.from_edit.hide()
        self.to_edit.hide()
        self.search_edit.blockSignals(False)
        self.type_cb.blockSignals(False)
        self.cat_cb.blockSignals(False)
        self.acc_cb.blockSignals(False)
        self.range_cb.blockSignals(False)
        self._page = 0
        self._reload_table()

    def _on_header_sort(self, col: int) -> None:
        mapping = {0: "tx_date", 1: "title", 2: "category", 3: "account", 4: "tx_type", 5: "amount_paise"}
        if col not in mapping:
            return
        field = mapping[col]
        if self._sort_by == field:
            self._sort_dir = "ASC" if self._sort_dir == "DESC" else "DESC"
        else:
            self._sort_by = field
            self._sort_dir = "DESC" if field in ("tx_date", "amount_paise") else "ASC"
        self._page = 0
        self._reload_table()

    def _goto_page(self, page: int) -> None:
        max_page = max(0, (self._total - 1) // self.PAGE_SIZE)
        self._page = max(0, min(max_page, page))
        self._reload_table()

    def refresh(self, month_year: str) -> None:
        self._month_year = month_year
        self._reload_combos()
        self._reload_table()

    def _reload_table(self) -> None:
        p = self._p
        d_from, d_to = self._date_bounds()
        rows, total, totals = self.repo.query_transactions(
            self.user_id,
            search=self.search_edit.text(),
            tx_type=self.type_cb.currentData(),
            category_id=self.cat_cb.currentData(),
            account_id=self.acc_cb.currentData(),
            date_from=d_from,
            date_to=d_to,
            sort_by=self._sort_by,
            sort_dir=self._sort_dir,
            limit=self.PAGE_SIZE,
            offset=self._page * self.PAGE_SIZE,
        )
        self._rows = rows
        self._total = total

        self.sum_count._val_lbl.setText(f"{total:,}")  # type: ignore[attr-defined]
        self.sum_inc._val_lbl.setText(format_inr(totals["income_paise"], show_paise=False))  # type: ignore[attr-defined]
        self.sum_exp._val_lbl.setText(format_inr(totals["expense_paise"], show_paise=False))  # type: ignore[attr-defined]
        net_col = p["success"] if totals["net_paise"] >= 0 else p["danger"]
        self.sum_net._val_lbl.setText(format_inr(totals["net_paise"], show_paise=False, show_sign=True))  # type: ignore[attr-defined]
        self.sum_net._val_lbl.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {net_col};")  # type: ignore[attr-defined]
        self.sum_trf._val_lbl.setText(format_inr(totals["transfer_paise"], show_paise=False))  # type: ignore[attr-defined]

        self.table.setRowCount(len(rows))
        for idx, r in enumerate(rows):
            self.table.setRowHeight(idx, 46)
            d_it = QTableWidgetItem(r["tx_date"])
            d_it.setForeground(QColor(p["text_secondary"]))
            self.table.setItem(idx, 0, d_it)

            desc = r["title"] + (f"  •  {r['tags']}" if r.get("tags") else "")
            t_it = QTableWidgetItem(desc)
            t_it.setToolTip(r.get("notes") or r["title"])
            self.table.setItem(idx, 1, t_it)

            cat_txt = "Transfer" if r["tx_type"] == "transfer" else (r["category_name"] or "Uncategorized")
            c_it = QTableWidgetItem(cat_txt)
            c_it.setForeground(QColor(r.get("category_color") or p["primary"]))
            self.table.setItem(idx, 2, c_it)

            acc_txt = f"{r['account_name']} → {r['to_account_name']}" if r["tx_type"] == "transfer" and r.get("to_account_name") else r["account_name"]
            self.table.setItem(idx, 3, QTableWidgetItem(acc_txt))

            type_col = p["success"] if r["tx_type"] == "income" else (p["danger"] if r["tx_type"] == "expense" else p["primary"])
            ty_it = QTableWidgetItem(r["tx_type"].title())
            ty_it.setForeground(QColor(type_col))
            self.table.setItem(idx, 4, ty_it)

            pref = "+" if r["tx_type"] == "income" else ("-" if r["tx_type"] == "expense" else "↔ ")
            am_it = QTableWidgetItem(f"{pref}{format_inr(r['amount_paise'])}")
            am_it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            am_it.setForeground(QColor(type_col))
            f = am_it.font()
            f.setBold(True)
            am_it.setFont(f)
            self.table.setItem(idx, 5, am_it)

            # Action buttons cell
            act = QWidget()
            al = QHBoxLayout(act)
            al.setContentsMargins(4, 0, 4, 0)
            al.setSpacing(4)
            ed_b = QPushButton()
            ed_b.setProperty("variant", "ghost")
            ed_b.setIcon(svg_icon("edit", p["text_secondary"], 14))
            ed_b.setFixedSize(30, 30)
            ed_b.setCursor(Qt.CursorShape.PointingHandCursor)
            ed_b.setToolTip("Edit Transaction")
            del_b = QPushButton()
            del_b.setProperty("variant", "ghost")
            del_b.setIcon(svg_icon("trash", p["danger"], 14))
            del_b.setFixedSize(30, 30)
            del_b.setCursor(Qt.CursorShape.PointingHandCursor)
            del_b.setToolTip("Delete Transaction")
            tx_id = r["id"]
            ed_b.clicked.connect(lambda _=False, x=tx_id: self._edit_tx(x))
            del_b.clicked.connect(lambda _=False, x=tx_id: self._delete_tx(x))
            al.addWidget(ed_b)
            al.addWidget(del_b)
            self.table.setCellWidget(idx, 6, act)

        start = self._page * self.PAGE_SIZE + 1 if total > 0 else 0
        end = min(total, (self._page + 1) * self.PAGE_SIZE)
        self.page_info.setText(f"Showing {start}–{end} of {total:,} transaction(s)")
        self.prev_btn.setEnabled(self._page > 0)
        self.next_btn.setEnabled(end < total)

    def _on_double_click(self, row: int, _col: int) -> None:
        if 0 <= row < len(self._rows):
            self._edit_tx(self._rows[row]["id"])

    def _add_tx(self) -> None:
        dlg = TransactionDialog(self.repo, self.user_id, self._p, self)
        if dlg.exec():
            self.toast_requested.emit("Transaction saved accurately.", "success", "", None)
            self.data_changed.emit()

    def _edit_tx(self, tx_id: int) -> None:
        existing = self.repo.get_transaction(self.user_id, tx_id)
        dlg = TransactionDialog(self.repo, self.user_id, self._p, self, existing=existing)
        if dlg.exec():
            self.toast_requested.emit("Transaction updated & balances recalculated.", "success", "", None)
            self.data_changed.emit()

    def _delete_tx(self, tx_id: int) -> None:
        row = self.repo.get_transaction(self.user_id, tx_id)
        if not confirm_action(
            self,
            "Delete Transaction",
            f"Delete '{row['title']}' ({format_inr(row['amount_paise'])})?\nAccount balance will be reversed automatically.",
        ):
            return
        snapshot = self.repo.delete_transaction(self.user_id, tx_id)

        def undo() -> None:
            self.repo.create_transaction(
                self.user_id,
                snapshot["account_id"],
                snapshot["tx_type"],
                snapshot["amount_paise"],
                snapshot["title"],
                snapshot["tx_date"],
                category_id=snapshot["category_id"],
                to_account_id=snapshot["to_account_id"],
                notes=snapshot["notes"],
                tags=snapshot["tags"],
                is_recurring=bool(snapshot["is_recurring"]),
            )
            self.data_changed.emit()

        self.toast_requested.emit(f"Deleted '{snapshot['title']}'.", "info", "UNDO", undo)
        self.data_changed.emit()

    def _open_import(self) -> None:
        dlg = CsvImportDialog(self.repo, self.user_id, self._p, self)
        if dlg.exec() and dlg.import_result:
            res = dlg.import_result
            self.toast_requested.emit(
                f"Imported {res['imported']} row(s), skipped {res['skipped']} duplicate(s).",
                "success",
                "",
                None,
            )
            self.data_changed.emit()

    def _export_csv(self) -> None:
        d_from, d_to = self._date_bounds()
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Filtered Transactions (CSV)", f"finvault_transactions_{self._month_year}.csv", "CSV Files (*.csv)"
        )
        if not path:
            return
        count = export_transactions_csv(
            self.repo,
            self.user_id,
            path,
            date_from=d_from,
            date_to=d_to,
            tx_type=self.type_cb.currentData(),
            category_id=self.cat_cb.currentData(),
            account_id=self.acc_cb.currentData(),
            search=self.search_edit.text(),
        )
        self.toast_requested.emit(f"Exported {count} transaction(s) to CSV.", "success", "", None)
