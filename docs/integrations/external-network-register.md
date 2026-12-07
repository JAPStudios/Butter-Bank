# External network and repository evaluation register

## Purpose

Record the external repositories and provider ecosystems supplied for Butter Bank evaluation. This is a source register, not a declaration that these projects are compatible, approved dependencies, production integrations or replacements for Butter Bank's own systems.

## Butter Bank's own blockchain and currency

Milkchain is the blockchain underlying Biscuits. Biscuits is the cryptocurrency developed through Milkchain. They are a connected blockchain-and-currency system and must be assessed together. An external network adapter may connect Butter Bank to other networks without replacing Milkchain or Biscuits.

## Evaluation rules

1. Do not wholesale-import another financial institution's, payment provider's or blockchain project's repository.
2. Inspect each exact repository, its current maintenance state, license, dependency tree, security history, supported protocols and deployment assumptions before selecting any code.
3. Record the specific component and version proposed for reuse. A GitHub organization page is not itself a software dependency and may contain repositories with different licenses and purposes.
4. Keep external payment-network settlement, Butter Bank's internal ledger entries and Milkchain consensus finality as separate states. Never infer one from another.
5. Keep custody, private-key control, fiat conversion, card authorization, securities, wagering, EBT/SNAP and prize accounting behind separately designed and reviewed boundaries.
6. Require authorization checks, account ownership checks, idempotency, replay protection, reconciliation and auditable records for any adapter that can affect balances.
7. No external repository is approved for production use by appearing in this register. No production integration or regulatory approval is implied.

## Payment and financial-service ecosystems to evaluate

- [American Express repositories](https://github.com/orgs/americanexpress/repositories) — provider/developer tooling; evaluate only a specific documented API or SDK relevant to a supported integration.
- [Cash App repositories](https://github.com/orgs/cashapp/repositories) — payment and developer tooling; repository availability does not establish access to Cash App payment rails.
- [Coinbase repositories](https://github.com/orgs/coinbase/repositories) — exchange, wallet and developer tooling; assess each product separately.
- [Interledger repositories](https://github.com/orgs/interledger/repositories) — interoperability specifications and implementations; evaluate Open Payments, Rhyza and related components as a separate external-network adapter.
- [PayPal repositories](https://github.com/orgs/paypal/repositories) — payment-provider SDKs and APIs; assess specific products and eligibility separately.
- [Venmo](https://github.com/venmo) — inspect the exact repository and its current purpose before considering any reuse.

## Blockchain, ledger and cryptocurrency ecosystems to evaluate

- [Algorand](https://github.com/orgs/algorand/repositories)
- [Ava Labs](https://github.com/orgs/ava-labs/repositories)
- [Bitcoin](https://github.com/orgs/bitcoin/repositories)
- [BNB Chain](https://github.com/orgs/bnb-chain/repositories)
- [Bitcoin Gold](https://github.com/BTCGPU/BTCGPU)
- [DeSo Protocol](https://github.com/orgs/deso-protocol/repositories)
- [EOSIO](https://github.com/orgs/EOSIO/repositories)
- [Ethereum](https://github.com/orgs/ethereum/repositories)
- [IOTA](https://github.com/orgs/iotaledger/repositories)
- [LBRY Foundation](https://github.com/orgs/LBRYFoundation/repositories)
- [Litecoin](https://github.com/orgs/litecoin-project/repositories)
- [Polygon / Matic](https://github.com/orgs/maticnetwork/repositories)
- [MazaCoin](https://github.com/orgs/MazaCoin/repositories)
- [MobileCoin Foundation](https://github.com/orgs/mobilecoinfoundation/repositories)
- [MobileCoin](https://github.com/orgs/mobilecoinofficial/repositories)
- [Monero](https://github.com/orgs/monero-project/repositories)
- [Namecoin](https://github.com/orgs/namecoin/repositories)
- [Nano](https://github.com/orgs/nanocurrency/repositories)
- [NEAR](https://github.com/orgs/near/repositories)
- [Parity Technologies](https://github.com/orgs/paritytech/repositories)
- [Peercoin](https://github.com/orgs/peercoin/repositories)
- [Solana Labs](https://github.com/orgs/solana-labs/repositories)
- [Stellar](https://github.com/orgs/stellar/repositories)
- [Vertcoin](https://github.com/orgs/vertcoin-project/repositories)
- [XRP Ledger Foundation](https://github.com/orgs/XRPLF/repositories)
- [Zcash](https://github.com/zcash/zcash)
- [Tezos](https://gitlab.com/tezos/tezos)

These are distinct networks and codebases, not interchangeable modules. Their consensus mechanisms, asset models, security assumptions, licenses and operating requirements differ. They are comparison or adapter candidates only where a concrete Butter Bank use case exists.

## Integration boundary

- Butter Bank's financial ledger remains authoritative for Butter Bank account records.
- Milkchain consensus governs the state of Milkchain and Biscuits according to Milkchain's own protocol.
- An external chain or payment provider has its own independent settlement/finality model.
- An adapter must explicitly map a supported external asset or payment instruction to a Butter Bank operation. It must not silently treat an external token as Biscuits or a foreign-chain confirmation as Milkchain finality.
- Currency conversion requires a separately defined pricing source, liquidity model, fees, disclosures and reconciliation policy. A target exchange relationship to government currencies cannot be guaranteed merely by choosing a blockchain.

## Current status

- The Open Payments interoperability architecture note is documented separately in [open-payments-interoperability.md](open-payments-interoperability.md).
- This register adds no external source code and changes no Milkchain consensus rules, Biscuits supply or monetary policy.
- No repository in this list has been license-cleared, security-audited or approved for production by this document.
- The next implementation step is to select one concrete payment or asset-transfer use case, identify the exact upstream repository and version, then perform license, security and compatibility review before writing an adapter.
