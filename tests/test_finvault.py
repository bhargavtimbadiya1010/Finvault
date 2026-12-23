"""Comprehensive accuracy, ledger integrity, security, analytics & export tests for FinVault."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import openpyxl
from PySide6.QtWidgets import QApplication

from app.auth import evaluate_password_strength, hash_password, verify_password
from app.database import Database
from app.money import (
    MoneyParseError,
    format_inr,
    format_inr_compact,
    parse_amount_to_paise,
    safe_pct,
)
from app.repository import FinanceRepository, RepositoryError, advance_due_date
from app.seed import ensure_demo_user
from app.services.analytics import (
    compute_financial_health_score,
    generate_smart_insights,
    get_category_breakdown,
    get_daily_spending_heatmap,
    get_dashboard_kpis,
    get_monthly_cashflow,
    get_weekday_spending,
)
from app.services.csv_import import (
    auto_detect_mapping,
    commit_csv_import,
    parse_flexible_date,
    preview_csv_import,
    read_csv_file,
)
from app.services.exports import (
    export_excel_workbook,
    export_pdf_report,
    export_transactions_csv,
)
from app.services.forecast import forecast_next_month_expense


class TestMoneyAndFormatting(unittest.TestCase):
    def test_exact_paise_parsing(self) -> None:
        self.assertEqual(parse_amount_to_paise("₹1,25,000.50"), 12_500_050)
        self.assertEqual(parse_amount_to_paise("Rs. 450"), 45_000)
        self.assertEqual(parse_amount_to_paise("0.1"), 10)
        self.assertEqual(parse_amount_to_paise("0.2"), 20)
        # No floating-point drift!
        self.assertEqual(parse_amount_to_paise("0.1") + parse_amount_to_paise("0.2"), 30)
        self.assertEqual(parse_amount_to_paise("(1,250.75)", allow_negative=True), -125_075)
        self.assertEqual(parse_amount_to_paise("100.005", allow_round=True), 10_001)  # ROUND_HALF_UP!
        with self.assertRaises(MoneyParseError):
            parse_amount_to_paise("100.123")
        with self.assertRaises(MoneyParseError):
            parse_amount_to_paise("-50")
        with self.assertRaises(MoneyParseError):
            parse_amount_to_paise("0")
        with self.assertRaises(MoneyParseError):
            parse_amount_to_paise("abc")

    def test_indian_formatting(self) -> None:
        self.assertEqual(format_inr(0), "₹0.00")
        self.assertEqual(format_inr(99900), "₹999.00")
        self.assertEqual(format_inr(100000), "₹1,000.00")
        self.assertEqual(format_inr(12500050), "₹1,25,000.50")
        self.assertEqual(format_inr(12345678900, show_paise=False), "₹12,34,56,789")
        self.assertEqual(format_inr(-450025), "-₹4,500.25")
        self.assertEqual(format_inr(450000, show_paise=False, show_sign=True), "+₹4,500")
        self.assertEqual(format_inr_compact(85000), "₹850")
        self.assertEqual(format_inr_compact(1250000), "₹12.5K")
        self.assertEqual(format_inr_compact(12500000), "₹1.25L")
        self.assertEqual(format_inr_compact(2400000000), "₹2.4Cr")
        self.assertEqual(safe_pct(10, 0), 0.0)


class TestDatabaseLedgerAndFeatures(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test.db"
        self.db = Database(self.db_path)
        self.repo = FinanceRepository(self.db)

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_auth_and_user_isolation(self) -> None:
        h, s = hash_password("Secret123")
        self.assertTrue(verify_password("Secret123", h, s))
        self.assertFalse(verify_password("WrongPass", h, s))
        self.assertEqual(evaluate_password_strength("Abcd1234!")[0], 4)

        u1 = self.repo.register_user("Alice Shah", "alice@test.in", "Pass1234")
        u2 = self.repo.register_user("Bob Mehta", "bob@test.in", "Pass5678")
        with self.assertRaises(RepositoryError):
            self.repo.register_user("Dup", "ALICE@test.in", "Pass9999")

        auth = self.repo.authenticate_user("alice@test.in", "Pass1234")
        self.assertEqual(auth["id"], u1["id"])
        self.assertNotIn("password_hash", auth)
        with self.assertRaises(RepositoryError):
            self.repo.authenticate_user("alice@test.in", "bad")

        a1 = self.repo.list_accounts(u1["id"])[0]["id"]
        c1 = self.repo.list_categories(u1["id"], "income")[0]["id"]
        self.repo.create_transaction(u1["id"], a1, "income", 50_000_00, "Salary", "2026-12-01", category_id=c1)
        # User 2 must see zero transactions from User 1
        rows, cnt, _ = self.repo.query_transactions(u2["id"])
        self.assertEqual(cnt, 0)
        self.assertEqual(rows, [])

        # Change password
        self.repo.change_password(u1["id"], "Pass1234", "NewPass99")
        with self.assertRaises(RepositoryError):
            self.repo.authenticate_user("alice@test.in", "Pass1234")
        self.assertEqual(self.repo.authenticate_user("alice@test.in", "NewPass99")["id"], u1["id"])

    def test_double_entry_ledger_math(self) -> None:
        u = self.repo.register_user("Ledger Test", "ledger@test.in", "Test1234", seed_default_accounts=False)
        uid = u["id"]
        bank = self.repo.create_account(uid, "HDFC", "bank", opening_balance_paise=1_00_000_00)
        cc = self.repo.create_account(uid, "ICICI CC", "credit_card", opening_balance_paise=-10_000_00, credit_limit_paise=1_00_000_00)
        inc_c = self.repo.list_categories(uid, "income")[0]["id"]
        exp_c = self.repo.list_categories(uid, "expense")[0]["id"]

        tx1 = self.repo.create_transaction(uid, bank, "income", 50_000_00, "Salary", "2026-12-01", category_id=inc_c)
        tx2 = self.repo.create_transaction(uid, cc, "expense", 5_000_00, "Shopping", "2026-12-05", category_id=exp_c)
        # Credit card payment = transfer from bank to cc (must NOT inflate income/expense!)
        tx3 = self.repo.create_transaction(uid, bank, "transfer", 12_000_00, "CC Bill", "2026-12-10", to_account_id=cc)

        self.assertEqual(self.repo.get_account(uid, bank)["balance_paise"], 1_38_000_00)
        self.assertEqual(self.repo.get_account(uid, cc)["balance_paise"], -3_000_00)

        # Totals exclude transfers!
        _, cnt, totals = self.repo.query_transactions(uid)
        self.assertEqual(cnt, 3)
        self.assertEqual(totals["income_paise"], 50_000_00)
        self.assertEqual(totals["expense_paise"], 5_000_00)
        self.assertEqual(totals["transfer_paise"], 12_000_00)
        self.assertEqual(totals["net_paise"], 45_000_00)

        # Edit tx2: change account from CC to bank, increase amount to ₹7,500
        self.repo.update_transaction(uid, tx2, bank, "expense", 7_500_00, "Shopping Edited", "2026-12-05", category_id=exp_c)
        self.assertEqual(self.repo.get_account(uid, cc)["balance_paise"], 2_000_00)
        self.assertEqual(self.repo.get_account(uid, bank)["balance_paise"], 1_30_500_00)

        # Delete transfer tx3 -> reverses both accounts!
        self.repo.delete_transaction(uid, tx3)
        self.assertEqual(self.repo.get_account(uid, bank)["balance_paise"], 1_42_500_00)
        self.assertEqual(self.repo.get_account(uid, cc)["balance_paise"], -10_000_00)

        # Reconcile bank to ₹1,45,000.00 -> adds +₹2,500.00 adjustment
        self.repo.reconcile_account_balance(uid, bank, 1_45_000_00)
        self.assertEqual(self.repo.get_account(uid, bank)["balance_paise"], 1_45_000_00)

        # Full ledger audit must show zero discrepancy!
        audit = self.repo.audit_ledger_integrity(uid)
        self.assertTrue(audit["ok"], f"Audit failed: {audit}")
        self.assertEqual(audit["mismatches"], [])

    def test_recurring_bill_month_end_and_payment(self) -> None:
        # Jan 31 -> Feb 28 (non-leap) -> Mar 31 (no permanent drift!)
        d1 = date(2026, 1, 31)
        d2 = advance_due_date(d1, "monthly", 31)
        self.assertEqual(d2, date(2026, 2, 28))
        d3 = advance_due_date(d2, "monthly", 31)
        self.assertEqual(d3, date(2026, 3, 31))
        # Leap year check
        self.assertEqual(advance_due_date(date(2024, 1, 31), "monthly", 31), date(2024, 2, 29))

        u = self.repo.register_user("Bill User", "bill@test.in", "Test1234")
        acc = self.repo.list_accounts(u["id"])[0]["id"]
        cat = self.repo.list_categories(u["id"], "expense")[0]["id"]
        bid = self.repo.create_bill(u["id"], "Rent", 20_000_00, "monthly", "2026-01-31", category_id=cat, account_id=acc)
        tx_id, nxt = self.repo.mark_bill_paid(u["id"], bid, paid_date="2026-01-31")
        self.assertGreater(tx_id, 0)
        self.assertEqual(nxt, "2026-02-28")
        self.assertEqual(self.repo.get_account(u["id"], acc)["balance_paise"], -20_000_00)
        self.assertTrue(self.repo.audit_ledger_integrity(u["id"])["ok"])

    def test_budgets_goals_alerts(self) -> None:
        u = self.repo.register_user("Goal User", "goal@test.in", "Test1234")
        uid = u["id"]
        acc = self.repo.list_accounts(uid)[0]["id"]
        food = next(c["id"] for c in self.repo.list_categories(uid, "expense") if c["name"] == "Food & Dining")

        # Unique overall budget (NULL category) enforcement!
        self.repo.upsert_budget(uid, None, "2026-12", 10_000_00)
        self.repo.upsert_budget(uid, None, "2026-12", 12_000_00)
        self.repo.upsert_budget(uid, food, "2026-12", 5_000_00)
        self.repo.create_transaction(uid, acc, "expense", 6_000_00, "Dinner Party", "2026-12-10", category_id=food)

        budgets = self.repo.get_budgets_with_spent(uid, "2026-12", today=date(2026, 12, 15))
        self.assertEqual(len(budgets), 2)
        food_b = next(b for b in budgets if b["category_id"] == food)
        self.assertEqual(food_b["status"], "exceeded")
        self.assertEqual(food_b["pct"], 120.0)

        # Idempotent alerts (refresh twice must not duplicate!)
        self.repo.refresh_alerts(uid, month_year="2026-12", today=date(2026, 12, 15))
        cnt1 = self.repo.unread_alert_count(uid)
        self.repo.refresh_alerts(uid, month_year="2026-12", today=date(2026, 12, 15))
        cnt2 = self.repo.unread_alert_count(uid)
        self.assertEqual(cnt1, cnt2)
        self.assertGreaterEqual(cnt1, 1)

        # Deleting a budget must also remove its stale alerts
        self.repo.delete_budget(uid, food_b["id"])
        self.assertEqual(
            [a for a in self.repo.list_alerts(uid) if f"_{food_b['id']}_" in a["dedupe_key"]],
            [],
        )

        # Goals: initial current_paise must create matching goal_contributions row
        gid = self.repo.create_goal(uid, "Laptop", 10_000_00, current_paise=4_000_00)
        res = self.repo.contribute_to_goal(uid, gid, 6_000_00)
        self.assertTrue(res["just_completed"])
        self.assertEqual(res["status"], "completed")
        contribs = self.repo.list_goal_contributions(uid, gid)
        contrib_sum = sum(
            c["amount_paise"] if c["entry_type"] == "deposit" else -c["amount_paise"]
            for c in contribs
        )
        self.assertEqual(contrib_sum, 10_000_00)
        with self.assertRaises(RepositoryError):
            self.repo.withdraw_from_goal(uid, gid, 20_000_00)

    def test_csv_import_and_duplicate_guard(self) -> None:
        self.assertEqual(parse_flexible_date("14/12/2026"), "2026-12-14")
        self.assertEqual(parse_flexible_date("05-Nov-2026"), "2026-11-05")

        u = self.repo.register_user("CSV User", "csv@test.in", "Test1234")
        acc = self.repo.list_accounts(u["id"])[0]["id"]
        csv_path = Path(self.tmpdir.name) / "stmt.csv"
        csv_path.write_text(
            "Date,Narration,Debit,Credit\n"
            "01/12/2026,Monthly Salary,,90000\n"
            "04/12/2026,Swiggy Order,650.50,\n"
            "06/12/2026,Bad Row,not_a_number,\n",
            encoding="utf-8",
        )
        headers, rows = read_csv_file(csv_path)
        mapping = auto_detect_mapping(headers)
        preview = preview_csv_import(self.repo, u["id"], rows, mapping)
        self.assertEqual([r["status"] for r in preview], ["valid", "valid", "error"])
        res1 = commit_csv_import(self.repo, u["id"], acc, preview)
        self.assertEqual(res1, {"imported": 2, "skipped": 0, "errors": 1})

        # Re-importing same CSV must skip both duplicates!
        preview2 = preview_csv_import(self.repo, u["id"], rows, mapping)
        self.assertEqual([r["status"] for r in preview2], ["duplicate", "duplicate", "error"])
        res2 = commit_csv_import(self.repo, u["id"], acc, preview2)
        self.assertEqual(res2, {"imported": 0, "skipped": 2, "errors": 1})
        self.assertEqual(self.repo.get_account(u["id"], acc)["balance_paise"], 89_349_50)

    def test_empty_user_edge_cases(self) -> None:
        u = self.repo.register_user("Empty User", "empty@test.in", "Test1234")
        ym = "2026-12"
        kpis = get_dashboard_kpis(self.repo, u["id"], ym)
        self.assertEqual(kpis["net_worth_paise"], 0)
        hs = compute_financial_health_score(self.repo, u["id"], ym)
        self.assertTrue(0 <= hs["score"] <= 100)
        fc = forecast_next_month_expense(self.repo, u["id"], ym)
        self.assertFalse(fc["ready"])
        ins = generate_smart_insights(self.repo, u["id"], ym)
        self.assertGreaterEqual(len(ins), 1)

    def test_demo_seed_analytics_exports_and_backup(self) -> None:
        demo = ensure_demo_user(self.repo, reference_date=date(2026, 12, 21))
        uid = demo["id"]
        ym = "2026-12"

        # 1. Exact double-entry ledger integrity across 12 months of seeded data!
        audit = self.repo.audit_ledger_integrity(uid)
        self.assertTrue(audit["ok"], f"Demo ledger drift: {audit}")
        self.assertGreater(audit["transactions_checked"], 150)

        # 2. Cashflow Net Worth reconstruction consistency
        cf = get_monthly_cashflow(self.repo, uid, ym, months=12)
        self.assertEqual(len(cf), 12)
        kpis = get_dashboard_kpis(self.repo, uid, ym)
        self.assertEqual(cf[-1]["net_worth_paise"], kpis["net_worth_paise"])
        for i in range(1, len(cf)):
            self.assertEqual(cf[i]["net_worth_paise"] - cf[i - 1]["net_worth_paise"], cf[i]["net_paise"])

        # 3. Breakdown, Heatmap, Weekday, Health, Insights, Forecast
        cats = get_category_breakdown(self.repo, uid, "2026-12-01", "2026-12-31", "expense")
        self.assertGreater(len(cats), 3)
        self.assertEqual(sum(c["amount_paise"] for c in cats), kpis["expense_paise"])

        hm = get_daily_spending_heatmap(self.repo, uid, ym)
        self.assertEqual(hm["total_paise"], kpis["expense_paise"])

        wd = get_weekday_spending(self.repo, uid, "2026-12-01", "2026-12-31")
        self.assertEqual(sum(x["amount_paise"] for x in wd), kpis["expense_paise"])

        hs = compute_financial_health_score(self.repo, uid, ym, today=date(2026, 12, 21))
        self.assertTrue(0 <= hs["score"] <= 100)
        self.assertEqual(sum(p["score"] for p in hs["pillars"]), hs["score"])

        fc = forecast_next_month_expense(self.repo, uid, ym)
        self.assertTrue(fc["ready"])
        self.assertGreater(fc["predicted_paise"], 0)
        self.assertLessEqual(fc["low_paise"], fc["predicted_paise"])
        self.assertGreaterEqual(fc["high_paise"], fc["predicted_paise"])

        # 4. Exports: CSV, Excel, PDF
        csv_p = Path(self.tmpdir.name) / "out.csv"
        xlsx_p = Path(self.tmpdir.name) / "out.xlsx"
        pdf_p = Path(self.tmpdir.name) / "out.pdf"
        cnt = export_transactions_csv(self.repo, uid, csv_p, date_from="2026-12-01", date_to="2026-12-31")
        self.assertGreater(cnt, 5)
        export_excel_workbook(self.repo, uid, ym, xlsx_p)
        wb = openpyxl.load_workbook(xlsx_p)
        self.assertEqual(wb.sheetnames, ["Summary", "Transactions", "Budgets", "Goals", "Accounts"])
        self.assertEqual(wb["Summary"]["C13"].value, "=C11-C12")

        export_pdf_report(self.repo, uid, ym, pdf_p)
        self.assertTrue(pdf_p.exists() and pdf_p.stat().st_size > 10_000)

        # 5. DB Backup & Restore roundtrip
        backup_p = Path(self.tmpdir.name) / "backup.db"
        self.db.backup_to(backup_p)
        ok, _ = self.db.integrity_check()
        self.assertTrue(ok)
        self.db.restore_from(backup_p)
        self.assertTrue(self.repo.audit_ledger_integrity(uid)["ok"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
