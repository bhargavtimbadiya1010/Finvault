"""All modal dialogs and the Bank Statement CSV Import Wizard."""

from __future__ import annotations

from datetime import date
from typing import Any

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.config import ACCOUNT_TYPES, CATEGORY_ICONS, COLOR_PALETTE, FREQUENCIES
from app.money import MoneyParseError, format_inr, paise_to_decimal, parse_amount_to_paise
from app.repository import FinanceRepository, RepositoryError
from app.services.csv_import import (
    auto_detect_mapping,
    commit_csv_import,
    preview_csv_import,
    read_csv_file,
)
from app.ui.icons import svg_icon
from app.ui.widgets import configure_date_edit


class _BaseDialog(QDialog):
    """Consistent dark/light styled modal dialog with inline error banner."""

    def __init__(self, title: str, palette: dict[str, str], parent: QWidget | None = None, *, width: int = 480) -> None:
        super().__init__(parent)
        self._p = palette
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(width)

        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(24, 22, 24, 22)
        self.root.setSpacing(14)

        self.title_lbl = QLabel(title)
        self.title_lbl.setStyleSheet("font-size: 18px; font-weight: 700;")
        self.root.addWidget(self.title_lbl)

        self.err_lbl = QLabel()
        self.err_lbl.setWordWrap(True)
        self.err_lbl.hide()
        self.root.addWidget(self.err_lbl)

        self.body = QVBoxLayout()
        self.body.setSpacing(10)
        self.root.addLayout(self.body)

        self.footer = QHBoxLayout()
        self.footer.addStretch()
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setProperty("variant", "secondary")
        self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_btn.clicked.connect(self.reject)
        self.save_btn = QPushButton("Save")
        self.save_btn.setProperty("variant", "primary")
        self.save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.footer.addWidget(self.cancel_btn)
        self.footer.addWidget(self.save_btn)
        self.root.addSpacing(4)
        self.root.addLayout(self.footer)

    def show_error(self, msg: str) -> None:
        self.err_lbl.setText(msg)
        self.err_lbl.setStyleSheet(
            f"background-color: {self._p['danger_soft']}; color: {self._p['danger']}; "
            f"border: 1px solid {self._p['danger']}; border-radius: 8px; "
            "padding: 7px 10px; font-size: 12px; font-weight: 600;"
        )
        self.err_lbl.show()


class _ColorSwatchPicker(QWidget):
    def __init__(self, initial: str = "#6366F1", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.selected = initial
        self._btns: list[tuple[str, QPushButton]] = []
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(6)
        for i, col in enumerate(COLOR_PALETTE):
            b = QPushButton()
            b.setFixedSize(26, 26)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, c=col: self.set_color(c))
            grid.addWidget(b, i // 8, i % 8)
            self._btns.append((col, b))
        self._refresh()

    def set_color(self, color: str) -> None:
        self.selected = color
        self._refresh()

    def _refresh(self) -> None:
        for col, b in self._btns:
            border = "2px solid #FFFFFF" if col.lower() == self.selected.lower() else "1px solid transparent"
            b.setStyleSheet(f"background-color: {col}; border-radius: 13px; border: {border};")


class TransactionDialog(_BaseDialog):
    """Add or edit Expense, Income, or Account-to-Account Transfer."""

    def __init__(
        self,
        repo: FinanceRepository,
        user_id: int,
        palette: dict[str, str],
        parent: QWidget | None = None,
        *,
        existing: dict[str, Any] | None = None,
        default_type: str = "expense",
    ) -> None:
        super().__init__("Edit Transaction" if existing else "New Transaction", palette, parent, width=500)
        self.repo = repo
        self.user_id = user_id
        self.existing = existing
        self.saved_tx_id: int | None = None
        self._tx_type = existing["tx_type"] if existing else default_type
        self._last_cat_by_type: dict[str, int | None] = {"expense": None, "income": None}

        self._accounts = repo.list_accounts(user_id, include_archived=False)
        self._account_map = {a["id"]: a for a in self._accounts}
        self._cats_all = repo.list_categories(user_id)

        # Segmented type toggle
        seg = QFrame()
        seg.setObjectName("CardAlt")
        seg_lay = QHBoxLayout(seg)
        seg_lay.setContentsMargins(4, 4, 4, 4)
        seg_lay.setSpacing(4)
        self._type_btns: dict[str, QPushButton] = {}
        for t_key, t_lbl in [("expense", "Expense"), ("income", "Income"), ("transfer", "Transfer")]:
            btn = QPushButton(t_lbl)
            btn.setProperty("seg", "true")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, k=t_key: self._set_type(k))
            seg_lay.addWidget(btn, 1)
            self._type_btns[t_key] = btn
        self.body.addWidget(seg)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        self.amount_edit = QLineEdit()
        self.amount_edit.setPlaceholderText("0.00")
        self.amount_edit.setStyleSheet("font-size: 16px; font-weight: 700;")

        self.amount_preview_lbl = QLabel("")
        self.amount_preview_lbl.setProperty("role", "subtle")
        self.amount_preview_lbl.setStyleSheet("font-size: 11px; font-weight: 600; padding-left: 2px;")
        self.amount_preview_lbl.hide()

        amt_wrap = QVBoxLayout()
        amt_wrap.setContentsMargins(0, 0, 0, 0)
        amt_wrap.setSpacing(3)
        amt_wrap.addWidget(self.amount_edit)
        amt_wrap.addWidget(self.amount_preview_lbl)

        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("e.g. Swiggy Dinner, House Rent, DMart Groceries")

        self.date_edit = configure_date_edit(QDateEdit())
        self.date_edit.setDate(QDate.currentDate())

        self.account_lbl = QLabel("Account")
        self.account_cb = QComboBox()
        for a in self._accounts:
            self.account_cb.addItem(f"{a['name']}  ({format_inr(a['balance_paise'], show_paise=False)})", a["id"])

        self.to_account_lbl = QLabel("To Account")
        self.to_account_cb = QComboBox()
        for a in self._accounts:
            self.to_account_cb.addItem(f"{a['name']}  ({format_inr(a['balance_paise'], show_paise=False)})", a["id"])

        self.cat_lbl = QLabel("Category")
        self.cat_cb = QComboBox()

        self.tags_edit = QLineEdit()
        self.tags_edit.setPlaceholderText("Optional tags (comma-separated, e.g. travel, client)")

        self.notes_edit = QPlainTextEdit()
        self.notes_edit.setPlaceholderText("Optional notes or receipt reference ID...")
        self.notes_edit.setFixedHeight(66)

        form.addRow("Amount (₹) *", amt_wrap)
        form.addRow("Title *", self.title_edit)
        form.addRow("Date *", self.date_edit)
        form.addRow(self.account_lbl, self.account_cb)
        form.addRow(self.to_account_lbl, self.to_account_cb)
        form.addRow(self.cat_lbl, self.cat_cb)
        form.addRow("Tags", self.tags_edit)
        form.addRow("Notes", self.notes_edit)
        self.body.addLayout(form)

        # Gentle non-blocking balance warning banner
        self.warn_lbl = QLabel()
        self.warn_lbl.setWordWrap(True)
        self.warn_lbl.hide()
        self.body.addWidget(self.warn_lbl)

        if existing:
            self.amount_edit.setText(str(paise_to_decimal(existing["amount_paise"])))
            self.title_edit.setText(existing["title"])
            self.date_edit.setDate(QDate.fromString(existing["tx_date"], "yyyy-MM-dd"))
            idx = self.account_cb.findData(existing["account_id"])
            if idx >= 0:
                self.account_cb.setCurrentIndex(idx)
            if existing.get("to_account_id"):
                tidx = self.to_account_cb.findData(existing["to_account_id"])
                if tidx >= 0:
                    self.to_account_cb.setCurrentIndex(tidx)
            if existing.get("category_id") and existing["tx_type"] in ("expense", "income"):
                self._last_cat_by_type[existing["tx_type"]] = existing["category_id"]
            self.tags_edit.setText(existing.get("tags", ""))
            self.notes_edit.setPlainText(existing.get("notes", ""))

        # Wire live UX feedback & keyboard shortcuts
        self.amount_edit.textChanged.connect(self._update_live_hints)
        self.account_cb.currentIndexChanged.connect(self._on_source_account_changed)
        self.cat_cb.currentIndexChanged.connect(self._remember_category)
        self.amount_edit.returnPressed.connect(self._save)
        self.title_edit.returnPressed.connect(self._save)
        self.tags_edit.returnPressed.connect(self._save)
        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self._save)
        QShortcut(QKeySequence("Ctrl+Enter"), self, activated=self._save)

        self._set_type(self._tx_type)
        if existing and existing.get("category_id"):
            cidx = self.cat_cb.findData(existing["category_id"])
            if cidx >= 0:
                self.cat_cb.setCurrentIndex(cidx)

        self.save_btn.setText("Update Transaction" if existing else "Save Transaction")
        self.save_btn.setDefault(True)
        self.save_btn.clicked.connect(self._save)
        self.amount_edit.setFocus()
        self.amount_edit.selectAll()

    def _remember_category(self) -> None:
        if self._tx_type in ("expense", "income") and self.cat_cb.currentData() is not None:
            self._last_cat_by_type[self._tx_type] = self.cat_cb.currentData()

    def _on_source_account_changed(self) -> None:
        if (
            self._tx_type == "transfer"
            and self.to_account_cb.count() > 1
            and self.to_account_cb.currentIndex() == self.account_cb.currentIndex()
        ):
            self.to_account_cb.setCurrentIndex((self.account_cb.currentIndex() + 1) % self.to_account_cb.count())
        self._update_live_hints()

    def _update_live_hints(self) -> None:
        raw = self.amount_edit.text().strip()
        if not raw:
            self.amount_preview_lbl.hide()
            self.warn_lbl.hide()
            return
        try:
            paise = parse_amount_to_paise(raw)
        except MoneyParseError:
            self.amount_preview_lbl.hide()
            self.warn_lbl.hide()
            return

        color = (
            self._p["success"]
            if self._tx_type == "income"
            else (self._p["danger"] if self._tx_type == "expense" else self._p["primary"])
        )
        prefix = "+" if self._tx_type == "income" else ("-" if self._tx_type == "expense" else "↔ ")
        self.amount_preview_lbl.setText(f"Formatted: {prefix}{format_inr(paise)}")
        self.amount_preview_lbl.setStyleSheet(f"color: {color}; font-size: 11px; font-weight: 700; padding-left: 2px;")
        self.amount_preview_lbl.show()

        # Non-blocking insufficient balance warning for Expense / Transfer on non-CC accounts
        if self._tx_type in ("expense", "transfer"):
            acc_id = self.account_cb.currentData()
            acc = self._account_map.get(acc_id)
            if acc and acc["account_type"] != "credit_card":
                avail = int(acc["balance_paise"])
                # When editing an existing tx on the same account, reverse old impact first
                if self.existing and self.existing["account_id"] == acc_id and self.existing["tx_type"] in ("expense", "transfer"):
                    avail += int(self.existing["amount_paise"])
                elif self.existing and self.existing["account_id"] == acc_id and self.existing["tx_type"] == "income":
                    avail -= int(self.existing["amount_paise"])
                if self.existing and self.existing.get("to_account_id") == acc_id and self.existing["tx_type"] == "transfer":
                    avail -= int(self.existing["amount_paise"])
                projected = avail - paise
                if projected < 0:
                    self.warn_lbl.setText(
                        f"Note: {acc['name']} balance is {format_inr(avail)} — saving this will take it to {format_inr(projected)}. (You can still save if intentional.)"
                    )
                    self.warn_lbl.setStyleSheet(
                        f"background-color: {self._p['warning_soft']}; color: {self._p['warning']}; "
                        f"border: 1px solid {self._p['warning']}; border-radius: 8px; "
                        "padding: 7px 10px; font-size: 11px; font-weight: 600;"
                    )
                    self.warn_lbl.show()
                    return
        self.warn_lbl.hide()

    def _set_type(self, tx_type: str) -> None:
        self._tx_type = tx_type
        for k, b in self._type_btns.items():
            b.setProperty("active", "true" if k == tx_type else "false")
            b.style().unpolish(b)
            b.style().polish(b)

        placeholders = {
            "expense": ("e.g. Swiggy Dinner, House Rent, DMart Groceries", "Optional notes or receipt reference ID..."),
            "income": ("e.g. Monthly Salary, Freelance Invoice, Cashback", "Optional payment source or reference ID..."),
            "transfer": ("e.g. Top-up UPI Wallet, ATM Withdrawal, CC Bill Payment", "Optional transfer reference / UTR number..."),
        }
        title_ph, notes_ph = placeholders[tx_type]
        self.title_edit.setPlaceholderText(title_ph)
        self.notes_edit.setPlaceholderText(notes_ph)

        is_tr = tx_type == "transfer"
        self.account_lbl.setText("From Account *" if is_tr else "Account *")
        self.to_account_lbl.setVisible(is_tr)
        self.to_account_cb.setVisible(is_tr)
        self.cat_lbl.setVisible(not is_tr)
        self.cat_cb.setVisible(not is_tr)
        if is_tr and self.to_account_cb.count() > 1 and self.to_account_cb.currentIndex() == self.account_cb.currentIndex():
            self.to_account_cb.setCurrentIndex((self.account_cb.currentIndex() + 1) % self.to_account_cb.count())
        if not is_tr:
            self.cat_cb.blockSignals(True)
            self.cat_cb.clear()
            for c in self._cats_all:
                if c["cat_type"] == tx_type:
                    self.cat_cb.addItem(c["name"], c["id"])
            preferred_id = self._last_cat_by_type.get(tx_type)
            selected_idx = self.cat_cb.findData(preferred_id) if preferred_id is not None else -1
            if selected_idx < 0:
                preferred_name = "Food & Dining" if tx_type == "expense" else "Salary"
                selected_idx = self.cat_cb.findText(preferred_name)
            if selected_idx >= 0:
                self.cat_cb.setCurrentIndex(selected_idx)
            self.cat_cb.blockSignals(False)
            self._remember_category()
        self._update_live_hints()

    def _save(self) -> None:
        self.err_lbl.hide()
        if not self._accounts:
            self.show_error("Please create an account first before adding transactions.")
            return
        try:
            amount_paise = parse_amount_to_paise(self.amount_edit.text())
        except MoneyParseError as exc:
            self.show_error(str(exc))
            return
        title = self.title_edit.text().strip()
        if not title:
            self.show_error("Please enter a transaction title.")
            return
        tx_date = self.date_edit.date().toString("yyyy-MM-dd")
        acc_id = self.account_cb.currentData()
        to_acc_id = self.to_account_cb.currentData() if self._tx_type == "transfer" else None
        cat_id = self.cat_cb.currentData() if self._tx_type != "transfer" else None
        try:
            if self.existing:
                self.repo.update_transaction(
                    self.user_id,
                    self.existing["id"],
                    acc_id,
                    self._tx_type,
                    amount_paise,
                    title,
                    tx_date,
                    category_id=cat_id,
                    to_account_id=to_acc_id,
                    notes=self.notes_edit.toPlainText(),
                    tags=self.tags_edit.text(),
                )
                self.saved_tx_id = self.existing["id"]
            else:
                self.saved_tx_id = self.repo.create_transaction(
                    self.user_id,
                    acc_id,
                    self._tx_type,
                    amount_paise,
                    title,
                    tx_date,
                    category_id=cat_id,
                    to_account_id=to_acc_id,
                    notes=self.notes_edit.toPlainText(),
                    tags=self.tags_edit.text(),
                )
        except RepositoryError as exc:
            self.show_error(str(exc))
            return
        self.accept()


class AccountDialog(_BaseDialog):
    def __init__(
        self,
        repo: FinanceRepository,
        user_id: int,
        palette: dict[str, str],
        parent: QWidget | None = None,
        *,
        existing: dict[str, Any] | None = None,
    ) -> None:
        super().__init__("Edit Account" if existing else "New Account / Wallet", palette, parent, width=470)
        self.repo = repo
        self.user_id = user_id
        self.existing = existing

        form = QFormLayout()
        form.setSpacing(10)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("e.g. HDFC Savings, GPay UPI, ICICI CC")
        self.type_cb = QComboBox()
        for k, lbl in ACCOUNT_TYPES:
            self.type_cb.addItem(lbl, k)
        self.inst_edit = QLineEdit()
        self.inst_edit.setPlaceholderText("e.g. HDFC Bank, State Bank of India")
        self.last4_edit = QLineEdit()
        self.last4_edit.setPlaceholderText("Optional last 4 digits (e.g. 4821)")
        self.last4_edit.setMaxLength(4)

        self.opening_lbl = QLabel("Opening Balance (₹)")
        self.opening_edit = QLineEdit("0")
        self.opening_edit.setPlaceholderText("Use negative for existing CC bill, e.g. -5000")

        self.limit_lbl = QLabel("Credit Limit (₹)")
        self.limit_edit = QLineEdit("0")

        self.colors = _ColorSwatchPicker(existing["color"] if existing else "#6366F1")

        form.addRow("Account Name *", self.name_edit)
        form.addRow("Account Type *", self.type_cb)
        form.addRow("Institution", self.inst_edit)
        form.addRow("Last 4 Digits", self.last4_edit)
        if not existing:
            form.addRow(self.opening_lbl, self.opening_edit)
        form.addRow(self.limit_lbl, self.limit_edit)
        form.addRow("Card Accent", self.colors)
        self.body.addLayout(form)

        if existing:
            self.name_edit.setText(existing["name"])
            idx = self.type_cb.findData(existing["account_type"])
            if idx >= 0:
                self.type_cb.setCurrentIndex(idx)
            self.inst_edit.setText(existing.get("institution", ""))
            self.last4_edit.setText(existing.get("last4", ""))
            self.limit_edit.setText(str(paise_to_decimal(existing.get("credit_limit_paise", 0))))

        self.type_cb.currentIndexChanged.connect(self._toggle_limit)
        self._toggle_limit()
        self.save_btn.setText("Update Account" if existing else "Create Account")
        self.save_btn.clicked.connect(self._save)

    def _toggle_limit(self) -> None:
        is_cc = self.type_cb.currentData() == "credit_card"
        self.limit_lbl.setVisible(is_cc)
        self.limit_edit.setVisible(is_cc)

    def _save(self) -> None:
        self.err_lbl.hide()
        try:
            limit_paise = (
                parse_amount_to_paise(self.limit_edit.text() or "0", allow_zero=True)
                if self.type_cb.currentData() == "credit_card"
                else 0
            )
            if self.existing:
                self.repo.update_account(
                    self.user_id,
                    self.existing["id"],
                    self.name_edit.text(),
                    self.type_cb.currentData(),
                    institution=self.inst_edit.text(),
                    last4=self.last4_edit.text(),
                    credit_limit_paise=limit_paise,
                    color=self.colors.selected,
                )
            else:
                ob = parse_amount_to_paise(
                    self.opening_edit.text() or "0", allow_negative=True, allow_zero=True
                )
                self.repo.create_account(
                    self.user_id,
                    self.name_edit.text(),
                    self.type_cb.currentData(),
                    institution=self.inst_edit.text(),
                    last4=self.last4_edit.text(),
                    opening_balance_paise=ob,
                    credit_limit_paise=limit_paise,
                    color=self.colors.selected,
                )
        except (MoneyParseError, RepositoryError) as exc:
            self.show_error(str(exc))
            return
        self.accept()


class ReconcileDialog(_BaseDialog):
    """Safely reconcile account balance via an explicit adjustment transaction."""

    def __init__(self, repo: FinanceRepository, user_id: int, account: dict[str, Any], palette: dict[str, str], parent: QWidget | None = None) -> None:
        super().__init__(f"Reconcile — {account['name']}", palette, parent, width=440)
        self.repo = repo
        self.user_id = user_id
        self.account = account

        info = QLabel(
            f"Current ledger balance: <b>{format_inr(account['balance_paise'])}</b><br>"
            "Enter the actual balance shown by your bank/wallet. FinVault will record an adjustment "
            "transaction so your double-entry ledger remains 100% accurate."
        )
        info.setWordWrap(True)
        info.setProperty("role", "muted")
        self.body.addWidget(info)

        form = QFormLayout()
        self.target_edit = QLineEdit(str(paise_to_decimal(account["balance_paise"])))
        self.target_edit.setStyleSheet("font-size: 16px; font-weight: 700;")
        self.target_edit.textChanged.connect(self._update_delta)
        self.delta_lbl = QLabel("Adjustment: ₹0.00")
        self.delta_lbl.setStyleSheet("font-weight: 700;")
        self.note_edit = QLineEdit("Actual statement balance sync")
        form.addRow("Actual Balance (₹) *", self.target_edit)
        form.addRow("Adjustment Preview", self.delta_lbl)
        form.addRow("Note", self.note_edit)
        self.body.addLayout(form)

        self.save_btn.setText("Reconcile Balance")
        self.save_btn.clicked.connect(self._save)

    def _update_delta(self) -> None:
        try:
            tgt = parse_amount_to_paise(self.target_edit.text(), allow_negative=True, allow_zero=True)
            diff = tgt - int(self.account["balance_paise"])
            if diff == 0:
                self.delta_lbl.setText("Matches ledger exactly (₹0.00)")
                self.delta_lbl.setStyleSheet(f"color: {self._p['success']}; font-weight: 700;")
            else:
                kind = "Income" if diff > 0 else "Expense"
                col = self._p["success"] if diff > 0 else self._p["danger"]
                self.delta_lbl.setText(f"{format_inr(diff, show_sign=True)} ({kind} adjustment)")
                self.delta_lbl.setStyleSheet(f"color: {col}; font-weight: 700;")
        except MoneyParseError:
            self.delta_lbl.setText("Enter a valid amount")
            self.delta_lbl.setStyleSheet(f"color: {self._p['text_muted']};")

    def _save(self) -> None:
        try:
            tgt = parse_amount_to_paise(self.target_edit.text(), allow_negative=True, allow_zero=True)
            self.repo.reconcile_account_balance(self.user_id, self.account["id"], tgt, self.note_edit.text())
        except (MoneyParseError, RepositoryError) as exc:
            self.show_error(str(exc))
            return
        self.accept()


class BudgetDialog(_BaseDialog):
    def __init__(
        self,
        repo: FinanceRepository,
        user_id: int,
        month_year: str,
        palette: dict[str, str],
        parent: QWidget | None = None,
        *,
        existing: dict[str, Any] | None = None,
    ) -> None:
        super().__init__("Edit Budget" if existing else "Set Monthly Budget", palette, parent, width=440)
        self.repo = repo
        self.user_id = user_id
        self.month_year = month_year
        self.existing = existing

        form = QFormLayout()
        form.setSpacing(10)
        self.cat_cb = QComboBox()
        self.cat_cb.addItem("Overall Monthly Budget (All Expenses)", None)
        for c in repo.list_categories(user_id, "expense"):
            self.cat_cb.addItem(c["name"], c["id"])

        self.limit_edit = QLineEdit()
        self.limit_edit.setPlaceholderText("e.g. 10000")
        self.limit_edit.setStyleSheet("font-size: 16px; font-weight: 700;")

        m_lbl = QLabel(month_year)
        m_lbl.setStyleSheet("font-weight: 700;")
        form.addRow("Month", m_lbl)
        form.addRow("Scope *", self.cat_cb)
        form.addRow("Monthly Limit (₹) *", self.limit_edit)
        self.body.addLayout(form)

        if existing:
            idx = self.cat_cb.findData(existing["category_id"])
            if idx >= 0:
                self.cat_cb.setCurrentIndex(idx)
            self.cat_cb.setEnabled(False)
            self.limit_edit.setText(str(paise_to_decimal(existing["limit_paise"])))

        self.save_btn.setText("Save Budget")
        self.save_btn.clicked.connect(self._save)

    def _save(self) -> None:
        try:
            lim = parse_amount_to_paise(self.limit_edit.text())
            self.repo.upsert_budget(self.user_id, self.cat_cb.currentData(), self.month_year, lim)
        except (MoneyParseError, RepositoryError) as exc:
            self.show_error(str(exc))
            return
        self.accept()


class GoalDialog(_BaseDialog):
    def __init__(
        self,
        repo: FinanceRepository,
        user_id: int,
        palette: dict[str, str],
        parent: QWidget | None = None,
        *,
        existing: dict[str, Any] | None = None,
    ) -> None:
        super().__init__("Edit Savings Goal" if existing else "New Savings Goal", palette, parent, width=470)
        self.repo = repo
        self.user_id = user_id
        self.existing = existing

        form = QFormLayout()
        form.setSpacing(10)
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("e.g. Emergency Fund, New Laptop, Goa Trip")
        self.target_edit = QLineEdit()
        self.target_edit.setPlaceholderText("e.g. 150000")
        self.current_edit = QLineEdit("0")
        self.use_dl_chk = QCheckBox("Set target deadline")
        self.dl_edit = configure_date_edit(QDateEdit(QDate.currentDate().addMonths(6)))
        self.dl_edit.setEnabled(False)
        self.use_dl_chk.toggled.connect(self.dl_edit.setEnabled)

        self.icon_cb = QComboBox()
        for ic in ["shield", "laptop", "plane", "home", "car", "graduation_cap", "heart", "gift", "target", "sparkles"]:
            self.icon_cb.addItem(svg_icon(ic, palette["primary"], 16), ic.replace("_", " ").title(), ic)

        self.desc_edit = QLineEdit()
        self.desc_edit.setPlaceholderText("Optional motivation or note")
        self.colors = _ColorSwatchPicker(existing["color"] if existing else "#10B981")

        form.addRow("Goal Title *", self.title_edit)
        form.addRow("Target Amount (₹) *", self.target_edit)
        if not existing:
            form.addRow("Already Saved (₹)", self.current_edit)
        form.addRow(self.use_dl_chk, self.dl_edit)
        form.addRow("Icon", self.icon_cb)
        form.addRow("Notes", self.desc_edit)
        form.addRow("Color", self.colors)
        self.body.addLayout(form)

        if existing:
            self.title_edit.setText(existing["title"])
            self.target_edit.setText(str(paise_to_decimal(existing["target_paise"])))
            if existing.get("deadline"):
                self.use_dl_chk.setChecked(True)
                self.dl_edit.setDate(QDate.fromString(existing["deadline"], "yyyy-MM-dd"))
            idx = self.icon_cb.findData(existing.get("icon", "shield"))
            if idx >= 0:
                self.icon_cb.setCurrentIndex(idx)
            self.desc_edit.setText(existing.get("description", ""))

        self.save_btn.setText("Update Goal" if existing else "Create Goal")
        self.save_btn.clicked.connect(self._save)

    def _save(self) -> None:
        try:
            tgt = parse_amount_to_paise(self.target_edit.text())
            dl = self.dl_edit.date().toString("yyyy-MM-dd") if self.use_dl_chk.isChecked() else None
            if self.existing:
                self.repo.update_goal(
                    self.user_id,
                    self.existing["id"],
                    self.title_edit.text(),
                    tgt,
                    deadline=dl,
                    description=self.desc_edit.text(),
                    color=self.colors.selected,
                    icon=self.icon_cb.currentData(),
                )
            else:
                curr = parse_amount_to_paise(self.current_edit.text() or "0", allow_zero=True)
                self.repo.create_goal(
                    self.user_id,
                    self.title_edit.text(),
                    tgt,
                    current_paise=curr,
                    deadline=dl,
                    description=self.desc_edit.text(),
                    color=self.colors.selected,
                    icon=self.icon_cb.currentData(),
                )
        except (MoneyParseError, RepositoryError) as exc:
            self.show_error(str(exc))
            return
        self.accept()


class GoalAdjustDialog(_BaseDialog):
    def __init__(
        self,
        repo: FinanceRepository,
        user_id: int,
        goal: dict[str, Any],
        mode: str,  # 'deposit' | 'withdraw'
        palette: dict[str, str],
        parent: QWidget | None = None,
    ) -> None:
        title = f"Add Money — {goal['title']}" if mode == "deposit" else f"Withdraw — {goal['title']}"
        super().__init__(title, palette, parent, width=440)
        self.repo = repo
        self.user_id = user_id
        self.goal = goal
        self.mode = mode
        self.just_completed = False

        info = QLabel(
            f"Saved: <b>{format_inr(goal['current_paise'], show_paise=False)}</b>  /  "
            f"Target: <b>{format_inr(goal['target_paise'], show_paise=False)}</b> ({goal['pct']:.1f}%)"
        )
        self.body.addWidget(info)

        # Quick amount chips
        chips = QHBoxLayout()
        for preset in (1000, 5000, 10000, 25000):
            b = QPushButton(f"₹{preset:,}")
            b.setProperty("variant", "secondary")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, p=preset: self.amt_edit.setText(str(p)))
            chips.addWidget(b)
        self.body.addLayout(chips)

        form = QFormLayout()
        self.amt_edit = QLineEdit()
        self.amt_edit.setPlaceholderText("Enter amount (₹)")
        self.amt_edit.setStyleSheet("font-size: 16px; font-weight: 700;")
        self.date_edit = configure_date_edit(QDateEdit(QDate.currentDate()))
        self.acc_cb = QComboBox()
        for a in repo.list_accounts(user_id, include_archived=False):
            self.acc_cb.addItem(f"{a['name']} ({format_inr(a['balance_paise'], show_paise=False)})", a["id"])
        lbl_chk = "Also record as Expense (external FD/SIP)" if mode == "deposit" else "Also record as Income deposit to account"
        self.link_tx_chk = QCheckBox(lbl_chk)
        self.note_edit = QLineEdit()
        self.note_edit.setPlaceholderText("Optional note")

        form.addRow("Amount (₹) *", self.amt_edit)
        form.addRow("Date", self.date_edit)
        form.addRow("Account", self.acc_cb)
        form.addRow("", self.link_tx_chk)
        form.addRow("Note", self.note_edit)
        self.body.addLayout(form)

        self.save_btn.setText("Add Contribution" if mode == "deposit" else "Withdraw Funds")
        self.save_btn.clicked.connect(self._save)

    def _save(self) -> None:
        try:
            amt = parse_amount_to_paise(self.amt_edit.text())
            d_iso = self.date_edit.date().toString("yyyy-MM-dd")
            acc_id = self.acc_cb.currentData()
            if self.mode == "deposit":
                res = self.repo.contribute_to_goal(
                    self.user_id, self.goal["id"], amt,
                    entry_date=d_iso, account_id=acc_id,
                    record_as_expense=self.link_tx_chk.isChecked(),
                    note=self.note_edit.text(),
                )
                self.just_completed = bool(res.get("just_completed"))
            else:
                self.repo.withdraw_from_goal(
                    self.user_id, self.goal["id"], amt,
                    entry_date=d_iso, account_id=acc_id,
                    record_as_income=self.link_tx_chk.isChecked(),
                    note=self.note_edit.text(),
                )
        except (MoneyParseError, RepositoryError) as exc:
            self.show_error(str(exc))
            return
        self.accept()


class BillDialog(_BaseDialog):
    def __init__(
        self,
        repo: FinanceRepository,
        user_id: int,
        palette: dict[str, str],
        parent: QWidget | None = None,
        *,
        existing: dict[str, Any] | None = None,
    ) -> None:
        super().__init__("Edit Recurring Bill" if existing else "New Recurring Bill", palette, parent, width=480)
        self.repo = repo
        self.user_id = user_id
        self.existing = existing

        form = QFormLayout()
        form.setSpacing(10)
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("e.g. House Rent, Netflix, Nifty SIP")
        self.amt_edit = QLineEdit()
        self.amt_edit.setPlaceholderText("0.00")
        self.freq_cb = QComboBox()
        for k, lbl in FREQUENCIES:
            self.freq_cb.addItem(lbl, k)
        self.freq_cb.setCurrentIndex(1)  # Monthly default

        self.due_edit = configure_date_edit(QDateEdit(QDate.currentDate().addDays(7)))

        self.cat_cb = QComboBox()
        for c in repo.list_categories(user_id, "expense"):
            self.cat_cb.addItem(c["name"], c["id"])

        self.acc_cb = QComboBox()
        for a in repo.list_accounts(user_id, include_archived=False):
            self.acc_cb.addItem(a["name"], a["id"])

        self.remind_spin = QSpinBox()
        self.remind_spin.setRange(0, 30)
        self.remind_spin.setValue(5)
        self.remind_spin.setSuffix(" days before")

        self.active_chk = QCheckBox("Active reminder")
        self.active_chk.setChecked(True)
        self.notes_edit = QLineEdit()
        self.notes_edit.setPlaceholderText("Optional auto-debit / consumer number")

        form.addRow("Title *", self.title_edit)
        form.addRow("Amount (₹) *", self.amt_edit)
        form.addRow("Frequency *", self.freq_cb)
        form.addRow("Next Due Date *", self.due_edit)
        form.addRow("Category", self.cat_cb)
        form.addRow("Pay From", self.acc_cb)
        form.addRow("Remind Me", self.remind_spin)
        form.addRow("Notes", self.notes_edit)
        if existing:
            form.addRow("", self.active_chk)
        self.body.addLayout(form)

        if existing:
            self.title_edit.setText(existing["title"])
            self.amt_edit.setText(str(paise_to_decimal(existing["amount_paise"])))
            fi = self.freq_cb.findData(existing["frequency"])
            if fi >= 0:
                self.freq_cb.setCurrentIndex(fi)
            self.due_edit.setDate(QDate.fromString(existing["next_due_date"], "yyyy-MM-dd"))
            ci = self.cat_cb.findData(existing.get("category_id"))
            if ci >= 0:
                self.cat_cb.setCurrentIndex(ci)
            ai = self.acc_cb.findData(existing.get("account_id"))
            if ai >= 0:
                self.acc_cb.setCurrentIndex(ai)
            self.remind_spin.setValue(int(existing.get("auto_remind_days", 5)))
            self.notes_edit.setText(existing.get("notes", ""))
            self.active_chk.setChecked(bool(existing.get("is_active", 1)))

        self.save_btn.setText("Update Bill" if existing else "Save Bill")
        self.save_btn.clicked.connect(self._save)

    def _save(self) -> None:
        try:
            amt = parse_amount_to_paise(self.amt_edit.text())
            if self.existing:
                self.repo.update_bill(
                    self.user_id,
                    self.existing["id"],
                    self.title_edit.text(),
                    amt,
                    self.freq_cb.currentData(),
                    self.due_edit.date().toString("yyyy-MM-dd"),
                    category_id=self.cat_cb.currentData(),
                    account_id=self.acc_cb.currentData(),
                    auto_remind_days=self.remind_spin.value(),
                    notes=self.notes_edit.text(),
                    is_active=self.active_chk.isChecked(),
                )
            else:
                self.repo.create_bill(
                    self.user_id,
                    self.title_edit.text(),
                    amt,
                    self.freq_cb.currentData(),
                    self.due_edit.date().toString("yyyy-MM-dd"),
                    category_id=self.cat_cb.currentData(),
                    account_id=self.acc_cb.currentData(),
                    auto_remind_days=self.remind_spin.value(),
                    notes=self.notes_edit.text(),
                )
        except (MoneyParseError, RepositoryError) as exc:
            self.show_error(str(exc))
            return
        self.accept()


class CategoryDialog(_BaseDialog):
    def __init__(
        self,
        repo: FinanceRepository,
        user_id: int,
        palette: dict[str, str],
        parent: QWidget | None = None,
        *,
        existing: dict[str, Any] | None = None,
        default_type: str = "expense",
    ) -> None:
        super().__init__("Edit Category" if existing else "New Category", palette, parent, width=440)
        self.repo = repo
        self.user_id = user_id
        self.existing = existing

        form = QFormLayout()
        form.setSpacing(10)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("e.g. Pet Care, Cloud Hosting, Rental Income")
        self.type_cb = QComboBox()
        self.type_cb.addItem("Expense", "expense")
        self.type_cb.addItem("Income", "income")
        self.type_cb.setCurrentIndex(0 if (existing["cat_type"] if existing else default_type) == "expense" else 1)
        if existing:
            self.type_cb.setEnabled(False)
        self.icon_cb = QComboBox()
        for ic in CATEGORY_ICONS:
            self.icon_cb.addItem(svg_icon(ic, palette["primary"], 16), ic.replace("_", " ").title(), ic)
        self.colors = _ColorSwatchPicker(existing["color"] if existing else "#6366F1")

        form.addRow("Category Name *", self.name_edit)
        form.addRow("Type", self.type_cb)
        form.addRow("Icon", self.icon_cb)
        form.addRow("Color", self.colors)
        self.body.addLayout(form)

        if existing:
            self.name_edit.setText(existing["name"])
            ii = self.icon_cb.findData(existing.get("icon", "tag"))
            if ii >= 0:
                self.icon_cb.setCurrentIndex(ii)

        self.save_btn.setText("Update Category" if existing else "Create Category")
        self.save_btn.clicked.connect(self._save)

    def _save(self) -> None:
        try:
            if self.existing:
                self.repo.update_category(
                    self.user_id,
                    self.existing["id"],
                    self.name_edit.text(),
                    self.icon_cb.currentData(),
                    self.colors.selected,
                )
            else:
                self.repo.create_category(
                    self.user_id,
                    self.name_edit.text(),
                    self.type_cb.currentData(),
                    self.icon_cb.currentData(),
                    self.colors.selected,
                )
        except RepositoryError as exc:
            self.show_error(str(exc))
            return
        self.accept()


class CsvImportDialog(_BaseDialog):
    """Bank statement CSV import wizard with mapping, preview & duplicate guard."""

    def __init__(self, repo: FinanceRepository, user_id: int, palette: dict[str, str], parent: QWidget | None = None) -> None:
        super().__init__("Import Bank Statement (CSV)", palette, parent, width=820)
        self.repo = repo
        self.user_id = user_id
        self._headers: list[str] = []
        self._rows: list[dict[str, str]] = []
        self._preview: list[dict[str, Any]] = []
        self.import_result: dict[str, int] | None = None

        # Row 1: File selector & target account
        top = QHBoxLayout()
        self.file_lbl = QLineEdit()
        self.file_lbl.setReadOnly(True)
        self.file_lbl.setPlaceholderText("Select a .csv bank statement or exported ledger...")
        browse_btn = QPushButton("Browse CSV...")
        browse_btn.setProperty("variant", "secondary")
        browse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        browse_btn.clicked.connect(self._pick_file)

        self.acc_cb = QComboBox()
        for a in repo.list_accounts(user_id, include_archived=False):
            self.acc_cb.addItem(a["name"], a["id"])
        self.acc_cb.setMinimumWidth(160)

        top.addWidget(self.file_lbl, 1)
        top.addWidget(browse_btn)
        top.addWidget(QLabel("Import to:"))
        top.addWidget(self.acc_cb)
        self.body.addLayout(top)

        # Row 2: Column mapping grid
        map_box = QFrame()
        map_box.setObjectName("CardAlt")
        m_grid = QGridLayout(map_box)
        m_grid.setContentsMargins(12, 10, 12, 10)
        m_grid.setSpacing(8)
        self._map_cbs: dict[str, QComboBox] = {}
        fields = [
            ("date", "Date *"), ("title", "Description *"),
            ("amount", "Amount"), ("tx_type", "Type (Dr/Cr)"),
            ("debit", "Debit Col"), ("credit", "Credit Col"),
            ("category", "Category"), ("notes", "Notes"),
        ]
        for i, (key, lbl) in enumerate(fields):
            cb = QComboBox()
            cb.addItem("— None —", "")
            self._map_cbs[key] = cb
            r, c = divmod(i, 4)
            m_grid.addWidget(QLabel(lbl), r * 2, c)
            m_grid.addWidget(cb, r * 2 + 1, c)
        self.body.addWidget(map_box)

        # Preview trigger + stats
        p_row = QHBoxLayout()
        self.preview_btn = QPushButton("Validate & Preview Rows")
        self.preview_btn.setProperty("variant", "secondary")
        self.preview_btn.setEnabled(False)
        self.preview_btn.clicked.connect(self._run_preview)
        self.stats_lbl = QLabel("Choose a CSV file to get started. Supports Indian DD/MM/YYYY dates, ₹ commas, CR/DR & Debit/Credit columns.")
        self.stats_lbl.setProperty("role", "muted")
        self.stats_lbl.setWordWrap(True)
        p_row.addWidget(self.preview_btn)
        p_row.addWidget(self.stats_lbl, 1)
        self.body.addLayout(p_row)

        # Preview table
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Status", "Date", "Title", "Type", "Category", "Amount / Note"])
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setMinimumHeight(250)
        self.body.addWidget(self.table)

        self.save_btn.setText("Import Valid Rows")
        self.save_btn.setEnabled(False)
        self.save_btn.clicked.connect(self._commit)

    def _pick_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select CSV File", "", "CSV Files (*.csv);;All Files (*.*)")
        if not path:
            return
        try:
            headers, rows = read_csv_file(path)
        except Exception as exc:
            self.show_error(str(exc))
            return
        self.err_lbl.hide()
        self.file_lbl.setText(path)
        self._headers = headers
        self._rows = rows
        detected = auto_detect_mapping(headers)
        for key, cb in self._map_cbs.items():
            cb.clear()
            cb.addItem("— None —", "")
            for h in headers:
                cb.addItem(h, h)
            if key in detected:
                idx = cb.findData(detected[key])
                if idx >= 0:
                    cb.setCurrentIndex(idx)
        self.preview_btn.setEnabled(True)
        self.stats_lbl.setText(f"Loaded {len(rows)} row(s). Auto-mapped columns — click 'Validate & Preview Rows'.")
        self._run_preview()

    def _run_preview(self) -> None:
        mapping = {k: cb.currentData() for k, cb in self._map_cbs.items() if cb.currentData()}
        if not mapping.get("date"):
            self.show_error("Please map the Date column.")
            return
        if not mapping.get("amount") and not (mapping.get("debit") and mapping.get("credit")):
            self.show_error("Please map either the Amount column or both Debit & Credit columns.")
            return
        self.err_lbl.hide()
        self._preview = preview_csv_import(self.repo, self.user_id, self._rows, mapping)
        valid_c = sum(1 for r in self._preview if r["status"] == "valid")
        dup_c = sum(1 for r in self._preview if r["status"] == "duplicate")
        err_c = sum(1 for r in self._preview if r["status"] == "error")
        self.stats_lbl.setText(f"Preview ready:  {valid_c} valid  •  {dup_c} duplicate (will skip)  •  {err_c} error(s)")

        self.table.setRowCount(min(200, len(self._preview)))
        for idx, r in enumerate(self._preview[:200]):
            st_item = QTableWidgetItem(r["status"].upper())
            col = self._p["success"] if r["status"] == "valid" else (self._p["warning"] if r["status"] == "duplicate" else self._p["danger"])
            st_item.setForeground(QColor(col))
            self.table.setItem(idx, 0, st_item)
            self.table.setItem(idx, 1, QTableWidgetItem(r["tx_date"]))
            self.table.setItem(idx, 2, QTableWidgetItem(r["title"]))
            self.table.setItem(idx, 3, QTableWidgetItem(r["tx_type"].title() if r["tx_type"] else "—"))
            self.table.setItem(idx, 4, QTableWidgetItem(r["category_name"] or "—"))
            amt_txt = r["error"] if r["status"] == "error" else format_inr(r["amount_paise"])
            self.table.setItem(idx, 5, QTableWidgetItem(amt_txt))

        self.save_btn.setEnabled(valid_c > 0 and self.acc_cb.currentData() is not None)
        self.save_btn.setText(f"Import {valid_c} Valid Row(s)")

    def _commit(self) -> None:
        acc_id = self.acc_cb.currentData()
        if acc_id is None:
            self.show_error("Please select a destination account.")
            return
        try:
            self.import_result = commit_csv_import(self.repo, self.user_id, acc_id, self._preview)
        except Exception as exc:
            self.show_error(str(exc))
            return
        self.accept()
