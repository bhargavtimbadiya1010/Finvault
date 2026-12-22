"""Budgets & Spending Alerts Page with burn-rate projection & daily safe spend."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.money import format_inr
from app.repository import FinanceRepository
from app.services.analytics import month_label
from app.ui.dialogs import BudgetDialog
from app.ui.icons import svg_icon
from app.ui.widgets import Card, ColorProgressBar, EmptyState, IconBadge, PillBadge, confirm_action


class BudgetsPage(QScrollArea):
    data_changed = Signal()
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

        hdr = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        t = QLabel("Budgets & Spending Limits")
        t.setProperty("role", "pageTitle")
        self.sub = QLabel("")
        self.sub.setProperty("role", "muted")
        self.sub.setStyleSheet("font-size: 12px;")
        title_box.addWidget(t)
        title_box.addWidget(self.sub)

        self.copy_btn = QPushButton("  Copy Previous Month")
        self.copy_btn.setProperty("variant", "secondary")
        self.copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_btn.clicked.connect(self._copy_prev)
        self.add_btn = QPushButton("  Set Budget")
        self.add_btn.setProperty("variant", "primary")
        self.add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_btn.clicked.connect(self._add_budget)

        hdr.addLayout(title_box)
        hdr.addStretch()
        hdr.addWidget(self.copy_btn)
        hdr.addWidget(self.add_btn)
        self.lay.addLayout(hdr)

        # Overall highlight banner
        self.overall_card = Card(padding=20)
        self.overall_lay = QVBoxLayout()
        self.overall_card.main_layout.addLayout(self.overall_lay)
        self.lay.addWidget(self.overall_card)

        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(14)
        self.lay.addWidget(self.grid_host)
        self.lay.addStretch()

        self.setWidget(container)
        self._apply_icons()

    def _apply_icons(self) -> None:
        self.copy_btn.setIcon(svg_icon("refresh", self._p["text_secondary"], 15))
        self.add_btn.setIcon(svg_icon("plus", "#FFFFFF", 15))

    def set_theme(self, palette: dict[str, str]) -> None:
        self._p = palette
        self._apply_icons()
        self.refresh(self._month_year)

    def _clear(self, layout) -> None:
        while layout.count():
            it = layout.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
            elif it.layout() is not None:
                self._clear(it.layout())
                it.layout().deleteLater()

    def refresh(self, month_year: str) -> None:
        self._month_year = month_year
        p = self._p
        self.sub.setText(f"Monthly limits & burn-rate projections for {month_label(month_year)}")
        budgets = self.repo.get_budgets_with_spent(self.user_id, month_year)

        overall = next((b for b in budgets if b["category_id"] is None), None)
        cat_budgets = [b for b in budgets if b["category_id"] is not None]

        # Overall Card
        self._clear(self.overall_lay)
        if overall:
            self.overall_card.show()
            col = p["danger"] if overall["status"] == "exceeded" else (p["warning"] if overall["status"] == "warning" else p["success"])
            top = QHBoxLayout()
            lbl = QLabel("Overall Monthly Budget")
            lbl.setStyleSheet("font-size: 16px; font-weight: 800;")
            st_text = "EXCEEDED" if overall["status"] == "exceeded" else ("WARNING (≥80%)" if overall["status"] == "warning" else "ON TRACK")
            badge = PillBadge(st_text, col)
            ed_b = QPushButton("Edit")
            ed_b.setProperty("variant", "ghost")
            ed_b.setCursor(Qt.CursorShape.PointingHandCursor)
            ed_b.clicked.connect(lambda: self._edit_budget(overall))
            del_b = QPushButton()
            del_b.setProperty("variant", "ghost")
            del_b.setIcon(svg_icon("trash", p["danger"], 14))
            del_b.clicked.connect(lambda: self._delete_budget(overall))
            top.addWidget(lbl)
            top.addWidget(badge)
            top.addStretch()
            top.addWidget(ed_b)
            top.addWidget(del_b)
            self.overall_lay.addLayout(top)

            nums = QHBoxLayout()
            sp = QLabel(f"{format_inr(overall['spent_paise'], show_paise=False)} spent  of  {format_inr(overall['limit_paise'], show_paise=False)}")
            sp.setStyleSheet("font-size: 20px; font-weight: 800;")
            pct_l = QLabel(f"{overall['pct']:.1f}%")
            pct_l.setStyleSheet(f"font-size: 20px; font-weight: 800; color: {col};")
            nums.addWidget(sp)
            nums.addStretch()
            nums.addWidget(pct_l)
            self.overall_lay.addLayout(nums)

            pb = ColorProgressBar(11, p)
            pb.set_progress(overall["pct"], col)
            self.overall_lay.addWidget(pb)

            meta = QHBoxLayout()
            rem_txt = (
                f"Remaining: {format_inr(overall['remaining_paise'], show_paise=False)}"
                if overall["remaining_paise"] >= 0
                else f"Over budget by: {format_inr(abs(overall['remaining_paise']), show_paise=False)}"
            )
            m1 = QLabel(rem_txt)
            m1.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {col};")
            m2 = QLabel(
                f"Safe daily spend: {format_inr(overall['daily_safe_paise'], show_paise=False)}/day ({overall['remaining_days']} day(s) left)"
                if overall["remaining_days"] > 0
                else "Month concluded"
            )
            m2.setProperty("role", "muted")
            m2.setStyleSheet("font-size: 12px;")
            m3 = QLabel(f"Projected EOM: {format_inr(overall['projected_paise'], show_paise=False)}")
            m3.setProperty("role", "muted")
            m3.setStyleSheet("font-size: 12px;")
            meta.addWidget(m1)
            meta.addStretch()
            meta.addWidget(m2)
            meta.addSpacing(20)
            meta.addWidget(m3)
            self.overall_lay.addLayout(meta)
        else:
            self.overall_card.hide()

        # Category Budget Grid
        self._clear(self.grid)
        if not budgets:
            es = EmptyState(
                "pie_chart",
                f"No budgets for {month_label(month_year, short=True)}",
                "Set an overall spending cap or category budgets — or copy last month's plan in one click.",
                "Set First Budget",
            )
            es.action_clicked.connect(self._add_budget)
            self.grid.addWidget(es, 0, 0, 1, 2)
            return

        for idx, b in enumerate(cat_budgets):
            card = Card(padding=16)
            col = p["danger"] if b["status"] == "exceeded" else (p["warning"] if b["status"] == "warning" else p["success"])
            top = QHBoxLayout()
            ib = IconBadge(b.get("category_icon") or "tag", b.get("category_color") or col, size=36, icon_size=17)
            info = QVBoxLayout()
            info.setSpacing(1)
            nm = QLabel(b["label"])
            nm.setStyleSheet("font-size: 14px; font-weight: 700;")
            st_lbl = "Exceeded" if b["status"] == "exceeded" else ("Approaching limit" if b["status"] == "warning" else "On track")
            sub = QLabel(f"{st_lbl}  •  {b['pct']:.1f}% used")
            sub.setStyleSheet(f"font-size: 11px; color: {col}; font-weight: 600;")
            info.addWidget(nm)
            info.addWidget(sub)
            ed_b = QPushButton()
            ed_b.setProperty("variant", "ghost")
            ed_b.setIcon(svg_icon("edit", p["text_secondary"], 14))
            ed_b.setFixedSize(28, 28)
            ed_b.clicked.connect(lambda _=False, x=b: self._edit_budget(x))
            dl_b = QPushButton()
            dl_b.setProperty("variant", "ghost")
            dl_b.setIcon(svg_icon("trash", p["danger"], 14))
            dl_b.setFixedSize(28, 28)
            dl_b.clicked.connect(lambda _=False, x=b: self._delete_budget(x))
            top.addWidget(ib)
            top.addLayout(info, 1)
            top.addWidget(ed_b)
            top.addWidget(dl_b)
            card.main_layout.addLayout(top)

            nums = QHBoxLayout()
            v1 = QLabel(format_inr(b["spent_paise"], show_paise=False))
            v1.setStyleSheet("font-size: 18px; font-weight: 800;")
            v2 = QLabel(f"of {format_inr(b['limit_paise'], show_paise=False)}")
            v2.setProperty("role", "muted")
            v2.setStyleSheet("font-size: 13px;")
            nums.addWidget(v1)
            nums.addWidget(v2)
            nums.addStretch()
            card.main_layout.addLayout(nums)

            bar = ColorProgressBar(8, p)
            bar.set_progress(b["pct"], col)
            card.main_layout.addWidget(bar)

            foot = QHBoxLayout()
            rem = (
                f"{format_inr(b['remaining_paise'], show_paise=False)} left"
                if b["remaining_paise"] >= 0
                else f"Over by {format_inr(abs(b['remaining_paise']), show_paise=False)}"
            )
            fl = QLabel(rem)
            fl.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {col};")
            pr = QLabel(f"Proj: {format_inr(b['projected_paise'], show_paise=False)}")
            pr.setProperty("role", "subtle")
            pr.setStyleSheet("font-size: 11px;")
            foot.addWidget(fl)
            foot.addStretch()
            foot.addWidget(pr)
            card.main_layout.addLayout(foot)

            self.grid.addWidget(card, idx // 2, idx % 2)

        for c in range(2):
            self.grid.setColumnStretch(c, 1)

    def _add_budget(self) -> None:
        dlg = BudgetDialog(self.repo, self.user_id, self._month_year, self._p, self)
        if dlg.exec():
            self.toast_requested.emit("Budget saved.", "success")
            self.data_changed.emit()

    def _edit_budget(self, budget: dict) -> None:
        dlg = BudgetDialog(self.repo, self.user_id, self._month_year, self._p, self, existing=budget)
        if dlg.exec():
            self.toast_requested.emit("Budget updated.", "success")
            self.data_changed.emit()

    def _delete_budget(self, budget: dict) -> None:
        if not confirm_action(self, "Delete Budget", f"Remove budget for '{budget['label']}'?"):
            return
        self.repo.delete_budget(self.user_id, budget["id"])
        self.toast_requested.emit("Budget removed.", "info")
        self.data_changed.emit()

    def _copy_prev(self) -> None:
        copied = self.repo.copy_budgets_from_previous_month(self.user_id, self._month_year)
        if copied > 0:
            self.toast_requested.emit(f"Copied {copied} budget(s) from previous month.", "success")
            self.data_changed.emit()
        else:
            self.toast_requested.emit("No new budgets found in previous month to copy.", "info")
