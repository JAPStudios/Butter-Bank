import tempfile
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from admission import issuer_set_hash, sign_admission
from bft_chain import BFTChain
from consensus import make_vote, select_proposer, validator_set_hash
from financial_ledger import FinancialLedger
from milkchain_ledger import apply_finalized_block
from node import signing_bytes


class MilkchainBFTLedgerIntegrationTests(unittest.TestCase):
    def test_real_bft_finalization_posts_transfer_once(self):
        with tempfile.TemporaryDirectory() as directory:
            issuers = [Ed25519PrivateKey.generate() for _ in range(4)]
            issuer_public = [
                key.public_key().public_bytes_raw().hex() for key in issuers
            ]
            validator_keys = [Ed25519PrivateKey.generate() for _ in range(4)]
            chain_id = "butter-biscuits-ledger-integration"
            issuer_hash = issuer_set_hash(issuer_public)
            certificates = []
            for key in validator_keys:
                validator_public = key.public_key().public_bytes_raw().hex()
                certificates.append({
                    "chain_id": chain_id,
                    "validator_public_key": validator_public,
                    "issued_epoch": 1,
                    "expires_epoch": 100,
                    "issuer_set_hash": issuer_hash,
                    "signatures": [
                        sign_admission(
                            issuer, chain_id, validator_public, 1, 100, issuer_hash
                        )
                        for issuer in issuers[:3]
                    ],
                })

            sender_key = Ed25519PrivateKey.generate()
            recipient_key = Ed25519PrivateKey.generate()
            sender = sender_key.public_key().public_bytes_raw().hex()
            recipient = recipient_key.public_key().public_bytes_raw().hex()
            cfg = {
                "chain_id": chain_id,
                "symbol": "Biscuits",
                "decimals": 0,
                "consensus": "bft",
                "difficulty": 1,
                "block_reward": 0,
                "genesis_allocations": {sender: 1000},
                "admission_epoch": 10,
                "admission_issuers": issuer_public,
                "admission_certificates": certificates,
                "peers": [],
            }
            chain = BFTChain(cfg, Path(directory) / "chain.json")
            transaction = {
                "chain_id": chain_id,
                "sender": sender,
                "recipient": recipient,
                "amount": 125,
                "fee": 0,
                "nonce": 1,
            }
            transaction["signature"] = sender_key.sign(
                signing_bytes(transaction)
            ).hex()
            accepted, message = chain.add_tx(transaction)
            self.assertTrue(accepted, message)

            proposer = select_proposer(chain.validators, 1, 0)
            block = chain.build_proposal(proposer)
            keys_by_public = {
                key.public_key().public_bytes_raw().hex(): key
                for key in validator_keys
            }
            votes = [
                make_vote(
                    keys_by_public[item["public_key"]],
                    chain_id,
                    1,
                    0,
                    "precommit",
                    block["hash"],
                    validator_set_hash(chain.validators),
                )
                for item in chain.validators[:3]
            ]
            accepted, message = chain.accept_finalized_block(block, 0, votes)
            self.assertTrue(accepted, message)
            self.assertTrue(chain.valid_chain(chain.blocks))

            ledger = FinancialLedger(Path(directory) / "ledger.sqlite3")
            try:
                ledger.register_currency("BIS", 0, "crypto")
                sender_account = ledger.create_account("sender", "BIS")
                recipient_account = ledger.create_account("recipient", "BIS")
                clearing = ledger.create_account(
                    "system", "BIS", "clearing", allow_negative=True
                )
                ledger.post("opening", "Opening BIS balance", [
                    (sender_account, 1000), (clearing, -1000),
                ])
                mapping = {
                    sender: sender_account,
                    recipient: recipient_account,
                }
                first = apply_finalized_block(
                    ledger, chain, 1, "BIS", mapping.__getitem__
                )
                second = apply_finalized_block(
                    ledger, chain, 1, "BIS", mapping.__getitem__
                )
                self.assertEqual(first, second)
                self.assertEqual(ledger.balance_minor(sender_account), 875)
                self.assertEqual(ledger.balance_minor(recipient_account), 125)
            finally:
                ledger.close()


if __name__ == "__main__":
    unittest.main()
