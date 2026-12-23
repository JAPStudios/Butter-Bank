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
        invoice_income = sum(amount for _, _, amount, _ in dashboard_api.SEED_INVOICES)
        self.assertEqual(january["income_minor"], dashboard_api.SEED_SALARY_MINOR + invoice_income)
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


class FoundSectionsTests(unittest.TestCase):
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

    def test_pockets_match_account_balances_with_masked_numbers(self):
        pockets = self.payload["pockets"]
        self.assertEqual(
            [pocket["key"] for pocket in pockets],
            ["checking", "savings", "investments", "credit"],
        )
        for pocket in pockets:
            self.assertRegex(pocket["mask"], r"^\d{4}$")
            self.assertEqual(pocket["routing"], dashboard_api.ROUTING_NUMBER)
        balances = {pocket["key"]: pocket["balance_minor"] for pocket in pockets}
        accounts = {account["type"]: account["balance_minor"] for account in self.payload["accounts"]}
        self.assertEqual(balances, accounts)

    def test_transactions_carry_category_pocket_and_direction(self):
        transactions = self.payload["transactions"]
        self.assertTrue(transactions)
        self.assertLessEqual(len(transactions), 60)
        rent = next(item for item in transactions if item["description"] == "Brightline Properties")
        self.assertEqual(rent["category"], "rent")
        self.assertEqual(rent["direction"], "out")
        self.assertEqual(rent["pocket"], "Primary")
        salary = next(item for item in transactions if item["description"] == "Salary")
        self.assertEqual(salary["direction"], "in")
        transfer = next(item for item in transactions if item["description"] == "Transfer to savings")
        self.assertEqual(transfer["direction"], "transfer")
        self.assertEqual(transfer["destination"], "Taxes")

    def test_invoices_are_the_invoice_income_postings(self):
        invoices = self.payload["invoices"]
        self.assertEqual(len(invoices), 12)
        self.assertTrue(all(invoice["status"] == "paid" for invoice in invoices))
        self.assertIn("Sarah Whitfield", {invoice["client"] for invoice in invoices})
        self.assertTrue(all(invoice["amount_minor"] > 0 for invoice in invoices))

    def test_bills_are_scheduled_sorted_and_unpaid(self):
        bills = self.payload["bills"]
        self.assertEqual(len(bills), len(dashboard_api.SEED_BILLS))
        self.assertTrue(all(bill["status"] == "due" for bill in bills))
        self.assertEqual(bills, sorted(bills, key=lambda bill: bill["due"]))
        self.assertGreaterEqual(bills[0]["due"], NOW.date().isoformat())

    def test_contractors_and_cards_are_derived_from_the_ledger(self):
        contractors = self.payload["contractors"]
        self.assertEqual({item["name"] for item in contractors}, {"Marcus Lee", "Priya Raman"})
        self.assertGreater(contractors[0]["paid_minor"], 0)
        cards = self.payload["cards"]
        self.assertEqual([card["id"] for card in cards], ["card-debit", "card-credit"])
        self.assertEqual(cards[1]["limit_minor"], dashboard_api.CREDIT_LIMIT_MINOR)
        self.assertGreater(cards[1]["spent_minor"], 0)

    def test_tax_estimate_uses_ledger_profit(self):
        tax = self.payload["tax"]
        self.assertEqual(tax["profit_minor"], tax["income_minor"] - tax["deductible_minor"])
        self.assertEqual(
            tax["estimate_minor"],
            max(0, round(tax["profit_minor"] * dashboard_api.TAX_RATE_PCT / 100)),
        )
        savings = next(pocket for pocket in self.payload["pockets"] if pocket["key"] == "savings")
        self.assertEqual(tax["set_aside_minor"], savings["balance_minor"])


class LedgerActionTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.db_path = str(Path(self._tmp.name) / "ledger.db")
        self.ledger = FinancialLedger(self.db_path)
        self.addCleanup(self.ledger.close)
        dashboard_api.seed_demo(self.ledger, self.db_path, today=TODAY)

    def dashboard(self):
        conn = sqlite3.connect("file:{}?mode=ro".format(self.db_path), uri=True)
        conn.row_factory = sqlite3.Row
        try:
            return dashboard_api.build_dashboard(conn, now=NOW)
        finally:
            conn.close()

    def test_move_money_transfers_between_pockets(self):
        before = {pocket["key"]: pocket["balance_minor"] for pocket in self.dashboard()["pockets"]}
        dashboard_api.move_money(self.db_path, "checking", "savings", 250000)
        after = {pocket["key"]: pocket["balance_minor"] for pocket in self.dashboard()["pockets"]}
        self.assertEqual(after["checking"], before["checking"] - 250000)
        self.assertEqual(after["savings"], before["savings"] + 250000)
        self.assertTrue(self.ledger.verify_integrity()["ok"])

    def test_move_money_rejects_invalid_requests(self):
        for source, destination, amount in (
            ("checking", "checking", 100),
            ("checking", "vault", 100),
            ("checking", "savings", 0),
            ("checking", "savings", "100"),
            ("checking", "savings", True),
        ):
            with self.subTest(source=source, destination=destination, amount=amount):
                with self.assertRaises(ValueError):
                    dashboard_api.move_money(self.db_path, source, destination, amount)

    def test_pay_bill_posts_once_and_marks_it_paid(self):
        bill = self.dashboard()["bills"][0]
        dashboard_api.pay_bill(self.db_path, bill["id"], now=NOW)
        paid = next(item for item in self.dashboard()["bills"] if item["id"] == bill["id"])
        self.assertEqual(paid["status"], "paid")
        with self.assertRaises(dashboard_api.IdempotencyConflict):
            dashboard_api.pay_bill(self.db_path, bill["id"], now=NOW)
        self.assertTrue(self.ledger.verify_integrity()["ok"])

    def test_pay_bill_rejects_unknown_bill(self):
        with self.assertRaises(LookupError):
            dashboard_api.pay_bill(self.db_path, "bill:unknown:2027-01", now=NOW)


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
