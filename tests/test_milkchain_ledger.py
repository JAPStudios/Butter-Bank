import tempfile
import unittest
from pathlib import Path

from financial_ledger import FinancialLedger, LedgerError
from milkchain_ledger import MilkchainSettlementError, apply_finalized_block


class FakeFinalizedChain:
    id = "butter-biscuits-test"
    cfg = {"decimals": 0}

    def __init__(self, block):
        self.blocks = [{"height": 0}, block]

    def valid_chain(self, blocks):
        return blocks == self.blocks[:len(blocks)]


class MilkchainLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ledger = FinancialLedger(Path(self.temp.name) / "ledger.sqlite3")
        self.ledger.register_currency("BIS", 0, "crypto")
        self.sender = "11" * 32
        self.recipient = "22" * 32
        self.sender_account = self.ledger.create_account("sender", "BIS")
        self.recipient_account = self.ledger.create_account("recipient", "BIS")
        self.clearing = self.ledger.create_account(
            "system", "BIS", "clearing", allow_negative=True
        )
        self.ledger.post("opening-bis", "Opening BIS balance", [
            (self.sender_account, 500), (self.clearing, -500),
        ])
        self.tx = {
            "chain_id": FakeFinalizedChain.id,
            "sender": self.sender,
            "recipient": self.recipient,
            "amount": 125,
            "fee": 0,
            "nonce": 1,
            "signature": "test-signature",
        }
        self.block = {
            "height": 1,
            "transactions": [
                {"type": "coinbase", "recipient": "33" * 32, "amount": 0},
                self.tx,
            ],
            "commit_certificate": [{"vote": "verified-by-chain"}],
        }
        self.chain = FakeFinalizedChain(self.block)
        self.mapping = {
            self.sender: self.sender_account,
            self.recipient: self.recipient_account,
        }

    def tearDown(self):
        self.ledger.close()
        self.temp.cleanup()

    def apply_block(self, chain=None, code="BIS"):
        return apply_finalized_block(
            self.ledger, chain or self.chain, 1, code,
            lambda address: self.mapping[address],
        )

    def test_finalized_transfer_posts_balanced_crypto_entries(self):
        result = self.apply_block()
        self.assertEqual(len(result), 1)
        self.assertEqual(self.ledger.balance_minor(self.sender_account), 375)
        self.assertEqual(self.ledger.balance_minor(self.recipient_account), 125)
        self.assertEqual(self.ledger.currency("BIS")["asset_class"], "crypto")

    def test_reapplying_same_finalized_block_is_idempotent(self):
        first = self.apply_block()
        second = self.apply_block()
        self.assertEqual(first, second)
        self.assertEqual(self.ledger.balance_minor(self.sender_account), 375)
        self.assertEqual(self.ledger.balance_minor(self.recipient_account), 125)

    def test_later_transfer_failure_rolls_back_entire_finalized_block(self):
        later = dict(self.tx)
        later["amount"] = 400
        later["nonce"] = 2
        self.block["transactions"].append(later)

        with self.assertRaises(LedgerError):
            self.apply_block()

        self.assertEqual(self.ledger.balance_minor(self.sender_account), 500)
        self.assertEqual(self.ledger.balance_minor(self.recipient_account), 0)
        self.assertEqual(
            [entry["description"] for entry in self.ledger.journal(self.sender_account)],
            ["Opening BIS balance"],
        )

    def test_multi_transfer_block_commits_and_replays_as_one_batch(self):
        later = dict(self.tx)
        later["amount"] = 75
        later["nonce"] = 2
        self.block["transactions"].append(later)

        first = self.apply_block()
        second = self.apply_block()

        self.assertEqual(len(first), 2)
        self.assertEqual(first, second)
        self.assertEqual(self.ledger.balance_minor(self.sender_account), 300)
        self.assertEqual(self.ledger.balance_minor(self.recipient_account), 200)

    def test_fiat_asset_is_rejected(self):
        with self.assertRaisesRegex(MilkchainSettlementError, "crypto ledger asset"):
            self.apply_block(code="USD")

    def test_ledger_asset_precision_must_match_chain_decimals(self):
        self.ledger.register_currency("BIS8", 8, "crypto")
        with self.assertRaisesRegex(MilkchainSettlementError, "minor-unit exponent"):
            self.apply_block(code="BIS8")

    def test_unfinalized_or_invalid_chain_prefix_is_rejected(self):
        block = dict(self.block)
        block.pop("commit_certificate")
        chain = FakeFinalizedChain(block)
        with self.assertRaisesRegex(MilkchainSettlementError, "commit certificate"):
            self.apply_block(chain=chain)

        class InvalidChain(FakeFinalizedChain):
            def valid_chain(self, blocks):
                return False

        with self.assertRaisesRegex(MilkchainSettlementError, "prefix failed validation"):
            self.apply_block(chain=InvalidChain(self.block))

    def test_wrong_asset_mapping_is_rejected(self):
        fiat_account = self.ledger.create_account("fiat-recipient", "USD")
        self.mapping[self.recipient] = fiat_account
        with self.assertRaisesRegex(MilkchainSettlementError, "configured Milkchain asset"):
            self.apply_block()

    def test_nonzero_user_fee_is_rejected(self):
        self.tx["fee"] = 1
        with self.assertRaisesRegex(MilkchainSettlementError, "fees are not supported"):
            self.apply_block()
        self.assertEqual(self.ledger.balance_minor(self.sender_account), 500)

    def test_unknown_address_mapping_fails_without_posting(self):
        self.mapping.pop(self.recipient)
        with self.assertRaises(KeyError):
            self.apply_block()
        self.assertEqual(self.ledger.balance_minor(self.sender_account), 500)


if __name__ == "__main__":
    unittest.main()
