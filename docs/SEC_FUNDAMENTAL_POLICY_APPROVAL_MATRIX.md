# SEC Fundamental Policy Approval Matrix

Status: approval preparation only. No accounting policy, metric mapping, or
point-in-time (PIT) policy is approved by this document. It records choices
for human decision; it does not authorize implementation or historical
backtest use.

Companion design and evidence:
[SEC_FUNDAMENTAL_METRIC_MAPPING_DESIGN.md](./SEC_FUNDAMENTAL_METRIC_MAPPING_DESIGN.md).
The companion design remains the source for the complete taxonomy evidence,
including the four concepts absent from the reviewed 2026 taxonomy.

## 1. Evidence reviewed and current implementation boundary

### Documents and code reviewed

- [SEC_FUNDAMENTAL_METRIC_MAPPING_DESIGN.md](./SEC_FUNDAMENTAL_METRIC_MAPPING_DESIGN.md):
  19 metric definitions, concept candidates, the 7
  `REVIEW_REQUIRED` / 12 `CONDITIONAL` matrix, historical investigation of
  four `NOT_FOUND` concepts, PIT cautions, and Registry versioning proposal.
- [SEC_EDGAR_COLLECTION_FOUNDATION.md](./SEC_EDGAR_COLLECTION_FOUNDATION.md):
  collection boundaries, timestamp distinctions, raw payload provenance,
  accession identity, and immutable filing records.
- [models.py](../app/db/models.py): `FundamentalObservationRecord`,
  `FeatureRunRecord`, `FeatureRunFundamentalInputRecord`, and
  `FundamentalObservationLineageRecord`.
- [fundamental_repository.py](../app/services/fundamental_repository.py):
  append-only observation writes, PIT policy guard, and feature-input
  recording.
- [sec_filing_resolver.py](../app/services/sec_filing_resolver.py):
  extraction of filing date, acceptance timestamp, actual payload receipt
  time, and explicit null publication/PIT times.
- [feature_engineering.py](../app/services/feature_engineering.py) and
  [feature_repository.py](../app/services/feature_repository.py): current
  price-feature cutoff behavior and Feature Run persistence.

No separate PIT or Fundamental Feature design document was found under
`docs/`; the relevant facts above come from the collection design and source.

### Facts established by the repository

- `fundamental_observations` has separate `filed_at` (date),
  `accepted_at`, `published_at`, `available_at`, and `pit_usable_at` fields,
  plus `timestamp_precision`, `availability_basis`, and `pit_policy_version`.
- The current filing resolver reads `filingDate` as a date and
  `acceptanceDateTime` as an offset-aware timestamp where parseable. It records
  the actual response receipt as `available_at`. It sets `published_at` and
  `pit_usable_at` to null; it does not infer a publication time.
- `APPROVED_PIT_POLICY_VERSIONS` is empty. The repository rejects a non-null
  `pit_usable_at` unless the policy version is explicitly approved. The model
  also prevents `OBSERVED` mode from claiming a historical PIT timestamp.
- `FeatureRunRecord.data_cutoff_at` is timezone-aware. Current price-feature
  code rejects bars whose market time or `available_at` exceeds the cutoff.
  The existing fundamental input table records Observation IDs/revisions;
  no Fundamental Feature calculation pipeline was found.
- Observation `revision` / `supersedes_id` concern revisions of the same
  provider record. The separate logical-fact lineage is not a general
  multi-input normalization lineage. Raw payload manifests and hashes provide
  source traceability, not publication-time proof.
- The collection design keeps each filing accession distinct and prohibits
  treating collection time or filing date alone as historical availability.

These are implementation facts, not approvals of any policy below.

## 2. Approval status vocabulary

| Status | Meaning in this decision packet |
|---|---|
| `APPROVED` | All required accounting, evidence, PIT, implementation, and validation gates have explicit approval. Not currently assigned to any metric or PIT policy. |
| `CONDITIONAL` | A design candidate whose stated conditions are not blanket approval. It remains blocked from Registry or execution until each condition is satisfied and reviewed. |
| `REVIEW_REQUIRED` | Accounting meaning, attribution, or mapping needs a human decision. |
| `REJECTED` | A reviewed option or mapping is explicitly disallowed for the stated metric. This does not imply the source fact itself is invalid. |
| `UNVERIFIED` | Evidence is insufficient to establish the taxonomy attribute, source behavior, or semantic fit. |
| `BLOCKED` | Execution/Registry state: the metric or policy cannot be used. This is not a taxonomy or accounting conclusion. |

`CONDITIONAL` is not `APPROVED`. A metric may have a `CONDITIONAL` design
status and still be `BLOCKED` for Registry v1, feature calculation, and
backtesting.

## 3. Accounting policy decisions for human approval

All seven decisions below are `UNRESOLVED`. Options are presented for review,
not ranked or selected. Before approval, do not turn a proposed option into a
mapping, calculation, or default.

### A1. Revenue scope and assessed-tax treatment

- **Current state:** `revenue` is `REVIEW_REQUIRED`; no single Revenue scope
  or tax treatment has been approved.
- **Options and accounting/comparability implications:**
  1. Define a narrow customer-contract revenue metric excluding assessed tax.
     The candidate
     `RevenueFromContractWithCustomerExcludingAssessedTax` is closest to that
     scope, but it may not cover all revenue for every industry or issuer.
  2. Define customer-contract revenue including assessed tax using
     `RevenueFromContractWithCustomerIncludingAssessedTax`. Tax collected can
     make cross-jurisdiction comparisons less comparable; do not combine it
     with the excluding-tax concept.
  3. Define a broader issuer revenue metric using `Revenues`. This broader
     activity scope can include revenue not represented by customer-contract
     concepts and may reduce like-for-like comparability.
  4. Keep a single generic `revenue` unresolved or split its meaning in a
     future separately approved design. Do not add a new metric in this
     approval packet.
- **Affected metric:** `revenue`; may also affect whether `gross_profit` can
  be derived.
- **Related concepts:** `RevenueFromContractWithCustomerExcludingAssessedTax`,
  `RevenueFromContractWithCustomerIncludingAssessedTax`, `Revenues`,
  `SalesRevenueNet`.
- **Industry exceptions:** Contract revenue coverage, tax presentation, and
  revenue line-item structures can differ by industry and jurisdiction.
  `SalesRevenueNet` is historically deprecated in the reviewed packages and
  is not an automatic fallback.
- **Mis-selection risk:** Revenue can be omitted, double counted, or compared
  on inconsistent tax and activity scopes; downstream margins can be distorted.
- **Evidence required:** Official applicable taxonomy release and definitions;
  approved accounting interpretation of assessed tax, returns/allowances,
  contract/non-contract scope; representative filing/context review across
  intended industries. The current design records that SEC documentation
  pages were inaccessible during the earlier evidence review.
- **Approval reviewers:** Accounting policy reviewer, data/product owner, and
  XBRL/taxonomy reviewer; identify named approvers in the decision record.
- **Before approval:** Keep the mapping unapproved and `revenue` blocked;
  return no normalized value from these candidates and do not substitute by
  row order or availability.

### A2. Net Income attribution basis

- **Current state:** `net_income` is `REVIEW_REQUIRED`; intended attribution
  has not been selected.
- **Options and accounting/comparability implications:**
  1. Parent-attributable net income using `NetIncomeLoss`.
  2. Consolidated profit/loss including the noncontrolling-interest portion
     using `ProfitLoss`.
  3. Common-shareholder income. The supplied candidate list does not establish
     an approved concept for this basis; do not add one by assumption.
  4. Leave `net_income` unresolved or split into separately defined metrics
     only through a later approved design.
- **Affected metric:** `net_income`; EPS numerator interpretation may be
  affected, but EPS must not be used to infer or repair attribution.
- **Related concepts:** `NetIncomeLoss`, `ProfitLoss`.
- **Industry/comparability:** Consolidation and NCI structures vary. Comparing
  parent-attributable values with consolidated values is not like-for-like.
- **Mis-selection risk:** Earnings can be overstated/understated relative to
  intended ownership basis; valuation or profitability ratios can become
  inconsistent.
- **Evidence required:** Applicable taxonomy documentation and presentation;
  accounting review of parent/NCI attribution and consolidated scope; issuer
  filing examples that identify the chosen line item and context.
- **Approval reviewers:** Accounting policy reviewer and product owner, with
  XBRL reviewer confirming concept/context.
- **Before approval:** Do not activate `net_income`; do not treat
  `ProfitLoss` as an automatic fallback for `NetIncomeLoss` or infer basis
  from EPS.

### A3. Stockholders' Equity and NCI

- **Current state:** `stockholders_equity` is `REVIEW_REQUIRED`;
  `stockholders_equity_incl_nci` is `CONDITIONAL`. The generic key's
  attribution basis still needs ratification.
- **Options and accounting/comparability implications:**
  1. Define `stockholders_equity` as parent-attributable equity using
     `StockholdersEquity`; keep NCI-inclusive equity separate.
  2. Define the generic key as total equity including NCI using
     `StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest`;
     this changes the intended meaning and requires explicit renaming/approval.
  3. Keep the two metrics distinct and leave the generic key unresolved until
     the product owner selects its meaning.
- **Affected metrics:** `stockholders_equity`,
  `stockholders_equity_incl_nci`.
- **Related concepts:** `StockholdersEquity`,
  `StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest`.
- **Industry/comparability:** NCI significance depends on group structure;
  temporary equity and presentation/context can also affect comparability.
- **Mis-selection risk:** Equity and leverage ratios may mix parent-only and
  consolidated denominators or count NCI twice.
- **Evidence required:** Applicable definitions and statement contexts;
  accounting review of NCI and temporary-equity treatment; filing examples
  verifying intended scope.
- **Approval reviewers:** Accounting policy reviewer, product owner, and
  XBRL reviewer.
- **Before approval:** Keep both concepts separate. Do not infer equity from
  assets less liabilities or silently substitute one concept for the other.

### A4. Long-term Debt and Finance Lease scope

- **Current state:** `long_term_debt` is `REVIEW_REQUIRED`; lease inclusion,
  current maturities, and whether the metric is debt-only are not ratified.
- **Options and accounting/comparability implications:**
  1. Noncurrent debt excluding lease obligations and current maturities:
     `LongTermDebtNoncurrent` is the candidate most aligned to this scope.
  2. Include lease obligations. The requested
     `LongTermDebtAndFinanceLeaseObligationsNoncurrent` was not found in
     reviewed 2018–2026 packages. The distinct
     `LongTermDebtAndCapitalLeaseObligations` discussed in the companion
     document is not a verified replacement.
  3. Use `LongTermDebt` only if a reviewer establishes its maturity scope and
     confirms it matches the intended definition; the companion design
     explicitly rejects it as an automatic fallback.
  4. Keep debt and lease liabilities as distinct scopes in a future approved
     design rather than force a single mapping.
- **Affected metric:** `long_term_debt`.
- **Related concepts:** `LongTermDebtNoncurrent`,
  `LongTermDebtAndFinanceLeaseObligationsNoncurrent`, `LongTermDebt`; the
  distinct capital-lease concept is historical/evidence context only.
- **Industry/comparability:** Lease accounting and financing structures vary.
  Current maturities, noncurrent amounts, and finance-lease treatment must be
  comparable before ranking leverage.
- **Mis-selection risk:** Lease liabilities can be omitted or counted twice;
  current maturities can be mixed into noncurrent debt, distorting leverage.
- **Evidence required:** Applicable taxonomy definition and status;
  accounting decision on debt/lease and maturity scope; review of filing
  contexts and component overlap for intended industries.
- **Approval reviewers:** Accounting policy reviewer, product owner, and
  taxonomy/XBRL reviewer.
- **Before approval:** Keep `long_term_debt` blocked. Do not map the
  not-found concept to a similar name or sum debt components without a
  separately approved rule.

### A5. Restricted Cash treatment

- **Current state:** `cash_and_equivalents` is `REVIEW_REQUIRED`; inclusion
  of restricted cash has not been defined.
- **Options and accounting/comparability implications:**
  1. Unrestricted cash and cash equivalents only.
  2. Include some or all restricted cash only if the intended economic
     definition and source context support it.
  3. Keep the metric unresolved where the available tagged fact cannot
     distinguish the selected scope.
- **Affected metric:** `cash_and_equivalents`.
- **Related concept:** `CashAndCashEquivalentsAtCarryingValue`.
- **Industry/comparability:** Restricted balances may be material and
  industry-specific (for example, regulated, contractual, or customer funds);
  presentation and disclosure can differ.
- **Mis-selection risk:** Liquidity and net-debt comparisons can be biased by
  treating unavailable/restricted funds as freely deployable cash, or by
  omitting amounts intended by the metric.
- **Evidence required:** Taxonomy definition plus accounting review of
  restricted-cash scope; filing/context and disclosure examples to determine
  whether the candidate can represent the chosen meaning.
- **Approval reviewers:** Accounting policy reviewer and product owner, with
  XBRL reviewer confirming source context.
- **Before approval:** Do not infer restricted-cash inclusion from the
  concept name; keep the metric blocked when the scope cannot be established.

### A6. CAPEX asset scope

- **Current state:** `capital_expenditures` is `REVIEW_REQUIRED`; PP&E-only
  versus broader productive-asset scope has not been selected.
- **Options and accounting/comparability implications:**
  1. PP&E acquisition payments using
     `PaymentsToAcquirePropertyPlantAndEquipment`.
  2. Broader productive assets using `PaymentsToAcquireProductiveAssets`,
     which the companion evidence describes as including software and other
     intangible assets. This is not semantically interchangeable with PP&E.
  3. Keep the metric unresolved if both scopes are needed but cannot be
     compared or selected without a split in a later approved design.
- **Affected metric:** `capital_expenditures`; derived cash-flow or investment
  ratios are downstream consumers but are not approved here.
- **Industry/comparability:** Software, extractive, infrastructure, and
  other capital-intensive sectors may classify investment differently.
- **Mis-selection risk:** Asset investment may be omitted or mixed across
  different scopes, distorting reinvestment and free-cash-flow comparisons.
- **Evidence required:** Applicable taxonomy documentation and relationship
  evidence; accounting/product decision on asset classes; filing/context
  examples across intended industries.
- **Approval reviewers:** Accounting policy reviewer, product owner, and
  XBRL reviewer.
- **Before approval:** Do not combine the two concepts or infer one from the
  other; leave the metric blocked if scope cannot be validated.

### A7. CAPEX sign policy

- **Current state:** `capital_expenditures` is `REVIEW_REQUIRED` for sign
  semantics as well as asset scope. Taxonomy balance attributes do not by
  themselves prove the sign of a reported Company Facts value.
- **Options and comparability implications:**
  1. Preserve the reported source value and sign as canonical normalized
     observation; any analytical “positive outflow” representation is a
     distinct, versioned derived value.
  2. Store only an analytical positive-outflow value. This loses the direct
     reported sign unless raw source value and transform lineage are retained;
     do not choose without an explicit decision.
  3. Reject or mark ambiguous facts when filing examples establish
     inconsistent signs and no context-specific rule is approved.
- **Affected metric:** `capital_expenditures`.
- **Related concepts:** `PaymentsToAcquirePropertyPlantAndEquipment`,
  `PaymentsToAcquireProductiveAssets`.
- **Industry/comparability:** Presentation signs and reporting conventions
  may vary; validate actual source facts rather than infer sign from a
  taxonomy balance attribute.
- **Mis-selection risk:** Global negation or absolute value can reverse
  cash-flow direction or erase meaningful source information.
- **Evidence required:** Applicable taxonomy attributes, plus synthetic
  parser tests later and representative filing/source-fact verification
  before implementation approval. Do not use actual issuer data in this
  preparation stage.
- **Approval reviewers:** Accounting policy reviewer, quantitative/product
  owner, and XBRL reviewer.
- **Before approval:** Preserve raw bytes and source sign; do not globally
  negate, take absolute values, or enable CAPEX-derived features.

## 4. PIT policy decisions for human approval

The table distinguishes source timestamps from the time an observation may
legitimately enter a historical feature run. Current code behavior is shown
separately from proposed policy. No option below is approved.

| Decision item | Meaning and source | Available precision / historical replay | Policy requiring approval | Current implementation and unapproved gate |
|---|---|---|---|---|
| Filing Date (`filed_at`) | SEC Submissions `filingDate`; date associated with the filing, stored as a `DATE`. | Date precision only; cannot establish an intraday public time or timezone. Historical filing date can be replayed as date metadata, not as exact availability. | Decide whether and how a date-only filing can support a daily cutoff. Do not synthesize midnight, close, or an exact timestamp. | Resolver records the date. `pit_usable_at` remains null; block PIT use when the cutoff policy requires time-of-day precision not available. |
| Accepted Timestamp (`accepted_at`) | SEC Submissions `acceptanceDateTime`, if provided and parseable with timezone. | Second-level source string when valid; resolver normalizes offset-aware values to UTC. Missing, malformed, or timezone-naive values are not a proven UTC instant. | Decide whether acceptance is sufficient evidence of public availability, including dissemination lag and edge cases. It is not automatically equivalent to publication. | Resolver records a valid timestamp or null. No policy authorizes it as `pit_usable_at`; block until evidence and policy are approved. |
| Published Timestamp (`published_at`) | Exact time when information became publicly accessible; no approved source is established in the current design. | Currently unavailable; cannot be reconstructed from filing date or collection time. | Identify an authoritative timestamp source and define its meaning, precision, timezone, corrections, and evidence retention. | Resolver sets null. No historical PIT use unless a documented source and policy later support it. |
| Collection Available Timestamp (`available_at`) | Actual time this system received the provider response/payload. | Actual acquisition time recorded by the collector; proves local availability no earlier than receipt, not the original public time. | Define observed-data use and retain acquisition provenance. Never backdate it to a prior filing/publication time. | Resolver records response receipt in UTC. Can support observed-as-collected workflows, not historical availability before receipt. |
| PIT Usable Timestamp (`pit_usable_at`) | Policy-derived earliest time a particular fact is admissible for a PIT feature, considering evidence, source vintage, and policy. | Only as precise as the weakest relevant evidence; must not be more precise than its source. | Approve a versioned derivation rule, evidence basis, timestamp precision, amendment/vintage handling, and conservative fallback/block conditions. | No approved policy version exists; repository guard rejects non-null values without one. Keep null and block historical Fundamental Features/backtests. |
| Timestamp precision | Confidence/precision label for asserted timestamps; model allows `UNKNOWN`, `DATE`, `SECOND`. | `DATE` is not a timestamp; `SECOND` is only justified by an exact offset-aware source; unknown stays unknown. | Define precision propagation and permissible comparison at cutoff, including timezone normalization and equality behavior. | Fields and constraints exist, but no complete approved PIT precision policy. Do not upgrade precision by conversion or imputation. |
| Original Filing | Initial accession carrying a filing vintage. | Filing date and optional acceptance metadata may be available; historical usability still depends on public-availability evidence. | Define eligible forms and vintage selection as-of cutoff; retain accession-level source/payload identity. | Collector supports 10-K/10-Q and amendments as distinct accessions; observations/payloads are append-oriented. No backtest eligibility is implied. |
| Amended Filing | A later accession, commonly represented with an amended form such as 10-K/A or 10-Q/A. | Its own filing/acceptance/receipt evidence; it does not prove what was known at the original filing's time. | Decide if/when an amendment supersedes values for a later cutoff, whether only amended facts or the full amended filing are selected, and how partial amendments are scoped. | Collector preserves separate accessions. Never overwrite original observations; block cross-vintage substitution absent an approved cutoff-aware rule. |
| Restated Filing / later revision | A later filing or source vintage that reports a changed value for an earlier period. | Later-vintage evidence cannot be treated as available at the earlier period end. | Define restatement identification, effective vintage, and whether it is a new observation/revision under source identity or a separate logical fact. Preserve both vintages. | Append-only source records and lineage exist, but do not constitute a complete PIT vintage-selection policy. Block unresolved conflicts as `RESTATEMENT_CONFLICT` / `PIT_UNAVAILABLE`. |
| Multiple filings for the same period | Distinct accessions may contain facts for the same issuer, metric, and fiscal period. | Period equality alone does not establish that one filing was available by cutoff or that contexts/vintages are equivalent. | Define precedence by evidence available at cutoff, accession and context identity, amended/restated status, and conflicts. Never select newest/latest today for a past cutoff. | Accessions remain distinct; no approved selection policy. If eligible facts conflict, do not silently select; block or surface ambiguity. |
| YTD to standalone quarter | A derived duration obtained by subtracting compatible cumulative values, when direct standalone-quarter facts are unavailable. | Depends on the availability and vintage of both inputs; the derived value is not available before both inputs are admissible. | Require same issuer, fiscal year, metric definition, approved concept, taxonomy, unit/currency, reporting basis, compatible interval, and approved filing-vintage pairing. Preserve formula version and both inputs. | No Fundamental normalization/calculation pipeline exists. Do not derive until all inputs pass PIT cutoff; otherwise `INSUFFICIENT_DATA`, `PERIOD_MISMATCH`, or `RESTATEMENT_CONFLICT`. |
| Fiscal-year changes / non-standard periods | Issuers can change year-end or report stub, 52/53-week, or other non-calendar periods. | Start/end dates are observable when present; `fy`, `fp`, and `frame` alone do not establish comparable duration or annualization. | Define period identity from verified dates/context and filing vintage. Decide treatment of transition periods and non-standard durations; do not annualize or split without an approved formula. | No fiscal-calendar normalization was found. Reject incompatible periods or mark `INVALID_CONTEXT` / `PERIOD_MISMATCH`; do not infer missing dates. |
| Backtest cutoff boundary | `FeatureRunRecord.data_cutoff_at` is a timezone-aware instant that bounds inputs for a run. | Exact only when the evidence timestamps are exact. A date-only filing timestamp cannot establish intraday inclusion. | Approve inclusive/exclusive boundary, UTC conversion, same-instant handling, date-only policy, source timestamp precedence, and reproducibility tests. Require every selected input's approved PIT time to be at or before the cutoff. | Price feature code checks market time and `available_at` against cutoff. Fundamental PIT policy is not approved and no Fundamental Feature pipeline was found; keep Fundamental inputs blocked. |

### Timestamp rules pending approval

- `filed_at`, `accepted_at`, `published_at`, and `available_at` describe
  different events. Never copy one into another.
- `filed_at` is date-only in the current model. Do not manufacture an
  intraday instant from it.
- `accepted_at` can be evidence for a specific event when its offset-aware
  source value is present; its sufficiency as public availability is not
  decided here.
- `available_at` is system receipt time. It cannot prove the fact was
  available historically before collection.
- `pit_usable_at` remains null until a versioned policy is explicitly
  approved and the repository's approved-version gate is deliberately
  updated in a future implementation task.
- A feature run must not consume an input whose admissibility is uncertain
  just because its fiscal period ended before the cutoff.

## 5. Metric-by-metric approval conditions

The current design status below is copied from the companion design; this
packet does not change it. The status column is a design review state, not an
execution permission. Every row remains `BLOCKED` for Registry v1 and
historical backtests pending the gates in section 6.

| Metric | Current status | Accounting meaning / unit / period | NCI/EPS policy | Reviewed XBRL concepts | Accounting decision | PIT decision | Additional validation and `APPROVED` conditions | Unapproved behavior |
|---|---|---|---|---|---|---|---|---|
| `revenue` | `REVIEW_REQUIRED` | Issuer revenue for a defined reporting interval; monetary, reported currency; `DURATION`. | NCI/EPS not applicable. | `RevenueFromContractWithCustomerExcludingAssessedTax`, `RevenueFromContractWithCustomerIncludingAssessedTax`, `SalesRevenueNet`, `Revenues`. | Select customer-contract vs broad issuer revenue, tax and returns treatment, and industry scope. | Approve filing vintage, source timestamp, and cutoff eligibility. | Official release/definition, reviewed industry contexts, no tax-scope mixing, and explicit semantic signoff. | `BLOCKED`; no fallback or derived value. |
| `cost_of_revenue` | `REVIEW_REQUIRED` | Reported cost associated with recognized revenue; monetary, reported currency; `DURATION`. | NCI/EPS not applicable. | `CostOfRevenue`, `CostOfGoodsAndServicesSold`, `CostOfGoodsSold`, `CostOfServices`. | Decide goods/services/financial-services scope; historical concepts require separate review. | Approve vintage and cutoff for each source fact and any derived pairing. | Confirm cost scope by industry, taxonomy status, sign and same-basis pairing with revenue. | `BLOCKED`; no concept priority by row order and no deprecated fallback. |
| `gross_profit` | `CONDITIONAL` | Reported gross-profit subtotal; monetary, reported currency; `DURATION`. | NCI/EPS not applicable. | `GrossProfit`; possible separate calculation from approved revenue and cost metrics. | Decide direct vs derived eligibility and input scope. | Both inputs and direct facts must pass the same cutoff/vintage policy. | Verify direct concept; derived result needs approved formula version, matching periods/currency/basis/dimensions, and multi-input lineage. | `BLOCKED`; do not synthesize when direct data is missing. |
| `operating_income` | `CONDITIONAL` | Reported operating income/loss; monetary, reported currency; `DURATION`. | NCI/EPS not applicable. | `OperatingIncomeLoss`. | Approve income-statement scope, including continuing/discontinued operations and industry contexts. | Approve filing vintage and admissibility by cutoff. | Verify official definition and intended filing contexts; distinguish from operating cash flow. | `BLOCKED`; no similarly named subtotal fallback. |
| `net_income` | `REVIEW_REQUIRED` | Net income/loss under a yet-to-be-selected attribution basis; monetary, reported currency; `DURATION`. | Do not mix parent, NCI-inclusive, or common-shareholder bases; do not infer from EPS. | `NetIncomeLoss`, `ProfitLoss`. | Select attribution basis or keep unresolved; no automatic substitution. | Approve vintage and cutoff independently of period end. | Confirm definition, context, attribution, and accounting signoff; if common-shareholder basis is selected, required concept evidence is not established by this candidate list. | `BLOCKED`; no fallback by availability. |
| `eps_basic` | `CONDITIONAL` | Basic earnings per share; reported currency/share; `DURATION`. | Basic only; separate from diluted; do not sum quarters or split annual EPS. | `EarningsPerShareBasic`. | Confirm share class/context and any intended issuer scope. | Approve when this accession's data becomes admissible; no backdating. | Verify per-share unit, context, and filing examples; any derivation needs a separate formula and weighted-average share lineage. | `BLOCKED`; never substitute diluted or derive from annual EPS. |
| `eps_diluted` | `CONDITIONAL` | Diluted earnings per share; reported currency/share; `DURATION`. | Diluted only; separate from basic; do not sum quarters or split annual EPS. | `EarningsPerShareDiluted`. | Confirm diluted share/class context. | Approve vintage and cutoff independently. | Verify unit/context and filing examples; any derivation needs a separate formula and diluted weighted-average share lineage. | `BLOCKED`; never substitute basic or derive from annual EPS. |
| `total_assets` | `CONDITIONAL` | Reported assets at a reporting date; monetary, reported currency; `INSTANT`. | NCI/EPS not applicable. | `Assets`. | Confirm issuer, consolidated/non-segment scope and reporting-date semantics. | Select eligible filing vintage and cutoff policy. | Verify instant context, unit/currency, and intended entity scope. | `BLOCKED`; no summing dates or inferring from liabilities/equity. |
| `total_liabilities` | `CONDITIONAL` | Reported liabilities at a reporting date; monetary, reported currency; `INSTANT`. | NCI/EPS not applicable. | `Liabilities`. | Confirm entity and consolidated/non-segment scope. | Select eligible filing vintage and cutoff policy. | Verify instant context, unit/currency, and intended entity scope. | `BLOCKED`; no inference from assets less equity. |
| `stockholders_equity` | `REVIEW_REQUIRED` | Equity under a generic key whose attribution basis is not yet ratified; monetary, reported currency; `INSTANT`. | Parent/NCI basis must be explicit. | `StockholdersEquity`. | Ratify parent-attributable basis and treatment of temporary equity. | Select filing vintage and cutoff policy; amendments do not overwrite originals. | Verify official definition, NCI and temporary-equity context, and accounting signoff. | `BLOCKED`; no substitution from NCI-inclusive equity. |
| `stockholders_equity_incl_nci` | `CONDITIONAL` | Equity including NCI at reporting date; monetary, reported currency; `INSTANT`. | NCI included explicitly; not interchangeable with parent-attributable equity. | `StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest`. | Confirm total-equity scope and context. | Select filing vintage and cutoff policy. | Verify definition, unit, instant context, and separation from parent equity. | `BLOCKED`; no derivation from assets less liabilities. |
| `cash_and_equivalents` | `REVIEW_REQUIRED` | Cash and cash equivalents at a reporting date; monetary, reported currency; `INSTANT`. | NCI/EPS not applicable. | `CashAndCashEquivalentsAtCarryingValue`. | Resolve restricted-cash inclusion and deployability scope. | Select filing vintage and cutoff policy. | Verify concept/context against the chosen restricted-cash policy and industry cases. | `BLOCKED`; do not infer inclusion from the name or cash-flow changes. |
| `current_assets` | `CONDITIONAL` | Reported current assets at reporting date; monetary, reported currency; `INSTANT`. | NCI/EPS not applicable. | `AssetsCurrent`. | Confirm entity and classification scope. | Select eligible filing vintage and cutoff policy. | Verify current classification, instant context, and unit. | `BLOCKED`; no component sum or total-assets fallback. |
| `current_liabilities` | `CONDITIONAL` | Reported current liabilities at reporting date; monetary, reported currency; `INSTANT`. | NCI/EPS not applicable. | `LiabilitiesCurrent`. | Confirm entity and classification scope. | Select eligible filing vintage and cutoff policy. | Verify current classification, instant context, and unit. | `BLOCKED`; no component sum or total-liabilities fallback. |
| `long_term_debt` | `REVIEW_REQUIRED` | Intended noncurrent debt scope is unresolved; monetary, reported currency; `INSTANT`. | NCI/EPS not applicable. | `LongTermDebtNoncurrent`, `LongTermDebtAndFinanceLeaseObligationsNoncurrent`, `LongTermDebt`. | Decide lease inclusion, current maturities, and whether lease-inclusive metric is distinct. | Select filing vintage and cutoff policy; do not combine incompatible accessions. | Verify current taxonomy status, scope, maturity buckets, and no overlap; missing concept has no verified replacement. | `BLOCKED`; no automatic use of `LongTermDebt` or capital-lease concept. |
| `operating_cash_flow` | `CONDITIONAL` | Net operating cash flow for interval; monetary, reported currency; `DURATION`. | NCI/EPS not applicable. | `NetCashProvidedByUsedInOperatingActivities`. | Confirm discontinued-operation and dimension scope. | Approve YTD/standalone selection and source vintage at cutoff. | Verify unit, duration, cash-flow sign, and intended reporting basis. | `BLOCKED`; no substitute from balance-sheet cash changes. |
| `capital_expenditures` | `REVIEW_REQUIRED` | Cash paid for an asset scope not yet selected; monetary, reported currency; `DURATION`. | NCI/EPS not applicable. | `PaymentsToAcquirePropertyPlantAndEquipment`, `PaymentsToAcquireProductiveAssets`. | Decide PP&E-only vs broader productive assets and reported vs analytical sign. | Approve source vintage and both-input availability if any calculation is later proposed. | Verify scope, reported sign in representative contexts, and separately version any transform with lineage. | `BLOCKED`; no concept merge, global negation, or absolute value. |
| `investing_cash_flow` | `CONDITIONAL` | Net investing cash flow for interval; monetary, reported currency; `DURATION`. | NCI/EPS not applicable. | `NetCashProvidedByUsedInInvestingActivities`. | Confirm discontinued-operation and dimension scope. | Approve filing vintage and cutoff; distinguish YTD from standalone duration. | Verify duration, unit, and source sign; do not conflate with CAPEX. | `BLOCKED`; no balance-change derivation. |
| `financing_cash_flow` | `CONDITIONAL` | Net financing cash flow for interval; monetary, reported currency; `DURATION`. | NCI/EPS not applicable. | `NetCashProvidedByUsedInFinancingActivities`. | Confirm discontinued-operation and dimension scope. | Approve filing vintage and cutoff; distinguish YTD from standalone duration. | Verify duration, unit, and source sign. | `BLOCKED`; no financing-balance derivation. |

### Global metric rejection conditions

Regardless of any later policy selection:

- Never treat a missing value as numeric zero.
- Never infer period identity from `frame`, `fy`, or `fp` alone.
- Never sum competing concepts or select a conflict by row order.
- Never combine currency/unit, reporting basis, dimensions, or accession
  vintages that have not been shown compatible.
- Preserve the source fact and reported sign. A derived or transformed value
  needs its own calculation version and input lineage.
- Keep Basic and Diluted EPS distinct; keep parent-attributable and
  NCI-inclusive equity/income distinct.

## 6. Registry v1 entry gates

A metric remains `BLOCKED` until every applicable gate below has evidence,
an identified reviewer, and a recorded decision. A `CONDITIONAL` status alone
does not satisfy any gate.

1. **Metric definition and unit:** approve the economic meaning, currency/unit,
   expected period type, and any industry scope.
2. **Taxonomy mapping:** pin the filing-applicable taxonomy release; verify
   concept definition, data type, period type, unit, balance and relevant
   relationships; separately approve semantic equivalence.
3. **Period and sign:** approve instant/duration validation, YTD versus
   standalone-quarter rules, source-sign preservation, and any separately
   versioned transform.
4. **Attribution/variants:** explicitly approve NCI basis, EPS variant, debt
   scope, and any other relevant distinction; do not treat a similar concept
   as fallback.
5. **PIT:** approve timestamp sources, precision propagation, `pit_usable_at`
   derivation, cutoff boundary, timezone, and missing-evidence behavior as a
   named versioned policy.
6. **Filing vintage:** define original/amended/restated filing handling and
   same-period accession conflicts as-of each cutoff. Keep all source
   vintages append-only.
7. **Normalization version:** define immutable Registry and normalizer
   versions/hashes, applicability period, reviewer/approval metadata, and
   reproducible reprocessing behavior.
8. **Lineage and raw payload:** link every normalized result to its source
   Observation, accession/context, payload manifest and hash; derived metrics
   require immutable links to all input facts and a formula version.
9. **Quality and ambiguity:** define non-zero absence statuses, unsupported
   concept, invalid context, unit/period mismatch, insufficient inputs, PIT
   unavailability, and restatement conflict behavior. No success-shaped
   fallback and no zero-fill.
10. **Implementation and tests:** implement only after policy approval;
    validate with synthetic fixtures and mocked sources, without requiring
    live SEC requests. Verify schema constraints and feature cutoff behavior
    in the approved test environment.
11. **Activation decision:** approve a per-metric subset. Any unmet,
    unverified, or conflicting gate leaves that metric absent/`BLOCKED`; do
    not require all metrics to be enabled at once.

The current repository has no approved PIT policy version, and this document
does not authorize adding one. Registry v1 is not ready for activation.

## 7. Unresolved evidence and human decisions needed

- Name the accounting policy approvers and product owner; current repository
  documents do not assign these roles to individuals.
- Decide the seven accounting policies in section 3 and record rationale,
  official evidence, scope, reviewer, approval date, and effective registry
  version.
- Identify an authoritative source for exact public availability and establish
  whether acceptance time is sufficient for the intended PIT use.
- Define date-only filing behavior at intraday and daily cutoffs without
  inventing an instant.
- Approve accession/vintage precedence, amendment scope, restatement
  treatment, and same-period conflict handling.
- Decide when YTD values across separate filings may be paired and how fiscal
  year changes, stub periods, and 52/53-week periods are treated.
- Review actual filing contexts only in a separately authorized,
  non-production evidence-validation stage; no issuer facts were fetched for
  this document.
- The four 2026 `NOT_FOUND` concepts and their 2018–2026 history remain as
  recorded in the companion design. Historical presence or deprecation does
  not make any one a current approved mapping.

## 8. Change and safety record

- This is a human approval-preparation document, not a policy approval.
- No metric status, concept mapping, Registry entry, or PIT policy was
  approved or activated.
- No Python source, model, Repository, migration, test, or Observation was
  changed.
- No database, SEC endpoint, issuer data, or brokerage service was accessed.
- No commit or push was performed.
