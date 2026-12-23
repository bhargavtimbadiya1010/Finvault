<div align="center">

<img src="assets/finvault_logo.svg" alt="FinVault Logo" width="96" height="96" />

# FinVault

**Offline-first, fintech-grade Personal Finance & Wealth Dashboard built with pure Python, PySide6 (Qt 6), and SQLite.**

Track accounts, master budgets, automate recurring bills, forecast spending with Machine Learning, and export audit-ready INR (₹) reports — with **exact integer-paise double-entry precision** and zero web bloat.

<p>
  <img src="https://img.shields.io/badge/Python-3.13+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.13+" />
  <img src="https://img.shields.io/badge/GUI-PySide6%20%2F%20Qt%206-41CD52?style=for-the-badge&logo=qt&logoColor=white" alt="PySide6 Qt 6" />
  <img src="https://img.shields.io/badge/Database-SQLite%203-003B57?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite 3" />
  <img src="https://img.shields.io/badge/ML-scikit--learn-F7931E?style=for-the-badge&logo=scikitlearn&logoColor=white" alt="scikit-learn" />
  <img src="https://img.shields.io/badge/Tests-9%2F9%20Passing-10B981?style=for-the-badge" alt="Tests Passing" />
  <img src="https://img.shields.io/badge/License-MIT-6366F1?style=for-the-badge" alt="MIT License" />
</p>

<p>
  <a href="#-screenshots">Screenshots</a> •
  <a href="#-features">Features</a> •
  <a href="#-architecture">Architecture</a> •
  <a href="#-quick-start">Quick Start</a> •
  <a href="#-tests--accuracy">Tests</a> •
  <a href="#-keyboard-shortcuts">Shortcuts</a>
</p>

</div>

---

## ✨ Why FinVault?

Most personal finance projects either rely on basic spreadsheets, floating-point math that silently drifts by paise, or heavy web stacks. **FinVault** is engineered as a fast, private, native desktop application:

- **100% Exact INR Accounting** — Every monetary value is stored as **integer paise** (`₹1 = 100 paise`) and parsed with `decimal.Decimal` (`ROUND_HALF_UP`). Transfers move money between accounts without inflating Income or Expenses.
- **Native Fintech UI (Zero HTML/CSS/JS)** — Hand-crafted Dark & Light QSS design system, inline vector SVG icons, animated launch splash screen, and custom interactive `QPainter` charts with hover tooltips.
- **Private & Offline-First** — Your data never leaves your device. Passwords use Python's memory-hard `hashlib.scrypt` with random per-user salts and constant-time verification (`hmac.compare_digest`).
- **Audit-Ready Reports & ML Insights** — Native vector A4 PDF statements, multi-sheet Excel `.xlsx` workbooks with live `SUM`/`SUMIF` formulas, bank statement CSV import with duplicate protection, and `scikit-learn` expense forecasting.

---

## 📸 Screenshots

### Launch & Authentication
<table>
  <tr>
    <td align="center" width="44%">
      <img src="assets/splash.png" alt="FinVault Animated Splash Screen" width="100%" /><br/>
      <sub><b>Animated Splash Screen</b> — 60fps orbital ring, aurora glow & live init status</sub>
    </td>
    <td align="center" width="56%">
      <img src="assets/login.png" alt="FinVault Login Screen" width="100%" /><br/>
      <sub><b>Split-Screen Sign In & Register</b> — password strength meter & 1-click Demo</sub>
    </td>
  </tr>
</table>

### Bento Dashboard — Dark & Light Mode
<table>
  <tr>
    <td align="center" width="50%">
      <img src="assets/dashboard_dark.png" alt="FinVault Dashboard Dark Mode" width="100%" /><br/>
      <sub><b>Dark Mode</b> — KPI sparklines, Cash Flow area chart, Donut, Health Score & Bills</sub>
    </td>
    <td align="center" width="50%">
      <img src="assets/dashboard_light.png" alt="FinVault Dashboard Light Mode" width="100%" /><br/>
      <sub><b>Light Mode</b> — instant live theme switch persisted per user</sub>
    </td>
  </tr>
</table>

### Analytics, ML Forecast & Insights
<table>
  <tr>
    <td align="center" width="50%">
      <img src="assets/analytics_dark.png" alt="FinVault Analytics & ML Forecast" width="100%" /><br/>
      <sub><b>Cash Flow, Net Worth & Ridge Regression Forecast</b></sub>
    </td>
    <td align="center" width="50%">
      <img src="assets/analytics_insights.png" alt="FinVault Calendar Heatmap & Smart Insights" width="100%" /><br/>
      <sub><b>Daily Spending Heatmap, Weekday Breakdown & Smart Insights</b></sub>
    </td>
  </tr>
</table>

### Transactions Ledger
<p align="center">
  <img src="assets/transactions.png" alt="FinVault Transactions Ledger" width="96%" />
</p>

---

## 🚀 Features

| Module | Highlights |
|---|---|
| **Authentication & Security** | Sign In, Register (live password strength meter), Change Password, remembered email (never password), strict per-user SQL isolation (`WHERE user_id = ?`), `hashlib.scrypt` + `hmac.compare_digest`. |
| **Executive Dashboard** | Net Worth, Income, Expense & Savings Rate KPI cards (sparklines, MoM deltas, exact-paise hover tooltips), smooth Bezier Cash Flow chart (`6M`/`12M`), interactive Expense Donut (click slice → filter ledger!), Health Score ring, Budget Watch, Upcoming Bills (`Pay` 1-click), Recent Transactions & Goals snapshot. |
| **Transactions Ledger** | Full CRUD for **Income**, **Expense**, and **Transfers**; dynamic placeholders, smart default categories, live formatted INR preview, gentle non-blocking low-balance warning, multi-filter toolbar, column sorting, pagination, and **Undo Delete** toast. |
| **Bank Statement CSV Import** | 3-step wizard with auto column detection (`Date`, `Narration`/`Title`, `Amount` or split `Debit`/`Credit`, `DR`/`CR` markers), Indian `DD/MM/YYYY` parsing, smart merchant category guessing, preview table, and SHA-256 duplicate protection. |
| **Accounts & Wallets** | Bank, Savings, UPI, Cash, Investment/FD & Credit Card cards with credit utilization bars, archive/restore, quick transfers, and **Reconcile Balance** (records explicit adjustment transactions to preserve ledger accuracy). |
| **Budgets & Alerts** | Overall monthly budget + category-wise limits, *Copy Previous Month*, daily safe-spend rate, projected end-of-month burn rate, and idempotent 80% / 100% notification bell alerts. |
| **Savings Goals** | Radial progress rings, target deadlines, recommended monthly saving calculation, Contribute / Withdraw (optional transaction linking), and `COMPLETED` badges. |
| **Recurring Bills & SIPs** | Weekly, Monthly, Quarterly & Yearly scheduling with **month-end anchor handling** (`Jan 31 → Feb 28 → Mar 31`, leap-year safe), monthly & annualized commitments, overdue alerts, payment audit log, and 1-click **Mark Paid**. |
| **Analytics & ML Forecast** | Grouped Cash Flow bars + Net trend, reconstructed historical Net Worth trajectory, Calendar Spending Heatmap, Weekday spending, Income Sources donut, Top Merchants, 5-pillar **Financial Health Score (0–100)**, data-grounded **Smart Insights**, and **Ridge Regression + Weighted Moving Average** expense forecasting (`scikit-learn`). |
| **Reports & Local Vault** | Native vector **A4 PDF report** (`QPdfWriter`), styled 5-sheet **Excel `.xlsx` workbook** with live `SUM` / `SUMIF` formulas (`openpyxl`), UTF-8 BOM **CSV exports**, and integrity-checked SQLite `.backup()` / Restore. |
| **Settings & Ledger Audit** | Custom categories (icons, colors, safe transaction reassignment), Profile editor, Dark/Light toggle, Reset/Delete account, and **Live Double-Entry Ledger Integrity Audit** verifying every account down to `₹0.00` discrepancy. |

---

## 🏗 Architecture

```mermaid
flowchart TB
    Entry["main.py — FinVaultApp"] --> Splash["SplashScreen (60fps Brand Intro)"]
    Splash --> Login["LoginWindow (Sign In / Register / Demo)"]
    Login --> Shell["MainWindow (Sidebar + TopBar + 9 Pages)"]

    Shell --> UI["UI Layer\nTheme QSS • SVG Icons • QPainter Charts • Dialogs"]
    UI --> Services["Service Layer\nAnalytics • ML Forecast • CSV Import • PDF/Excel Exports"]
    UI --> Repo["FinanceRepository\nAtomic Double-Entry CRUD • Auth • Integrity Audit"]
    Services --> Repo
    Repo --> Money["money.py\nInteger Paise • Decimal ROUND_HALF_UP • INR Format"]
    Repo --> DB[("SQLite 3 (WAL)\nForeign Keys • Indexed • Online Backup")]
```

### Database Schema (Normalized & MySQL-Portable)
`users` • `accounts` • `categories` • `transactions` (with double-entry `CHECK` constraints & unique `import_hash`) • `budgets` (NULL-safe unique overall index) • `goals` • `goal_contributions` • `recurring_bills` • `bill_payments` • `alerts`

> **Why SQLite over MySQL?** Zero server installation, full ACID transactions, WAL concurrency, strict foreign keys, and portable single-file `.db` backup/restore — ideal for an offline-first desktop vault. Its normalized schema translates directly to MySQL (`INTEGER` → `INT`/`BIGINT`, `TEXT` → `VARCHAR`/`DATE`) for future client-server deployment.

---

## 🛠 Tech Stack

| Layer | Technology |
|---|---|
| Language | **Python 3.13+** |
| Desktop GUI & Charts | **PySide6-Essentials** (`QtWidgets`, `QtGui`, `QtSvg`, `QPdfWriter`, custom `QPainter`) |
| Database & Security | **SQLite 3** (built-in) • **scrypt** (`hashlib` + `hmac`) |
| Analytics & Forecasting | **NumPy** • **scikit-learn** (`Ridge`) • **python-dateutil** |
| Reports & Exports | **openpyxl** (`.xlsx` with live formulas) • **QPdfWriter** (vector PDF) • **csv** (UTF-8 BOM) |

---

## ⚡ Quick Start

### Prerequisites
- Python **3.10+** (tested on Python **3.13**)
- Windows, macOS, or Linux desktop environment

### Installation & Run

```bash
# 1. Clone the repository
git clone https://github.com/bhargavtimbadiya1010/Finvault.git
cd Finvault

# 2. (Optional) Create & activate a virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Launch FinVault
python main.py
```

### Demo Account
Want to explore instantly with **12 months of realistic Indian INR financial data** (6 accounts, 390+ transactions, budgets, goals, recurring bills & alerts)?

- Click **"Try Demo Account (Bhargav Patel)"** on the Sign In screen, **or** log in manually with:
  - **Email:** `demo@finvault.in`
  - **Password:** `Demo@2026`

*(Your personal accounts and local database are created automatically in `data/finvault.db`, which is excluded from Git via `.gitignore`.)*

---

## 🧪 Tests & Accuracy

Run the automated test suite covering exact integer-paise parsing, Indian formatting, scrypt auth & user isolation, double-entry ledger math, recurring bill month-end anchors, NULL-safe budgets & idempotent alerts, CSV import duplicate guard, empty-user safety, ML forecasting, PDF/Excel/CSV generation, and DB backup/restore:

```bash
python -m unittest discover -s tests -v
```

```text
Ran 9 tests in ~8s — OK (0 ledger discrepancies)
```

---

## ⌨️ Keyboard Shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl + N` | New Transaction dialog |
| `Ctrl + Enter` | Save Transaction from anywhere in dialog |
| `Ctrl + F` | Jump to Transactions search bar |
| `Ctrl + T` | Toggle Dark / Light mode |
| `Ctrl + 1` … `Ctrl + 9` | Navigate Dashboard → Settings |
| `Esc` | Close active dialog |

---

## 📂 Project Structure

```text
finvault/
├── main.py                      # App entry point (Splash -> Login -> MainWindow)
├── requirements.txt             # Exact minimal dependencies (5 packages)
├── LICENSE                      # MIT License
├── assets/                      # Vector brand logo & README showcase screenshots
├── app/
│   ├── __init__.py              # App metadata & version
│   ├── config.py                # Paths, defaults, account types, categories
│   ├── money.py                 # Exact integer-paise math & ₹ formatting
│   ├── database.py              # SQLite WAL wrapper, schema, backup/restore
│   ├── auth.py                  # scrypt password hashing & strength meter
│   ├── repository.py            # Atomic double-entry CRUD & integrity audit
│   ├── seed.py                  # Realistic 12-month Indian INR demo seeder
│   ├── services/
│   │   ├── analytics.py         # KPIs, net worth, heatmap, health score, insights
│   │   ├── forecast.py          # scikit-learn Ridge + WMA expense forecast
│   │   ├── csv_import.py        # CSV auto-mapper, parser & duplicate guard
│   │   └── exports.py           # Vector PDF, formula-driven Excel & CSV
│   └── ui/
│       ├── theme.py             # Dark & Light QSS design system + calendar styling
│       ├── icons.py             # Custom FinVault SVG emblem & inline icons
│       ├── splash_screen.py     # 60fps animated launch splash screen
│       ├── charts.py            # Interactive QPainter charts & gauges
│       ├── widgets.py           # Reusable KPI cards, badges, toasts & date picker
│       ├── login_window.py      # Split-screen Sign In / Register / Demo UI
│       ├── main_window.py       # Shell, sidebar, topbar, alerts & shortcuts
│       ├── dialogs.py           # All CRUD modals + CSV Import Wizard
│       └── pages/               # 9 complete feature pages
└── tests/
    └── test_finvault.py         # Accuracy, security, ledger & export tests
```

---

## 🗺 Roadmap

- [ ] Optional PyInstaller standalone executable (`.exe`) build script
- [ ] Pluggable MySQL storage backend adapter
- [ ] Recurring income tracking & multi-currency conversion support
- [ ] Transaction receipt image attachment viewer

---

## 📄 License

Distributed under the **MIT License**. See [LICENSE](LICENSE) for more information.

<div align="center">
  <sub>Built with precision in Python & PySide6 • Designed for INR (₹)</sub>
</div>
