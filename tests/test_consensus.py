import io
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
import json
import threading
import urllib.request
import tempfile
from pathlib import Path
from unittest.mock import patch
from email.message import Message

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from consensus import (
    make_proposal,
    make_vote,
    make_round_change,
    select_proposer,
    validator_set_hash,
    MAX_ROUND,
    verify_commit_certificate,
    verify_prevote_certificate,
    verify_proposal,
    verify_vote,
    verify_round_change,
    verify_round_change_certificate,
)
from signer import ConsensusSigner
from engine import ConsensusEngine
from consensus_network import ConsensusHTTPServer, read_json_message, normalize_peer_fingerprints
from bft_node import bft_round_timeout_loop


def validator(power=1):
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes_raw().hex()
    return key, {"public_key": public, "voting_power": power}


class BFTPrimitiveTests(unittest.TestCase):
    def setUp(self):
        self.keys_and_records = [validator(power) for power in (2, 1, 1, 1)]
        self.validators = [record for _, record in self.keys_and_records]
        self.chain_id = "biscuits-testnet"
        self.block_hash = "ab" * 32
        self.set_hash = validator_set_hash(self.validators)

    def test_validator_set_rejects_duplicate_keys_and_zero_power(self):
        duplicate = [self.validators[0], self.validators[0]]
        with self.assertRaises(ValueError):
            validator_set_hash(duplicate)
        case_duplicate = [
            {"public_key": self.validators[0]["public_key"].lower(), "voting_power": 1},
            {"public_key": self.validators[0]["public_key"].upper(), "voting_power": 1},
        ]
        with self.assertRaises(ValueError):
            validator_set_hash(case_duplicate)
        invalid = [{"public_key": self.validators[0]["public_key"], "voting_power": 0}]
        with self.assertRaises(ValueError):
            validator_set_hash(invalid)

    def test_proposal_signature_and_validator_membership(self):
        proposer = select_proposer(self.validators, 1, 0)
        proposer_key = next(key for key, record in self.keys_and_records
                            if record["public_key"] == proposer)
        proposal = make_proposal(
            proposer_key, self.chain_id, 1, 0,
            self.block_hash, self.set_hash,
        )
        self.assertTrue(verify_proposal(proposal, self.validators, self.chain_id))
        tampered = dict(proposal, block_hash="cd" * 32)
        self.assertFalse(verify_proposal(tampered, self.validators, self.chain_id))
        self.assertFalse(verify_proposal(
            dict(proposal, block_hash=proposal["block_hash"].upper()),
            self.validators, self.chain_id
        ))
        self.assertFalse(verify_proposal(
            dict(proposal, signature=proposal["signature"].upper()),
            self.validators, self.chain_id
        ))
        self.assertFalse(verify_proposal(proposal, self.validators, "other-chain"))

    def test_votes_are_domain_separated_and_signed(self):
        vote = make_vote(
            self.keys_and_records[0][0], self.chain_id, 1, 0,
            "precommit", self.block_hash, self.set_hash,
        )
        self.assertTrue(verify_vote(vote, self.validators, self.chain_id))
        self.assertFalse(verify_vote(dict(vote, step="prevote"), self.validators, self.chain_id))
        self.assertFalse(verify_vote(
            dict(vote, block_hash=vote["block_hash"].upper()),
            self.validators, self.chain_id
        ))


    def test_prevote_certificate_requires_unique_supermajority_for_exact_round_and_block(self):
        votes = [
            make_vote(key, self.chain_id, 1, 2, "prevote",
                      self.block_hash, self.set_hash)
            for key, _ in self.keys_and_records[:3]
        ]
        self.assertTrue(verify_prevote_certificate(
            votes, self.validators, self.chain_id, 1, 2, self.block_hash
        ))
        self.assertFalse(verify_prevote_certificate(
            votes[:2], self.validators, self.chain_id, 1, 2, self.block_hash
        ))
        self.assertFalse(verify_prevote_certificate(
            votes + [votes[0]], self.validators, self.chain_id, 1, 2, self.block_hash
        ))
        self.assertFalse(verify_prevote_certificate(
            votes, self.validators, self.chain_id, 1, 1, self.block_hash
        ))
        self.assertFalse(verify_prevote_certificate(
            votes, self.validators, self.chain_id, 1, 2, "cd" * 32
        ))
        wrong_step = [
            make_vote(key, self.chain_id, 1, 2, "precommit",
                      self.block_hash, self.set_hash)
            for key, _ in self.keys_and_records[:3]
        ]
        self.assertFalse(verify_prevote_certificate(
            wrong_step, self.validators, self.chain_id, 1, 2, self.block_hash
        ))

    def test_round_change_certificate_requires_authenticated_supermajority(self):
        messages = [
            make_round_change(key, self.chain_id, 1, 1, self.set_hash)
            for key, _ in self.keys_and_records[:3]
        ]
        self.assertTrue(verify_round_change(messages[0], self.validators, self.chain_id))
        self.assertTrue(verify_round_change_certificate(
            messages, self.validators, self.chain_id, 1, 1
        ))
        self.assertFalse(verify_round_change_certificate(
            messages[:1], self.validators, self.chain_id, 1, 1
        ))
        self.assertFalse(verify_round_change_certificate(
            messages + [messages[0]], self.validators, self.chain_id, 1, 1
        ))
        self.assertFalse(verify_round_change_certificate(
            messages, self.validators, self.chain_id, 1, 2
        ))
        altered = dict(messages[0], round=2)
        self.assertFalse(verify_round_change(altered, self.validators, self.chain_id))


    def test_engine_advances_only_after_persisted_round_change_quorum(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "round-change-state.json"
            signer = ConsensusSigner(
                self.keys_and_records[0][0], self.chain_id, self.validators, path
            )
            engine = ConsensusEngine(signer, lambda block: block.get("hash"))
            local = engine.request_round_change(1)
            self.assertIsNone(engine.receive_round_change(
                make_round_change(self.keys_and_records[1][0], self.chain_id, 1, 1, self.set_hash)
            ))
            result = engine.receive_round_change(
                make_round_change(self.keys_and_records[2][0], self.chain_id, 1, 1, self.set_hash)
            )
            self.assertEqual(result["round"], 1)
            self.assertEqual(engine.round, 1)
            signer.close()
            reopened = ConsensusSigner(
                self.keys_and_records[0][0], self.chain_id, self.validators, path
            )
            self.assertEqual(reopened.current_round, 1)
            self.assertEqual(reopened.state["signed_round_changes"]["1"], local)
            reopened.close()


    def test_round_change_after_vote_blocks_more_votes_in_old_round(self):
        with tempfile.TemporaryDirectory() as directory:
            signer = ConsensusSigner(
                self.keys_and_records[0][0], self.chain_id, self.validators,
                Path(directory) / "anti-equivocation-state.json"
            )
            signer.sign_vote(0, "prevote", self.block_hash)
            request = signer.sign_round_change(1)
            self.assertTrue(verify_round_change(request, self.validators, self.chain_id))
            with self.assertRaises(ValueError):
                signer.sign_vote(0, "prevote", self.block_hash)
            signer.close()
        with tempfile.TemporaryDirectory() as directory:
            signer = ConsensusSigner(
                self.keys_and_records[0][0], self.chain_id, self.validators,
                Path(directory) / "anti-equivocation-state-2.json"
            )
            signer.sign_round_change(1)
            with self.assertRaises(ValueError):
                signer.sign_vote(0, "prevote", self.block_hash)
            signer.close()

    def test_locked_signer_advances_with_certificate_without_unlocking(self):
        with tempfile.TemporaryDirectory() as directory:
            signer = ConsensusSigner(
                self.keys_and_records[0][0], self.chain_id, self.validators,
                Path(directory) / "locked-round-state.json"
            )
            prevotes = [
                make_vote(key, self.chain_id, 1, 0, "prevote", self.block_hash, self.set_hash)
                for key, _ in self.keys_and_records[:3]
            ]
            signer.lock_from_prevotes(prevotes, 0, self.block_hash)
            request = signer.sign_round_change(1)
            certificate = [
                request,
                *[
                    make_round_change(key, self.chain_id, 1, 1, self.set_hash)
                    for key, _ in self.keys_and_records[1:3]
                ],
            ]
            self.assertEqual(signer.advance_round(certificate), 1)
            self.assertEqual(signer.locked_block_hash, self.block_hash)
            with self.assertRaises(ValueError):
                signer.sign_vote(1, "prevote", "cd" * 32)
            signer.close()

    def test_round_change_is_chain_and_validator_set_bound(self):
        message = make_round_change(
            self.keys_and_records[0][0], self.chain_id, 1, 2, self.set_hash
        )
        self.assertFalse(verify_round_change(message, self.validators, "other-chain"))
        changed_set = self.validators[:-1]
        self.assertFalse(verify_round_change(message, changed_set, self.chain_id))

    def test_commit_requires_strictly_more_than_two_thirds_power(self):
        votes = [
            make_vote(key, self.chain_id, 1, 0, "precommit", self.block_hash, self.set_hash)
            for key, _ in self.keys_and_records[:3]
        ]
        # 4/5 voting power is greater than two thirds.
        self.assertTrue(verify_commit_certificate(
            votes, self.validators, self.chain_id, 1, 0, self.block_hash
        ))
        # 2/5 voting power is insufficient.
        self.assertFalse(verify_commit_certificate(
            votes[:1], self.validators, self.chain_id, 1, 0, self.block_hash
        ))
        self.assertFalse(verify_commit_certificate(
            votes, self.validators, self.chain_id, True, 0, self.block_hash
        ))
        self.assertFalse(verify_commit_certificate(
            votes, self.validators, self.chain_id, 1, False, self.block_hash
        ))

    def test_commit_rejects_duplicate_validator_votes(self):
        vote = make_vote(
            self.keys_and_records[0][0], self.chain_id, 1, 0,
            "precommit", self.block_hash, self.set_hash,
        )
        self.assertFalse(verify_commit_certificate(
            [vote, vote], self.validators, self.chain_id, 1, 0, self.block_hash
        ))

    def test_proposer_selection_is_deterministic_and_validated(self):
        first = select_proposer(self.validators, 12, 3)
        self.assertEqual(first, select_proposer(self.validators, 12, 3))
        self.assertIn(first, {v["public_key"] for v in self.validators})
        with self.assertRaises(ValueError):
            select_proposer(self.validators, 0, 0)

    def test_signer_persists_votes_and_refuses_double_signing(self):
        key, _ = self.keys_and_records[0]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'validator-state.json'
            signer = ConsensusSigner(key, self.chain_id, self.validators, path)
            vote = signer.sign_vote(0, 'prevote', self.block_hash)
            with self.assertRaisesRegex(RuntimeError, "already in use"):
                ConsensusSigner(key, self.chain_id, self.validators, path)
            signer.close()
            reopened = ConsensusSigner(key, self.chain_id, self.validators, path)
            self.assertEqual(vote, reopened.sign_vote(0, 'prevote', self.block_hash))
            with self.assertRaises(ValueError):
                reopened.sign_vote(0, 'prevote', 'cd' * 32)
            reopened.close()

    def test_signer_fails_closed_when_directory_sync_fails(self):
        key, _ = self.keys_and_records[0]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "durability-state.json"
            signer = ConsensusSigner(key, self.chain_id, self.validators, path)
            real_fsync = os.fsync
            calls = []

            def fail_directory_sync(fd):
                calls.append(fd)
                if len(calls) == 2:
                    raise OSError("directory sync failed")
                return real_fsync(fd)

            with patch("signer.os.fsync", side_effect=fail_directory_sync):
                with self.assertRaisesRegex(OSError, "directory sync failed"):
                    signer.sign_vote(0, "prevote", self.block_hash)

            with self.assertRaisesRegex(RuntimeError, "durability is uncertain"):
                signer.sign_vote(0, "prevote", self.block_hash)
            signer.close()

    def test_signer_requires_prevote_quorum_lock_before_precommit(self):
        key, _ = self.keys_and_records[0]
        with tempfile.TemporaryDirectory() as directory:
            signer = ConsensusSigner(key, self.chain_id, self.validators, Path(directory) / 'state.json')
            with self.assertRaises(ValueError):
                signer.sign_vote(0, 'precommit', self.block_hash)
            prevotes = [make_vote(k, self.chain_id, 1, 0, 'prevote', self.block_hash, self.set_hash) for k, _ in self.keys_and_records[:3]]
            signer.lock_from_prevotes(prevotes, 0, self.block_hash)
            self.assertTrue(verify_vote(signer.sign_vote(0, 'precommit', self.block_hash), self.validators, self.chain_id))
            with self.assertRaises(ValueError):
                signer.sign_vote(1, 'prevote', 'cd' * 32)

    def test_proposal_rejects_non_designated_validator(self):
        selected = select_proposer(self.validators, 1, 0)
        wrong = next(k for k, record in self.keys_and_records if record['public_key'] != selected)
        proposal = make_proposal(wrong, self.chain_id, 1, 0, self.block_hash, self.set_hash)
        self.assertFalse(verify_proposal(proposal, self.validators, self.chain_id))

    def test_engine_finalizes_only_after_prevotes_and_precommits_quorum(self):
        with tempfile.TemporaryDirectory() as directory:
            local_key = self.keys_and_records[0][0]
            signer = ConsensusSigner(local_key, self.chain_id, self.validators,
                                     Path(directory) / "engine-state.json")
            engine = ConsensusEngine(signer, lambda block: block.get("hash"))
            proposer_key = next(
                key for key, record in self.keys_and_records
                if record["public_key"] == select_proposer(self.validators, 1, 0)
            )
            block = {"hash": self.block_hash, "payload": "valid-test-block"}
            proposal = make_proposal(proposer_key, self.chain_id, 1, 0,
                                     self.block_hash, self.set_hash)
            self.assertTrue(engine.receive_proposal(proposal, block))
            local_prevote = engine.prevote(self.block_hash)
            prevotes = [local_prevote] + [
                make_vote(key, self.chain_id, 1, 0, "prevote",
                          self.block_hash, self.set_hash)
                for key, _ in self.keys_and_records[1:3]
            ]
            precommit = None
            for vote in prevotes:
                action = engine.receive_vote(vote)
                if action is not None:
                    precommit = action
            self.assertIsNotNone(precommit)
            self.assertTrue(verify_vote(precommit, self.validators, self.chain_id))
            precommits = [
                make_vote(key, self.chain_id, 1, 0, "precommit",
                          self.block_hash, self.set_hash)
                for key, _ in self.keys_and_records[1:3]
            ] + [precommit]
            finalized = None
            for vote in precommits:
                action = engine.receive_vote(vote)
                if action is not None:
                    finalized = action
            self.assertIsNotNone(finalized)
            self.assertEqual(finalized["block"], block)
            self.assertEqual(signer.height, 2)

    def test_engine_requires_certificate_to_advance_round_and_rejects_invalid_block(self):
        with tempfile.TemporaryDirectory() as directory:
            signer = ConsensusSigner(
                self.keys_and_records[0][0], self.chain_id, self.validators,
                Path(directory) / "engine-state.json"
            )
            engine = ConsensusEngine(signer, lambda block: block.get("hash"))
            proposer_key = next(
                key for key, record in self.keys_and_records
                if record["public_key"] == select_proposer(self.validators, 1, 0)
            )
            proposal = make_proposal(proposer_key, self.chain_id, 1, 0,
                                     self.block_hash, self.set_hash)
            self.assertFalse(engine.receive_proposal(proposal, {"hash": "cd" * 32}))
            certificate = [
                make_round_change(key, self.chain_id, 1, 1, self.set_hash)
                for key, _ in self.keys_and_records[:3]
            ]
            self.assertEqual(engine.advance_round(certificate), 1)
            locked_prevotes = [
                make_vote(key, self.chain_id, 1, 1, "prevote",
                          self.block_hash, self.set_hash)
                for key, _ in self.keys_and_records[:3]
            ]
            signer.lock_from_prevotes(locked_prevotes, 1, self.block_hash)
            with self.assertRaises(RuntimeError):
                engine.advance_round()

    def test_locked_state_survives_restart_and_round_change_preserves_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "locked-state.json"
            key = self.keys_and_records[0][0]
            signer = ConsensusSigner(key, self.chain_id, self.validators, path)
            certificate = [
                make_round_change(item_key, self.chain_id, 1, 1, self.set_hash)
                for item_key, _ in self.keys_and_records[:3]
            ]
            signer.advance_round(certificate)
            prevotes = [
                make_vote(item_key, self.chain_id, 1, 1, "prevote",
                          self.block_hash, self.set_hash)
                for item_key, _ in self.keys_and_records[:3]
            ]
            signer.lock_from_prevotes(prevotes, 1, self.block_hash)
            signer.close()

            reopened = ConsensusSigner(key, self.chain_id, self.validators, path)
            self.assertEqual(reopened.current_round, 1)
            self.assertEqual(reopened.locked_block_hash, self.block_hash)
            request = reopened.sign_round_change(2)
            self.assertTrue(verify_round_change(request, self.validators, self.chain_id))
            self.assertEqual(reopened.advance_round([
                request,
                *[
                    make_round_change(item_key, self.chain_id, 1, 2, self.set_hash)
                    for item_key, _ in self.keys_and_records[1:3]
                ],
            ]), 2)
            self.assertEqual(reopened.locked_block_hash, self.block_hash)
            with self.assertRaisesRegex(ValueError, "persisted lock"):
                reopened.sign_vote(2, "prevote", "cd" * 32)
            reopened.close()
            recovered = ConsensusSigner(key, self.chain_id, self.validators, path)
            self.assertEqual(recovered.current_round, 2)
            self.assertEqual(recovered.locked_block_hash, self.block_hash)
            recovered.close()
            reopened.close()

    def test_http_transport_accepts_signed_proposal_and_vote(self):
        with tempfile.TemporaryDirectory() as directory:
            signer = ConsensusSigner(self.keys_and_records[0][0], self.chain_id,
                                     self.validators, Path(directory) / "network-state.json")
            engine = ConsensusEngine(signer, lambda block: block.get("hash"))
            server = ConsensusHTTPServer(engine, host="127.0.0.1", port=0)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            url = "http://127.0.0.1:" + str(server.server.server_address[1])
            try:
                proposer_key = next(
                    key for key, record in self.keys_and_records
                    if record["public_key"] == select_proposer(self.validators, 1, 0)
                )
                block = {"hash": self.block_hash}
                proposal = make_proposal(proposer_key, self.chain_id, 1, 0,
                                         self.block_hash, self.set_hash)
                payload = json.dumps({"proposal": proposal, "block": block}).encode()
                request = urllib.request.Request(
                    url + "/consensus/proposal", data=payload,
                    headers={"Content-Type": "application/json"}, method="POST"
                )
                with urllib.request.urlopen(request, timeout=2) as response:
                    self.assertEqual(response.status, 200)
                vote = make_vote(self.keys_and_records[1][0], self.chain_id, 1, 0,
                                 "prevote", self.block_hash, self.set_hash)
                payload = json.dumps({"vote": vote}).encode()
                request = urllib.request.Request(
                    url + "/consensus/vote", data=payload,
                    headers={"Content-Type": "application/json"}, method="POST"
                )
                with urllib.request.urlopen(request, timeout=2) as response:
                    self.assertEqual(response.status, 200)
                self.assertIn(("0", "prevote"), {
                    (str(key[0]), key[1]) for key in engine.votes
                })
            finally:
                server.shutdown()
                thread.join(timeout=2)

    def test_http_transport_round_change_requires_quorum(self):
        with tempfile.TemporaryDirectory() as directory:
            signer = ConsensusSigner(
                self.keys_and_records[0][0], self.chain_id, self.validators,
                Path(directory) / "round-change-network-state.json"
            )
            engine = ConsensusEngine(signer, lambda block: block.get("hash"))
            server = ConsensusHTTPServer(engine, host="127.0.0.1", port=0)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            url = "http://127.0.0.1:" + str(server.server.server_address[1])
            try:
                server.publish_round_change(1)
                for key, _ in self.keys_and_records[1:3]:
                    round_change = make_round_change(
                        key, self.chain_id, 1, 1, self.set_hash
                    )
                    payload = json.dumps({"round_change": round_change}).encode()
                    request = urllib.request.Request(
                        url + "/consensus/round-change", data=payload,
                        headers={"Content-Type": "application/json"}, method="POST"
                    )
                    with urllib.request.urlopen(request, timeout=2) as response:
                        self.assertEqual(response.status, 200)
                self.assertEqual(engine.round, 1)
            finally:
                server.shutdown()
                thread.join(timeout=2)

    def test_transport_rejects_remote_plain_http_peer(self):
        with tempfile.TemporaryDirectory() as directory:
            signer = ConsensusSigner(self.keys_and_records[0][0], self.chain_id,
                                     self.validators, Path(directory) / "network-state.json")
            engine = ConsensusEngine(signer, lambda block: block.get("hash"))
            with self.assertRaises(ValueError):
                ConsensusHTTPServer(engine, peers=["http://example.com:8334"])

    def test_commit_certificate_finalizes_validator_without_local_prevote_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            signer = ConsensusSigner(
                self.keys_and_records[0][0], self.chain_id, self.validators,
                Path(directory) / "signer.json"
            )
            votes = [
                make_vote(key, self.chain_id, 1, 0, "precommit",
                          self.block_hash, self.set_hash)
                for key, _ in self.keys_and_records[:3]
            ]
            signer.finalize(votes, 0, self.block_hash)
            self.assertEqual(signer.height, 2)

    def test_engine_persists_block_callback_before_advancing_signer(self):
        with tempfile.TemporaryDirectory() as directory:
            signer = ConsensusSigner(
                self.keys_and_records[0][0], self.chain_id, self.validators,
                Path(directory) / "signer.json"
            )
            observed_heights = []
            engine = ConsensusEngine(
                signer, lambda block: block.get("hash"),
                on_finalized=lambda result: observed_heights.append(signer.height)
            )
            proposer_key = next(
                key for key, record in self.keys_and_records
                if record["public_key"] == select_proposer(self.validators, 1, 0)
            )
            block = {"hash": self.block_hash}
            proposal = make_proposal(proposer_key, self.chain_id, 1, 0,
                                     self.block_hash, self.set_hash)
            self.assertTrue(engine.receive_proposal(proposal, block))
            local_prevote = engine.prevote(self.block_hash)
            prevotes = [local_prevote] + [
                make_vote(key, self.chain_id, 1, 0, "prevote",
                          self.block_hash, self.set_hash)
                for key, _ in self.keys_and_records[1:3]
            ]
            precommit = None
            for vote in prevotes:
                action = engine.receive_vote(vote)
                if action is not None:
                    precommit = action
            precommits = [precommit] + [
                make_vote(key, self.chain_id, 1, 0, "precommit",
                          self.block_hash, self.set_hash)
                for key, _ in self.keys_and_records[1:3]
            ]
            for vote in precommits:
                engine.receive_vote(vote)
            self.assertEqual(observed_heights, [1])
            self.assertEqual(signer.height, 2)

    def test_round_number_survives_restart_and_prevents_regression(self):
        key, _ = self.keys_and_records[0]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            signer = ConsensusSigner(key, self.chain_id, self.validators, path)
            certificate = [
                make_round_change(key, self.chain_id, 1, 1, self.set_hash)
                for key, _ in self.keys_and_records[:3]
            ]
            self.assertEqual(signer.advance_round(certificate), 1)
            signer.close()
            reopened = ConsensusSigner(key, self.chain_id, self.validators, path)
            engine = ConsensusEngine(reopened, lambda block: block.get("hash"))
            self.assertEqual(engine.round, 1)
            with self.assertRaises(ValueError):
                reopened.sign_vote(0, "prevote", self.block_hash)
            reopened.sign_vote(1, "prevote", self.block_hash)
            reopened.close()

    def test_commit_retries_after_transient_chain_persistence_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            signer = ConsensusSigner(
                self.keys_and_records[0][0], self.chain_id, self.validators,
                Path(directory) / "signer.json"
            )
            calls = []
            def persist(result):
                calls.append(result["block_hash"])
                if len(calls) == 1:
                    raise OSError("temporary disk failure")
            engine = ConsensusEngine(
                signer, lambda block: block.get("hash"), on_finalized=persist
            )
            proposer_key = next(
                key for key, record in self.keys_and_records
                if record["public_key"] == select_proposer(self.validators, 1, 0)
            )
            block = {"hash": self.block_hash}
            proposal = make_proposal(proposer_key, self.chain_id, 1, 0,
                                     self.block_hash, self.set_hash)
            self.assertTrue(engine.receive_proposal(proposal, block))
            local_prevote = engine.prevote(self.block_hash)
            prevotes = [local_prevote] + [
                make_vote(key, self.chain_id, 1, 0, "prevote",
                          self.block_hash, self.set_hash)
                for key, _ in self.keys_and_records[1:3]
            ]
            precommit = None
            for vote in prevotes:
                action = engine.receive_vote(vote)
                if action is not None:
                    precommit = action
            precommits = [precommit] + [
                make_vote(key, self.chain_id, 1, 0, "precommit",
                          self.block_hash, self.set_hash)
                for key, _ in self.keys_and_records[1:3]
            ]
            for vote in precommits:
                engine.receive_vote(vote)
            self.assertEqual(signer.height, 1)
            self.assertIsNotNone(engine.retry_pending_finalization())
            self.assertEqual(signer.height, 2)
            self.assertEqual(len(calls), 2)

    def test_commit_retries_after_transient_signer_persistence_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            signer = ConsensusSigner(
                self.keys_and_records[0][0], self.chain_id, self.validators,
                Path(directory) / "signer.json"
            )
            persisted = []
            engine = ConsensusEngine(
                signer, lambda block: block.get("hash"),
                on_finalized=lambda result: persisted.append(result["block_hash"]),
            )
            proposer_key = next(
                key for key, record in self.keys_and_records
                if record["public_key"] == select_proposer(self.validators, 1, 0)
            )
            block = {"hash": self.block_hash}
            proposal = make_proposal(
                proposer_key, self.chain_id, 1, 0, self.block_hash, self.set_hash
            )
            self.assertTrue(engine.receive_proposal(proposal, block))
            local_prevote = engine.prevote(self.block_hash)
            prevotes = [local_prevote] + [
                make_vote(key, self.chain_id, 1, 0, "prevote",
                          self.block_hash, self.set_hash)
                for key, _ in self.keys_and_records[1:3]
            ]
            precommit = None
            for vote in prevotes:
                action = engine.receive_vote(vote)
                if action is not None:
                    precommit = action
            self.assertIsNotNone(precommit)

            original_save = signer._save
            attempts = [0]
            def flaky_save():
                attempts[0] += 1
                if attempts[0] == 1:
                    raise OSError("temporary signer-state persistence failure")
                original_save()
            signer._save = flaky_save

            precommits = [precommit] + [
                make_vote(key, self.chain_id, 1, 0, "precommit",
                          self.block_hash, self.set_hash)
                for key, _ in self.keys_and_records[1:3]
            ]
            for vote in precommits:
                engine.receive_vote(vote)
            self.assertEqual(signer.height, 1)
            self.assertEqual(signer.locked_block_hash, self.block_hash)
            self.assertEqual(len(persisted), 1)

            engine.receive_vote(precommits[-1])
            self.assertEqual(signer.height, 2)
            self.assertIsNone(signer.locked_block_hash)
            self.assertEqual(len(persisted), 2)
            signer.close()

    def test_concurrent_signing_returns_one_persisted_vote(self):
        key, _ = self.keys_and_records[0]
        with tempfile.TemporaryDirectory() as directory:
            signer = ConsensusSigner(key, self.chain_id, self.validators,
                                     Path(directory) / "state.json")
            with ThreadPoolExecutor(max_workers=8) as executor:
                votes = list(executor.map(
                    lambda _: signer.sign_vote(0, "prevote", self.block_hash),
                    range(32)
                ))
            self.assertTrue(all(vote == votes[0] for vote in votes))
            signer.close()
            reopened = ConsensusSigner(key, self.chain_id, self.validators,
                                       Path(directory) / "state.json")
            self.assertEqual(reopened.sign_vote(0, "prevote", self.block_hash), votes[0])
            reopened.close()

    def test_concurrent_duplicate_network_votes_count_once(self):
        with tempfile.TemporaryDirectory() as directory:
            signer = ConsensusSigner(
                self.keys_and_records[0][0], self.chain_id, self.validators,
                Path(directory) / "state.json"
            )
            engine = ConsensusEngine(signer, lambda block: block.get("hash"))
            proposer_key = next(
                key for key, record in self.keys_and_records
                if record["public_key"] == select_proposer(self.validators, 1, 0)
            )
            block = {"hash": self.block_hash}
            proposal = make_proposal(proposer_key, self.chain_id, 1, 0,
                                     self.block_hash, self.set_hash)
            self.assertTrue(engine.receive_proposal(proposal, block))
            vote = make_vote(self.keys_and_records[1][0], self.chain_id, 1, 0,
                             "prevote", self.block_hash, self.set_hash)
            with ThreadPoolExecutor(max_workers=8) as executor:
                list(executor.map(lambda _: engine.receive_vote(vote), range(32)))
            self.assertEqual(len(engine.votes[(0, "prevote")]), 1)

    def test_consensus_transport_requires_tls_on_public_listener(self):
        with tempfile.TemporaryDirectory() as directory:
            signer = ConsensusSigner(
                self.keys_and_records[0][0], self.chain_id, self.validators,
                Path(directory) / "signer.json"
            )
            engine = ConsensusEngine(signer, lambda block: block.get("hash"))
            with self.assertRaises(ValueError):
                ConsensusHTTPServer(engine, host="0.0.0.0", port=0)

    def test_remote_https_peers_require_mutual_tls_client_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            signer = ConsensusSigner(
                self.keys_and_records[0][0], self.chain_id, self.validators,
                Path(directory) / "remote-peer-state.json"
            )
            engine = ConsensusEngine(signer, lambda block: block.get("hash"))
            with self.assertRaisesRegex(ValueError, "trusted CA and a client certificate"):
                ConsensusHTTPServer(
                    engine, peers=["https://validator.example:8334"],
                    host="127.0.0.1", port=0
                )
            signer.close()

    def test_peer_certificate_fingerprints_are_strictly_validated(self):
        fingerprint = "AB" * 32
        self.assertEqual(
            normalize_peer_fingerprints([fingerprint]),
            frozenset({fingerprint.lower()})
        )
        with self.assertRaises(ValueError):
            normalize_peer_fingerprints(["not-a-fingerprint"])
        with self.assertRaises(ValueError):
            normalize_peer_fingerprints(["aa" * 30 + " aa "])
        with self.assertRaises(ValueError):
            normalize_peer_fingerprints(["ab" * 32, "AB" * 32])

    @unittest.skipIf(os.name == "nt", "POSIX file-mode and symlink semantics")
    def test_signer_rejects_group_readable_state_file(self):
        key, _ = self.keys_and_records[0]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            signer = ConsensusSigner(key, self.chain_id, self.validators, path)
            signer.close()
            path.chmod(0o644)
            with self.assertRaisesRegex(ValueError, "permissions 0600"):
                ConsensusSigner(key, self.chain_id, self.validators, path)

    @unittest.skipIf(os.name == "nt", "POSIX file-mode and symlink semantics")
    def test_signer_rejects_state_file_symlink(self):
        key, _ = self.keys_and_records[0]
        with tempfile.TemporaryDirectory() as directory:
            real = Path(directory) / "real-state.json"
            link = Path(directory) / "linked-state.json"
            signer = ConsensusSigner(key, self.chain_id, self.validators, real)
            signer.close()
            link.symlink_to(real)
            with self.assertRaisesRegex(ValueError, "symbolic link"):
                ConsensusSigner(key, self.chain_id, self.validators, link)

    def test_signer_exclusive_process_lock_is_released_on_close(self):
        key, _ = self.keys_and_records[0]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            first = ConsensusSigner(key, self.chain_id, self.validators, path)
            with self.assertRaisesRegex(RuntimeError, "already in use"):
                ConsensusSigner(key, self.chain_id, self.validators, path)
            first.close()
            with self.assertRaisesRegex(RuntimeError, "signer is closed"):
                first.sign_vote(0, "prevote", self.block_hash)
            second = ConsensusSigner(key, self.chain_id, self.validators, path)
            second.close()

    def test_engine_counts_at_most_one_vote_per_validator_per_round_step(self):
        with tempfile.TemporaryDirectory() as directory:
            signer = ConsensusSigner(
                self.keys_and_records[0][0], self.chain_id, self.validators,
                Path(directory) / "state.json"
            )
            engine = ConsensusEngine(signer, lambda block: block.get("hash"))
            first = make_vote(
                self.keys_and_records[1][0], self.chain_id, 1, 0,
                "prevote", self.block_hash, self.set_hash
            )
            conflicting = make_vote(
                self.keys_and_records[1][0], self.chain_id, 1, 0,
                "prevote", "ab" * 32, self.set_hash
            )
            self.assertIsNone(engine.receive_vote(first))
            self.assertIsNone(engine.receive_vote(conflicting))
            self.assertEqual(len(engine.votes[(0, "prevote")]), 1)
            self.assertEqual(
                engine.votes[(0, "prevote")][first["validator"]]["block_hash"],
                self.block_hash
            )

    def test_engine_ignores_stale_future_and_wrong_chain_votes(self):
        with tempfile.TemporaryDirectory() as directory:
            signer = ConsensusSigner(
                self.keys_and_records[0][0], self.chain_id, self.validators,
                Path(directory) / "state.json"
            )
            engine = ConsensusEngine(signer, lambda block: block.get("hash"))
            stale = make_vote(
                self.keys_and_records[1][0], self.chain_id, 1, 0,
                "prevote", self.block_hash, self.set_hash
            )
            stale["height"] = 0
            self.assertIsNone(engine.receive_vote(stale))
            for height, round_number, chain_id in (
                (2, 0, self.chain_id), (1, 1, self.chain_id),
                (1, 0, "other-chain")
            ):
                vote = make_vote(
                    self.keys_and_records[1][0], chain_id, height, round_number,
                    "prevote", self.block_hash, self.set_hash
                )
                self.assertIsNone(engine.receive_vote(vote))
            self.assertEqual(sum(len(votes) for votes in engine.votes.values()), 0)



class PersistedSignerSlotValidationTests(unittest.TestCase):
    def setUp(self):
        self.keys_and_records = [validator() for _ in range(4)]
        self.validators = [record for _, record in self.keys_and_records]
        self.chain_id = "biscuits-persisted-state-test"

    def _rewrite_state(self, path, mutate):
        key = self.keys_and_records[0][0]
        signer = ConsensusSigner(key, self.chain_id, self.validators, path)
        signer.sign_vote(0, "prevote", "ab" * 32)
        signer.close()
        state = json.loads(path.read_text())
        mutate(state)
        path.write_text(json.dumps(state))
        path.chmod(0o600)
        return key

    def test_rejects_noncanonical_signed_vote_slot(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "signer.json"
            key = self._rewrite_state(path, lambda state: state["signed"].update({
                "01:0:prevote": state["signed"].pop("1:0:prevote")
            }))
            with self.assertRaisesRegex(ValueError, "persisted signing record"):
                ConsensusSigner(key, self.chain_id, self.validators, path)

    def test_rejects_signed_vote_from_future_height(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "signer.json"
            key = self._rewrite_state(path, lambda state: state["signed"].update({
                "2:0:prevote": dict(state["signed"].pop("1:0:prevote"))
            }))
            with self.assertRaisesRegex(ValueError, "persisted signing record"):
                ConsensusSigner(key, self.chain_id, self.validators, path)

    def test_rejects_noncanonical_round_change_slot(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "signer.json"
            key = self.keys_and_records[0][0]
            signer = ConsensusSigner(key, self.chain_id, self.validators, path)
            signer.sign_round_change(1)
            signer.close()
            state = json.loads(path.read_text())
            state["signed_round_changes"]["01"] = state["signed_round_changes"].pop("1")
            path.write_text(json.dumps(state))
            path.chmod(0o600)
            with self.assertRaisesRegex(ValueError, "persisted round-change"):
                ConsensusSigner(key, self.chain_id, self.validators, path)



class BFTRoundTimeoutLoopTests(unittest.TestCase):
    class StopAfter:
        def __init__(self, count):
            self.count = count
            self.calls = []

        def wait(self, timeout):
            self.calls.append(timeout)
            return len(self.calls) >= self.count

    class FakeSigner:
        pending_round_change_targets = (4, 7)

    class FakeEngine:
        def __init__(self):
            self.height = 3
            self.round = 1
            self.signer = BFTRoundTimeoutLoopTests.FakeSigner()

    class FakeServer:
        def __init__(self):
            self.engine = BFTRoundTimeoutLoopTests.FakeEngine()
            self.targets = []

        def publish_round_change(self, target):
            self.targets.append(target)

    def test_timeout_loop_retries_persisted_target_with_bounded_exponential_backoff(self):
        server = self.FakeServer()
        stop = self.StopAfter(4)

        bft_round_timeout_loop(
            server, initial_timeout=2, maximum_timeout=8, stop_event=stop
        )

        self.assertEqual(stop.calls, [2, 4, 8, 8])
        self.assertEqual(server.targets, [4, 4, 4])

    def test_timeout_loop_rejects_invalid_timeout_configuration(self):
        server = self.FakeServer()
        for initial, maximum in ((0, 8), (-1, 8), (True, 8), (2, 1), (2, False), (float("nan"), 8), (2, float("inf")), (2, float("nan")), (10**10000, 10**10001)):
            with self.subTest(initial=initial, maximum=maximum):
                with self.assertRaises(ValueError):
                    bft_round_timeout_loop(
                        server, initial_timeout=initial,
                        maximum_timeout=maximum, stop_event=self.StopAfter(1)
                    )

    def test_timeout_loop_exits_without_publishing_when_already_stopped(self):
        server = self.FakeServer()
        stop = self.StopAfter(1)

        bft_round_timeout_loop(server, stop_event=stop)

        self.assertEqual(server.targets, [])


class BFTRoundBoundsTests(unittest.TestCase):
    def setUp(self):
        self.keys_and_records = [validator() for _ in range(4)]
        self.validators = [record for _, record in self.keys_and_records]
        self.chain_id = "biscuits-round-bound-test"
        self.block_hash = "ab" * 32
        self.set_hash = validator_set_hash(self.validators)

    def test_consensus_primitives_reject_rounds_above_32_bit_limit(self):
        key = self.keys_and_records[0][0]
        with self.assertRaises(ValueError):
            select_proposer(self.validators, 1, MAX_ROUND + 1)
        with self.assertRaises(ValueError):
            make_proposal(
                key, self.chain_id, 1, MAX_ROUND + 1,
                self.block_hash, self.set_hash
            )
        with self.assertRaises(ValueError):
            make_vote(
                key, self.chain_id, 1, MAX_ROUND + 1,
                "prevote", self.block_hash, self.set_hash
            )
        with self.assertRaises(ValueError):
            make_round_change(
                key, self.chain_id, 1, MAX_ROUND + 1, self.set_hash
            )

    def test_signer_refuses_round_change_above_32_bit_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            signer = ConsensusSigner(
                self.keys_and_records[0][0], self.chain_id, self.validators,
                Path(directory) / "signer.json"
            )
            with self.assertRaises(ValueError):
                signer.sign_round_change(MAX_ROUND + 1)
            signer.close()

    def test_signer_rejects_persisted_round_above_32_bit_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "signer.json"
            signer = ConsensusSigner(
                self.keys_and_records[0][0], self.chain_id, self.validators, path
            )
            signer.close()
            state = json.loads(path.read_text())
            state["round"] = MAX_ROUND + 1
            path.write_text(json.dumps(state))
            path.chmod(0o600)
            with self.assertRaisesRegex(ValueError, "persisted consensus round"):
                ConsensusSigner(
                    self.keys_and_records[0][0], self.chain_id,
                    self.validators, path
                )


class ValidRoundProposalTests(unittest.TestCase):
    def setUp(self):
        self.keys_and_records = [validator() for _ in range(4)]
        self.validators = [record for _, record in self.keys_and_records]
        self.chain_id = "biscuits-valid-round-proposal-test"
        self.block_hash = "ab" * 32
        self.set_hash = validator_set_hash(self.validators)

    def _proposal(self, valid_round, certificate):
        proposer = select_proposer(self.validators, 1, 2)
        key = next(key for key, record in self.keys_and_records
                   if record["public_key"] == proposer)
        return make_proposal(
            key, self.chain_id, 1, 2, self.block_hash, self.set_hash,
            valid_round, certificate,
        )

    def test_proposal_binds_and_verifies_exact_prior_round_prevote_certificate(self):
        certificate = [
            make_vote(key, self.chain_id, 1, 1, "prevote",
                      self.block_hash, self.set_hash)
            for key, _ in self.keys_and_records[:3]
        ]
        proposal = self._proposal(1, certificate)
        self.assertTrue(verify_proposal(proposal, self.validators, self.chain_id))
        tampered = dict(proposal)
        tampered["valid_round"] = 0
        self.assertFalse(verify_proposal(tampered, self.validators, self.chain_id))
        tampered = dict(proposal)
        tampered["valid_round_certificate"] = certificate[:2]
        self.assertFalse(verify_proposal(tampered, self.validators, self.chain_id))

    def test_proposal_rejects_future_round_duplicate_signers_and_wrong_block(self):
        valid = [
            make_vote(key, self.chain_id, 1, 1, "prevote",
                      self.block_hash, self.set_hash)
            for key, _ in self.keys_and_records[:3]
        ]
        duplicate = [valid[0], valid[0], valid[1]]
        self.assertFalse(verify_proposal(
            self._proposal(1, duplicate), self.validators, self.chain_id
        ))
        wrong_block = [
            make_vote(key, self.chain_id, 1, 1, "prevote",
                      "cd" * 32, self.set_hash)
            for key, _ in self.keys_and_records[:3]
        ]
        self.assertFalse(verify_proposal(
            self._proposal(1, wrong_block), self.validators, self.chain_id
        ))
        with self.assertRaises(ValueError):
            self._proposal(2, valid)

    def test_proposal_rejects_missing_or_unexpected_valid_round_proof(self):
        proposer = select_proposer(self.validators, 1, 2)
        key = next(key for key, record in self.keys_and_records
                   if record["public_key"] == proposer)
        with self.assertRaises(ValueError):
            make_proposal(key, self.chain_id, 1, 2, self.block_hash,
                          self.set_hash, 1, [])
        proposal = make_proposal(key, self.chain_id, 1, 2,
                                 self.block_hash, self.set_hash)
        tampered = dict(proposal)
        tampered["valid_round_certificate"] = [
            make_vote(item_key, self.chain_id, 1, 1, "prevote",
                      self.block_hash, self.set_hash)
            for item_key, _ in self.keys_and_records[:3]
        ]
        self.assertFalse(verify_proposal(tampered, self.validators, self.chain_id))



class LockedRoundRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.keys_and_records = [validator() for _ in range(4)]
        self.validators = [record for _, record in self.keys_and_records]
        self.chain_id = "biscuits-locked-recovery-test"
        self.old_hash = "ab" * 32
        self.new_hash = "cd" * 32
        self.set_hash = validator_set_hash(self.validators)

    def _round_change_certificate(self, target):
        return [
            make_round_change(key, self.chain_id, 1, target, self.set_hash)
            for key, _ in self.keys_and_records[:3]
        ]

    def _prevote_certificate(self, round_number, block_hash):
        return [
            make_vote(key, self.chain_id, 1, round_number, "prevote",
                      block_hash, self.set_hash)
            for key, _ in self.keys_and_records[:3]
        ]

    def test_valid_round_unlock_authorization_survives_restart_and_updates_lock_only_after_quorum(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "signer.json"
            key = self.keys_and_records[0][0]
            signer = ConsensusSigner(key, self.chain_id, self.validators, path)
            signer.lock_from_prevotes(self._prevote_certificate(0, self.old_hash),
                                      0, self.old_hash)
            signer.sign_round_change(2)
            signer.advance_round(self._round_change_certificate(2))
            certificate = self._prevote_certificate(1, self.new_hash)
            signer.authorize_unlock(1, 2, self.new_hash, certificate)
            signer.close()

            reopened = ConsensusSigner(key, self.chain_id, self.validators, path)
            self.assertEqual(reopened.locked_block_hash, self.old_hash)
            self.assertEqual(reopened.sign_vote(2, "prevote", self.new_hash)["block_hash"],
                             self.new_hash)
            self.assertEqual(reopened.locked_block_hash, self.old_hash)
            with self.assertRaises(ValueError):
                reopened.sign_vote(2, "precommit", self.new_hash)
            with self.assertRaisesRegex(ValueError, "conflicts with this round"):
                reopened.sign_vote(2, "precommit", self.old_hash)
            reopened.lock_from_prevotes(self._prevote_certificate(2, self.new_hash),
                                        2, self.new_hash)
            self.assertEqual(reopened.locked_block_hash, self.new_hash)
            self.assertEqual(reopened.locked_round, 2)
            reopened.close()

    def test_locked_engine_accepts_only_newer_valid_round_proposal(self):
        with tempfile.TemporaryDirectory() as directory:
            key = self.keys_and_records[0][0]
            signer = ConsensusSigner(key, self.chain_id, self.validators,
                                     Path(directory) / "signer.json")
            signer.lock_from_prevotes(self._prevote_certificate(0, self.old_hash),
                                      0, self.old_hash)
            signer.sign_round_change(2)
            signer.advance_round(self._round_change_certificate(2))
            proposer = select_proposer(self.validators, 1, 2)
            proposer_key = next(k for k, record in self.keys_and_records
                                if record["public_key"] == proposer)
            certificate = self._prevote_certificate(1, self.new_hash)
            proposal = make_proposal(
                proposer_key, self.chain_id, 1, 2, self.new_hash, self.set_hash,
                1, certificate,
            )
            engine = ConsensusEngine(signer, lambda block: block.get("hash"))
            self.assertTrue(engine.receive_proposal(proposal, {"hash": self.new_hash}))
            self.assertEqual(engine.prevote(self.new_hash)["block_hash"], self.new_hash)
            conflicting_hash = "ef" * 32
            invalid = make_proposal(
                proposer_key, self.chain_id, 1, 2, conflicting_hash, self.set_hash
            )
            self.assertFalse(engine.receive_proposal(invalid, {"hash": conflicting_hash}))
            signer.close()

    def test_unlock_authorization_expires_when_validator_advances_again(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "signer.json"
            key = self.keys_and_records[0][0]
            signer = ConsensusSigner(key, self.chain_id, self.validators, path)
            signer.lock_from_prevotes(self._prevote_certificate(0, self.old_hash),
                                      0, self.old_hash)
            signer.sign_round_change(2)
            signer.advance_round(self._round_change_certificate(2))
            signer.authorize_unlock(
                1, 2, self.new_hash, self._prevote_certificate(1, self.new_hash)
            )
            signer.sign_round_change(3)
            signer.advance_round(self._round_change_certificate(3))
            self.assertIsNone(signer.state["unlock_authorization"])
            signer.close()
            reopened = ConsensusSigner(key, self.chain_id, self.validators, path)
            with self.assertRaisesRegex(ValueError, "persisted lock"):
                reopened.sign_vote(3, "prevote", self.new_hash)
            reopened.close()

    def test_restart_rejects_tampered_persisted_unlock_certificate(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "signer.json"
            key = self.keys_and_records[0][0]
            signer = ConsensusSigner(key, self.chain_id, self.validators, path)
            signer.lock_from_prevotes(self._prevote_certificate(0, self.old_hash),
                                      0, self.old_hash)
            signer.sign_round_change(2)
            signer.advance_round(self._round_change_certificate(2))
            signer.authorize_unlock(
                1, 2, self.new_hash, self._prevote_certificate(1, self.new_hash)
            )
            signer.close()
            state = json.loads(path.read_text())
            state["unlock_authorization"]["certificate"][0]["signature"] = "00" * 64
            path.write_text(json.dumps(state))
            path.chmod(0o600)
            with self.assertRaisesRegex(ValueError, "persisted unlock authorization"):
                ConsensusSigner(key, self.chain_id, self.validators, path)

    def test_locked_signer_rejects_valid_round_not_newer_than_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            signer = ConsensusSigner(
                self.keys_and_records[0][0], self.chain_id, self.validators,
                Path(directory) / "signer.json"
            )
            signer.sign_round_change(1)
            signer.advance_round(self._round_change_certificate(1))
            signer.lock_from_prevotes(self._prevote_certificate(1, self.old_hash),
                                      1, self.old_hash)
            signer.sign_round_change(3)
            signer.advance_round(self._round_change_certificate(3))
            with self.assertRaisesRegex(ValueError, "newer than the lock"):
                signer.authorize_unlock(
                    1, 3, self.new_hash, self._prevote_certificate(1, self.new_hash)
                )
            signer.close()


class ConsensusHTTPBodyParsingTests(unittest.TestCase):
    def _headers(self, *content_lengths, transfer_encoding=None):
        headers = Message()
        for value in content_lengths:
            headers.add_header("Content-Length", value)
        if transfer_encoding is not None:
            headers.add_header("Transfer-Encoding", transfer_encoding)
        return headers

    def test_accepts_one_complete_json_object(self):
        body = b'{"vote":{}}'
        self.assertEqual(
            read_json_message(self._headers(str(len(body))), io.BytesIO(body)),
            {"vote": {}},
        )

    def test_rejects_duplicate_json_keys_at_every_object_level(self):
        for body in (
            b'{"vote":{},"vote":{}}',
            b'{"vote":{"height":1,"height":2}}',
        ):
            with self.subTest(body=body), self.assertRaisesRegex(
                ValueError, "duplicate JSON object key"
            ):
                read_json_message(
                    self._headers(str(len(body))), io.BytesIO(body)
                )
    def test_rejects_duplicate_content_length_headers(self):
        with self.assertRaisesRegex(ValueError, "exactly one Content-Length"):
            read_json_message(self._headers("2", "2"), io.BytesIO(b"{}"))

    def test_rejects_transfer_encoding(self):
        with self.assertRaisesRegex(ValueError, "Transfer-Encoding"):
            read_json_message(
                self._headers("2", transfer_encoding="chunked"), io.BytesIO(b"{}")
            )

    def test_rejects_non_decimal_content_length(self):
        for value in ("+2", " 2", "2, 2", "٢"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "invalid Content-Length"):
                    read_json_message(self._headers(value), io.BytesIO(b"{}"))

    def test_rejects_truncated_request_body(self):
        with self.assertRaisesRegex(ValueError, "incomplete request body"):
            read_json_message(self._headers("3"), io.BytesIO(b"{}"))

    def test_rejects_oversized_request_body_before_reading(self):
        with self.assertRaisesRegex(ValueError, "invalid message size"):
            read_json_message(self._headers("1000001"), io.BytesIO(b"{}"))

    def test_rejects_non_object_json(self):
        with self.assertRaisesRegex(ValueError, "JSON object"):
            read_json_message(self._headers("2"), io.BytesIO(b"[]"))


class LiveValidatorRotationTests(unittest.TestCase):
    def setUp(self):
        self.chain_id = "biscuits-live-rotation-test"
        self.old = [validator() for _ in range(4)]
        self.new = [validator() for _ in range(4)]
        self.old_set = [record for _, record in self.old]
        self.new_set = [record for _, record in self.new]
        self.block_hash = "ab" * 32

    def _proposal_and_precommits(self, engine, keys_and_records):
        proposer = select_proposer(engine.validators, engine.height, engine.round)
        proposer_key = next(
            key for key, record in keys_and_records
            if record["public_key"] == proposer
        )
        proposal = make_proposal(
            proposer_key, self.chain_id, engine.height, engine.round,
            self.block_hash, engine.validator_set_hash,
        )
        block = {"hash": self.block_hash}
        self.assertTrue(engine.receive_proposal(proposal, block))
        result = None
        for key, record in keys_and_records[:3]:
            vote = make_vote(
                key, self.chain_id, engine.height, engine.round, "precommit",
                self.block_hash, engine.validator_set_hash,
            )
            action = engine.receive_vote(vote)
            if action is not None:
                result = action
        return result

    def test_finalization_rotates_signer_after_old_set_commits_transition_block(self):
        with tempfile.TemporaryDirectory() as directory:
            old_signer = ConsensusSigner(
                self.old[0][0], self.chain_id, self.old_set,
                Path(directory) / "old-state.json",
            )
            new_signer = ConsensusSigner(
                self.new[0][0], self.chain_id, self.new_set,
                Path(directory) / "new-state.json", initial_height=2,
            )
            engine = ConsensusEngine(
                old_signer, lambda block: block.get("hash"),
                on_finalized=lambda result: {
                    "validators": self.new_set,
                    "activation_height": 2,
                    "chain_height": 2,
                },
                on_validator_set=lambda: new_signer,
            )
            finalized = self._proposal_and_precommits(engine, self.old)
            self.assertIsNotNone(finalized)
            self.assertTrue(engine.active)
            self.assertIs(engine.signer, new_signer)
            self.assertEqual(engine.height, 2)
            self.assertEqual(engine.validator_set_hash, validator_set_hash(self.new_set))
            with self.assertRaises(RuntimeError):
                old_signer.sign_vote(0, "prevote", self.block_hash)
            new_signer.close()

    def test_removed_validator_becomes_observer_and_cannot_sign(self):
        with tempfile.TemporaryDirectory() as directory:
            old_signer = ConsensusSigner(
                self.old[0][0], self.chain_id, self.old_set,
                Path(directory) / "old-state.json",
            )
            engine = ConsensusEngine(old_signer, lambda block: block.get("hash"))
            engine.activate_validator_set(
                self.new_set, None, activation_height=2, chain_height=2
            )
            self.assertFalse(engine.active)
            self.assertIsNone(engine.signer)
            with self.assertRaisesRegex(RuntimeError, "not a member"):
                engine.request_round_change(1)

            finalized = self._proposal_and_precommits(engine, self.new)
            self.assertIsNotNone(finalized)
            self.assertEqual(engine.height, 3)
            self.assertEqual(engine.validator_set_hash, validator_set_hash(self.new_set))

    def test_observer_engine_can_validate_proposals_without_a_signing_key(self):
        engine = ConsensusEngine(
            None, lambda block: block.get("hash"),
            validators=self.new_set, chain_id=self.chain_id, initial_height=1,
        )
        proposer = select_proposer(self.new_set, 1, 0)
        proposer_key = next(
            key for key, record in self.new if record["public_key"] == proposer
        )
        proposal = make_proposal(
            proposer_key, self.chain_id, 1, 0, self.block_hash,
            validator_set_hash(self.new_set),
        )
        self.assertTrue(engine.receive_proposal(proposal, {"hash": self.block_hash}))
        with self.assertRaisesRegex(RuntimeError, "not a member"):
            engine.prevote(self.block_hash)


if __name__ == "__main__":
    unittest.main()
