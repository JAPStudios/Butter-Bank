# Butter Bank funding and upstream integration audit

Audit date: 2026-12-31  
Repository: https://github.com/JAPStudios/Butter-Bank  
Audited branch: `main`

## Executive finding

Butter Bank is not yet represented in this repository as a single, licensed, production-ready financial institution. The repository contains a React/Vite dashboard, Python ledger and API code, a Rust Milkchain crate, and 75 pinned Git submodule references. Those references are source pointers, not 75 codebases already imported into Butter Bank. The existing CI workflow recursively checks out the pinned submodules and verifies their commit IDs; it does not merge their code into the application.

The correct integration objective is a coherent Butter Bank system, not indiscriminate incorporation of every repository belonging to every named payment provider, bank, wallet, or blockchain. An SDK for a provider's API does not itself reproduce that provider's payment network, banking charter, account services, card programme, custody, clearing, or regulatory permissions.

No external upstream code was merged in this audit. License, architecture, dependency, security, operational, and service-agreement checks must precede any source-code import.

## Repository facts observed

- GitHub reports the repository's default branch as `main`, public visibility, and no recognized repository-level license.
- The root tree contains no root `LICENSE`, `LICENSE.md`, or `COPYING` file. This is a repository-level licensing gap; it does not establish the license of each upstream submodule.
- `milkchain/Cargo.toml` declares the Milkchain Rust crate as MIT licensed. That declaration does not license the entire repository or third-party upstreams.
- `package.json` identifies a React 19 / Vite 6 application.
- `src/backend/financial_ledger.py` describes an integer-minor-unit, multi-currency, SQLite double-entry ledger.
- `src/backend/banking_api.py` describes a loopback-first API using injected bearer-credential resolution and explicitly says it does not implement external payment settlement.
- `src/App.jsx` labels the dashboard a financial-technology project and says it does not provide deposit accounts or payment services.
- The repository README contains generic Wix Git Integration and Base44 starter material. The root currently contains both Vite/React code and Wix-related configuration; the deployment and source-of-truth arrangement needs to be documented before changes are made that could affect the published site.
- `.gitmodules` declares 75 upstream repositories under `upstream/`. The Git tree records these as submodule gitlinks (mode `160000`), not as vendored source trees.
- `.github/workflows/fetch-pinned-upstreams.yml` checks out all declared submodules recursively and verifies that each is at its pinned commit. This is a reproducible fetch/check workflow, not a code merge.

## Funding routes assessed

### 1. NSF PESOSE — direct applicant route is possible for an eligible for-profit

Current solicitation: [NSF 26-506](https://www.nsf.gov/funding/opportunities/pesose-pathways-enable-secure-open-source-ecosystems/nsf26-506/solicitation).

The solicitation expressly lists U.S.-based for-profit organizations, including small businesses, among eligible applicants. It does not require a university applicant. A for-profit applicant must demonstrate strong scientific or engineering research or education capabilities. Nonprofit and for-profit proposers must also satisfy the solicitation's U.S. ownership and control requirements; the eligible ownership majority must hold more than 50% of the equity and control. For non-IHE applicants, the PI must be an employee of the proposing organization and normally resident in the United States.

The next listed full-proposal deadline is March 2, 2027. Maximum awards are $300,000 for Track 1 (up to one year) and $1,500,000 for Track 2 or Track 3 (up to two years). Track 1 supports scoping and planning, not product development. Tracks 2 and 3 support ecosystem expansion or security work around an existing open-source product.

Every proposal must identify an existing publicly available open-source product and describe its development/testing model, dissemination, user base, and contributor base. The solicitation also requires three to five letters from third-party current users and/or contributors who are not directly related to the proposing team. It does not specify a fixed minimum number of users or contributors, but the letters and underlying evidence are mandatory.

Repository readiness is presently unproven: GitHub reports no repository-level license, there is no root license file, and no third-party user/contributor letters or independently verifiable community evidence were identified in this repository audit. The 75 submodule references do not substitute for a license for Butter Bank's own product or proof of an active Butter Bank ecosystem. Therefore, PESOSE is a conditional future application route, not a claim that the current repository already satisfies the proposal requirements.

### 2. NSF SBIR — possible only for JAPStudios, LLC as an eligible for-profit R&D applicant

Current solicitation: [NSF 26-510](https://www.nsf.gov/funding/opportunities/small-business-innovation-research-small-business-technology/nsf26-510/solicitation).

NSF states that it does not fund nonprofit entities through SBIR/STTR. The applicant would therefore have to be an eligible small business such as JAPStudios, LLC, not a nonprofit Butter Bank entity. The company must have fewer than 500 employees including affiliates, meet the 51% U.S.-citizen/permanent-resident ownership and control test, and meet the PI employment and other programme requirements. A Phase I applicant must first submit a Project Pitch and receive an invitation before filing a full proposal.

The next listed Phase I deadline is March 4, 2027. Phase I supports up to $305,000 for 6–18 months of research and development. This is non-dilutive R&D funding, not bank capitalization, deposit insurance, loan-loss reserves, liquidity, or general operating capital. A proposal would need a specific high-risk technical innovation and measurable R&D objectives; describing Butter Bank as a competitor to existing providers is not itself an SBIR technical case.

### 3. NCUA CDRLF — a current grant round, but only for eligible low-income-designated credit unions

The 2026 CDRLF grant round opened December 22, 2026 and closes February 26, 2027. The NCUA announced approximately $3.465 million for low-income-designated credit unions. The initiatives include Underserved Outreach (up to $50,000), Technology/Cybersecurity/Super Intelligence (up to $25,000), and Training (up to $25,000). The applicant must already be a low-income-designated credit union and maintain active SAM.gov registration.

This is a genuine current grant opportunity only if Butter Bank is organized and operating in an eligible credit-union form and has the required low-income designation by the applicable rules. It is not a grant to JAPStudios, LLC or to an unchartered financial-technology project. Choosing a credit-union structure is not a universal requirement for Butter Bank; it is a condition of this particular NCUA programme.

### 4. CDFI Fund — technical assistance is a later-stage route, not startup bank capital

The CDFI Fund says Certified CDFIs and Emerging/Certifiable CDFIs can apply for Technical Assistance awards, with Emerging CDFIs required to show a path to certification within three years. Financial Assistance is limited to Certified CDFIs and includes multiple forms of capital; its dollar-for-dollar non-federal matching requirement makes it distinct from a pure unrestricted grant.

These criteria are funding-programme eligibility rules. They do not give the CDFI Fund general regulatory authority over Butter Bank. Technical Assistance is a possible capacity-building route after the institution meets the applicable CDFI criteria; it should not be represented as an available pre-charter capitalization grant.

### 5. SBA lender participation — a lending authorization, not funding for Butter Bank

SBA lender participation allows an eligible lender to make SBA-guaranteed loans to eligible borrowers. For the 7(a) programme, SBA requires the lender to be supervised and examined by a state or federal regulator, or to apply under the applicable Small Business Lending Company or Non-Federally Regulated Lender pathway, and to demonstrate the continuing ability to evaluate, process, close, disburse, service, and liquidate small-business loans.

The Microloan intermediary route has separate requirements, including nonprofit status and at least one year of direct microloan servicing and technical-assistance experience. SBA lender participation is not a grant to capitalize Butter Bank. It is a federal programme authorization, not a registration under a private HeLLP jurisdiction.

## Institutional authorization and capitalization are separate from grants

A private governance framework or internal HeLLP jurisdiction can define internal rules and relationships, but it does not replace a U.S. state or federal charter, banking regulator, deposit-insurance approval, or applicable federal registration. There is no single worldwide registration that turns a blockchain protocol into a globally recognized nonprofit financial institution.

New York DFS distinguishes bank and credit-union pathways. Its commercial-bank charter guidance discusses incorporators, management, market need, capital adequacy, and assurances of FDIC deposit insurance. It states that capital must be sufficient for the proposed business and risk profile, with the Department expecting a new bank to maintain at least an 8% Tier 1 capital-to-assets ratio for the first three years. Its credit-union guidance describes field-of-membership/common-bond or community-of-interest requirements and member ownership and control. The selected legal form therefore changes the relevant regulator and capital plan; it does not dictate which grants Butter Bank must pursue.

Milkchain can be governed as a protocol and its software can be released under an identified open-source license. If a separate nonprofit legal person is intended to own or administer Milkchain, that legal person must be formed under a real jurisdiction's law. Butter Bank can define its relationship with that entity in its governing documents, but a private internal jurisdiction is not a substitute for public-law registration.

## Upstream integration policy

The 75 submodule declarations should be treated as an upstream source catalogue. Each item needs an integration record with:
1. exact upstream URL and pinned commit;
2. current upstream maintenance status;
3. upstream license and notice obligations at that pinned commit;
4. supported language, runtime, and platform;
5. security advisories and software bill of materials;
6. the Butter Bank capability it would support;
7. whether the source is an SDK, protocol implementation, node, wallet, sample, or provider-specific client;
8. whether integration requires a commercial account, credentials, contract, regulatory permission, or provider approval;
9. tests and an isolated adapter boundary; and
10. an explicit decision: retain as reference, keep as submodule, package as a dependency, port a limited component, or reject.

### Initial integration boundaries

- **Core account and ledger:** retain Butter Bank's own ledger as the authoritative internal accounting component. Do not replace it by importing another bank's application or payment provider's SDK.
- **External payment rails:** evaluate Interledger Open Payments and payment-provider SDKs only for explicitly selected external integrations. SDK presence does not grant access to a provider's network or services.
- **Card and merchant acceptance:** provider-specific Stripe, PayPal, Cash App Pay, Amex, and Venmo sources must remain isolated adapters. Select only providers with an intended business relationship and documented API permissions.
- **Milkchain and digital assets:** Milkchain is the named Butter Bank blockchain. Other chain clients and nodes should be included only where a defined interoperability, custody, or bridge requirement exists. Do not run or merge every blockchain node merely because its repository was listed.
- **Wallets and mobile SDKs:** select a target platform and wallet architecture first. Android, iOS, browser, and server SDKs are not interchangeable.
- **Examples and samples:** sample integrations are references, not production dependencies.

## Safe next engineering sequence

1. Preserve the current `main` branch and its Wix-linked deployment behavior.
2. Resolve the repository-wide license with an explicit owner decision; retain and comply with each upstream's own license and notices.
3. Produce an SBOM and license report for the root application and all 75 pinned submodules.
4. Document the intended deployment architecture and choose the source of truth for the Wix site, Vite dashboard, Python API, and Rust Milkchain crate.
5. Define account, identity, ledger, settlement, card, compliance, and Milkchain interfaces before selecting dependencies.
6. Select a small number of upstreams for isolated adapters, pin versions, add tests, and document provider agreements and credentials separately.
7. Run CI, Python tests, JavaScript tests, Rust tests, dependency scanning, and security review before merging changes into `main`.

## Official programme and regulatory sources

- NSF PESOSE solicitation NSF 26-506: https://www.nsf.gov/funding/opportunities/pesose-pathways-enable-secure-open-source-ecosystems/nsf26-506/solicitation
- NSF SBIR/STTR solicitation NSF 26-510: https://www.nsf.gov/funding/opportunities/small-business-innovation-research-small-business-technology/nsf26-510/solicitation
- NSF SBIR/STTR eligibility: https://seedfund.nsf.gov/solicitation-eligibility/
- NSF Project Pitch: https://seedfund.nsf.gov/project-pitch/
- NCUA 2026 CDRLF grant announcement: https://ncua.gov/newsroom/press-release/2026/ncua-awards-347-million-through-expanded-cdrlf-grants-december-2026
- CDFI Fund programme: https://www.cdfifund.gov/cdfi
- SBA lender requirements: https://www.sba.gov/sba-lenders/
- New York DFS commercial-bank charter guidance: https://www.dfs.ny.gov/apps_and_licensing/banks_and_trusts/information_and_procedure
- New York DFS credit-union guidance: https://www.dfs.ny.gov/apps_and_licensing/banks_and_trusts/credit_unions

## Funding opportunity status verified on 2026-12-31

The following status update is based on current programme pages. It does not represent an award, an application, or a determination that Butter Bank or JAPStudios, LLC is eligible.

### Open Technology Fund — narrow Internet Freedom Fund fit only

OTF accepts Internet Freedom Fund concept notes on a rolling basis and lists awards from $10,000 to $900,000. The fund supports internet-freedom technology development, applied research, and digital-security work. It expressly excludes ordinary internet connectivity and general ICT-for-development work. It is therefore not a funding route for Butter Bank's complete financial-institution development or ordinary connectivity service. A separately defined technology component would need to address censorship, surveillance, privacy, circumvention, or digital-security needs within OTF's remit. See https://www.opentech.fund/funds/internet-freedom-fund/ and https://docs.opentech.fund/otf-application-guidebook/our-funds-and-fellowships/internet-freedom-fund.

### FuzeHub 2027 Manufacturing Grants — conditional New York partnership

Round 1 opens January 11, 2027 and closes February 10, 2027; individual awards may not exceed $70,000. The eligible applicant is a New York State not-for-profit organization partnering with at least one and up to three early-stage New York technology or manufacturing companies. Each industry partner must be physically established in New York, have generated less than $100,000 in revenue in each fiscal year since inception and less than $500,000 cumulatively, have received less than $2 million in investments excluding grants, and have a Dun & Bradstreet profile with a registered eligible NAICS code. JAPStudios, LLC could only be considered as an industry partner if it independently satisfies all requirements and the proposed work fits the manufacturing programme. The grant applicant is the eligible not-for-profit lead; this is not a direct award to JAPStudios, LLC or a general Butter Bank operating grant. See https://fuzehub.com/2027-manufacturing-grants/.

### Interledger Foundation 2027 Digital Financial Services Grant — closed

The 2027 Digital Financial Services Grant offered up to three awards of $350,000 for 18-month implementation periods. Phase 1 closed December 11, 2026 at 11:59 p.m. Eastern. The opportunity required a regulated or regulation-ready financial-service provider with technical, regulatory, operational, and compliance readiness, an Interledger/Rhyza implementation, and a real-world payment use case. No next application window is currently announced. This round is not presently available. See https://www.interledger.org/blog/2027-digital-financial-services-grant-now-open/.

### NCUA CDRLF 2026 grants — only after eligible credit-union status

The application window opened December 22, 2026 and closes February 26, 2027 at 11:59 p.m. Eastern. Applicants must already be qualifying low-income-designated credit unions with an active SAM.gov registration and UEI. The round supports technology/cybersecurity, training, and underserved outreach. A proposed or unchartered Butter Bank is not eligible merely because it intends to serve low-income individuals. If Butter Bank later obtains an eligible credit-union charter and low-income designation, the programme may become relevant. The application asks whether an unsuccessful grant request should be converted to consideration for a low-interest loan; an applicant that excludes borrowing should select no. Grant awards are reimbursement-based and restricted to approved activities; recurring operating costs, rent, utilities, insurance, and loan-loss allowances are not allowable. See https://ncua.gov/support-services/credit-union-resources-expansion/grants-loans/grants/2026-community-development-revolving-loan-fund-grant-round-application-guidelines.

### Status of applications and awards

As of this audit update, no Butter Bank funding application or award has been verified in the available project records. Do not describe any listed opportunity as funding secured or an application submitted unless documentary confirmation is added.

## CI repair included in this pull request

The root package.json exists without a root package-lock.json, while the dashboard workflow configured npm caching against package-lock.json and invoked npm ci. The workflow failed at actions/setup-node@v4 before npm build, JavaScript tests, or Python tests could run. This pull request removes the nonexistent lockfile cache dependency and uses npm install --no-audit --no-fund so the workflow can proceed with the repository's current lockfile-free package configuration. This change is intended to unblock CI; successful test results must be confirmed from the resulting workflow run before merge.
