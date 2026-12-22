"""Export services: Vector PDF report (Qt QPdfWriter), formatted Excel (.xlsx), and CSV."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from PySide6.QtCore import QMarginsF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen

from app.config import ACCOUNT_TYPE_LABELS, APP_NAME
from app.money import format_inr, paise_to_float
from app.repository import FinanceRepository
from app.services.analytics import (
    compute_financial_health_score,
    generate_smart_insights,
    get_category_breakdown,
    get_dashboard_kpis,
    get_month_bounds,
    month_label,
)


def export_transactions_csv(
    repo: FinanceRepository,
    user_id: int,
    target_path: Path | str,
    *,
    date_from: str | None = None,
    date_to: str | None = None,
    tx_type: str | None = None,
    category_id: int | None = None,
    account_id: int | None = None,
    search: str = "",
) -> int:
    rows, _, _ = repo.query_transactions(
        user_id,
        search=search,
        tx_type=tx_type,
        category_id=category_id,
        account_id=account_id,
        date_from=date_from,
        date_to=date_to,
        limit=None,
    )
    p = Path(target_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    # UTF-8 BOM ensures Microsoft Excel renders ₹ cleanly
    with p.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["Date", "Title", "Type", "Category", "Account", "To Account", "Amount (INR)", "Tags", "Notes"])
        for r in rows:
            writer.writerow(
                [
                    r["tx_date"],
                    r["title"],
                    r["tx_type"].title(),
                    r["category_name"] or ("Transfer" if r["tx_type"] == "transfer" else "Uncategorized"),
                    r["account_name"],
                    r["to_account_name"] or "",
                    f"{paise_to_float(r['amount_paise']):.2f}",
                    r["tags"],
                    r["notes"],
                ]
            )
    return len(rows)


def export_excel_workbook(
    repo: FinanceRepository,
    user_id: int,
    month_year: str,
    target_path: Path | str,
    *,
    date_from: str | None = None,
    date_to: str | None = None,
) -> Path:
    """Export a styled multi-sheet Excel workbook with live SUM/SUMIF formulas."""
    p = Path(target_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    user = repo.get_user(user_id)
    start_iso, end_iso = (date_from, date_to) if (date_from and date_to) else get_month_bounds(month_year)[:2]

    kpis = get_dashboard_kpis(repo, user_id, month_year)
    health = compute_financial_health_score(repo, user_id, month_year)
    cat_exp = get_category_breakdown(repo, user_id, start_iso, end_iso, "expense")
    budgets = repo.get_budgets_with_spent(user_id, month_year)
    goals = repo.list_goals(user_id)
    accounts = repo.list_accounts(user_id, include_archived=True)
    tx_rows, _, _ = repo.query_transactions(
        user_id, date_from=start_iso, date_to=end_iso, limit=None
    )

    wb = Workbook()
    # Styles
    header_fill = PatternFill("solid", fgColor="1E293B")
    accent_fill = PatternFill("solid", fgColor="4F46E5")
    zebra_fill = PatternFill("solid", fgColor="F8FAFC")
    card_fill = PatternFill("solid", fgColor="EEF2FF")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    title_font = Font(name="Calibri", size=16, bold=True, color="0F172A")
    sub_font = Font(name="Calibri", size=10, color="64748B")
    bold_font = Font(name="Calibri", size=11, bold=True, color="0F172A")
    inr_fmt = '₹#,##,##0.00'
    thin = Side(style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    # --- Sheet 1: Summary ---
    ws = wb.active
    ws.title = "Summary"
    ws.views.sheetView[0].showGridLines = False

    ws["B2"] = f"{APP_NAME} Financial Report"
    ws["B2"].font = title_font
    ws["B3"] = f"Account Holder: {user['full_name']} ({user['email']})   |   Period: {start_iso} to {end_iso}"
    ws["B3"].font = sub_font
    ws["B4"] = f"Generated: {datetime.now().strftime('%d %b %Y, %I:%M %p')}"
    ws["B4"].font = sub_font

    kpi_rows = [
        ("Net Worth (All Active Accounts)", paise_to_float(kpis["net_worth_paise"])),
        ("Liquid Cash (Bank/UPI/Cash)", paise_to_float(kpis["liquid_paise"])),
        ("Investments / FD", paise_to_float(kpis["investments_paise"])),
        ("Credit Card Debt", paise_to_float(kpis["debt_paise"])),
        ("Period Total Income", paise_to_float(sum(r["amount_paise"] for r in tx_rows if r["tx_type"] == "income"))),
        ("Period Total Expense", paise_to_float(sum(r["amount_paise"] for r in tx_rows if r["tx_type"] == "expense"))),
        ("Period Net Savings", "=C10-C11"),
        ("Financial Health Score (out of 100)", health["score"]),
    ]
    ws["B6"] = "Key Metric"
    ws["C6"] = "Value"
    for col in ("B", "C"):
        ws[f"{col}6"].fill = accent_fill
        ws[f"{col}6"].font = header_font
        ws[f"{col}6"].alignment = Alignment(horizontal="left" if col == "B" else "right")
    for idx, (label, val) in enumerate(kpi_rows, start=7):
        ws[f"B{idx}"] = label
        ws[f"C{idx}"] = val
        ws[f"B{idx}"].font = bold_font if idx in (7, 12, 13) else Font(name="Calibri", size=11)
        ws[f"C{idx}"].font = bold_font if idx in (7, 12, 13) else Font(name="Calibri", size=11)
        ws[f"B{idx}"].fill = card_fill if idx in (7, 11, 13) else zebra_fill
        ws[f"C{idx}"].fill = card_fill if idx in (7, 11, 13) else zebra_fill
        ws[f"B{idx}"].border = border
        ws[f"C{idx}"].border = border
        if isinstance(val, float) or (isinstance(val, str) and val.startswith("=")):
            ws[f"C{idx}"].number_format = inr_fmt
    # Fix Net Savings formula row numbers accurately:
    # row 7=Net Worth, 8=Liquid, 9=Inv, 10=Debt, 11=Income, 12=Expense, 13=Net Savings, 14=Score
    ws["C13"] = "=C11-C12"
    ws["C13"].number_format = inr_fmt
    ws["C14"].number_format = '0" / 100"'

    # Category breakdown table on Summary sheet
    ws["E6"] = "Expense Category"
    ws["F6"] = "Amount (INR)"
    ws["G6"] = "Share (%)"
    ws["H6"] = "Transactions"
    for col in ("E", "F", "G", "H"):
        ws[f"{col}6"].fill = header_fill
        ws[f"{col}6"].font = header_font
    for i, c in enumerate(cat_exp, start=7):
        ws[f"E{i}"] = c["name"]
        ws[f"F{i}"] = paise_to_float(c["amount_paise"])
        ws[f"F{i}"].number_format = inr_fmt
        ws[f"G{i}"] = c["pct"] / 100.0
        ws[f"G{i}"].number_format = "0.0%"
        ws[f"H{i}"] = c["tx_count"]
        for col in ("E", "F", "G", "H"):
            ws[f"{col}{i}"].border = border
            if i % 2 == 0:
                ws[f"{col}{i}"].fill = zebra_fill
    if cat_exp:
        tot_r = 7 + len(cat_exp)
        ws[f"E{tot_r}"] = "TOTAL"
        ws[f"F{tot_r}"] = f"=SUM(F7:F{tot_r - 1})"
        ws[f"F{tot_r}"].number_format = inr_fmt
        ws[f"G{tot_r}"] = f"=SUM(G7:G{tot_r - 1})"
        ws[f"G{tot_r}"].number_format = "0.0%"
        ws[f"H{tot_r}"] = f"=SUM(H7:H{tot_r - 1})"
        for col in ("E", "F", "G", "H"):
            ws[f"{col}{tot_r}"].font = bold_font
            ws[f"{col}{tot_r}"].fill = card_fill
            ws[f"{col}{tot_r}"].border = border

    ws.column_dimensions["A"].width = 3
    ws.column_dimensions["B"].width = 36
    ws.column_dimensions["C"].width = 20
    ws.column_dimensions["D"].width = 4
    ws.column_dimensions["E"].width = 26
    ws.column_dimensions["F"].width = 18
    ws.column_dimensions["G"].width = 12
    ws.column_dimensions["H"].width = 14

    # --- Sheet 2: Transactions ---
    wt = wb.create_sheet("Transactions")
    wt.freeze_panes = "A2"
    tx_headers = ["Date", "Title", "Type", "Category", "Account", "To Account", "Amount (INR)", "Tags", "Notes"]
    wt.append(tx_headers)
    for col_idx in range(1, len(tx_headers) + 1):
        cell = wt.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
    for r_idx, r in enumerate(tx_rows, start=2):
        wt.append(
            [
                r["tx_date"],
                r["title"],
                r["tx_type"].title(),
                r["category_name"] or ("Transfer" if r["tx_type"] == "transfer" else "Uncategorized"),
                r["account_name"],
                r["to_account_name"] or "",
                paise_to_float(r["amount_paise"]),
                r["tags"],
                r["notes"],
            ]
        )
        amt_cell = wt.cell(row=r_idx, column=7)
        amt_cell.number_format = inr_fmt
        amt_cell.font = Font(
            color="059669" if r["tx_type"] == "income" else ("E11D48" if r["tx_type"] == "expense" else "4F46E5"),
            bold=True,
        )
        if r_idx % 2 == 1:
            for c_i in range(1, 10):
                wt.cell(row=r_idx, column=c_i).fill = zebra_fill
    if tx_rows:
        last_r = len(tx_rows) + 1
        wt.cell(row=last_r + 2, column=6, value="Total Income").font = bold_font
        c_inc = wt.cell(row=last_r + 2, column=7, value=f'=SUMIF(C2:C{last_r},"Income",G2:G{last_r})')
        c_inc.number_format = inr_fmt
        c_inc.font = Font(bold=True, color="059669")
        wt.cell(row=last_r + 3, column=6, value="Total Expense").font = bold_font
        c_exp = wt.cell(row=last_r + 3, column=7, value=f'=SUMIF(C2:C{last_r},"Expense",G2:G{last_r})')
        c_exp.number_format = inr_fmt
        c_exp.font = Font(bold=True, color="E11D48")
        wt.cell(row=last_r + 4, column=6, value="Net Savings").font = bold_font
        c_net = wt.cell(row=last_r + 4, column=7, value=f"=G{last_r + 2}-G{last_r + 3}")
        c_net.number_format = inr_fmt
        c_net.font = bold_font
    _autosize_sheet(wt)

    # --- Sheet 3: Budgets ---
    wb_sheet = wb.create_sheet("Budgets")
    wb_sheet.freeze_panes = "A2"
    wb_sheet.append(["Budget", "Month", "Limit (INR)", "Spent (INR)", "Remaining (INR)", "Used %", "Status"])
    for c_i in range(1, 8):
        cell = wb_sheet.cell(row=1, column=c_i)
        cell.fill = header_fill
        cell.font = header_font
    for r_i, b in enumerate(budgets, start=2):
        wb_sheet.append(
            [
                b["label"],
                b["month_year"],
                paise_to_float(b["limit_paise"]),
                paise_to_float(b["spent_paise"]),
                f"=C{r_i}-D{r_i}",
                f"=IF(C{r_i}>0,D{r_i}/C{r_i},0)",
                b["status"].replace("_", " ").title(),
            ]
        )
        for col_n in (3, 4, 5):
            wb_sheet.cell(row=r_i, column=col_n).number_format = inr_fmt
        wb_sheet.cell(row=r_i, column=6).number_format = "0.0%"
    _autosize_sheet(wb_sheet)

    # --- Sheet 4: Goals ---
    wg = wb.create_sheet("Goals")
    wg.freeze_panes = "A2"
    wg.append(["Goal", "Status", "Target (INR)", "Saved (INR)", "Remaining (INR)", "Progress %", "Deadline"])
    for c_i in range(1, 8):
        cell = wg.cell(row=1, column=c_i)
        cell.fill = header_fill
        cell.font = header_font
    for r_i, g in enumerate(goals, start=2):
        wg.append(
            [
                g["title"],
                g["status"].title(),
                paise_to_float(g["target_paise"]),
                paise_to_float(g["current_paise"]),
                f"=MAX(0,C{r_i}-D{r_i})",
                f"=IF(C{r_i}>0,D{r_i}/C{r_i},0)",
                g["deadline"] or "—",
            ]
        )
        for col_n in (3, 4, 5):
            wg.cell(row=r_i, column=col_n).number_format = inr_fmt
        wg.cell(row=r_i, column=6).number_format = "0.0%"
    _autosize_sheet(wg)

    # --- Sheet 5: Accounts ---
    wa = wb.create_sheet("Accounts")
    wa.freeze_panes = "A2"
    wa.append(["Account", "Type", "Institution", "Last 4", "Opening (INR)", "Current Balance (INR)", "Credit Limit (INR)", "Active"])
    for c_i in range(1, 9):
        cell = wa.cell(row=1, column=c_i)
        cell.fill = header_fill
        cell.font = header_font
    for r_i, a in enumerate(accounts, start=2):
        wa.append(
            [
                a["name"],
                ACCOUNT_TYPE_LABELS.get(a["account_type"], a["account_type"]),
                a["institution"],
                a["last4"],
                paise_to_float(a["opening_balance_paise"]),
                paise_to_float(a["balance_paise"]),
                paise_to_float(a["credit_limit_paise"]),
                "Yes" if a["is_active"] else "Archived",
            ]
        )
        for col_n in (5, 6, 7):
            wa.cell(row=r_i, column=col_n).number_format = inr_fmt
    if accounts:
        tot = len(accounts) + 2
        wa.cell(row=tot, column=5, value="Net Worth").font = bold_font
        nw_cell = wa.cell(row=tot, column=6, value=f'=SUMIF(H2:H{tot - 1},"Yes",F2:F{tot - 1})')
        nw_cell.number_format = inr_fmt
        nw_cell.font = bold_font
    _autosize_sheet(wa)

    wb.save(str(p))
    return p


def _autosize_sheet(ws) -> None:
    for col_idx in range(1, ws.max_column + 1):
        max_len = 10
        letter = get_column_letter(col_idx)
        for row_idx in range(1, min(ws.max_row + 1, 200)):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is not None:
                s = str(val)
                if not s.startswith("="):
                    max_len = max(max_len, len(s))
        ws.column_dimensions[letter].width = min(44, max_len + 4)


def export_pdf_report(
    repo: FinanceRepository,
    user_id: int,
    month_year: str,
    target_path: Path | str,
    *,
    date_from: str | None = None,
    date_to: str | None = None,
) -> Path:
    """Generate a crisp vector A4 PDF financial report using Qt's native QPdfWriter."""
    p = Path(target_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    user = repo.get_user(user_id)
    start_iso, end_iso = (date_from, date_to) if (date_from and date_to) else get_month_bounds(month_year)[:2]

    kpis = get_dashboard_kpis(repo, user_id, month_year)
    health = compute_financial_health_score(repo, user_id, month_year)
    cat_exp = get_category_breakdown(repo, user_id, start_iso, end_iso, "expense")
    budgets = repo.get_budgets_with_spent(user_id, month_year)
    insights = generate_smart_insights(repo, user_id, month_year)
    tx_rows, tx_total, totals = repo.query_transactions(
        user_id, date_from=start_iso, date_to=end_iso, limit=250
    )

    writer = QPdfWriter(str(p))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setResolution(150)
    writer.setPageMargins(QMarginsF(12, 12, 12, 12), QPageLayout.Unit.Millimeter)

    painter = QPainter(writer)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

    page_rect = painter.viewport()
    W = float(page_rect.width())
    H = float(page_rect.height())
    page_num = 1

    def draw_footer() -> None:
        painter.setPen(QColor("#94A3B8"))
        painter.setFont(QFont("Segoe UI", 8))
        painter.drawLine(0, int(H - 28), int(W), int(H - 28))
        painter.drawText(QRectF(0, H - 24, W * 0.7, 20), Qt.AlignmentFlag.AlignLeft, f"{APP_NAME} Confidential Personal Finance Report  •  Generated {datetime.now().strftime('%d %b %Y, %I:%M %p')}")
        painter.drawText(QRectF(W * 0.7, H - 24, W * 0.3, 20), Qt.AlignmentFlag.AlignRight, f"Page {page_num}")

    def new_page(subtitle: str = "") -> float:
        nonlocal page_num
        draw_footer()
        writer.newPage()
        page_num += 1
        painter.fillRect(QRectF(0, 0, W, 38), QColor("#0F172A"))
        painter.setPen(QColor("#FFFFFF"))
        painter.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        painter.drawText(QRectF(16, 0, W * 0.5, 38), Qt.AlignmentFlag.AlignVCenter, f"{APP_NAME}  •  {subtitle}")
        painter.setPen(QColor("#94A3B8"))
        painter.setFont(QFont("Segoe UI", 9))
        painter.drawText(QRectF(W * 0.5, 0, W * 0.5 - 16, 38), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{start_iso} to {end_iso}")
        return 56.0

    # ---- Page 1 Header Banner ----
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#0F172A"))
    painter.drawRoundedRect(QRectF(0, 0, W, 108), 12, 12)
    painter.setBrush(QColor("#6366F1"))
    painter.drawRoundedRect(QRectF(0, 0, 10, 108), 5, 5)

    painter.setPen(QColor("#818CF8"))
    painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
    painter.drawText(QRectF(28, 16, W * 0.6, 20), Qt.AlignmentFlag.AlignLeft, f"{APP_NAME.upper()}  •  FINANCIAL STATEMENT")
    painter.setPen(QColor("#FFFFFF"))
    painter.setFont(QFont("Segoe UI", 22, QFont.Weight.Bold))
    painter.drawText(QRectF(28, 36, W * 0.65, 36), Qt.AlignmentFlag.AlignLeft, month_label(month_year) if not date_from else "Custom Period Report")
    painter.setPen(QColor("#CBD5E1"))
    painter.setFont(QFont("Segoe UI", 10))
    painter.drawText(QRectF(28, 74, W * 0.65, 22), Qt.AlignmentFlag.AlignLeft, f"{user['full_name']}  ({user['email']})")

    # Period badge right side
    painter.setPen(QColor("#E2E8F0"))
    painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
    painter.drawText(QRectF(W * 0.62, 30, W * 0.35, 22), Qt.AlignmentFlag.AlignRight, f"{start_iso}  →  {end_iso}")
    painter.setPen(QColor("#10B981"))
    painter.setFont(QFont("Segoe UI", 18, QFont.Weight.Bold))
    painter.drawText(QRectF(W * 0.62, 54, W * 0.35, 30), Qt.AlignmentFlag.AlignRight, f"Health: {health['score']}/100 ({health['grade']})")

    y = 130.0

    # ---- 4 KPI Boxes ----
    cards = [
        ("TOTAL INCOME", format_inr(totals["income_paise"], show_paise=False), "#10B981", "#ECFDF5"),
        ("TOTAL EXPENSE", format_inr(totals["expense_paise"], show_paise=False), "#F43F5E", "#FFF1F2"),
        ("NET SAVINGS", format_inr(totals["net_paise"], show_paise=False), "#6366F1", "#EEF2FF"),
        ("CURRENT NET WORTH", format_inr(kpis["net_worth_paise"], show_paise=False), "#0F172A", "#F1F5F9"),
    ]
    gap = 14.0
    cw = (W - gap * 3) / 4.0
    for idx, (label, val, accent, bg) in enumerate(cards):
        cx = idx * (cw + gap)
        painter.setPen(QPen(QColor("#E2E8F0"), 1))
        painter.setBrush(QColor(bg))
        painter.drawRoundedRect(QRectF(cx, y, cw, 76), 9, 9)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(accent))
        painter.drawRoundedRect(QRectF(cx + 12, y + 12, 26, 4), 2, 2)
        painter.setPen(QColor("#64748B"))
        f_lbl = QFont("Segoe UI", 8, QFont.Weight.Bold)
        f_lbl.setPointSizeF(7.5)
        painter.setFont(f_lbl)
        painter.drawText(QRectF(cx + 12, y + 22, cw - 24, 16), Qt.AlignmentFlag.AlignLeft, label)
        painter.setPen(QColor(accent))
        painter.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        painter.drawText(QRectF(cx + 12, y + 40, cw - 24, 28), Qt.AlignmentFlag.AlignLeft, val)

    y += 102.0

    # ---- Expense Category Breakdown ----
    painter.setPen(QColor("#0F172A"))
    painter.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
    painter.drawText(QRectF(0, y, W, 24), Qt.AlignmentFlag.AlignLeft, "Expense Breakdown by Category")
    y += 30.0
    if not cat_exp:
        painter.setPen(QColor("#64748B"))
        painter.setFont(QFont("Segoe UI", 10))
        painter.drawText(QRectF(0, y, W, 22), Qt.AlignmentFlag.AlignLeft, "No expense transactions recorded for this period.")
        y += 30.0
    else:
        max_amt = max(c["amount_paise"] for c in cat_exp)
        for c in cat_exp[:10]:
            painter.setPen(QColor("#1E293B"))
            f_cat = QFont("Segoe UI", 9, QFont.Weight.DemiBold)
            f_cat.setPointSizeF(9.5)
            painter.setFont(f_cat)
            painter.drawText(QRectF(0, y, W * 0.30, 22), Qt.AlignmentFlag.AlignVCenter, c["name"])
            bar_x = W * 0.31
            bar_max_w = W * 0.42
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#E2E8F0"))
            painter.drawRoundedRect(QRectF(bar_x, y + 5, bar_max_w, 11), 5, 5)
            fill_w = max(4.0, bar_max_w * (c["amount_paise"] / max(1, max_amt)))
            painter.setBrush(QColor(c["color"]))
            painter.drawRoundedRect(QRectF(bar_x, y + 5, fill_w, 11), 5, 5)
            painter.setPen(QColor("#0F172A"))
            f_val = QFont("Segoe UI", 9, QFont.Weight.Bold)
            f_val.setPointSizeF(9.5)
            painter.setFont(f_val)
            painter.drawText(QRectF(W * 0.74, y, W * 0.16, 22), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, format_inr(c["amount_paise"], show_paise=False))
            painter.setPen(QColor("#64748B"))
            painter.setFont(QFont("Segoe UI", 9))
            painter.drawText(QRectF(W * 0.90, y, W * 0.10, 22), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{c['pct']:.1f}%")
            y += 26.0
    y += 18.0

    # ---- Budget Performance Table ----
    if budgets:
        if y + 120 > H - 60:
            y = new_page("Budget Performance")
        painter.setPen(QColor("#0F172A"))
        painter.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        painter.drawText(QRectF(0, y, W, 24), Qt.AlignmentFlag.AlignLeft, f"Budget Performance ({month_label(month_year, short=True)})")
        y += 30.0
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#F1F5F9"))
        painter.drawRoundedRect(QRectF(0, y, W, 24), 4, 4)
        painter.setPen(QColor("#475569"))
        f_th = QFont("Segoe UI", 8, QFont.Weight.Bold)
        f_th.setPointSizeF(8.5)
        painter.setFont(f_th)
        cols = [(8, 0.36, "Category", Qt.AlignmentFlag.AlignLeft), (0.37, 0.16, "Limit", Qt.AlignmentFlag.AlignRight), (0.54, 0.16, "Spent", Qt.AlignmentFlag.AlignRight), (0.71, 0.16, "Remaining", Qt.AlignmentFlag.AlignRight), (0.88, 0.11, "Status", Qt.AlignmentFlag.AlignRight)]
        for x_off, w_f, txt, al in cols:
            x = x_off if isinstance(x_off, int) else W * x_off
            painter.drawText(QRectF(x, y, W * w_f, 24), al | Qt.AlignmentFlag.AlignVCenter, txt)
        y += 26.0
        for idx, b in enumerate(budgets[:10]):
            if y + 24 > H - 55:
                y = new_page("Budget Performance")
            if idx % 2 == 1:
                painter.fillRect(QRectF(0, y, W, 23), QColor("#F8FAFC"))
            painter.setPen(QColor("#1E293B"))
            painter.setFont(QFont("Segoe UI", 9))
            painter.drawText(QRectF(8, y, W * 0.36, 23), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, b["label"])
            painter.drawText(QRectF(W * 0.37, y, W * 0.16, 23), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, format_inr(b["limit_paise"], show_paise=False))
            painter.drawText(QRectF(W * 0.54, y, W * 0.16, 23), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, format_inr(b["spent_paise"], show_paise=False))
            rem_color = "#10B981" if b["remaining_paise"] >= 0 else "#F43F5E"
            painter.setPen(QColor(rem_color))
            painter.drawText(QRectF(W * 0.71, y, W * 0.16, 23), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, format_inr(b["remaining_paise"], show_paise=False))
            st_lbl = "Exceeded" if b["status"] == "exceeded" else ("Warning" if b["status"] == "warning" else "On Track")
            st_col = "#F43F5E" if b["status"] == "exceeded" else ("#D97706" if b["status"] == "warning" else "#10B981")
            painter.setPen(QColor(st_col))
            f_st = QFont("Segoe UI", 8, QFont.Weight.Bold)
            f_st.setPointSizeF(8.5)
            painter.setFont(f_st)
            painter.drawText(QRectF(W * 0.88, y, W * 0.11, 23), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, st_lbl)
            y += 23.0
        y += 18.0

    # ---- Smart Insights Box ----
    if insights:
        if y + 110 > H - 55:
            y = new_page("Key Financial Insights")
        painter.setPen(QColor("#0F172A"))
        painter.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        painter.drawText(QRectF(0, y, W, 24), Qt.AlignmentFlag.AlignLeft, "Smart Financial Insights")
        y += 28.0
        for ins in insights[:5]:
            if y + 36 > H - 50:
                y = new_page("Key Financial Insights")
            accent = {"success": "#10B981", "warning": "#F59E0B", "danger": "#F43F5E"}.get(ins["level"], "#6366F1")
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#F8FAFC"))
            painter.drawRoundedRect(QRectF(0, y, W, 36), 6, 6)
            painter.setBrush(QColor(accent))
            painter.drawRoundedRect(QRectF(0, y, 5, 36), 2, 2)
            painter.setPen(QColor("#0F172A"))
            painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
            painter.drawText(QRectF(14, y + 3, W * 0.78, 16), Qt.AlignmentFlag.AlignLeft, ins["title"])
            painter.setPen(QColor("#475569"))
            painter.setFont(QFont("Segoe UI", 8))
            painter.drawText(QRectF(14, y + 18, W * 0.80, 15), Qt.AlignmentFlag.AlignLeft, ins["detail"])
            painter.setPen(QColor(accent))
            painter.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
            painter.drawText(QRectF(W * 0.83, y, W * 0.15, 36), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, ins["metric"])
            y += 42.0

    # ---- Transaction Ledger (New Page) ----
    y = new_page(f"Transaction Ledger ({tx_total} total)")

    def draw_tx_header(cy: float) -> float:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#1E293B"))
        painter.drawRoundedRect(QRectF(0, cy, W, 24), 4, 4)
        painter.setPen(QColor("#FFFFFF"))
        painter.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        painter.drawText(QRectF(8, cy, W * 0.13, 24), Qt.AlignmentFlag.AlignVCenter, "Date")
        painter.drawText(QRectF(W * 0.14, cy, W * 0.30, 24), Qt.AlignmentFlag.AlignVCenter, "Description")
        painter.drawText(QRectF(W * 0.45, cy, W * 0.18, 24), Qt.AlignmentFlag.AlignVCenter, "Category")
        painter.drawText(QRectF(W * 0.64, cy, W * 0.17, 24), Qt.AlignmentFlag.AlignVCenter, "Account")
        painter.drawText(QRectF(W * 0.82, cy, W * 0.17, 24), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, "Amount")
        return cy + 26.0

    y = draw_tx_header(y)
    for idx, r in enumerate(tx_rows):
        if y + 21 > H - 45:
            y = new_page("Transaction Ledger (cont.)")
            y = draw_tx_header(y)
        if idx % 2 == 1:
            painter.fillRect(QRectF(0, y, W, 20), QColor("#F8FAFC"))
        painter.setPen(QColor("#475569"))
        painter.setFont(QFont("Segoe UI", 8))
        painter.drawText(QRectF(8, y, W * 0.13, 20), Qt.AlignmentFlag.AlignVCenter, r["tx_date"])
        painter.setPen(QColor("#0F172A"))
        title_txt = r["title"] if len(r["title"]) <= 34 else r["title"][:32] + "…"
        painter.drawText(QRectF(W * 0.14, y, W * 0.30, 20), Qt.AlignmentFlag.AlignVCenter, title_txt)
        cat_txt = r["category_name"] or ("Transfer" if r["tx_type"] == "transfer" else "—")
        painter.setPen(QColor("#475569"))
        painter.drawText(QRectF(W * 0.45, y, W * 0.18, 20), Qt.AlignmentFlag.AlignVCenter, cat_txt[:20])
        acc_txt = f"{r['account_name']} → {r['to_account_name']}" if r["tx_type"] == "transfer" and r["to_account_name"] else r["account_name"]
        painter.drawText(QRectF(W * 0.64, y, W * 0.17, 20), Qt.AlignmentFlag.AlignVCenter, acc_txt[:20])
        if r["tx_type"] == "income":
            a_col, prefix = "#059669", "+"
        elif r["tx_type"] == "expense":
            a_col, prefix = "#E11D48", "-"
        else:
            a_col, prefix = "#4F46E5", "↔ "
        painter.setPen(QColor(a_col))
        painter.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        painter.drawText(QRectF(W * 0.82, y, W * 0.17, 20), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{prefix}{format_inr(r['amount_paise'], show_paise=False)}")
        y += 20.0

    if tx_total > len(tx_rows):
        painter.setPen(QColor("#64748B"))
        f_it = QFont("Segoe UI", 8)
        f_it.setItalic(True)
        painter.setFont(f_it)
        painter.drawText(QRectF(0, y + 6, W, 20), Qt.AlignmentFlag.AlignCenter, f"Showing latest {len(tx_rows)} of {tx_total} transactions. Export Excel/CSV for the complete ledger.")

    draw_footer()
    painter.end()
    return p
