"""JSON dashboard API for Butter Bank.

The app home renders live figures aggregated from the application's own
double-entry ledger (``financial_ledger.FinancialLedger``): month-end net worth,
monthly income and spend, spend by category, pockets, transactions, invoices,
bills, contractors, cards and the tax set-aside. Reads are plain GETs.

Two owner-scoped money actions are supported, both posting through the ledger's
own ``post()``/``transfer()`` so every transaction balances and is hash-verified:
moving money between pockets, and paying one of the scheduled demo bills. No
other route mutates the ledger, and no route accepts an account-owner reference
or an arbitrary account id from the client.

When the ledger database has no accounts yet, ``seed_demo`` fills it with a year
of realistic postings so a fresh sandbox shows live figures instead of empty
panels. The seed only back-dates ``created_at`` afterwards, which is not part of
the hashed journal content, so ``verify_integrity()`` still passes.
"""
from __future__ import annotations

import argparse
import calendar
import hashlib
import ipaddress
import json
import os
import re
import sqlite3
import uuid
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from financial_ledger import (
    FinancialLedger,
    IdempotencyConflict,
    InsufficientFunds,
    LedgerError,
)

CURRENCY = "USD"
DECIMALS = 2
MONTH_WINDOW = 12
OWNER_REF = "butter-bank-demo"
BUSINESS = {"name": "Butter & Rye", "owner": "Sarah Whitfield"}
ROUTING_NUMBER = "101019644"
TAX_RATE_PCT = 25
CREDIT_LIMIT_MINOR = 500000
MAX_ACTION_MINOR = 100_000_000

# Expense account types drive the spending breakdown; order is the legend order.
EXPENSE_CATEGORIES = (
    ("rent", "Rent"),
    ("food", "Food"),
    ("transport", "Transport"),
    ("fun", "Fun"),
    ("contractors", "Contractors"),
    ("other", "Other"),
)
EXPENSE_TYPES = tuple(key for key, _ in EXPENSE_CATEGORIES)
ASSET_TYPES = ("checking", "savings", "investments", "credit")
INCOME_TYPE = "income"
CATEGORY_LABELS = dict(EXPENSE_CATEGORIES)
POCKET_NAMES = {
    "checking": "Primary",
    "savings": "Taxes",
    "investments": "Operating expenses",
    "credit": "Credit card",
}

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
    ("seed-contractors", "contractors", False),
    ("seed-other", "other", False),
)

# Recurring monthly postings: vendor, expense account type, base amount in
# minor units, day of month.
SEED_MONTHLY_SPEND = (
    ("Brightline Properties", "rent", 180000, 3),
    ("Whole Foods Market", "food", 21000, 4),
    ("Trader Joe's", "food", 19500, 18),
    ("Le Pain Quotidien", "food", 16500, 12),
    ("Blue Bottle Coffee", "food", 4800, 6),
    ("Metro Transit", "transport", 22000, 2),
    ("Shell", "transport", 18500, 16),
    ("Spotify", "fun", 1800, 5),
    ("Ticketmaster", "fun", 24000, 19),
    ("City Power & Light", "other", 28000, 9),
    ("CVS Pharmacy", "other", 6500, 22),
)

# Monthly invoice income: client, invoice number for the first month, amount in
# minor units, day of month.
SEED_INVOICES = (
    ("Sarah Whitfield", 1042, 480000, 7),
    ("Harbor Street Studio", 1043, 320000, 14),
    ("Northwind Cafe", 1044, 215000, 21),
)

# Monthly contractor payments: name, amount in minor units, day of month.
SEED_CONTRACTORS = (
    ("Marcus Lee", 45000, 20),
    ("Priya Raman", 30000, 27),
)

# Scheduled bills: vendor, expense account type, amount in minor units, day.
SEED_BILLS = (
    ("Brightline Properties", "rent", 180000, 3),
    ("City Power & Light", "other", 28000, 9),
    ("Adobe Creative Cloud", "fun", 1800, 5),
    ("Metro Transit", "transport", 22000, 2),
)

SEED_MONTH_VARIATION = (1.0, 1.04, 0.97, 1.02, 1.06, 1.0, 1.08, 1.01, 0.99, 1.05, 1.03, 1.0)
SEED_OPENING_MINOR = 4200000
SEED_SALARY_MINOR = 540000
SEED_SALARY_RAISED_MINOR = 560000
SEED_SAVINGS_TRANSFER_MINOR = 50000
SEED_INVESTMENT_TRANSFER_MINOR = 75000
SEED_CARD_PURCHASE_MINOR = 18000
INVOICE_PATTERN = re.compile(r"^Invoice #(\d+) · (.+)$")
CONTRACTOR_PREFIX = "Contractor · "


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


def _mask(account_id):
    digest = hashlib.sha256(account_id.encode("utf-8")).hexdigest()
    return str(int(digest[:8], 16) % 9000 + 1000)


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _connect_readonly(db_path):
    conn = sqlite3.connect("file:{}?mode=ro".format(db_path), uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _account_ids(db_path):
    with sqlite3.connect(db_path) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(
            "SELECT account_id, account_type FROM accounts WHERE owner_ref=?",
            (OWNER_REF,),
        ).fetchall()
    return {row["account_type"]: row["account_id"] for row in rows}


def build_dashboard(conn, now=None):
    """Aggregate the ledger into the figures the app renders."""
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
    pockets = [
        {
            "id": row["account_id"],
            "key": row["account_type"],
            "name": POCKET_NAMES.get(row["account_type"], _account_name(row["account_type"])),
            "mask": _mask(row["account_id"]),
            "routing": ROUTING_NUMBER,
            "balance_minor": row["balance_minor"],
        }
        for row in account_rows
        if row["account_type"] in POCKET_NAMES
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

    transactions = _build_transactions(conn)
    invoices = _build_invoices(conn)
    paid_keys = _paid_bill_keys(conn)
    bills = build_bills(now, paid_keys)
    contractors = _build_contractors(conn)
    cards = _build_cards(conn, pockets, now)
    income_total = sum(month["income_minor"] for month in months)
    spend_total = sum(month["spend_minor"] for month in months)
    profit = income_total - spend_total
    tax = {
        "rate_pct": TAX_RATE_PCT,
        "income_minor": income_total,
        "deductible_minor": spend_total,
        "profit_minor": profit,
        "estimate_minor": max(0, round(profit * TAX_RATE_PCT / 100)),
        "set_aside_minor": next(
            (pocket["balance_minor"] for pocket in pockets if pocket["key"] == "savings"),
            0,
        ),
    }

    current = months[-1]
    return {
        "has_activity": bool(rows),
        "currency": CURRENCY,
        "decimals": DECIMALS,
        "as_of": now.isoformat(),
        "business": BUSINESS,
        "months": months,
        "accounts": accounts,
        "pockets": pockets,
        "recent": recent,
        "transactions": transactions,
        "invoices": invoices,
        "bills": bills,
        "contractors": contractors,
        "cards": cards,
        "tax": tax,
        "totals": {
            "net_worth_minor": current["net_worth_minor"],
            "income_minor": current["income_minor"],
            "spend_minor": current["spend_minor"],
            "saved_minor": current["saved_minor"],
            "savings_rate_pct": current["savings_rate_pct"],
        },
    }


def _account_name(account_type):
    return account_type.replace("_", " ").title()


def _build_transactions(conn, limit=60):
    """Group the latest journal transactions into one row per posting."""
    tx_rows = conn.execute(
        """
        SELECT DISTINCT t.transaction_id, t.description, t.created_at
        FROM journal_transactions t
        JOIN journal_entries e USING (transaction_id)
        JOIN accounts a USING (account_id)
        WHERE a.owner_ref = ?
        ORDER BY t.created_at DESC, t.rowid DESC
        LIMIT ?
        """,
        (OWNER_REF, limit),
    ).fetchall()
    if not tx_rows:
        return []
    ids = [row["transaction_id"] for row in tx_rows]
    entry_rows = conn.execute(
        """
        SELECT e.transaction_id, e.amount_minor, a.account_type
        FROM journal_entries e
        JOIN accounts a USING (account_id)
        WHERE a.owner_ref = ? AND e.transaction_id IN ({})
        """.format(", ".join("?" for _ in ids)),
        (OWNER_REF, *ids),
    ).fetchall()
    entries = {}
    for row in entry_rows:
        entries.setdefault(row["transaction_id"], []).append(row)

    transactions = []
    for row in tx_rows:
        rows = entries.get(row["transaction_id"], [])
        amounts = {entry["account_type"]: entry["amount_minor"] for entry in rows}
        gross = sum(amount for amount in amounts.values() if amount > 0)
        category = next((key for key in EXPENSE_TYPES if amounts.get(key, 0) > 0), None)
        if amounts.get(INCOME_TYPE, 0) < 0:
            direction = "in"
        elif category:
            direction = "out"
        else:
            direction = "transfer"
        pocket = next(
            (key for key in ASSET_TYPES if amounts.get(key, 0) < 0),
            next((key for key in ASSET_TYPES if amounts.get(key, 0) > 0), None),
        )
        destination = next(
            (key for key in ASSET_TYPES
             if key != pocket and amounts.get(key, 0) > 0 and amounts.get(pocket, 0) < 0),
            None,
        )
        transactions.append({
            "id": row["transaction_id"],
            "description": row["description"],
            "date": row["created_at"][:10],
            "amount_minor": gross,
            "direction": direction,
            "category": category,
            "category_label": CATEGORY_LABELS.get(category, "Transfer" if direction == "transfer" else "Income"),
            "pocket": POCKET_NAMES.get(pocket, ""),
            "destination": POCKET_NAMES.get(destination, ""),
        })
    return transactions


def _build_invoices(conn):
    """Invoices are the ledger's invoice-labelled income postings."""
    rows = conn.execute(
        """
        SELECT t.description, t.created_at,
               SUM(CASE WHEN a.account_type = ? THEN -e.amount_minor ELSE 0 END) AS amount_minor
        FROM journal_transactions t
        JOIN journal_entries e USING (transaction_id)
        JOIN accounts a USING (account_id)
        WHERE a.owner_ref = ?
        GROUP BY t.transaction_id
        ORDER BY t.created_at DESC, t.rowid DESC
        """,
        (INCOME_TYPE, OWNER_REF),
    ).fetchall()
    invoices = []
    for row in rows:
        match = INVOICE_PATTERN.match(row["description"])
        if not match or row["amount_minor"] <= 0:
            continue
        issued = date.fromisoformat(row["created_at"][:10])
        invoices.append({
            "number": match.group(1),
            "client": match.group(2),
            "amount_minor": row["amount_minor"],
            "issued": issued.isoformat(),
            "due": (issued + timedelta(days=30)).isoformat(),
            "status": "paid",
        })
    return invoices[:12]


def _build_contractors(conn):
    rows = conn.execute(
        """
        SELECT t.description AS description,
               MAX(t.created_at) AS last_paid,
               SUM(e.amount_minor) AS total_minor,
               COUNT(*) AS payments
        FROM journal_transactions t
        JOIN journal_entries e USING (transaction_id)
        JOIN accounts a USING (account_id)
        WHERE a.owner_ref = ? AND a.account_type = 'contractors'
        GROUP BY t.description
        ORDER BY total_minor DESC
        """,
        (OWNER_REF,),
    ).fetchall()
    contractors = []
    for row in rows:
        name = row["description"]
        if name.startswith(CONTRACTOR_PREFIX):
            name = name[len(CONTRACTOR_PREFIX):]
        contractors.append({
            "name": name,
            "paid_minor": row["total_minor"],
            "payments": row["payments"],
            "last_paid": row["last_paid"][:10],
            "w9_on_file": True,
        })
    return contractors


def _build_cards(conn, pockets, now):
    by_key = {pocket["key"]: pocket for pocket in pockets}
    month = month_key(now)
    spent_row = conn.execute(
        """
        SELECT COALESCE(-SUM(e.amount_minor), 0) AS spent
        FROM journal_entries e
        JOIN journal_transactions t USING (transaction_id)
        JOIN accounts a USING (account_id)
        WHERE a.owner_ref = ? AND a.account_type = 'credit'
          AND substr(t.created_at, 1, 7) = ?
        """,
        (OWNER_REF, month),
    ).fetchone()
    credit_spent = max(0, spent_row["spent"] if spent_row else 0)
    cards = []
    if "checking" in by_key:
        cards.append({
            "id": "card-debit",
            "name": "Business debit",
            "pocket": by_key["checking"]["name"],
            "mask": by_key["checking"]["mask"],
            "kind": "Physical",
            "limit_minor": None,
            "spent_minor": None,
        })
    if "credit" in by_key:
        cards.append({
            "id": "card-credit",
            "name": "Business credit",
            "pocket": by_key["credit"]["name"],
            "mask": by_key["credit"]["mask"],
            "kind": "Virtual",
            "limit_minor": CREDIT_LIMIT_MINOR,
            "spent_minor": credit_spent,
        })
    return cards


def _paid_bill_keys(conn):
    rows = conn.execute(
        """
        SELECT DISTINCT t.idempotency_key
        FROM journal_transactions t
        JOIN journal_entries e USING (transaction_id)
        JOIN accounts a USING (account_id)
        WHERE t.idempotency_key LIKE 'bill:%'
          AND a.owner_ref = ?
          AND a.account_type = 'checking'
        """,
        (OWNER_REF,),
    ).fetchall()
    return {row["idempotency_key"] for row in rows}


def build_bills(now, paid_keys=()):
    """The scheduled bills with their next due date and payment state."""
    bills = []
    for vendor, category, amount_minor, day in SEED_BILLS:
        year, month = now.year, now.month
        due_day = min(day, calendar.monthrange(year, month)[1])
        due = date(year, month, due_day)
        if due < now.date():
            month += 1
            if month == 13:
                year, month = year + 1, 1
            due_day = min(day, calendar.monthrange(year, month)[1])
            due = date(year, month, due_day)
        bill_id = "bill:{}:{}".format(_slug(vendor), month_key(due))
        bills.append({
            "id": bill_id,
            "vendor": vendor,
            "category": category,
            "category_label": CATEGORY_LABELS.get(category, "Other"),
            "amount_minor": amount_minor,
            "due": due.isoformat(),
            "status": "paid" if bill_id in paid_keys else "due",
        })
    bills.sort(key=lambda bill: bill["due"])
    return bills


def move_money(db_path, from_type, to_type, amount_minor):
    """Transfer funds between two pockets of the demo owner."""
    if from_type not in POCKET_NAMES or to_type not in POCKET_NAMES:
        raise ValueError("unknown pocket")
    if from_type == to_type:
        raise ValueError("pockets must differ")
    if (not isinstance(amount_minor, int) or isinstance(amount_minor, bool)
            or not 1 <= amount_minor <= MAX_ACTION_MINOR):
        raise ValueError("invalid amount")
    accounts = _account_ids(db_path)
    if from_type not in accounts or to_type not in accounts:
        raise LookupError("pocket not found")
    ledger = FinancialLedger(db_path)
    try:
        return ledger.transfer(
            OWNER_REF,
            accounts[from_type],
            accounts[to_type],
            amount_minor,
            "ui-transfer:" + str(uuid.uuid4()),
            "Move money · {} → {}".format(POCKET_NAMES[from_type], POCKET_NAMES[to_type]),
        )
    finally:
        ledger.close()


def pay_bill(db_path, bill_id, now=None):
    """Pay one scheduled bill from the Primary pocket."""
    now = now or datetime.now(timezone.utc)
    if not isinstance(bill_id, str) or not bill_id:
        raise ValueError("bill id is required")
    conn = _connect_readonly(db_path)
    try:
        paid_keys = _paid_bill_keys(conn)
    finally:
        conn.close()
    bills = build_bills(now, paid_keys)
    bill = next((item for item in bills if item["id"] == bill_id), None)
    if bill is None:
        raise LookupError("bill not found")
    if bill["status"] == "paid":
        raise IdempotencyConflict("bill was already paid")
    accounts = _account_ids(db_path)
    if "checking" not in accounts or bill["category"] not in accounts:
        raise LookupError("pocket not found")
    ledger = FinancialLedger(db_path)
    try:
        return ledger.post(
            bill_id,
            "Bill payment · {}".format(bill["vendor"]),
            [
                (accounts["checking"], -bill["amount_minor"]),
                (accounts[bill["category"]], bill["amount_minor"]),
            ],
        )
    finally:
        ledger.close()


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
    counter = 0

    def post(year, month, day, description, entries):
        nonlocal counter
        counter += 1
        created_at = datetime(
            year, month, day, 9, 0, tzinfo=timezone.utc
        ).isoformat()
        ledger.post(
            "seed:{}:{}".format(month_key(date(year, month, 1)), counter),
            description,
            entries,
            created_at=created_at,
        )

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

        for client, first_number, amount, day in SEED_INVOICES:
            day = _clamp_day(year, month, day)
            if not due(day):
                continue
            number = first_number + index * len(SEED_INVOICES)
            post(year, month, day, "Invoice #{} · {}".format(number, client), [
                (accounts["checking"], amount),
                (accounts["income"], -amount),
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

        for name, amount, day in SEED_CONTRACTORS:
            day = _clamp_day(year, month, day)
            if not due(day):
                continue
            post(year, month, day, CONTRACTOR_PREFIX + name, [
                (accounts["checking"], -amount),
                (accounts["contractors"], amount),
            ])

        if index == 6 and due(9):
            post(year, month, 9, "Ace Auto Repair", [
                (accounts["checking"], -68000),
                (accounts["other"], 68000),
            ])

        card_day = _clamp_day(year, month, 11)
        if due(card_day):
            post(year, month, card_day, "Figma", [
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

    # Event timestamps are supplied at posting time and remain immutable with
    # the rest of each journal transaction.
    return True


class DashboardHandler(BaseHTTPRequestHandler):
    """Serve the dashboard payload, its two money actions and a health probe."""

    db_path = ""
    server_version = "ButterBankDashboard/0.2"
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

    @staticmethod
    def _reject_duplicate_json_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON object key")
            result[key] = value
        return result

    def _json_body(self, limit=8192):
        content_types = self.headers.get_all("Content-Type", [])
        if len(content_types) != 1 or self.headers.get_content_type() != "application/json":
            raise ValueError("Content-Type must be application/json")
        if self.headers.get_all("Transfer-Encoding", []):
            raise ValueError("Transfer-Encoding is not supported")
        if self.headers.get_all("Content-Encoding", []):
            raise ValueError("Content-Encoding is not supported")
        lengths = self.headers.get_all("Content-Length", [])
        if len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdecimal():
            raise ValueError("exactly one Content-Length is required")
        length = int(lengths[0])
        if not 0 <= length <= limit:
            raise ValueError("request body too large")
        raw = self.rfile.read(length)
        if len(raw) != length:
            raise ValueError("incomplete request body")
        payload = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=self._reject_duplicate_json_keys,
        )
        if not isinstance(payload, dict):
            raise ValueError("request body must be an object")
        return payload

    def _dashboard_payload(self):
        conn = _connect_readonly(self.db_path)
        try:
            return build_dashboard(conn)
        finally:
            conn.close()

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/healthz":
            self._send_json(200, {"ok": True})
            return
        if path not in ("/api/dashboard", "/dashboard"):
            self._send_json(404, {"error": "not_found"})
            return
        try:
            self._send_json(200, self._dashboard_payload())
        except Exception:
            self._send_json(503, {"error": "ledger_unavailable"})

    def do_POST(self):
        path = urlsplit(self.path).path
        try:
            payload = self._json_body()
        except Exception:
            self._send_json(400, {"error": "invalid_request"})
            return
        try:
            if path == "/api/transfer":
                if set(payload) - {"from", "to", "amount_minor"}:
                    raise ValueError("unexpected transfer fields")
                move_money(
                    self.db_path,
                    payload.get("from"),
                    payload.get("to"),
                    payload.get("amount_minor"),
                )
                self._send_json(200, {"ok": True})
                return
            if path == "/api/bills/pay":
                if set(payload) != {"id"}:
                    raise ValueError("unexpected bill fields")
                pay_bill(self.db_path, payload.get("id"))
                self._send_json(200, {"ok": True})
                return
            self._send_json(404, {"error": "not_found"})
        except LookupError:
            self._send_json(404, {"error": "not_found"})
        except (IdempotencyConflict, InsufficientFunds):
            self._send_json(409, {"error": "conflict"})
        except (LedgerError, ValueError):
            self._send_json(400, {"error": "invalid_request"})
        except Exception:
            self._send_json(500, {"error": "internal_error"})

    def do_PUT(self):
        self._send_json(405, {"error": "method_not_allowed"})

    do_PATCH = do_PUT
    do_DELETE = do_PUT

    def log_message(self, format, *args):
        return


def create_server(db_path, host="127.0.0.1", port=8001):
    """Create the dashboard API on an IPv4 loopback address only."""
    if not isinstance(host, str):
        raise TypeError("dashboard API host must be an IPv4 loopback address")
    try:
        address = ipaddress.ip_address(host)
    except ValueError as exc:
        raise ValueError("dashboard API host must be an IPv4 loopback address") from exc
    if not isinstance(address, ipaddress.IPv4Address) or not address.is_loopback:
        raise ValueError("dashboard API host must be an IPv4 loopback address")
    if not isinstance(port, int) or isinstance(port, bool) or not 0 <= port <= 65535:
        raise ValueError("port must be an integer from 0 through 65535")
    handler = type("ConfiguredDashboardHandler", (DashboardHandler,), {
        "db_path": os.path.abspath(db_path),
    })
    server = ThreadingHTTPServer((host, port), handler)
    server.daemon_threads = True
    return server


def main():
    parser = argparse.ArgumentParser(description="Butter Bank dashboard API.")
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

    server = create_server(args.db, args.host, args.port)
    print("dashboard api on {}:{}".format(args.host, args.port), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
