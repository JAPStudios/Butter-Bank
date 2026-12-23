"""Read-only JSON dashboard API for Butter Bank.

The dashboard home renders live figures aggregated from the application's own
double-entry ledger (``financial_ledger.FinancialLedger``): month-end net worth,
monthly income and spend, spend by category, account balances and the latest
journal activity. Every route is a read-only GET; nothing here can post, move
or mutate funds.

When the ledger database has no accounts yet, ``seed_demo`` fills it with a year
of realistic postings so a fresh sandbox shows live aggregates instead of empty
panels. The seed goes through the ledger's own ``post()`` (so every transaction
balances and is hash-verified) and only back-dates ``created_at`` afterwards.
"""
from __future__ import annotations

import argparse
import calendar
import json
import os
import sqlite3
from datetime import date, datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from financial_ledger import FinancialLedger

CURRENCY = "USD"
DECIMALS = 2
MONTH_WINDOW = 12
OWNER_REF = "butter-bank-demo"

# Expense account types drive the spending donut; order is the legend order.
EXPENSE_CATEGORIES = (
    ("rent", "Rent"),
    ("food", "Food"),
    ("transport", "Transport"),
    ("fun", "Fun"),
    ("other", "Other"),
)
EXPENSE_TYPES = tuple(key for key, _ in EXPENSE_CATEGORIES)
ASSET_TYPES = ("checking", "savings", "investments", "credit")
INCOME_TYPE = "income"

SEED_ACCOUNTS = (
    ("seed-checking", "checking", False),
    ("seed-savings", "savings", False),
    ("seed-investments", "investments", False),
    ("seed-credit", "credit", True),
    ("seed-income", "income", True),
    ("seed-opening", "opening", True),
    ("seed-rent", "rent", False),
    ("seed-food", "food", False),
    ("seed-transport", "transport", False),
    ("seed-fun", "fun", False),
    ("seed-other", "other", False),
)

# Recurring monthly postings: description, expense account type, base amount
# in minor units, day of month.
SEED_MONTHLY_SPEND = (
    ("Rent", "rent", 180000, 3),
    ("Groceries", "food", 21000, 4),
    ("Groceries", "food", 19500, 18),
    ("Dining out", "food", 16500, 12),
    ("Coffee", "food", 4800, 6),
    ("Transit pass", "transport", 22000, 2),
    ("Fuel", "transport", 18500, 16),
    ("Streaming", "fun", 1800, 5),
    ("Concert tickets", "fun", 24000, 19),
    ("Utilities", "other", 28000, 9),
    ("Pharmacy", "other", 6500, 22),
)
SEED_MONTH_VARIATION = (1.0, 1.04, 0.97, 1.02, 1.06, 1.0, 1.08, 1.01, 0.99, 1.05, 1.03, 1.0)
SEED_OPENING_MINOR = 4200000
SEED_SALARY_MINOR = 540000
SEED_SALARY_RAISED_MINOR = 560000
SEED_SAVINGS_TRANSFER_MINOR = 50000
SEED_INVESTMENT_TRANSFER_MINOR = 75000
SEED_CARD_PURCHASE_MINOR = 18000


def month_key(value):
    return "{:04d}-{:02d}".format(value.year, value.month)


def month_window(now, count=MONTH_WINDOW):
    """Return the last ``count`` month keys, oldest first."""
    year, month = now.year, now.month
    keys = []
    for _ in range(count):
        keys.append("{:04d}-{:02d}".format(year, month))
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    return list(reversed(keys))


def month_label(key):
    year, month = (int(part) for part in key.split("-"))
    short = calendar.month_abbr[month].upper()
    return short, "{} {}".format(short, year), calendar.monthrange(year, month)[1]


def _account_name(account_type):
    return account_type.replace("_", " ").title()


def build_dashboard(conn, now=None):
    """Aggregate the ledger into the figures the dashboard home renders."""
    now = now or datetime.now(timezone.utc)
    window = month_window(now)

    rows = conn.execute(
        """
        SELECT substr(t.created_at, 1, 7) AS month,
               a.account_type AS account_type,
               SUM(e.amount_minor) AS total
        FROM journal_entries e
        JOIN journal_transactions t USING (transaction_id)
        JOIN accounts a USING (account_id)
        WHERE a.owner_ref = ?
        GROUP BY month, a.account_type
        """,
        (OWNER_REF,),
    ).fetchall()

    monthly = {}
    for row in rows:
        monthly.setdefault(row["month"], {})[row["account_type"]] = row["total"]

    # Month-end net worth: running total of every asset account's entries.
    net_worth_series = {}
    running = 0
    for key in sorted(monthly):
        running += sum(
            amount for account_type, amount in monthly[key].items()
            if account_type in ASSET_TYPES
        )
        net_worth_series[key] = running

    earlier = [key for key in net_worth_series if key < window[0]]
    last_net_worth = net_worth_series[earlier[-1]] if earlier else 0

    months = []
    for key in window:
        totals = monthly.get(key, {})
        if key in net_worth_series:
            last_net_worth = net_worth_series[key]
        net_worth = last_net_worth
        previous = months[-1]["net_worth_minor"] if months else None
        if previous is None:
            previous = net_worth_series[earlier[-1]] if earlier else 0
        delta_pct = None
        if previous:
            delta_pct = round((net_worth - previous) / abs(previous) * 100, 1)

        income = -sum(amount for account_type, amount in totals.items() if account_type == INCOME_TYPE)
        spend = sum(amount for account_type, amount in totals.items() if account_type in EXPENSE_TYPES)
        saved = income - spend
        short, label, days = month_label(key)
        categories = [
            {"key": category_key, "label": category_label, "spend_minor": totals.get(category_key, 0)}
            for category_key, category_label in EXPENSE_CATEGORIES
        ]
        months.append({
            "key": key,
            "short": short,
            "label": label,
            "days": days,
            "net_worth_minor": net_worth,
            "delta_pct": delta_pct,
            "income_minor": income,
            "spend_minor": spend,
            "saved_minor": saved,
            "savings_rate_pct": round(saved / income * 100) if income else 0,
            "categories": categories,
        })

    account_rows = conn.execute(
        """
        SELECT a.account_id, a.account_type,
               COALESCE(SUM(e.amount_minor), 0) AS balance_minor
        FROM accounts a
        LEFT JOIN journal_entries e USING (account_id)
        WHERE a.owner_ref = ?
        GROUP BY a.account_id
        ORDER BY a.created_at, a.account_id
        """,
        (OWNER_REF,),
    ).fetchall()
    accounts = [
        {
            "name": _account_name(row["account_type"]),
            "type": row["account_type"],
            "balance_minor": row["balance_minor"],
        }
        for row in account_rows
        if row["account_type"] in ASSET_TYPES
    ]

    recent_rows = conn.execute(
        """
        SELECT t.transaction_id, t.description, t.created_at,
               SUM(CASE WHEN e.amount_minor > 0 THEN e.amount_minor ELSE 0 END) AS gross_minor,
               MAX(CASE WHEN a.account_type = ? THEN 1 ELSE 0 END) AS has_income,
               MAX(CASE WHEN a.account_type IN ({}) THEN 1 ELSE 0 END) AS has_expense
        FROM journal_transactions t
        JOIN journal_entries e USING (transaction_id)
        JOIN accounts a USING (account_id)
        WHERE a.owner_ref = ?
        GROUP BY t.transaction_id
        ORDER BY t.created_at DESC, t.rowid DESC
        LIMIT 6
        """.format(", ".join("?" for _ in EXPENSE_TYPES)),
        (INCOME_TYPE, *EXPENSE_TYPES, OWNER_REF),
    ).fetchall()
    recent = []
    for row in recent_rows:
        direction = "in" if row["has_income"] else ("out" if row["has_expense"] else "transfer")
        recent.append({
            "description": row["description"],
            "date": row["created_at"][:10],
            "amount_minor": row["gross_minor"],
            "direction": direction,
        })

    current = months[-1]
    return {
        "has_activity": bool(rows),
        "currency": CURRENCY,
        "decimals": DECIMALS,
        "as_of": now.isoformat(),
        "months": months,
        "accounts": accounts,
        "recent": recent,
        "totals": {
            "net_worth_minor": current["net_worth_minor"],
            "income_minor": current["income_minor"],
            "spend_minor": current["spend_minor"],
            "saved_minor": current["saved_minor"],
            "savings_rate_pct": current["savings_rate_pct"],
        },
    }


def _clamp_day(year, month, day):
    return min(day, calendar.monthrange(year, month)[1])


def seed_demo(ledger, db_path, today=None):
    """Fill an empty ledger with a year of demo postings. Returns True if seeded."""
    today = today or date.today()
    if ledger.accounts_for_owner(OWNER_REF):
        return False

    accounts = {}
    for account_id, account_type, allow_negative in SEED_ACCOUNTS:
        accounts[account_type] = ledger.create_account(
            owner_ref=OWNER_REF,
            currency_code=CURRENCY,
            account_type=account_type,
            allow_negative=allow_negative,
            account_id=account_id,
        )

    window = month_window(today)
    posted = []
    counter = 0

    def post(year, month, day, description, entries):
        nonlocal counter
        counter += 1
        transaction_id = ledger.post(
            "seed:{}:{}".format(month_key(date(year, month, 1)), counter),
            description,
            entries,
        )
        posted.append((
            datetime(year, month, day, 9, 0, tzinfo=timezone.utc).isoformat(),
            transaction_id,
        ))

    for index, key in enumerate(window):
        year, month = (int(part) for part in key.split("-"))
        is_current_month = (year, month) == (today.year, today.month)
        variation = SEED_MONTH_VARIATION[index % len(SEED_MONTH_VARIATION)]

        def due(day):
            if is_current_month and day > today.day:
                return False
            return True

        if index == 0:
            post(year, month, 1, "Opening balance", [
                (accounts["checking"], SEED_OPENING_MINOR),
                (accounts["opening"], -SEED_OPENING_MINOR),
            ])

        salary = SEED_SALARY_RAISED_MINOR if index >= 6 else SEED_SALARY_MINOR
        post(year, month, 1, "Salary", [
            (accounts["checking"], salary),
            (accounts["income"], -salary),
        ])

        if index == 3:
            post(year, month, 5, "Annual bonus", [
                (accounts["checking"], 460000),
                (accounts["income"], -460000),
            ])

        for description, account_type, base_amount, day in SEED_MONTHLY_SPEND:
            day = _clamp_day(year, month, day)
            if not due(day):
                continue
            amount = int(round(base_amount * variation))
            post(year, month, day, description, [
                (accounts["checking"], -amount),
                (accounts[account_type], amount),
            ])

        if index == 6 and due(9):
            post(year, month, 9, "Car repair", [
                (accounts["checking"], -68000),
                (accounts["other"], 68000),
            ])

        card_day = _clamp_day(year, month, 11)
        if due(card_day):
            post(year, month, card_day, "Card purchase", [
                (accounts["credit"], -SEED_CARD_PURCHASE_MINOR),
                (accounts["fun"], SEED_CARD_PURCHASE_MINOR),
            ])
        payment_day = _clamp_day(year, month, 25)
        if due(payment_day):
            post(year, month, payment_day, "Card payment", [
                (accounts["checking"], -SEED_CARD_PURCHASE_MINOR),
                (accounts["credit"], SEED_CARD_PURCHASE_MINOR),
            ])

        post(year, month, 1, "Transfer to savings", [
            (accounts["checking"], -SEED_SAVINGS_TRANSFER_MINOR),
            (accounts["savings"], SEED_SAVINGS_TRANSFER_MINOR),
        ])
        post(year, month, 1, "Transfer to investments", [
            (accounts["checking"], -SEED_INVESTMENT_TRANSFER_MINOR),
            (accounts["investments"], SEED_INVESTMENT_TRANSFER_MINOR),
        ])

    # The ledger stamps every posting with the current time; back-date the demo
    # history so the monthly aggregates are real. created_at is not part of the
    # hashed journal content, so verify_integrity() still passes.
    with sqlite3.connect(db_path) as db:
        db.executemany(
            "UPDATE journal_transactions SET created_at=? WHERE transaction_id=?",
            [(created_at, transaction_id) for created_at, transaction_id in posted],
        )
    return True


class DashboardHandler(BaseHTTPRequestHandler):
    """Serve the dashboard payload and a health probe. GET only."""

    db_path = ""
    server_version = "ButterBankDashboard/0.1"
    sys_version = ""

    def _send_json(self, status, payload):
        body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/healthz":
            self._send_json(200, {"ok": True})
            return
        if path not in ("/api/dashboard", "/dashboard"):
            self._send_json(404, {"error": "not_found"})
            return
        try:
            conn = sqlite3.connect("file:{}?mode=ro".format(self.db_path), uri=True)
            conn.row_factory = sqlite3.Row
            try:
                payload = build_dashboard(conn)
            finally:
                conn.close()
        except Exception:
            self._send_json(503, {"error": "ledger_unavailable"})
            return
        self._send_json(200, payload)

    def do_POST(self):
        self._send_json(405, {"error": "method_not_allowed"})

    do_PUT = do_POST
    do_PATCH = do_POST
    do_DELETE = do_POST

    def log_message(self, format, *args):
        return


def main():
    parser = argparse.ArgumentParser(description="Read-only Butter Bank dashboard API.")
    parser.add_argument("--db", default="butterbank.db")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8001)
    parser.add_argument("--seed-demo", action="store_true", help="Populate an empty local ledger with clearly synthetic demo data.")
    args = parser.parse_args()

    ledger = FinancialLedger(args.db)
    try:
        if args.seed_demo and seed_demo(ledger, args.db):
            print("seeded demo ledger at {}".format(args.db), flush=True)
    finally:
        ledger.close()

    DashboardHandler.db_path = os.path.abspath(args.db)
    server = ThreadingHTTPServer((args.host, args.port), DashboardHandler)
    server.daemon_threads = True
    print("dashboard api on {}:{}".format(args.host, args.port), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
