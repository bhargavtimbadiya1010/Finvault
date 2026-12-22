"""Savings Goals Page with radial progress rings & monthly saving planner."""

from __future__ import annotations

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

from app.money import format_inr, safe_pct
from app.repository import FinanceRepository
from app.ui.charts import RadialGaugeWidget
from app.ui.dialogs import GoalAdjustDialog, GoalDialog
from app.ui.icons import svg_icon
from app.ui.widgets import Card, EmptyState, PillBadge, confirm_action


class GoalsPage(QScrollArea):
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
        t = QLabel("Savings Goals")
        t.setProperty("role", "pageTitle")
        self.add_btn = QPushButton("  New Goal")
        self.add_btn.setProperty("variant", "primary")
        self.add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_btn.clicked.connect(self._add_goal)
        hdr.addWidget(t)
        hdr.addStretch()
        hdr.addWidget(self.add_btn)
        self.lay.addLayout(hdr)

        # Summary strip
        sum_card = Card(padding=16)
        sl = QHBoxLayout()
        self.s_saved = self._stat("TOTAL SAVED", palette["success"])
        self.s_target = self._stat("TOTAL TARGET", palette["primary"])
        self.s_pct = self._stat("OVERALL PROGRESS", palette["info"])
        self.s_active = self._stat("ACTIVE / DONE", palette["text"])
        for s in (self.s_saved, self.s_target, self.s_pct, self.s_active):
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
        self.add_btn.setIcon(svg_icon("plus", "#FFFFFF", 15))

    def set_theme(self, palette: dict[str, str]) -> None:
        self._p = palette
        self._apply_icons()
        self.refresh("")

    def refresh(self, _month_year: str = "") -> None:
        p = self._p
        goals = self.repo.list_goals(self.user_id)
        tot_saved = sum(g["current_paise"] for g in goals)
        tot_tgt = sum(g["target_paise"] for g in goals)
        done = sum(1 for g in goals if g["status"] == "completed")
        active = len(goals) - done
        self.s_saved._val.setText(format_inr(tot_saved, show_paise=False))  # type: ignore[attr-defined]
        self.s_target._val.setText(format_inr(tot_tgt, show_paise=False))  # type: ignore[attr-defined]
        self.s_pct._val.setText(f"{safe_pct(tot_saved, tot_tgt):.1f}%")  # type: ignore[attr-defined]
        self.s_active._val.setText(f"{active} / {done}")  # type: ignore[attr-defined]

        while self.grid.count():
            it = self.grid.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()

        if not goals:
            es = EmptyState("target", "No savings goals yet", "Create targets for your emergency fund, gadgets, travel, or home.", "Create First Goal")
            es.action_clicked.connect(self._add_goal)
            self.grid.addWidget(es, 0, 0, 1, 2)
            return

        for idx, g in enumerate(goals):
            card = Card(padding=18)
            body = QHBoxLayout()
            body.setSpacing(18)

            ring = RadialGaugeWidget(size=108, stroke=10, palette=p)
            ring.set_value(
                g["pct"], 100,
                color=p["success"] if g["status"] == "completed" else g["color"],
                center_text=f"{g['pct']:.0f}%",
                sub_text="DONE" if g["status"] == "completed" else "SAVED",
            )
            body.addWidget(ring, alignment=Qt.AlignmentFlag.AlignCenter)

            info = QVBoxLayout()
            info.setSpacing(5)
            t_row = QHBoxLayout()
            title = QLabel(g["title"])
            title.setStyleSheet("font-size: 16px; font-weight: 800;")
            t_row.addWidget(title)
            if g["status"] == "completed":
                t_row.addWidget(PillBadge("COMPLETED", p["success"]))
            t_row.addStretch()
            ed = QPushButton()
            ed.setProperty("variant", "ghost")
            ed.setIcon(svg_icon("edit", p["text_secondary"], 14))
            ed.setFixedSize(28, 28)
            ed.clicked.connect(lambda _=False, x=g: self._edit_goal(x))
            dl = QPushButton()
            dl.setProperty("variant", "ghost")
            dl.setIcon(svg_icon("trash", p["danger"], 14))
            dl.setFixedSize(28, 28)
            dl.clicked.connect(lambda _=False, x=g: self._delete_goal(x))
            t_row.addWidget(ed)
            t_row.addWidget(dl)
            info.addLayout(t_row)

            if g.get("description"):
                desc = QLabel(g["description"])
                desc.setProperty("role", "muted")
                desc.setWordWrap(True)
                desc.setStyleSheet("font-size: 12px;")
                info.addWidget(desc)

            amt_lbl = QLabel(
                f"{format_inr(g['current_paise'], show_paise=False)}  <span style='color:{p['text_muted']}; font-weight:400;'>/ {format_inr(g['target_paise'], show_paise=False)}</span>"
            )
            amt_lbl.setStyleSheet("font-size: 18px; font-weight: 800;")
            info.addWidget(amt_lbl)

            if g["status"] != "completed":
                rem_txt = f"Remaining: {format_inr(g['remaining_paise'], show_paise=False)}"
                if g.get("deadline"):
                    dl_days = g["days_left"]
                    when = f"{abs(dl_days)}d overdue" if dl_days < 0 else f"{dl_days} days left"
                    rem_txt += f"  •  {g['deadline']} ({when})"
                rl = QLabel(rem_txt)
                rl.setProperty("role", "muted")
                rl.setStyleSheet("font-size: 11px;")
                info.addWidget(rl)
                if g.get("required_monthly_paise", 0) > 0:
                    plan = QLabel(f"Recommended saving: {format_inr(g['required_monthly_paise'], show_paise=False)} / month")
                    plan.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {g['color']};")
                    info.addWidget(plan)

            btns = QHBoxLayout()
            btns.setSpacing(8)
            dep = QPushButton("+ Add Money")
            dep.setProperty("variant", "success")
            dep.setCursor(Qt.CursorShape.PointingHandCursor)
            dep.clicked.connect(lambda _=False, x=g: self._adjust(x, "deposit"))
            wd = QPushButton("Withdraw")
            wd.setProperty("variant", "secondary")
            wd.setCursor(Qt.CursorShape.PointingHandCursor)
            wd.setEnabled(g["current_paise"] > 0)
            wd.clicked.connect(lambda _=False, x=g: self._adjust(x, "withdraw"))
            btns.addWidget(dep)
            btns.addWidget(wd)
            btns.addStretch()
            info.addSpacing(4)
            info.addLayout(btns)

            body.addLayout(info, 1)
            card.main_layout.addLayout(body)
            self.grid.addWidget(card, idx // 2, idx % 2)

        for c in range(2):
            self.grid.setColumnStretch(c, 1)

    def _add_goal(self) -> None:
        dlg = GoalDialog(self.repo, self.user_id, self._p, self)
        if dlg.exec():
            self.toast_requested.emit("New savings goal created!", "success")
            self.data_changed.emit()

    def _edit_goal(self, goal: dict) -> None:
        dlg = GoalDialog(self.repo, self.user_id, self._p, self, existing=goal)
        if dlg.exec():
            self.toast_requested.emit("Goal updated.", "success")
            self.data_changed.emit()

    def _adjust(self, goal: dict, mode: str) -> None:
        dlg = GoalAdjustDialog(self.repo, self.user_id, goal, mode, self._p, self)
        if dlg.exec():
            if mode == "deposit" and dlg.just_completed:
                self.toast_requested.emit(f"Congratulations! Goal '{goal['title']}' reached 100%!", "success")
            else:
                msg = "Contribution added." if mode == "deposit" else "Funds withdrawn from goal."
                self.toast_requested.emit(msg, "success")
            self.data_changed.emit()

    def _delete_goal(self, goal: dict) -> None:
        if not confirm_action(self, "Delete Goal", f"Delete savings goal '{goal['title']}'?"):
            return
        self.repo.delete_goal(self.user_id, goal["id"])
        self.toast_requested.emit("Goal deleted.", "info")
        self.data_changed.emit()
