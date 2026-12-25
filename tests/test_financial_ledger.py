import os
import stat
import tempfile
import unittest
from pathlib import Path

from financial_ledger import (
    FinancialLedger, IdempotencyConflict, InsufficientFunds, LedgerError,
)


class FinancialLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "financial-ledger.sqlite3"
        self.ledger = FinancialLedger(self.path)
        self.usd_a = self.ledger.create_account("customer-a", "USD")
        self.usd_b = self.ledger.create_account("customer-b", "USD")
        self.jpy_a = self.ledger.create_account("customer-a", "JPY")
        self.jpy_b = self.ledger.create_account("customer-b", "JPY")
        self.usd_clearing = self.ledger.create_account(
            "ledger-clearing", "USD", "clearing", allow_negative=True
        )
        self.jpy_clearing = self.ledger.create_account(
            "ledger-clearing", "JPY", "clearing", allow_negative=True
        )

    def tearDown(self):
        self.ledger.close()
        self.temp.cleanup()

    def test_integrity_audit_accepts_balanced_journal_and_reports_counts(self):
        self.ledger.post("audit-usd", "Audit USD entry", [
            (self.usd_a, 1250), (self.usd_clearing, -1250),
        ])
        self.ledger.post("audit-jpy", "Audit JPY entry", [
            (self.jpy_a, 5000), (self.jpy_clearing, -5000),
        ])
        result = self.ledger.verify_integrity()
        self.assertEqual(result, {
            "ok": True,
            "accounts": 6,
            "transactions": 2,
            "entries": 4,
        })

    def test_integrity_audit_detects_unbalanced_journal_tampering(self):
        self.ledger.post("audit-tamper", "Tamper test", [
            (self.usd_a, 100), (self.usd_clearing, -100),
        ])
        self.ledger._db.execute("DROP TRIGGER journal_entries_no_update")
        self.ledger._db.execute(
            "UPDATE journal_entries SET amount_minor=amount_minor+1 "
            "WHERE transaction_id=(SELECT transaction_id FROM journal_transactions "
            "WHERE idempotency_key='audit-tamper') AND account_id=?",
            (self.usd_a,),
        )
        with self.assertRaisesRegex(LedgerError, "does not balance"):
            self.ledger.verify_integrity()

    def test_integrity_audit_detects_balanced_journal_content_tampering(self):
        self.ledger.post("audit-content", "Content test", [
            (self.usd_a, 100), (self.usd_clearing, -100),
        ])
        self.ledger._db.execute("DROP TRIGGER journal_entries_no_update")
        self.ledger._db.execute(
            "UPDATE journal_entries SET amount_minor=amount_minor+1 "
            "WHERE transaction_id=(SELECT transaction_id FROM journal_transactions "
            "WHERE idempotency_key='audit-content') AND account_id=?",
            (self.usd_a,),
        )
        self.ledger._db.execute(
            "UPDATE journal_entries SET amount_minor=amount_minor-1 "
            "WHERE transaction_id=(SELECT transaction_id FROM journal_transactions "
            "WHERE idempotency_key='audit-content') AND account_id=?",
            (self.usd_clearing,),
        )
        with self.assertRaisesRegex(LedgerError, "content hash mismatch"):
            self.ledger.verify_integrity()

    def test_journal_records_are_append_only(self):
        transaction_id = self.ledger.post("immutable", "Immutable journal", [
            (self.usd_a, 100), (self.usd_clearing, -100),
        ])
        with self.assertRaisesRegex(Exception, "append-only"):
            self.ledger._db.execute(
                "UPDATE journal_entries SET amount_minor=amount_minor+1 "
                "WHERE transaction_id=?", (transaction_id,)
            )
        with self.assertRaisesRegex(Exception, "append-only"):
            self.ledger._db.execute(
                "DELETE FROM journal_entries WHERE transaction_id=?",
                (transaction_id,),
            )
        with self.assertRaisesRegex(Exception, "append-only"):
            self.ledger._db.execute(
                "UPDATE journal_transactions SET description='rewritten' "
                "WHERE transaction_id=?", (transaction_id,)
            )
        with self.assertRaisesRegex(Exception, "append-only"):
            self.ledger._db.execute(
                "DELETE FROM journal_transactions WHERE transaction_id=?",
                (transaction_id,),
            )
        self.assertEqual(self.ledger.verify_integrity()["ok"], True)

    def test_usd_uses_cents_and_jpy_uses_whole_yen(self):
        self.assertEqual(self.ledger.currency("USD")["minor_unit_exponent"], 2)
        self.assertEqual(self.ledger.currency("JPY")["minor_unit_exponent"], 0)
        self.ledger.post("usd-opening", "USD opening entry", [
            (self.usd_a, 1250), (self.usd_clearing, -1250),
        ])
        self.ledger.post("jpy-opening", "JPY opening entry", [
            (self.jpy_a, 5000), (self.jpy_clearing, -5000),
        ])
        self.assertEqual(self.ledger.balance_minor(self.usd_a), 1250)
        self.assertEqual(self.ledger.balance_minor(self.jpy_a), 5000)

    def test_cannot_post_between_different_currencies(self):
        with self.assertRaisesRegex(LedgerError, "cannot mix currencies"):
            self.ledger.post("mixed", "Invalid cross-currency posting", [
                (self.usd_a, 100), (self.jpy_b, -100),
            ])

    def test_each_transaction_must_balance(self):
        with self.assertRaisesRegex(LedgerError, "balance to zero"):
            self.ledger.post("unbalanced", "Invalid posting", [
                (self.usd_a, 100), (self.usd_b, -99),
            ])

    def test_negative_balance_is_rejected_atomically(self):
        before = self.ledger.balance_minor(self.usd_a)
        with self.assertRaises(InsufficientFunds):
            self.ledger.post("overspend", "Attempted overdraft", [
                (self.usd_a, -1), (self.usd_b, 1),
            ])
        self.assertEqual(self.ledger.balance_minor(self.usd_a), before)
        self.assertEqual(self.ledger.balance_minor(self.usd_b), 0)

    def test_idempotency_returns_original_transaction(self):
        self.ledger.post("opening", "Opening balance", [
            (self.usd_a, 900), (self.usd_clearing, -900),
        ])
        entries = [(self.usd_a, -900), (self.usd_b, 900)]
        first = self.ledger.post("same-request", "Transfer", entries)
        second = self.ledger.post("same-request", "Transfer", entries)
        self.assertEqual(first, second)
        self.assertEqual(self.ledger.balance_minor(self.usd_a), 0)
        self.assertEqual(self.ledger.balance_minor(self.usd_b), 900)

    def test_reused_idempotency_key_with_different_content_is_rejected(self):
        self.ledger.post("opening", "Opening balance", [
            (self.usd_a, 900), (self.usd_clearing, -900),
        ])
        self.ledger.post("same-request", "Transfer", [
            (self.usd_a, -900), (self.usd_b, 900),
        ])
        with self.assertRaises(IdempotencyConflict):
            self.ledger.post("same-request", "Different transfer", [
                (self.usd_a, -800), (self.usd_b, 800),
            ])

    def test_currency_metadata_cannot_be_silently_changed(self):
        with self.assertRaisesRegex(LedgerError, "different metadata"):
            self.ledger.register_currency("USD", 0, "fiat")

    def test_database_persists_accounts_and_journal(self):
        self.ledger.post("persistent", "Persistent entry", [
            (self.usd_a, 250), (self.usd_clearing, -250),
        ])
        self.ledger.close()
        self.ledger = FinancialLedger(self.path)
        self.assertEqual(self.ledger.balance_minor(self.usd_a), 250)
        self.assertEqual(len(self.ledger.journal(self.usd_a)), 1)

    def test_explicit_empty_account_id_is_rejected_instead_of_replaced(self):
        for account_id in ("", "   ", 0, False):
            with self.subTest(account_id=account_id):
                with self.assertRaisesRegex(LedgerError, "account ID"):
                    self.ledger.create_account(
                        "customer-a", "USD", account_id=account_id
                    )

    def test_owner_account_listing_is_scoped(self):
        accounts = self.ledger.accounts_for_owner("customer-a")
        self.assertEqual(
            {item["account_id"] for item in accounts},
            {self.usd_a, self.jpy_a},
        )
        self.assertTrue(all(item["owner_ref"] == "customer-a" for item in accounts))

    def test_statement_is_owner_scoped_and_returns_exact_balance(self):
        self.ledger.post("statement-fund", "Fund statement account", [
            (self.usd_a, 3456), (self.usd_clearing, -3456),
        ])
        statement = self.ledger.statement_for_owner("customer-a", self.usd_a)
        self.assertEqual(statement["account"]["account_id"], self.usd_a)
        self.assertEqual(statement["account"]["currency_code"], "USD")
        self.assertEqual(statement["balance_minor"], 3456)
        self.assertEqual(len(statement["entries"]), 1)
        with self.assertRaisesRegex(LedgerError, "not owned"):
            self.ledger.statement_for_owner("customer-b", self.usd_a)
        with self.assertRaisesRegex(LedgerError, "not owned"):
            self.ledger.account_for_owner("customer-b", self.usd_a)

    def test_internal_transfer_checks_owner_and_preserves_balances(self):
        self.ledger.post("fund-a", "Fund source account", [
            (self.usd_a, 1200), (self.usd_clearing, -1200),
        ])
        transaction_id = self.ledger.transfer(
            "customer-a", self.usd_a, self.usd_b, 700, "transfer-1"
        )
        self.assertTrue(transaction_id)
        self.assertEqual(self.ledger.balance_minor(self.usd_a), 500)
        self.assertEqual(self.ledger.balance_minor(self.usd_b), 700)
        self.assertEqual(
            self.ledger.transfer(
                "customer-a", self.usd_a, self.usd_b, 700, "transfer-1"
            ),
            transaction_id,
        )
        self.assertEqual(self.ledger.balance_minor(self.usd_a), 500)
        self.assertEqual(self.ledger.balance_minor(self.usd_b), 700)

    def test_internal_transfer_rejects_clearing_and_overdraft_destinations(self):
        self.ledger.post("fund-a", "Fund source account", [
            (self.usd_a, 1200), (self.usd_clearing, -1200),
        ])
        overdraft_destination = self.ledger.create_account(
            "special-purpose", "USD", "suspense", allow_negative=True
        )
        mixed_case_clearing = self.ledger.create_account(
            "special-purpose", "USD", "Clearing"
        )

        for destination in (
            self.usd_clearing, overdraft_destination, mixed_case_clearing
        ):
            with self.subTest(destination=destination):
                with self.assertRaisesRegex(
                    LedgerError, "destination account is not eligible"
                ):
                    self.ledger.transfer(
                        "customer-a", self.usd_a, destination, 100,
                        "protected-destination-" + destination,
                    )

        self.assertEqual(self.ledger.balance_minor(self.usd_a), 1200)
        self.assertEqual(self.ledger.balance_minor(self.usd_clearing), -1200)
        self.assertEqual(self.ledger.balance_minor(overdraft_destination), 0)
        self.assertEqual(self.ledger.balance_minor(mixed_case_clearing), 0)

    def test_internal_transfer_rejects_unauthorized_source(self):
        self.ledger.post("fund-a", "Fund source account", [
            (self.usd_a, 1200), (self.usd_clearing, -1200),
        ])
        with self.assertRaisesRegex(LedgerError, "not owned"):
            self.ledger.transfer(
                "customer-b", self.usd_a, self.usd_b, 100, "unauthorized-transfer"
            )
        self.assertEqual(self.ledger.balance_minor(self.usd_a), 1200)
        self.assertEqual(self.ledger.balance_minor(self.usd_b), 0)

    def test_internal_transfer_rejects_currency_mismatch_and_overdraft(self):
        self.ledger.post("fund-a", "Fund source account", [
            (self.usd_a, 100), (self.usd_clearing, -100),
        ])
        with self.assertRaisesRegex(LedgerError, "mix currencies"):
            self.ledger.transfer(
                "customer-a", self.usd_a, self.jpy_b, 1, "cross-currency"
            )
        with self.assertRaises(InsufficientFunds):
            self.ledger.transfer(
                "customer-a", self.usd_a, self.usd_b, 101, "overdraft-transfer"
            )
        self.assertEqual(self.ledger.balance_minor(self.usd_a), 100)
        self.assertEqual(self.ledger.balance_minor(self.usd_b), 0)

    def test_account_balance_cannot_overflow_signed_64_bit_range(self):
        maximum = 2**63 - 1
        self.ledger.post("max-balance", "Maximum supported balance", [
            (self.usd_a, maximum), (self.usd_clearing, -maximum),
        ])
        with self.assertRaisesRegex(LedgerError, "account-balance range"):
            self.ledger.post("overflow", "Overflow attempt", [
                (self.usd_a, 1), (self.usd_clearing, -1),
            ])
        self.assertEqual(self.ledger.balance_minor(self.usd_a), maximum)
        self.assertEqual(self.ledger.balance_minor(self.usd_clearing), -maximum)

    def test_internal_transfer_rejects_invalid_amount(self):
        for amount in (0, -1, True, 1.5):
            with self.subTest(amount=amount):
                with self.assertRaises(LedgerError):
                    self.ledger.transfer(
                        "customer-a", self.usd_a, self.usd_b, amount,
                        "invalid-" + repr(amount),
                    )

    @unittest.skipUnless(os.name == "posix", "POSIX file permissions")
    def test_database_file_is_created_with_private_permissions(self):
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)

    def test_database_parent_directory_is_created(self):
        nested = self.path.parent / "nested" / "ledger.sqlite3"
        ledger = FinancialLedger(nested)
        try:
            self.assertTrue(nested.is_file())
        finally:
            ledger.close()

    @unittest.skipUnless(hasattr(os, "symlink"), "symlink support")
    def test_symlinked_database_path_is_rejected(self):
        link = self.path.parent / "ledger-link.sqlite3"
        link.symlink_to(self.path)
        with self.assertRaisesRegex(LedgerError, "symbolic link"):
            FinancialLedger(link)

    def test_amounts_must_be_integers_not_floats_or_booleans(self):
        for index, amount in enumerate((1.5, True, 0)):
            with self.subTest(amount=amount):
                with self.assertRaises(LedgerError):
                    self.ledger.post("bad-" + str(index), "Invalid amount", [
                        (self.usd_a, amount), (self.usd_b, -amount),
                    ])


    def test_batch_posting_is_atomic_and_replay_is_idempotent(self):
        postings = [
            ("batch-one", "First batch transfer", [
                (self.usd_a, 100), (self.usd_clearing, -100),
            ]),
            ("batch-two", "Second batch transfer", [
                (self.usd_b, 200), (self.usd_clearing, -200),
            ]),
        ]

        first = self.ledger.post_batch(postings)
        second = self.ledger.post_batch(postings)

        self.assertEqual(first, second)
        self.assertEqual(self.ledger.balance_minor(self.usd_a), 100)
        self.assertEqual(self.ledger.balance_minor(self.usd_b), 200)
        self.assertEqual(self.ledger.verify_integrity()["transactions"], 2)

    def test_batch_rolls_back_earlier_postings_on_later_idempotency_conflict(self):
        self.ledger.post("reserved-key", "Original posting", [
            (self.usd_b, 50), (self.usd_clearing, -50),
        ])

        with self.assertRaises(IdempotencyConflict):
            self.ledger.post_batch([
                ("batch-before-conflict", "Posting before conflict", [
                    (self.usd_a, 100), (self.usd_clearing, -100),
                ]),
                ("reserved-key", "Different content", [
                    (self.usd_b, -50), (self.usd_clearing, 50),
                ]),
            ])

        self.assertEqual(self.ledger.balance_minor(self.usd_a), 0)
        self.assertEqual(self.ledger.balance_minor(self.usd_b), 50)
        self.assertEqual(
            [entry["idempotency_key"] for entry in self.ledger.journal(self.usd_a)],
            [],
        )
        self.assertEqual(self.ledger.verify_integrity()["transactions"], 1)


if __name__ == "__main__":
    unittest.main()
