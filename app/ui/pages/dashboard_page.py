"""Executive Bento-Grid Dashboard Overview Page."""

from __future__ import annotations

from typing import Any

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
from app.services.analytics import (
    compute_financial_health_score,
    get_category_breakdown,
    get_dashboard_kpis,
    get_month_bounds,
    get_monthly_cashflow,
    month_label,
)
from app.ui.charts import CashFlowAreaChart, DonutChartWidget, RadialGaugeWidget
from app.ui.icons import svg_icon
from app.ui.widgets import Card, ColorProgressBar, EmptyState, IconBadge, KpiCard, PillBadge


class DashboardPage(QScrollArea):
    """Bento-grid executive financial overview for the active month."""

    navigate_requested = Signal(str)
    add_tx_requested = Signal(str)
    edit_tx_requested = Signal(int)
    filter_category_requested = Signal(int)
    mark_bill_paid_requested = Signal(int)

    def __init__(self, repo: FinanceRepository, user_id: int, palette: dict[str, str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.user_id = user_id
        self._p = palette
        self._month_year = ""
        self._cf_months = 6

        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        self.lay = QVBoxLayout(container)
        self.lay.setContentsMargins(24, 20, 24, 28)
        self.lay.setSpacing(16)

        # ---- Row 1: 4 Executive KPI Cards ----
        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(14)
        self.kpi_net = KpiCard("Net Worth", "wallet", palette["primary"])
        self.kpi_inc = KpiCard("Monthly Income", "trending_up", palette["success"])
        self.kpi_exp = KpiCard("Monthly Expense", "trending_down", palette["danger"])
        self.kpi_sav = KpiCard("Savings Rate", "target", palette["info"])
        kpi_grid.addWidget(self.kpi_net, 0, 0)
        kpi_grid.addWidget(self.kpi_inc, 0, 1)
        kpi_grid.addWidget(self.kpi_exp, 0, 2)
        kpi_grid.addWidget(self.kpi_sav, 0, 3)
        for c in range(4):
            kpi_grid.setColumnStretch(c, 1)
        self.lay.addLayout(kpi_grid)

        # ---- Row 2: Cash Flow Area Chart (2fr) + Expense Donut (1.1fr) ----
        row2 = QHBoxLayout()
        row2.setSpacing(14)

        cf_card = Card()
        cf_hdr = QHBoxLayout()
        cf_title = QLabel("Cash Flow Trend")
        cf_title.setProperty("role", "sectionTitle")
        self.cf_sub = QLabel("Income vs Expenses")
        self.cf_sub.setProperty("role", "muted")
        self.cf_sub.setStyleSheet("font-size: 12px;")
        cf_title_box = QVBoxLayout()
        cf_title_box.setSpacing(1)
        cf_title_box.addWidget(cf_title)
        cf_title_box.addWidget(self.cf_sub)

        seg = QFrame()
        seg.setObjectName("CardAlt")
        sl = QHBoxLayout(seg)
        sl.setContentsMargins(3, 3, 3, 3)
        sl.setSpacing(2)
        self.btn_6m = QPushButton("6M")
        self.btn_6m.setProperty("seg", "true")
        self.btn_6m.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_12m = QPushButton("12M")
        self.btn_12m.setProperty("seg", "true")
        self.btn_12m.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_6m.clicked.connect(lambda: self._set_cf_range(6))
        self.btn_12m.clicked.connect(lambda: self._set_cf_range(12))
        sl.addWidget(self.btn_6m)
        sl.addWidget(self.btn_12m)

        cf_hdr.addLayout(cf_title_box)
        cf_hdr.addStretch()
        cf_hdr.addWidget(seg)
        cf_card.main_layout.addLayout(cf_hdr)

        self.cf_chart = CashFlowAreaChart(palette)
        cf_card.main_layout.addWidget(self.cf_chart, 1)

        donut_card = Card()
        dh = QHBoxLayout()
        dt = QLabel("Expense Breakdown")
        dt.setProperty("role", "sectionTitle")
        view_an = QPushButton("Analytics →")
        view_an.setProperty("variant", "ghost")
        view_an.setCursor(Qt.CursorShape.PointingHandCursor)
        view_an.clicked.connect(lambda: self.navigate_requested.emit("analytics"))
        dh.addWidget(dt)
        dh.addStretch()
        dh.addWidget(view_an)
        donut_card.main_layout.addLayout(dh)

        self.donut = DonutChartWidget(palette)
        self.donut.slice_clicked.connect(self.filter_category_requested.emit)
        donut_card.main_layout.addWidget(self.donut, 1)

        row2.addWidget(cf_card, 6)
        row2.addWidget(donut_card, 4)
        self.lay.addLayout(row2)

        # ---- Row 3: Financial Health Gauge + Budget Watch + Upcoming Bills ----
        row3 = QHBoxLayout()
        row3.setSpacing(14)

        # Health score card
        health_card = Card()
        hh = QHBoxLayout()
        ht = QLabel("Financial Health")
        ht.setProperty("role", "sectionTitle")
        hh.addWidget(ht)
        hh.addStretch()
        self.health_badge = PillBadge("A", palette["success"])
        hh.addWidget(self.health_badge)
        health_card.main_layout.addLayout(hh)

        h_body = QHBoxLayout()
        h_body.setSpacing(14)
        self.health_gauge = RadialGaugeWidget(size=122, stroke=11, palette=palette)
        h_body.addWidget(self.health_gauge, alignment=Qt.AlignmentFlag.AlignCenter)
        self.pillars_lay = QVBoxLayout()
        self.pillars_lay.setSpacing(7)
        h_body.addLayout(self.pillars_lay, 1)
        health_card.main_layout.addLayout(h_body, 1)

        # Budget Watch card
        budget_card = Card()
        bh = QHBoxLayout()
        bt = QLabel("Budget Watch")
        bt.setProperty("role", "sectionTitle")
        b_all = QPushButton("Manage →")
        b_all.setProperty("variant", "ghost")
        b_all.setCursor(Qt.CursorShape.PointingHandCursor)
        b_all.clicked.connect(lambda: self.navigate_requested.emit("budgets"))
        bh.addWidget(bt)
        bh.addStretch()
        bh.addWidget(b_all)
        budget_card.main_layout.addLayout(bh)
        self.budgets_lay = QVBoxLayout()
        self.budgets_lay.setSpacing(10)
        budget_card.main_layout.addLayout(self.budgets_lay)
        budget_card.main_layout.addStretch()

        # Upcoming Bills card
        bills_card = Card()
        blh = QHBoxLayout()
        blt = QLabel("Upcoming Bills")
        blt.setProperty("role", "sectionTitle")
        bl_all = QPushButton("View All →")
        bl_all.setProperty("variant", "ghost")
        bl_all.setCursor(Qt.CursorShape.PointingHandCursor)
        bl_all.clicked.connect(lambda: self.navigate_requested.emit("bills"))
        blh.addWidget(blt)
        blh.addStretch()
        blh.addWidget(bl_all)
        bills_card.main_layout.addLayout(blh)
        self.bills_lay = QVBoxLayout()
        self.bills_lay.setSpacing(8)
        bills_card.main_layout.addLayout(self.bills_lay)
        bills_card.main_layout.addStretch()

        row3.addWidget(health_card, 36)
        row3.addWidget(budget_card, 32)
        row3.addWidget(bills_card, 32)
        self.lay.addLayout(row3)

        # ---- Row 4: Recent Transactions + Savings Goals Snapshot ----
        row4 = QHBoxLayout()
        row4.setSpacing(14)

        recent_card = Card()
        rh = QHBoxLayout()
        rt = QLabel("Recent Transactions")
        rt.setProperty("role", "sectionTitle")
        r_all = QPushButton("Full Ledger →")
        r_all.setProperty("variant", "ghost")
        r_all.setCursor(Qt.CursorShape.PointingHandCursor)
        r_all.clicked.connect(lambda: self.navigate_requested.emit("transactions"))
        rh.addWidget(rt)
        rh.addStretch()
        rh.addWidget(r_all)
        recent_card.main_layout.addLayout(rh)
        self.recent_lay = QVBoxLayout()
        self.recent_lay.setSpacing(6)
        recent_card.main_layout.addLayout(self.recent_lay)
        recent_card.main_layout.addStretch()

        goals_card = Card()
        gh = QHBoxLayout()
        gt = QLabel("Savings Goals")
        gt.setProperty("role", "sectionTitle")
        g_all = QPushButton("Manage →")
        g_all.setProperty("variant", "ghost")
        g_all.setCursor(Qt.CursorShape.PointingHandCursor)
        g_all.clicked.connect(lambda: self.navigate_requested.emit("goals"))
        gh.addWidget(gt)
        gh.addStretch()
        gh.addWidget(g_all)
        goals_card.main_layout.addLayout(gh)
        self.goals_lay = QVBoxLayout()
        self.goals_lay.setSpacing(10)
        goals_card.main_layout.addLayout(self.goals_lay)
        goals_card.main_layout.addStretch()

        row4.addWidget(recent_card, 62)
        row4.addWidget(goals_card, 38)
        self.lay.addLayout(row4)

        self.setWidget(container)
        self._update_cf_buttons()

    def _clear_layout(self, layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
            elif item.layout() is not None:
                self._clear_layout(item.layout())
                item.layout().deleteLater()

    def _set_cf_range(self, months: int) -> None:
        self._cf_months = months
        self._update_cf_buttons()
        if self._month_year:
            self._load_cashflow()

    def _update_cf_buttons(self) -> None:
        for btn, val in ((self.btn_6m, 6), (self.btn_12m, 12)):
            btn.setProperty("active", "true" if self._cf_months == val else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _load_cashflow(self) -> None:
        cf = get_monthly_cashflow(self.repo, self.user_id, self._month_year, months=self._cf_months)
        self.cf_sub.setText(f"Last {self._cf_months} months ending {month_label(self._month_year, short=True)}")
        self.cf_chart.set_data(cf)

    def set_theme(self, palette: dict[str, str]) -> None:
        self._p = palette
        self.cf_chart.set_theme(palette)
        self.donut.set_theme(palette)
        self.health_gauge.set_theme(palette)
        if self._month_year:
            self.refresh(self._month_year)

    @staticmethod
    def _delta_badge(delta: float | None, *, invert: bool = False) -> tuple[str, str]:
        if delta is None:
            return "New", "#6366F1"
        arrow = "▲" if delta >= 0 else "▼"
        good = delta <= 0 if invert else delta >= 0
        color = "#10B981" if good else "#F43F5E"
        return f"{arrow} {abs(delta):.1f}% vs last mo", color

    def refresh(self, month_year: str) -> None:
        self._month_year = month_year
        p = self._p
        kpis = get_dashboard_kpis(self.repo, self.user_id, month_year)

        # KPI Cards
        nw_sub = f"Liquid {format_inr(kpis['liquid_paise'], show_paise=False)}"
        if kpis["debt_paise"] > 0:
            nw_sub += f" • Debt {format_inr(kpis['debt_paise'], show_paise=False)}"
        self.kpi_net.update_kpi(
            format_inr(kpis["net_worth_paise"], show_paise=False),
            badge_text=f"{kpis['account_count']} Active Accounts",
            badge_color=p["primary"],
            sub_text=nw_sub,
            spark_data=kpis["spark_net"],
            accent=p["primary"],
        )
        self.kpi_net.setToolTip(
            f"Exact Net Worth: {format_inr(kpis['net_worth_paise'])}\n"
            f"Liquid Cash: {format_inr(kpis['liquid_paise'])}\n"
            f"Investments: {format_inr(kpis['investments_paise'])}\n"
            f"Credit Card Debt: {format_inr(kpis['debt_paise'])}"
        )

        inc_txt, inc_col = self._delta_badge(kpis["income_delta_pct"])
        self.kpi_inc.update_kpi(
            format_inr(kpis["income_paise"], show_paise=False),
            badge_text=inc_txt,
            badge_color=inc_col,
            sub_text=f"Prev: {format_inr(kpis['prev_income_paise'], show_paise=False)}",
            spark_data=kpis["spark_income"],
            accent=p["success"],
        )
        self.kpi_inc.setToolTip(
            f"Exact Monthly Income: {format_inr(kpis['income_paise'])}\n"
            f"Previous Month: {format_inr(kpis['prev_income_paise'])}"
        )

        exp_txt, exp_col = self._delta_badge(kpis["expense_delta_pct"], invert=True)
        self.kpi_exp.update_kpi(
            format_inr(kpis["expense_paise"], show_paise=False),
            badge_text=exp_txt,
            badge_color=exp_col,
            sub_text=f"Prev: {format_inr(kpis['prev_expense_paise'], show_paise=False)}",
            spark_data=kpis["spark_expense"],
            accent=p["danger"],
        )
        self.kpi_exp.setToolTip(
            f"Exact Monthly Expense: {format_inr(kpis['expense_paise'])}\n"
            f"Previous Month: {format_inr(kpis['prev_expense_paise'])}"
        )

        sr = kpis["savings_rate_pct"]
        sr_col = p["success"] if sr >= 20 else (p["warning"] if sr >= 0 else p["danger"])
        self.kpi_sav.update_kpi(
            f"{sr:.1f}%",
            badge_text="On Target" if sr >= 20 else ("Positive" if sr >= 0 else "Deficit"),
            badge_color=sr_col,
            sub_text=f"Net: {format_inr(kpis['net_savings_paise'], show_paise=False, show_sign=True)}",
            spark_data=[max(0, x) for x in kpis["spark_net"]],
            accent=sr_col,
        )
        self.kpi_sav.setToolTip(
            f"Exact Net Savings: {format_inr(kpis['net_savings_paise'], show_sign=True)}\n"
            f"Savings Rate: {sr:.1f}%"
        )

        # Charts
        self._load_cashflow()
        s_iso, e_iso, _ = get_month_bounds(month_year)
        cat_exp = get_category_breakdown(self.repo, self.user_id, s_iso, e_iso, "expense")
        self.donut.set_data(cat_exp, "Total Spent")

        # Health Score
        health = compute_financial_health_score(self.repo, self.user_id, month_year)
        self.health_gauge.set_value(
            health["score"], 100,
            color=health["color"],
            center_text=str(health["score"]),
            sub_text=health["label"].upper(),
        )
        self.health_badge.setText(f"Grade {health['grade']}")
        self.health_badge.set_style(health["color"])
        self._clear_layout(self.pillars_lay)
        for pil in health["pillars"]:
            row = QVBoxLayout()
            row.setSpacing(3)
            hdr = QHBoxLayout()
            nl = QLabel(pil["name"])
            nl.setStyleSheet("font-size: 11px; font-weight: 600;")
            sl = QLabel(f"{pil['score']}/{pil['max']}")
            sl.setProperty("role", "muted")
            sl.setStyleSheet("font-size: 11px; font-weight: 700;")
            hdr.addWidget(nl)
            hdr.addStretch()
            hdr.addWidget(sl)
            pb = ColorProgressBar(5, p)
            pct = pil["score"] * 100.0 / max(1, pil["max"])
            pc = p["success"] if pct >= 75 else (p["warning"] if pct >= 45 else p["danger"])
            pb.set_progress(pct, pc)
            row.addLayout(hdr)
            row.addWidget(pb)
            self.pillars_lay.addLayout(row)

        # Budget Watch (top 4 prioritized by alert severity)
        self._clear_layout(self.budgets_lay)
        budgets = self.repo.get_budgets_with_spent(self.user_id, month_year)
        budgets.sort(key=lambda b: (0 if b["category_id"] is None else 1, -b["pct"]))
        if not budgets:
            es = EmptyState("pie_chart", "No budgets yet", "Set monthly limits to prevent overspending.", "Set Budget")
            es.action_clicked.connect(lambda: self.navigate_requested.emit("budgets"))
            self.budgets_lay.addWidget(es)
        else:
            for b in budgets[:4]:
                bw = QVBoxLayout()
                bw.setSpacing(4)
                top = QHBoxLayout()
                name = QLabel(b["label"])
                name.setStyleSheet("font-size: 12px; font-weight: 600;")
                col = p["danger"] if b["status"] == "exceeded" else (p["warning"] if b["status"] == "warning" else p["success"])
                amt_lbl = QLabel(f"{format_inr(b['spent_paise'], show_paise=False)} / {format_inr(b['limit_paise'], show_paise=False)}")
                amt_lbl.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {col};")
                top.addWidget(name)
                top.addStretch()
                top.addWidget(amt_lbl)
                bar = ColorProgressBar(7, p)
                bar.set_progress(b["pct"], col)
                bw.addLayout(top)
                bw.addWidget(bar)
                self.budgets_lay.addLayout(bw)

        # Upcoming Bills (top 4)
        self._clear_layout(self.bills_lay)
        bills = self.repo.list_bills(self.user_id, include_inactive=False)
        if not bills:
            es = EmptyState("calendar_clock", "No recurring bills", "Track rent, EMIs, and subscriptions here.", "Add Bill")
            es.action_clicked.connect(lambda: self.navigate_requested.emit("bills"))
            self.bills_lay.addWidget(es)
        else:
            for bill in bills[:4]:
                item = QFrame()
                item.setObjectName("CardAlt")
                il = QHBoxLayout(item)
                il.setContentsMargins(10, 8, 10, 8)
                il.setSpacing(10)
                st_col = p["danger"] if bill["status"] == "overdue" else (p["warning"] if bill["status"] == "due_soon" else p["primary"])
                info = QVBoxLayout()
                info.setSpacing(1)
                t_lbl = QLabel(bill["title"])
                t_lbl.setStyleSheet("font-size: 12px; font-weight: 600;")
                d_txt = (
                    f"{abs(bill['days_until_due'])}d overdue"
                    if bill["days_until_due"] < 0
                    else ("Due today" if bill["days_until_due"] == 0 else f"Due in {bill['days_until_due']}d")
                )
                sub = QLabel(f"{d_txt}  •  {format_inr(bill['amount_paise'], show_paise=False)}")
                sub.setStyleSheet(f"font-size: 11px; color: {st_col}; font-weight: 600;")
                info.addWidget(t_lbl)
                info.addWidget(sub)
                pay_btn = QPushButton("Pay")
                pay_btn.setProperty("variant", "success")
                pay_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                pay_btn.setFixedWidth(54)
                bid = bill["id"]
                pay_btn.clicked.connect(lambda _=False, x=bid: self.mark_bill_paid_requested.emit(x))
                il.addLayout(info, 1)
                il.addWidget(pay_btn)
                self.bills_lay.addWidget(item)

        # Recent Transactions (latest 6)
        self._clear_layout(self.recent_lay)
        recent, _, _ = self.repo.query_transactions(self.user_id, limit=6, sort_by="tx_date", sort_dir="DESC")
        if not recent:
            es = EmptyState("arrow_left_right", "No transactions yet", "Add your first income or expense to bring your dashboard alive.", "+ Add Transaction")
            es.action_clicked.connect(lambda: self.add_tx_requested.emit("expense"))
            self.recent_lay.addWidget(es)
        else:
            for r in recent:
                row_btn = QFrame()
                row_btn.setObjectName("CardAlt")
                rl = QHBoxLayout(row_btn)
                rl.setContentsMargins(12, 8, 12, 8)
                rl.setSpacing(12)
                if r["tx_type"] == "transfer":
                    ic_name, ic_col, amt_prefix = "arrow_left_right", p["primary"], "↔ "
                    sub_txt = f"{r['account_name']} → {r['to_account_name']}  •  {r['tx_date']}"
                elif r["tx_type"] == "income":
                    ic_name, ic_col, amt_prefix = r["category_icon"] or "trending_up", r["category_color"] or p["success"], "+"
                    sub_txt = f"{r['category_name'] or 'Income'}  •  {r['account_name']}  •  {r['tx_date']}"
                else:
                    ic_name, ic_col, amt_prefix = r["category_icon"] or "tag", r["category_color"] or p["danger"], "-"
                    sub_txt = f"{r['category_name'] or 'Expense'}  •  {r['account_name']}  •  {r['tx_date']}"

                ib = IconBadge(ic_name, ic_col, size=34, icon_size=16)
                mid = QVBoxLayout()
                mid.setSpacing(1)
                tl = QLabel(r["title"])
                tl.setStyleSheet("font-size: 13px; font-weight: 600;")
                sl = QLabel(sub_txt)
                sl.setProperty("role", "muted")
                sl.setStyleSheet("font-size: 11px;")
                mid.addWidget(tl)
                mid.addWidget(sl)

                a_col = p["success"] if r["tx_type"] == "income" else (p["danger"] if r["tx_type"] == "expense" else p["primary"])
                al = QLabel(f"{amt_prefix}{format_inr(r['amount_paise'], show_paise=False)}")
                al.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {a_col};")

                ed = QPushButton()
                ed.setProperty("variant", "ghost")
                ed.setIcon(svg_icon("edit", p["text_muted"], 14))
                ed.setFixedSize(28, 28)
                ed.setCursor(Qt.CursorShape.PointingHandCursor)
                txid = r["id"]
                ed.clicked.connect(lambda _=False, x=txid: self.edit_tx_requested.emit(x))

                rl.addWidget(ib)
                rl.addLayout(mid, 1)
                rl.addWidget(al)
                rl.addWidget(ed)
                self.recent_lay.addWidget(row_btn)

        # Savings Goals Snapshot (top 3)
        self._clear_layout(self.goals_lay)
        goals = self.repo.list_goals(self.user_id)
        if not goals:
            es = EmptyState("target", "No savings goals", "Plan big purchases or build an emergency fund.", "Create Goal")
            es.action_clicked.connect(lambda: self.navigate_requested.emit("goals"))
            self.goals_lay.addWidget(es)
        else:
            for g in goals[:3]:
                gw = QFrame()
                gw.setObjectName("CardAlt")
                gl = QHBoxLayout(gw)
                gl.setContentsMargins(12, 10, 12, 10)
                gl.setSpacing(12)
                ring = RadialGaugeWidget(size=54, stroke=6, palette=p)
                ring.set_value(g["pct"], 100, color=g["color"], center_text=f"{g['pct']:.0f}%")
                info = QVBoxLayout()
                info.setSpacing(2)
                gt = QLabel(g["title"])
                gt.setStyleSheet("font-size: 13px; font-weight: 700;")
                gs = QLabel(f"{format_inr(g['current_paise'], show_paise=False)} of {format_inr(g['target_paise'], show_paise=False)}")
                gs.setProperty("role", "muted")
                gs.setStyleSheet("font-size: 11px;")
                info.addWidget(gt)
                info.addWidget(gs)
                if g["status"] == "completed":
                    info.addWidget(PillBadge("COMPLETED", p["success"]))
                elif g.get("required_monthly_paise", 0) > 0:
                    rm = QLabel(f"Save ~{format_inr(g['required_monthly_paise'], show_paise=False)}/mo")
                    rm.setStyleSheet(f"font-size: 11px; color: {g['color']}; font-weight: 600;")
                    info.addWidget(rm)
                gl.addWidget(ring)
                gl.addLayout(info, 1)
                self.goals_lay.addWidget(gw)
