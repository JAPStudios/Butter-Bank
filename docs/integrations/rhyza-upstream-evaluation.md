# Rhyza upstream evaluation for Butter Bank

## Decision

Treat [Interledger Rhyza](https://github.com/interledger/rhyza) as the leading upstream implementation to evaluate for Butter Bank's Open Payments interoperability work. Do not copy the Rhyza monorepo into Butter Bank's Python application or merge its source tree into the existing ledger.

Rhyza is a separate financial-service infrastructure application. Its own README describes it as an open-source solution for extending a provider's existing financial infrastructure with Interledger and Open Payments-enabled accounts. The README identifies it as an evolution of Rafiki.

## Source snapshot reviewed

- Repository: https://github.com/interledger/rhyza
- Default branch: `main`
- Reviewed upstream commit: `349158b8695aad3a22554521af261560dfa6eab0`
- Commit date: 2026-12-07
- Commit subject: outgoing payment grant-limit validation
- License file: Apache License 2.0
- Package manifest: root `package.json`
- Runtime/tooling declared by upstream: Node.js, pnpm and Docker
- Upstream README documents an Open Payments specifications Git submodule and separate unit, integration and end-to-end test tiers.

The reviewed commit is a moving upstream snapshot, not a pinned production dependency. Recheck the selected commit and all transitive dependencies before each adoption or deployment. The Interledger Foundation's current grant FAQ identifies Rhyza as alpha and says production readiness is expected by the end of Q2 2027; grant implementation is expected to begin at the start of Q2 2027. The integration plan must therefore account for upstream alpha changes and avoid promising a production Rhyza deployment before the upstream readiness window.

## Fit with Butter Bank

Butter Bank currently has a Python application boundary (`banking_api.py`, `banking_service.py`, `banking_runtime.py`) and a SQLite double-entry ledger (`financial_ledger.py`). Its Milkchain adapter (`milkchain_ledger.py`) posts only validated BFT-finalized Milkchain transfers into that ledger.

Rhyza is not a drop-in Python library for those modules. The appropriate evaluation is a separately deployed Rhyza service connected through a narrowly scoped, authenticated adapter. This avoids coupling the Butter Bank ledger to Rhyza's internal implementation and avoids importing a large independent Node.js application into the Python repository.

## Proposed integration boundary

1. Butter Bank remains authoritative for Butter Bank account ownership and internal ledger entries.
2. Rhyza handles the selected Interledger and Open Payments provider-facing functionality.
3. The adapter maps only explicitly authorised Open Payments resources and operations to Butter Bank accounts.
4. A ledger mutation requires verified authorization, account ownership, idempotency, replay protection and an auditable operation record.
5. Open Payments transfer states, external settlement states, Butter Bank ledger postings and Milkchain consensus finality remain separately represented.
6. Rhyza must not be treated as Butter Bank's card processor, deposit custodian, bank sponsor, securities broker, wagering operator or EBT processor.
7. Milkchain remains the blockchain underlying Biscuits. No external network token or foreign-chain confirmation is treated as Biscuits or Milkchain finality.

## Implementation and grant work packages

- Pin and deploy a reviewed Rhyza version in a non-production environment.
- Define Butter Bank's Open Payments account/resource mapping and authorization lifecycle.
- Implement the authenticated adapter between Rhyza and the Butter Bank application service.
- Add integration tests for authorization denial, account ownership, duplicate requests, replay, timeouts, partial failures, reversals and reconciliation.
- Run the upstream unit, integration and end-to-end test suites in the deployment environment.
- Establish a documented peering and transaction-testing plan with a suitable counterpart.
- Complete threat modelling, key-management review, monitoring, incident response and operational runbooks.
- Conduct a controlled pilot only after the required regulatory, partner and operational conditions for the selected service are met.

These are proposed project tasks. They are not claims that a provider connection, live settlement, regulatory authorisation or production deployment already exists.

## License and attribution

The upstream `LICENSE` file identifies Apache-2.0. If Butter Bank redistributes Rhyza or derivative source, preserve the license and applicable copyright, patent and attribution notices, include the license, mark modified files and include any applicable upstream NOTICE content. Linking to or separately deploying Rhyza does not require copying its source into this repository.

## Explicit exclusions

This evaluation does not approve every repository listed in Butter Bank's external network register. It does not import or merge other banks, card networks, cryptocurrency chains or payment providers wholesale. Each additional upstream repository requires its own exact-repository, version, license, security, dependency and compatibility review.

This document records an upstream evaluation and an implementation proposal. It does not claim a completed Rhyza integration, a live Interledger connection, external payment settlement, custody, card issuance, deposit insurance or regulatory approval.
