import unittest

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from consensus import make_proposal, make_vote, validator_set_hash, verify_proposal, verify_vote


class MilkchainConsensusTests(unittest.TestCase):
    def setUp(self):
        self.private_key = Ed25519PrivateKey.generate()
        public_key = self.private_key.public_key().public_bytes_raw().hex()
        self.validators = [{"public_key": public_key, "voting_power": 1}]
        self.chain_id = "butter-bank-test-chain"
        self.validators_hash = validator_set_hash(self.validators)
        self.block_hash = "ab" * 32

    def test_signed_proposal_verifies_for_authorized_validator(self):
        proposal = make_proposal(
            self.private_key, self.chain_id, 1, 0,
            self.block_hash, self.validators_hash,
        )
        self.assertTrue(verify_proposal(proposal, self.validators, self.chain_id))

    def test_proposal_rejects_wrong_chain_id(self):
        proposal = make_proposal(
            self.private_key, self.chain_id, 1, 0,
            self.block_hash, self.validators_hash,
        )
        self.assertFalse(verify_proposal(proposal, self.validators, "other-chain"))

    def test_signed_prevote_verifies_for_validator(self):
        vote = make_vote(
            self.private_key, self.chain_id, 1, 0, "prevote",
            self.block_hash, self.validators_hash,
        )
        self.assertTrue(verify_vote(vote, self.validators, self.chain_id))


if __name__ == "__main__":
    unittest.main()
