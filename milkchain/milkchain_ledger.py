"""Post BFT-finalized Milkchain transfers into the crypto ledger.

This adapter records internal ledger representations of on-chain transfers. It
does not initiate external settlement, custody assets, or convert crypto to fiat.
"""
from __future__ import annotations

import hashlib
import json
import re

from financial_ledger import LedgerError


_ADDRESS = re.compile(r"^[0-9a-fA-F]{64}$")


class MilkchainSettlementError(LedgerError):
    """A finalized Milkchain transfer cannot be represented safely in the ledger."""


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _required_text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise MilkchainSettlementError(field + " must be a non-empty string")
    return value.strip()


def _address(value, field):
    if not isinstance(value, str) or not _ADDRESS.fullmatch(value):
        raise MilkchainSettlementError(
            field + " must be a 32-byte hexadecimal Milkchain address"
        )
    return value.lower()


def apply_finalized_block(ledger, chain, height, currency_code, account_for_address):
    """Post user transfers from one cryptographically finalized BFT block.

    Args:
        ledger: An open FinancialLedger instance.
        chain: The BFTChain whose persisted finalized history is authoritative.
        height: Zero-based height of the finalized block to apply.
        currency_code: Explicit ledger crypto-asset code for this Milkchain asset.
        account_for_address: Callable mapping a 32-byte chain address to an
            existing ledger account ID. The mapping must be supplied by the
            application; this module never invents account associations.

    Returns:
        A list of ledger transaction IDs, in block transaction order. Coinbase
        entries are intentionally excluded because issuance is not a transfer.

    The asset must already be registered with asset_class="crypto", and both
    mapped accounts must use that asset. Its registered minor-unit exponent
    must match the denomination chosen by the application for Milkchain amounts.
    """
    if not isinstance(height, int) or isinstance(height, bool) or height < 1:
        raise MilkchainSettlementError("height must identify a non-genesis block")
    if not callable(account_for_address):
        raise MilkchainSettlementError("account_for_address must be callable")

    code = _required_text(currency_code, "currency code").upper()
    currency = ledger.currency(code)
    if currency["asset_class"] != "crypto":
        raise MilkchainSettlementError("Milkchain transfers require a crypto ledger asset")

    chain_config = getattr(chain, "cfg", None)
    if not isinstance(chain_config, dict):
        raise MilkchainSettlementError("Milkchain chain configuration is unavailable")
    chain_decimals = chain_config.get("decimals", 0)
    if (not isinstance(chain_decimals, int) or isinstance(chain_decimals, bool)
            or not 0 <= chain_decimals <= 9):
        raise MilkchainSettlementError("Milkchain decimal precision must be an integer from 0 to 9")
    if currency["minor_unit_exponent"] != chain_decimals:
        raise MilkchainSettlementError(
            "ledger asset minor-unit exponent must match Milkchain decimal precision"
        )

    blocks = getattr(chain, "blocks", None)
    if not isinstance(blocks, list) or height >= len(blocks):
        raise MilkchainSettlementError("block height is not present in finalized chain history")

    block = blocks[height]
    if not isinstance(block, dict) or block.get("height") != height:
        raise MilkchainSettlementError("finalized block has an invalid height")
    if not isinstance(block.get("commit_certificate"), list):
        raise MilkchainSettlementError("block has no BFT commit certificate")

    # Validate the complete prefix so a caller cannot pass a fabricated block
    # or a chain whose local finalized history has been altered.
    if not chain.valid_chain(blocks[: height + 1]):
        raise MilkchainSettlementError("BFT finalized chain prefix failed validation")

    chain_id = getattr(chain, "id", None)
    if not isinstance(chain_id, str) or not chain_id.strip():
        raise MilkchainSettlementError("BFT chain has no valid chain ID")

    transactions = block.get("transactions")
    if not isinstance(transactions, list) or not transactions:
        raise MilkchainSettlementError("finalized block has no transaction list")

    postings = []
    for index, tx in enumerate(transactions):
        if not isinstance(tx, dict):
            raise MilkchainSettlementError("block transaction must be an object")
        if index == 0 and tx.get("type") == "coinbase":
            continue
        if tx.get("chain_id") != chain_id:
            raise MilkchainSettlementError("transaction chain ID does not match finalized chain")
        sender = _address(tx.get("sender"), "sender")
        recipient = _address(tx.get("recipient"), "recipient")
        amount = tx.get("amount")
        nonce = tx.get("nonce")
        fee = tx.get("fee", 0)
        if not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
            raise MilkchainSettlementError("transaction amount must be a positive integer")
        if not isinstance(nonce, int) or isinstance(nonce, bool) or nonce < 1:
            raise MilkchainSettlementError("transaction nonce must be a positive integer")
        if not isinstance(fee, int) or isinstance(fee, bool) or fee != 0:
            raise MilkchainSettlementError("Milkchain user transaction fees are not supported")

        source_id = _required_text(account_for_address(sender), "sender ledger account ID")
        destination_id = _required_text(
            account_for_address(recipient), "recipient ledger account ID"
        )
        source = ledger.account(source_id)
        destination = ledger.account(destination_id)
        for account in (source, destination):
            if account["currency_code"] != code:
                raise MilkchainSettlementError(
                    "mapped ledger accounts must use the configured Milkchain asset"
                )
        if source_id == destination_id:
            # A self-transfer changes no ledger balance; the chain still
            # records and validates its nonce independently.
            continue

        tx_digest = hashlib.sha256(_canonical(tx)).hexdigest()
        idempotency_key = (
            "milkchain:" + hashlib.sha256(chain_id.encode("utf-8")).hexdigest()
            + ":" + str(height) + ":" + tx_digest
        )
        postings.append((
            idempotency_key,
            "Milkchain finalized transfer " + str(height) + ":" + str(index),
            [(source_id, -amount), (destination_id, amount)],
        ))

    return ledger.post_batch(postings)
