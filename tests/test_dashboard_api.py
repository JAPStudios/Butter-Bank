import json
import sqlite3
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

import dashboard_api
from financial_ledger import FinancialLedger

NOW = datetime(2026, 12, 22, 11, 0, tzinfo=timezone.utc)
TODAY = date(2026, 12, 22)


class DashboardSeedTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.db_path = str(Path(self._tmp.name) / "ledger.db")
        self.ledger = FinancialLedger(self.db_path)
        self.addCleanup(self.ledger.close)
        dashboard_api.seed_demo(self.ledger, self.db_path, today=TODAY)
        self.conn = sqlite3.connect("file:{}?mode=ro".format(self.db_path), uri=True)
        self.conn.row_factory = sqlite3.Row
        self.addCleanup(self.conn.close)
        self.payload = dashboard_api.build_dashboard(self.conn, now=NOW)

    def test_window_covers_twelve_months_ending_this_month(self):
        self.assertTrue(self.payload["has_activity"])
        months = self.payload["months"]
        self.assertEqual(len(months), 12)
        self.assertEqual(months[0]["key"], "2026-01")
        self.assertEqual(months[-1]["key"], "2026-12")
        self.assertEqual(months[-1]["days"], 31)

    def test_month_categories_reconcile_with_month_spend(self):
        for month in self.payload["months"]:
            with self.subTest(month=month["key"]):
                self.assertEqual(
                    sum(category["spend_minor"] for category in month["categories"]),
                    month["spend_minor"],
                )

    def test_income_and_spend_are_aggregated_from_journal(self):
        january = self.payload["months"][0]
        self.assertEqual(
            january["income_minor"],
            dashboard_api.SEED_SALARY_MINOR
            + sum(amount for _, _, amount, _ in dashboard_api.SEED_INVOICES),
        )
        self.assertGreater(january["spend_minor"], 0)
        self.assertEqual(
            january["saved_minor"], january["income_minor"] - january["spend_minor"]
        )
        rent = next(c for c in january["categories"] if c["key"] == "rent")
        self.assertEqual(rent["spend_minor"], 180000)

    def test_net_worth_grows_and_matches_account_balances(self):
        months = self.payload["months"]
        self.assertGreater(months[-1]["net_worth_minor"], months[0]["net_worth_minor"])
        balances = sum(account["balance_minor"] for account in self.payload["accounts"])
        self.assertEqual(balances, months[-1]["net_worth_minor"])
        self.assertEqual(
            [account["type"] for account in self.payload["accounts"]],
            ["checking", "savings", "investments", "credit"],
        )

    def test_transactions_exclude_other_owners(self):
        foreign_checking = self.ledger.create_account(
            "other-owner", "USD", "checking"
        )
        foreign_clearing = self.ledger.create_account(
            "other-owner", "USD", "opening", allow_negative=True
        )
        self.ledger.post(
            "foreign-private-transaction",
            "CONFIDENTIAL OTHER CUSTOMER DESCRIPTION",
            [
                (foreign_checking, 2500),
                (foreign_clearing, -2500),
            ],
        )

        transactions = dashboard_api._build_transactions(self.conn)

        self.assertNotIn(
            "CONFIDENTIAL OTHER CUSTOMER DESCRIPTION",
            [item["description"] for item in transactions],
        )

    def test_recent_activity_is_classified(self):
        recent = self.payload["recent"]
        self.assertTrue(recent)
        self.assertLessEqual(len(recent), 6)
        directions = {item["direction"] for item in recent}
        self.assertTrue(directions <= {"in", "out", "transfer"})
        self.assertGreaterEqual(recent[0]["date"], recent[-1]["date"])

    def test_seed_is_idempotent(self):
        before = len(self.ledger.accounts_for_owner(dashboard_api.OWNER_REF))
        self.assertFalse(dashboard_api.seed_demo(self.ledger, self.db_path, today=TODAY))
        self.assertEqual(len(self.ledger.accounts_for_owner(dashboard_api.OWNER_REF)), before)

    def test_ledger_integrity_after_seed(self):
        report = self.ledger.verify_integrity()
        self.assertTrue(report["ok"])
        self.assertGreater(report["transactions"], 0)


class EmptyLedgerTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.db_path = str(Path(self._tmp.name) / "empty.db")
        ledger = FinancialLedger(self.db_path)
        ledger.close()
        self.conn = sqlite3.connect("file:{}?mode=ro".format(self.db_path), uri=True)
        self.conn.row_factory = sqlite3.Row
        self.addCleanup(self.conn.close)


    def test_account_without_journal_entries_is_not_activity(self):
        ledger = FinancialLedger(self.db_path)
        ledger.create_account(dashboard_api.OWNER_REF, "USD", "checking")
        ledger.close()
        payload = dashboard_api.build_dashboard(self.conn, now=NOW)
        self.assertFalse(payload["has_activity"])
        self.assertEqual(payload["accounts"][0]["balance_minor"], 0)

    def test_foreign_owner_bill_key_does_not_mark_dashboard_bill_paid(self):
        bill_id = next(
            bill["id"] for bill in dashboard_api.build_bills(NOW)
            if bill["vendor"] == "Brightline Properties"
        )
        ledger = FinancialLedger(self.db_path)
        try:
            checking = ledger.create_account("other-owner", "USD", "checking")
            rent = ledger.create_account("other-owner", "USD", "rent")
            opening = ledger.create_account(
                "other-owner", "USD", "opening", allow_negative=True
            )
            ledger.post(
                "foreign-owner-opening-funds",
                "Foreign owner's opening funds",
                [(checking, 180000), (opening, -180000)],
            )
            ledger.post(
                bill_id,
                "Foreign owner's bill payment",
                [(checking, -180000), (rent, 180000)],
            )
        finally:
            ledger.close()

        self.assertNotIn(bill_id, dashboard_api._paid_bill_keys(self.conn))
    def test_dashboard_request_rejects_duplicate_json_fields(self):
        with self.assertRaisesRegex(ValueError, "duplicate JSON object key"):
            json.loads(
                '{"from":"checking","from":"credit"}',
                object_pairs_hook=dashboard_api.DashboardHandler._reject_duplicate_json_keys,
            )
    def test_empty_ledger_reports_zeroes_and_empty_lists(self):
        payload = dashboard_api.build_dashboard(self.conn, now=NOW)
        self.assertFalse(payload["has_activity"])
        self.assertEqual(len(payload["months"]), 12)
        self.assertEqual(payload["totals"]["net_worth_minor"], 0)
        self.assertEqual(payload["totals"]["spend_minor"], 0)
        self.assertEqual(payload["accounts"], [])
        self.assertEqual(payload["recent"], [])


if __name__ == "__main__":
    unittest.main()
