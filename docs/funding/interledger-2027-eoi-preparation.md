# Interledger Foundation 2027 Digital Financial Services Grant — EOI preparation

**Status:** Working draft for review. Not submitted. No applicant identity, licence, partner, user count, funding amount or regulatory approval is invented here.

**EOI deadline:** 11:59 p.m. Eastern, December 11, 2026.  
**Award ceiling:** Up to USD 350,000 per award; up to three awards; 18-month implementation.  
**Official EOI:** https://submit.interledger.org/submit/369477/2027-digital-financial-services-grant-expression-of-interest/eligibility  
**Official grant page:** https://www.interledger.org/grant/innovation/financial-services/  
**Official FAQ:** https://interledger.org/grant/innovation/financial-services/faq/  
**Applicant Q&A:** https://interledger.org/blog/dfs-ama-sessions/

## Proposed project title

Butter Bank — Interoperable Digital Financial Accounts and Payments

## Draft project description

Butter Bank is developing a not-for-profit financial service intended to improve access to useful financial services, particularly for people with limited incomes and people experiencing financial hardship. The proposed project will connect Butter Bank's existing account and ledger software to interoperable payment infrastructure using Interledger Protocol, Open Payments APIs and Rhyza.

The project will focus on enabling secure, consent-based payment initiation and receipt between Butter Bank accounts and participating external financial-service providers. It will develop the integration between Rhyza and Butter Bank's account ledger, establish authenticated payment-event handling and reconciliation, and test interoperability with the Interledger Foundation's test environment and an appropriate institutional counterpart. A real-world pilot will proceed when the required regulatory, partner and operational conditions are in place.

The project is intended to make interoperable digital financial services more accessible and affordable. It will produce implementation evidence, reusable integration documentation and a tested pathway for connecting additional providers.

## Problem and intended users

People with limited incomes can face fragmented financial services, inconsistent account access and difficulty moving money between providers. Butter Bank's intended service brings account management and financial tools into one financial service while seeking to reduce cost barriers for people with limited financial resources.

The EOI should describe the specific payment problem in the applicant's intended market, the people affected and how an interoperable payment flow would improve their access. Add evidence, geography and intended pilot cohort only when verified. Do not present the listed experiences with third-party services as proof of wrongdoing by those providers.

## Proposed payment use case

1. A Butter Bank account holder initiates or receives an authorised payment involving a participating external provider.
2. The Open Payments flow handles the relevant account/resource interaction and consent.
3. Rhyza provides the Interledger and Open Payments connectivity.
4. Butter Bank's authenticated integration service validates the event, account ownership, authorisation and idempotency before posting an appropriate entry to its internal ledger.
5. External settlement and reconciliation are tracked separately from the Butter Bank ledger posting.
6. Milkchain remains the blockchain underlying Biscuits. Milkchain consensus finality is not treated as proof of settlement on an external payment network, and an external network asset is not treated as Biscuits.

The initial EOI should keep this use case distinct from card issuance, credit underwriting, securities trading, betting, prize games, EBT processing and other separately regulated services. Those are not represented as delivered by Rhyza.

## Existing technical work

The Butter Bank repository contains a Python application boundary, a SQLite double-entry financial ledger and a Milkchain ledger adapter. The adapter is designed to post validated BFT-finalized Milkchain transfers into the financial ledger.

The repository now documents the evaluation of Interledger Rhyza and the proposed service boundary:

- https://github.com/JAPStudios/Butter-Bank/blob/main/docs/integrations/rhyza-upstream-evaluation.md
- https://github.com/JAPStudios/Butter-Bank/commit/725a11ce96ca8b2f4483856fe19d8494da7f534a
- https://github.com/JAPStudios/Butter-Bank/commit/7e85932531d43a5a6d9a072cbb7a96d0aca96f1d

Rhyza has not been integrated or deployed in Butter Bank. No live Interledger connection, external settlement, institutional peering, card processing or production pilot is claimed. The Foundation states that Rhyza is currently alpha and is expected to be production-ready by the end of Q2 2027. The project plan must account for that upstream timeline.

## Regulatory and organisational readiness — facts required before submission

The Foundation intends this grant for regulated or regulation-ready financial-service providers. An applicant must demonstrate existing authorisation or a credible pathway toward the authorisation required for the proposed service.

Confirm and document all of the following before completing the EOI:

- **Applicant legal name:** [CONFIRM exact legal entity that will sign the grant agreement]
- **Applicant registration:** [CONFIRM jurisdiction, registration type, registration identifier and current status]
- **Applicant's relationship to Butter Bank:** [CONFIRM which entity operates or is authorised to develop the proposed financial service]
- **Regulatory position for the proposed payment use case:** [CONFIRM existing authorisations or identify the relevant regulator, required authorisations, outstanding steps and realistic timeline]
- **Regulated financial-service partner:** [CONFIRM whether one is already participating; otherwise describe the partner recruitment plan without implying an agreement exists]
- **Technical delivery capacity:** [CONFIRM named staff or contracted implementation capacity, relevant experience and availability]
- **Pilot geography and users:** [CONFIRM target market, user cohort and onboarding route]
- **Current customers or members:** [INSERT verified count or state that there is no current customer base]
- **Indicative grant request:** [DEVELOP from an itemised, supportable 18-month budget; do not automatically request the maximum]

A technology provider may apply with a regulated partner, but the application must state that arrangement clearly. The Foundation's November 23 Q&A says a partner letter is not mandatory at EOI stage, although confirmation of partner participation strengthens the application. A nonprofit or consortium may lead, but it must explain the regulatory situation of the financial-service provider.

## Indicative 18-month workplan

These are proposed work packages, not completed work or commitments from third parties.

| Work package | Indicative activity | Evidence/output |
|---|---|---|
| 1. Scope and readiness | Confirm payment flow, applicant authority, regulatory pathway, data protection and partner requirements | Approved project scope and readiness register |
| 2. Rhyza environment | Pin a reviewed upstream version and deploy a non-production environment as Rhyza matures | Reproducible test deployment |
| 3. Account and API integration | Map Butter Bank accounts and ledger events to the required Open Payments resources and APIs | Authenticated adapter and API documentation |
| 4. Ledger and event handling | Implement authorisation checks, event verification, idempotency, replay protection, error handling and reconciliation | Integration tests and auditable transaction records |
| 5. Security and compliance | Threat modelling, key management, access controls, monitoring, incident response and relevant legal/compliance work | Security review and operating procedures |
| 6. Network testing | Connect to the Foundation's test environment and progress toward an institutional counterpart | Test results, peering evidence and settlement/reconciliation results |
| 7. Pilot | Conduct a controlled pilot once required authorisations and partner arrangements are in place | Pilot results and user feedback |
| 8. Evaluation and sustainability | Measure access, affordability, reliability and interoperability; document ongoing operating requirements | Final evaluation and sustainability plan |

## Indicative eligible budget categories

Build the request from actual rates, quantities and quotations. The grant FAQ identifies these as potentially eligible when directly connected to implementation:

- Software engineering for Rhyza, Open Payments and Butter Bank integration
- API and ledger-adapter development
- Hosting, infrastructure, monitoring and test environments
- Security assessment, key-management work and testing
- Regulatory, licensing, risk-management and data-protection work necessary for the proposed payment service
- Network, peering, transaction and settlement testing
- Partner and pilot onboarding
- Monitoring, evaluation and technical documentation

Do not include unrelated general operating costs or the full development costs of every Butter Bank service without demonstrating their direct relationship to this project's implementation objectives.

## Expected outcomes

Set measurable targets only after confirming the pilot scope and partner capacity. Candidate outcomes include:

- A tested Rhyza integration connected to Butter Bank's existing account and ledger systems
- An operational connection to the Interledger test environment
- At least one institutional counterpart progressing to a live connection, subject to partner agreement
- Successful authorised payment tests with event verification, duplicate protection and reconciliation
- A controlled real-user pilot, subject to required authorisations
- Published implementation documentation and an evidence-based sustainability plan

## EOI submission checklist

- [ ] Confirm the applicant legal entity and its authority to apply.
- [ ] Confirm regulatory status or prepare a credible, jurisdiction-specific authorisation pathway.
- [ ] Confirm whether a regulated partner is participating and accurately describe the relationship.
- [ ] Select one clearly bounded payment use case.
- [ ] Verify target geography, intended users and onboarding method.
- [ ] Confirm who will carry out the engineering and operational work.
- [ ] Prepare an indicative budget based on actual cost assumptions.
- [ ] Review the EOI resource kit and complete the official Submittable form.
- [ ] Submit before 11:59 p.m. Eastern on December 11, 2026.

## Important programme conditions

The Foundation's FAQ states that awards are up to USD 350,000, with a maximum of three awards, for an 18-month implementation. Funding is released in milestone-based tranches. The Foundation expects a working Rhyza integration, a live Interledger connection with at least one partner institution, live transactions involving real users, evidence of improved service delivery and a sustainability strategy.

The EOI is a short first-stage application; it does not require a fully developed technical architecture or detailed implementation plan. Advancement to Phase 2 is not guaranteed and an invitation to Phase 2 does not guarantee an award.

## Source notes

- Interledger Foundation, 2027 Digital Financial Services Grant EOI: https://submit.interledger.org/submit/369477/2027-digital-financial-services-grant-expression-of-interest/eligibility
- Interledger Foundation, Digital Financial Services FAQ: https://interledger.org/grant/innovation/financial-services/faq/
- Interledger Foundation, November 23, 2026 programme and technical Q&A: https://interledger.org/blog/dfs-ama-sessions/
