#!/usr/bin/env python3
"""Run a Biscuits account-chain node using stake-free BFT finality."""
import argparse
import json
import math
import os
import stat
import time
import threading
from pathlib import Path
from http.server import ThreadingHTTPServer
from urllib.parse import urlparse

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from wallet import read_wallet

from consensus import make_proposal, select_proposer
from consensus_network import ConsensusHTTPServer
from engine import ConsensusEngine
from signer import ConsensusSigner
from bft_chain import BFTChain
from node import API, synchronize_peer


class BFTAPI(API):
    consensus_server = None
    consensus_key = None

    def do_POST(self):
        if urlparse(self.path).path != "/propose":
            return super().do_POST()
        try:
            request = self.body()
            if set(request) - {"block", "valid_round", "valid_round_certificate"}:
                raise ValueError("proposal request accepts only block and valid-round proof fields")
            chain = self.chain
            key = self.consensus_key
            signer = self.consensus_server.engine.signer
            proposer = key.public_key().public_bytes_raw().hex()
            selected = select_proposer(chain.validators, signer.height,
                                       self.consensus_server.engine.round)
            if proposer != selected:
                self.sendj(409, {"ok": False, "error": "this validator is not the proposer for the current round",
                                 "selected_proposer": selected})
                return
            block = request.get("block")
            if block is None:
                block = chain.build_proposal(proposer, self.consensus_server.engine.round)
            elif not isinstance(block, dict) or chain.validate_proposal_block(block) is None:
                raise ValueError("supplied proposal block is invalid for the current finalized chain")
            proposal = make_proposal(
                key, chain.id, signer.height, self.consensus_server.engine.round,
                block["hash"], self.consensus_server.engine.signer.validators_hash,
                request.get("valid_round"),
                request.get("valid_round_certificate", []),
            )
            self.consensus_server.publish_proposal(proposal, block)
            self.sendj(200, {"ok": True, "proposal": proposal, "block": block})
        except Exception as exc:
            self.sendj(400, {"ok": False, "error": str(exc)})


def load_validator_key(path, passphrase=None):
    """Load an encrypted validator wallet or a legacy raw 32-byte seed."""
    key_path = Path(path)
    if key_path.is_symlink() or not key_path.is_file():
        raise ValueError("validator private key must be a regular non-symlink file")
    flags = os.O_RDONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        descriptor = os.open(key_path, flags)
    except OSError as exc:
        raise ValueError("validator private key file cannot be opened safely") from exc
    try:
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode):
            raise ValueError("validator private key must be a regular file")
        if os.name != "nt" and stat.S_IMODE(metadata.st_mode) & 0o077:
            raise ValueError("validator private key file must have permissions 0600")
        with os.fdopen(descriptor, "rb") as stream:
            descriptor = None
            raw = stream.read()
    finally:
        if descriptor is not None:
            os.close(descriptor)

    # New validator keys use the same authenticated encrypted wallet format
    # as Biscuits user wallets. Legacy raw seed files remain readable so
    # existing validators can migrate without changing their public identity.
    try:
        document = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        document = None
    if isinstance(document, dict):
        key, _ = read_wallet(key_path, passphrase)
        return key

    import sys
    print(
        "Warning: this legacy validator key is stored without encryption. "
        "Regenerate or migrate it to an encrypted validator wallet.",
        file=sys.stderr,
    )
    try:
        seed = bytes.fromhex(raw.decode("ascii").strip())
    except (UnicodeDecodeError, ValueError):
        raise ValueError("validator private key must be a 32-byte hex seed or encrypted wallet")
    if len(seed) != 32:
        raise ValueError("validator private key must be a 32-byte hex seed")
    return Ed25519PrivateKey.from_private_bytes(seed)


def bft_peer_sync_loop(chain, engine, interval=10):
    while True:
        for peer in list(chain.peers):
            synchronize_peer(chain, peer)
        with chain.lock:
            committed_snapshot = list(chain.blocks)
        engine.catch_up_chain(committed_snapshot)
        engine.retry_pending_finalization()
        time.sleep(interval)



def bft_round_timeout_loop(consensus_server, initial_timeout=10.0,
                           maximum_timeout=120.0, stop_event=None):
    """Request certified round changes after inactivity, with bounded backoff.

    A locked or already-voted validator may request a later round, but its
    lock remains intact. Any conflicting prevote still requires a valid-round
    certificate checked and persisted by the signer.
    """
    if (not isinstance(initial_timeout, (int, float))
            or isinstance(initial_timeout, bool)
            or not isinstance(maximum_timeout, (int, float))
            or isinstance(maximum_timeout, bool)):
        raise ValueError("invalid BFT round timeout configuration")
    try:
        initial_timeout = float(initial_timeout)
        maximum_timeout = float(maximum_timeout)
    except (OverflowError, ValueError):
        raise ValueError("invalid BFT round timeout configuration")
    if (not math.isfinite(initial_timeout) or initial_timeout <= 0
            or not math.isfinite(maximum_timeout)
            or maximum_timeout < initial_timeout):
        raise ValueError("invalid BFT round timeout configuration")
    stop_event = stop_event or threading.Event()
    timeout = float(initial_timeout)
    observed = (consensus_server.engine.height, consensus_server.engine.round)
    while not stop_event.wait(timeout):
        engine = consensus_server.engine
        current = (engine.height, engine.round)
        if current != observed:
            observed = current
            timeout = float(initial_timeout)
            continue
        pending = engine.signer.pending_round_change_targets
        target_round = min(pending) if pending else engine.round + 1
        try:
            consensus_server.publish_round_change(target_round)
        except (RuntimeError, ValueError):
            # A prior vote or lock intentionally prevents an unsafe timeout vote.
            pass
        timeout = min(timeout * 2, float(maximum_timeout))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.json")
    parser.add_argument("--data", default=None)
    args = parser.parse_args()
    config_path = Path(args.config)
    if not config_path.exists():
        raise SystemExit("Config missing. Supply a BFT configuration JSON file.")
    cfg = json.loads(config_path.read_text(encoding="utf-8"))
    api_host = cfg.get("host", "127.0.0.1")
    if api_host not in ("127.0.0.1", "localhost", "::1"):
        raise SystemExit(
            "The node API is loopback-only; expose it through an authenticated TLS reverse proxy."
        )
    chain = BFTChain(cfg, args.data or f"data-{cfg.get('port', 8333)}.json")
    key = load_validator_key(cfg["validator_private_key_file"])
    signer = ConsensusSigner(
        key, chain.id, chain.validators,
        cfg.get("validator_state_file", f"data-{cfg.get('port', 8333)}.consensus.json"),
        initial_height=len(chain.blocks),
    )
    if signer.height < len(chain.blocks):
        signer.catch_up(chain.blocks[signer.height:])
    if signer.height != len(chain.blocks):
        raise SystemExit("Validator signer height does not match finalized chain height; refusing to sign.")
    def persist_finalized(result):
        ok, message = chain.accept_finalized_block(
            result["block"], result["round"], result["commit_votes"],
            result.get("valid_round"), result.get("valid_round_certificate"),
        )
        if not ok:
            raise RuntimeError(message)

    engine = ConsensusEngine(
        signer, chain.validate_proposal_block, on_finalized=persist_finalized
    )
    consensus_server = ConsensusHTTPServer(
        engine,
        peers=cfg.get("consensus_peers", []),
        host=cfg.get("consensus_host", "127.0.0.1"),
        port=int(cfg.get("consensus_port", 8334)),
        tls_certfile=cfg.get("consensus_tls_certfile"),
        tls_keyfile=cfg.get("consensus_tls_keyfile"),
    )
    BFTAPI.chain = chain
    BFTAPI.peers = chain.peers
    BFTAPI.consensus_server = consensus_server
    BFTAPI.consensus_key = key

    threading.Thread(target=consensus_server.serve_forever, daemon=True).start()
    timeout_stop = threading.Event()
    threading.Thread(
        target=bft_round_timeout_loop,
        args=(
            consensus_server,
            float(cfg.get("round_timeout_seconds", 10)),
            float(cfg.get("round_timeout_max_seconds", 120)),
            timeout_stop,
        ),
        daemon=True,
    ).start()
    threading.Thread(target=bft_peer_sync_loop, args=(chain, engine), daemon=True).start()
    http_server = ThreadingHTTPServer(
        (api_host, int(cfg.get("port", 8333))), BFTAPI
    )
    print(f"Biscuits BFT node on {cfg.get('host')}:{cfg.get('port')} "
          f"| chain={chain.id} | height={len(chain.blocks)-1} "
          f"| validators={len(chain.validators)}")
    try:
        http_server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        http_server.server_close()
        timeout_stop.set()
        consensus_server.shutdown()
        signer.close()


if __name__ == "__main__":
    main()
