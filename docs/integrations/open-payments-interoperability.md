# Open Payments interoperability

## Purpose

Document a proposed interoperability boundary between Butter Bank and the Interledger Open Payments ecosystem. This is an architecture proposal, not a claim that Butter Bank is already an Open Payments provider or that external settlement is operational.

## Relevant upstream projects

- [Open Payments specifications](https://github.com/interledger/open-payments-specifications): API specifications for wallet-address discovery, account-resource operations and authorization.
- [Open Payments documentation source](https://github.com/interledger/open-payments): documentation and SDK references.
- [Rhyza](https://github.com/interledger/rhyza): open-source infrastructure intended to let financial-service providers extend existing infrastructure with Interledger and Open Payments.
- [Open Payments Python SDK](https://github.com/interledger/open-payments-python-sdk): a Python client implementation to evaluate for compatibility with Butter Bank's Python services.

These projects are separate upstream repositories. This note references them; it does not copy or vendor their source code.

## Proposed boundary

1. Keep Butter Bank's account records and financial ledger authoritative for Butter Bank account balances.
2. Keep Milkchain consensus and Biscuits issuance/transfer rules separate from external payment-network operations.
3. Introduce an Open Payments adapter as a distinct service boundary. It must translate authenticated, authorized Open Payments requests into explicitly permitted Butter Bank ledger operations.
4. Require a verified authorization grant, account ownership check, idempotency protection, replay protection and an auditable transaction record before any ledger mutation.
5. Represent external payment status separately from Milkchain finality. A finalized Milkchain transaction must not be described as an externally settled bank payment, and an Open Payments response must not be treated as proof of blockchain finality.
6. Do not expose validator signing keys, wallet private keys or internal account identifiers through public payment APIs.
7. Do not route EBT/SNAP benefits, credit facilities, securities, wagering or prize balances through this adapter until each has a separately approved product and compliance design.

## Implementation sequence

- Review the Open Payments API specifications and the Python SDK's current API surface and license.
- Evaluate Rhyza's deployment architecture, supported account model, operational dependencies and license before selecting a deployment approach.
- Define the Butter Bank account/resource mapping and authorization-grant lifecycle.
- Implement a non-production adapter with mocked external services and explicit ledger boundaries.
- Add tests for authorization failures, duplicate requests, replay attempts, partial failures, reversals and reconciliation.
- Run upstream-compatible conformance and security tests before any external pilot.
- Document the settlement provider, safeguarding/custody model, reconciliation process, fees and incident response before enabling real funds.

## Non-goals

This proposal does not implement bank connectivity, card-network processing, fiat conversion, custody, deposit insurance, external settlement, regulatory approval or production deployment. It does not replace Milkchain or change Biscuits monetary policy.

## Validation required before production

- Confirm the selected upstream versions and licenses.
- Confirm that the provider and account structure meet applicable payment-services requirements.
- Complete threat modelling, key-management review, penetration testing and operational-readiness review.
- Establish a documented settlement and reconciliation process with the relevant regulated counterparties.
