"""Deep Analytics, Calendar Heatmap, Smart Insights, Health Score & ML Expense Forecast."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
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
    generate_smart_insights,
    get_category_breakdown,
    get_daily_spending_heatmap,
    get_month_bounds,
    get_monthly_cashflow,
    get_top_merchants,
    get_weekday_spending,
    month_label,
)
from app.services.forecast import forecast_next_month_expense
from app.ui.charts import (
    CalendarHeatmapWidget,
    DonutChartWidget,
    GroupedCashFlowBarChart,
    HorizontalBarChartWidget,
    NetWorthLineChart,
    RadialGaugeWidget,
)
from app.ui.widgets import Card, ColorProgressBar, IconBadge, PillBadge


class AnalyticsPage(QScrollArea):
    def __init__(self, repo: FinanceRepository, user_id: int, palette: dict[str, str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.user_id = user_id
        self._p = palette
        self._month_year = date.today().strftime("%Y-%m")
        self._months = 12
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        self.lay = QVBoxLayout(container)
        self.lay.setContentsMargins(24, 20, 24, 28)
        self.lay.setSpacing(16)

        # Header + period switcher
        hdr = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        t = QLabel("Analytics & Insights")
        t.setProperty("role", "pageTitle")
        self.sub = QLabel("")
        self.sub.setProperty("role", "muted")
        self.sub.setStyleSheet("font-size: 12px;")
        title_box.addWidget(t)
        title_box.addWidget(self.sub)

        seg = QFrame()
        seg.setObjectName("CardAlt")
        sl = QHBoxLayout(seg)
        sl.setContentsMargins(3, 3, 3, 3)
        sl.setSpacing(3)
        self._seg_btns: dict[int, QPushButton] = {}
        for m_val, lbl in [(3, "3M"), (6, "6M"), (12, "12M")]:
            b = QPushButton(lbl)
            b.setProperty("seg", "true")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, x=m_val: self._set_range(x))
            sl.addWidget(b)
            self._seg_btns[m_val] = b

        hdr.addLayout(title_box)
        hdr.addStretch()
        hdr.addWidget(seg)
        self.lay.addLayout(hdr)

        # Row 1: Grouped Cash Flow Bar+Net Line + Net Worth Trend
        r1 = QHBoxLayout()
        r1.setSpacing(14)
        bar_card = Card()
        bar_t = QLabel("Income vs Expense & Net Savings")
        bar_t.setProperty("role", "sectionTitle")
        self.bar_chart = GroupedCashFlowBarChart(palette)
        bar_card.main_layout.addWidget(bar_t)
        bar_card.main_layout.addWidget(self.bar_chart, 1)

        nw_card = Card()
        nw_t = QLabel("Cumulative Net Worth Trajectory")
        nw_t.setProperty("role", "sectionTitle")
        self.nw_chart = NetWorthLineChart(palette)
        nw_card.main_layout.addWidget(nw_t)
        nw_card.main_layout.addWidget(self.nw_chart, 1)
        r1.addWidget(bar_card, 6)
        r1.addWidget(nw_card, 4)
        self.lay.addLayout(r1)

        # Row 2: ML Expense Forecast + Financial Health Detailed Breakdown
        r2 = QHBoxLayout()
        r2.setSpacing(14)

        fc_card = Card()
        fh = QHBoxLayout()
        ft = QLabel("ML Expense Forecast")
        ft.setProperty("role", "sectionTitle")
        self.fc_badge = PillBadge("RIDGE + WMA", palette["primary"])
        fh.addWidget(ft)
        fh.addStretch()
        fh.addWidget(self.fc_badge)
        fc_card.main_layout.addLayout(fh)

        self.fc_value = QLabel("₹0")
        self.fc_value.setStyleSheet(f"font-size: 28px; font-weight: 800; color: {palette['primary']};")
        self.fc_range = QLabel("")
        self.fc_range.setProperty("role", "muted")
        self.fc_range.setStyleSheet("font-size: 12px;")
        self.fc_meta = QLabel("")
        self.fc_meta.setWordWrap(True)
        self.fc_meta.setProperty("role", "subtle")
        self.fc_meta.setStyleSheet("font-size: 11px;")
        fc_card.main_layout.addWidget(self.fc_value)
        fc_card.main_layout.addWidget(self.fc_range)
        fc_card.main_layout.addWidget(self.fc_meta)
        fc_cat_lbl = QLabel("Projected Top Categories")
        fc_cat_lbl.setStyleSheet("font-size: 12px; font-weight: 700; margin-top: 6px;")
        fc_card.main_layout.addWidget(fc_cat_lbl)
        self.fc_bars = HorizontalBarChartWidget(palette)
        fc_card.main_layout.addWidget(self.fc_bars)

        hs_card = Card()
        ht = QLabel("Financial Health Score Breakdown")
        ht.setProperty("role", "sectionTitle")
        hs_card.main_layout.addWidget(ht)
        hs_top = QHBoxLayout()
        self.hs_gauge = RadialGaugeWidget(size=126, stroke=12, palette=palette)
        hs_top.addWidget(self.hs_gauge)
        self.hs_pillars = QVBoxLayout()
        self.hs_pillars.setSpacing(8)
        hs_top.addLayout(self.hs_pillars, 1)
        hs_card.main_layout.addLayout(hs_top, 1)

        r2.addWidget(fc_card, 48)
        r2.addWidget(hs_card, 52)
        self.lay.addLayout(r2)

        # Row 3: Calendar Spending Heatmap + Weekday Spending + Income Sources
        r3 = QHBoxLayout()
        r3.setSpacing(14)

        hm_card = Card()
        hm_h = QHBoxLayout()
        self.hm_title = QLabel("Daily Spending Heatmap")
        self.hm_title.setProperty("role", "sectionTitle")
        self.hm_meta = QLabel("")
        self.hm_meta.setProperty("role", "muted")
        self.hm_meta.setStyleSheet("font-size: 11px;")
        hm_h.addWidget(self.hm_title)
        hm_h.addStretch()
        hm_h.addWidget(self.hm_meta)
        self.heatmap = CalendarHeatmapWidget(palette)
        hm_card.main_layout.addLayout(hm_h)
        hm_card.main_layout.addWidget(self.heatmap, 1)

        wd_card = Card()
        wdt = QLabel("Spending by Weekday")
        wdt.setProperty("role", "sectionTitle")
        self.wd_bars = HorizontalBarChartWidget(palette)
        wd_card.main_layout.addWidget(wdt)
        wd_card.main_layout.addWidget(self.wd_bars, 1)

        inc_card = Card()
        it = QLabel("Income Sources")
        it.setProperty("role", "sectionTitle")
        self.inc_donut = DonutChartWidget(palette)
        inc_card.main_layout.addWidget(it)
        inc_card.main_layout.addWidget(self.inc_donut, 1)

        r3.addWidget(hm_card, 36)
        r3.addWidget(wd_card, 32)
        r3.addWidget(inc_card, 32)
        self.lay.addLayout(r3)

        # Row 4: Smart Insights + Top Merchants
        r4 = QHBoxLayout()
        r4.setSpacing(14)

        ins_card = Card()
        inst = QLabel("Smart Automated Insights")
        inst.setProperty("role", "sectionTitle")
        ins_card.main_layout.addWidget(inst)
        self.insights_lay = QVBoxLayout()
        self.insights_lay.setSpacing(8)
        ins_card.main_layout.addLayout(self.insights_lay)
        ins_card.main_layout.addStretch()

        mer_card = Card()
        mt = QLabel("Top Spending Merchants / Payees")
        mt.setProperty("role", "sectionTitle")
        self.mer_bars = HorizontalBarChartWidget(palette)
        mer_card.main_layout.addWidget(mt)
        mer_card.main_layout.addWidget(self.mer_bars, 1)

        r4.addWidget(ins_card, 58)
        r4.addWidget(mer_card, 42)
        self.lay.addLayout(r4)

        self.setWidget(container)
        self._update_seg()

    def _set_range(self, months: int) -> None:
        self._months = months
        self._update_seg()
        self.refresh(self._month_year)

    def _update_seg(self) -> None:
        for k, b in self._seg_btns.items():
            b.setProperty("active", "true" if k == self._months else "false")
            b.style().unpolish(b)
            b.style().polish(b)

    def _clear(self, lay) -> None:
        while lay.count():
            it = lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
            elif it.layout() is not None:
                self._clear(it.layout())
                it.layout().deleteLater()

    def set_theme(self, palette: dict[str, str]) -> None:
        self._p = palette
        for ch in (self.bar_chart, self.nw_chart, self.fc_bars, self.hs_gauge, self.heatmap, self.wd_bars, self.inc_donut, self.mer_bars):
            ch.set_theme(palette)
        self.refresh(self._month_year)

    def refresh(self, month_year: str) -> None:
        self._month_year = month_year
        p = self._p
        self.sub.setText(f"Deep patterns, net worth trend, and ML forecast ending {month_label(month_year)}")

        cf = get_monthly_cashflow(self.repo, self.user_id, month_year, months=self._months)
        self.bar_chart.set_data(cf)
        self.nw_chart.set_data(cf)

        # ML Forecast
        fc = forecast_next_month_expense(self.repo, self.user_id, month_year)
        self.fc_value.setText(format_inr(fc["predicted_paise"], show_paise=False))
        self.fc_value.setStyleSheet(f"font-size: 28px; font-weight: 800; color: {p['primary']};")
        self.fc_range.setText(
            f"Target: {fc['target_label']}  •  Likely range: {format_inr(fc['low_paise'], show_paise=False)} – {format_inr(fc['high_paise'], show_paise=False)}"
        )
        tr_arrow = "▲" if fc["trend_direction"] == "rising" else ("▼" if fc["trend_direction"] == "falling" else "●")
        self.fc_meta.setText(
            f"Confidence: {fc['confidence']}  •  Trend: {tr_arrow} {fc['trend_direction'].title()} ({fc['trend_pct']:+.1f}%)  •  {fc['method']}"
        )
        self.fc_bars.set_data(
            [{"label": c["name"], "value": c["predicted_paise"], "color": c["color"]} for c in fc.get("category_forecasts", [])]
        )

        # Health Score Breakdown
        health = compute_financial_health_score(self.repo, self.user_id, month_year)
        self.hs_gauge.set_value(health["score"], 100, color=health["color"], center_text=str(health["score"]), sub_text=f"GRADE {health['grade']}")
        self._clear(self.hs_pillars)
        for pil in health["pillars"]:
            box = QVBoxLayout()
            box.setSpacing(2)
            row = QHBoxLayout()
            nm = QLabel(pil["name"])
            nm.setStyleSheet("font-size: 12px; font-weight: 700;")
            sc = QLabel(f"{pil['score']} / {pil['max']}")
            sc.setStyleSheet("font-size: 12px; font-weight: 700;")
            row.addWidget(nm)
            row.addStretch()
            row.addWidget(sc)
            pb = ColorProgressBar(6, p)
            pct = pil["score"] * 100.0 / max(1, pil["max"])
            pc = p["success"] if pct >= 75 else (p["warning"] if pct >= 45 else p["danger"])
            pb.set_progress(pct, pc)
            nt = QLabel(pil["note"])
            nt.setProperty("role", "subtle")
            nt.setStyleSheet("font-size: 11px;")
            box.addLayout(row)
            box.addWidget(pb)
            box.addWidget(nt)
            self.hs_pillars.addLayout(box)

        # Heatmap, Weekday, Income Sources, Top Merchants
        s_iso, e_iso, _ = get_month_bounds(month_year)
        hm = get_daily_spending_heatmap(self.repo, self.user_id, month_year)
        self.hm_title.setText(f"Daily Spending Heatmap — {month_label(month_year, short=True)}")
        self.hm_meta.setText(f"Avg {format_inr(hm['avg_day_paise'], show_paise=False)}/day  •  {hm['active_days']} active days")
        self.heatmap.set_data(hm)

        wd = get_weekday_spending(self.repo, self.user_id, s_iso, e_iso)
        wd_max = max((x["amount_paise"] for x in wd), default=0)
        self.wd_bars.set_data(
            [{"label": x["day"], "value": x["amount_paise"], "color": p["danger"] if (wd_max > 0 and x["amount_paise"] == wd_max) else p["primary"]} for x in wd]
        )

        inc_cats = get_category_breakdown(self.repo, self.user_id, s_iso, e_iso, "income")
        self.inc_donut.set_data(inc_cats, "Total Income")

        mers = get_top_merchants(self.repo, self.user_id, s_iso, e_iso, limit=6)
        self.mer_bars.set_data(
            [{"label": m["title"], "value": m["amount_paise"], "color": "#8B5CF6"} for m in mers]
        )

        # Smart Insights
        self._clear(self.insights_lay)
        for ins in generate_smart_insights(self.repo, self.user_id, month_year):
            card = QFrame()
            card.setObjectName("CardAlt")
            cl = QHBoxLayout(card)
            cl.setContentsMargins(12, 10, 12, 10)
            cl.setSpacing(12)
            col_map = {"success": p["success"], "warning": p["warning"], "danger": p["danger"], "info": p["primary"]}
            ic_map = {"success": "check_circle", "warning": "alert_triangle", "danger": "alert_triangle", "info": "sparkles"}
            col = col_map.get(ins["level"], p["primary"])
            cl.addWidget(IconBadge(ic_map.get(ins["level"], "info"), col, size=34, icon_size=16))
            mid = QVBoxLayout()
            mid.setSpacing(1)
            ti = QLabel(ins["title"])
            ti.setStyleSheet("font-size: 13px; font-weight: 700;")
            de = QLabel(ins["detail"])
            de.setWordWrap(True)
            de.setProperty("role", "muted")
            de.setStyleSheet("font-size: 11px;")
            mid.addWidget(ti)
            mid.addWidget(de)
            cl.addLayout(mid, 1)
            cl.addWidget(PillBadge(ins["metric"], col))
            self.insights_lay.addWidget(card)
