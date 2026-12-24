import unittest

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from consensus import make_round_change
from engine import ConsensusEngine


class ObserverRoundChangeTests(unittest.TestCase):
    def setUp(self):
        self.keys = [Ed25519PrivateKey.generate() for _ in range(4)]
        self.validators = [
            {
                "public_key": key.public_key().public_bytes_raw().hex(),
                "voting_power": 1,
            }
            for key in self.keys
        ]
        self.chain_id = "butter-bank-observer-round-test"
        self.engine = ConsensusEngine(
            None,
            lambda block: None,
            validators=self.validators,
            chain_id=self.chain_id,
            initial_height=1,
        )

    def certificate(self, target_round):
        return [
            make_round_change(
                key,
                self.chain_id,
                1,
                target_round,
                self.engine.validator_set_hash,
            )
            for key in self.keys[:3]
        ]

    def test_observer_rejects_round_regression(self):
        self.assertEqual(self.engine.advance_round(self.certificate(3)), 3)

        with self.assertRaises(ValueError):
            self.engine.advance_round(self.certificate(2))

        self.assertEqual(self.engine.round, 3)


if __name__ == "__main__":
    unittest.main()
