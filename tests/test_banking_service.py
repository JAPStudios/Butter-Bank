"""Regression tests for the authenticated BankingService boundary."""

import tempfile
import unittest
from pathlib import Path

from banking_service import AuthenticationError, BankingService
from financial_ledger import AccountAccessDenied, FinancialLedger


class BankingServiceAuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.ledger = FinancialLedger(str(Path(self.temp_dir.name) / "ledger.sqlite"))
        self.customer_account = self.ledger.create_account(
            "customer-1", "USD", "deposit", account_id="customer-1-deposit"
        )
        self.other_account = self.ledger.create_account(
            "customer-2", "USD", "deposit", account_id="customer-2-deposit"
        )
        self.funding_account = self.ledger.create_account(
            "system", "USD", "clearing", allow_negative=True,
            account_id="system-clearing",
        )
        self.ledger.post(
            "test-opening-customer-1",
            "Test opening balance",
            [(self.funding_account, -2500), (self.customer_account, 2500)],
        )
        self.service = BankingService(
            self.ledger,
            lambda credential: {
                "token-customer-1": "customer-1",
                "token-customer-2": "customer-2",
            }.get(credential),
        )

    def tearDown(self):
        self.ledger.close()
        self.temp_dir.cleanup()

    def test_invalid_credential_cannot_open_account(self):
        with self.assertRaises(AuthenticationError):
            self.service.open_account("invalid-token", "USD")

    def test_owner_can_read_only_their_own_accounts(self):
        accounts = self.service.accounts("token-customer-1")
        self.assertEqual([self.customer_account], [item["account_id"] for item in accounts])

        with self.assertRaises(AccountAccessDenied):
            self.service.statement(
                "token-customer-1", self.other_account
            )

    def test_owner_can_read_their_own_statement(self):
        statement = self.service.statement(
            "token-customer-1", self.customer_account
        )
        self.assertEqual(2500, statement["balance_minor"])
        self.assertEqual("customer-1", statement["account"]["owner_ref"])

    def test_transfer_is_idempotent_for_the_authenticated_owner(self):
        destination = self.ledger.create_account(
            "customer-1", "USD", "deposit", account_id="customer-1-savings"
        )
        first = self.service.transfer(
            "token-customer-1", self.customer_account, destination,
            500, "transfer-001",
        )
        second = self.service.transfer(
            "token-customer-1", self.customer_account, destination,
            500, "transfer-001",
        )
        self.assertEqual(first, second)
        self.assertEqual(2000, self.ledger.balance_minor(self.customer_account))
        self.assertEqual(500, self.ledger.balance_minor(destination))

    def test_cross_owner_source_transfer_is_rejected(self):
        with self.assertRaises(AccountAccessDenied):
            self.service.transfer(
                "token-customer-1", self.other_account, self.customer_account,
                100, "transfer-cross-owner",
            )


if __name__ == "__main__":
    unittest.main()
