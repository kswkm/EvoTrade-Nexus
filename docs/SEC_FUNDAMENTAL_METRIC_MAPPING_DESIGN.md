# SEC Fundamental Metric and Concept Mapping Design

Status: design only; no mapping in this document is approved for production.

For human review of the unresolved accounting and point-in-time decisions for
the 19 metrics, see
[SEC_FUNDAMENTAL_POLICY_APPROVAL_MATRIX.md](./SEC_FUNDAMENTAL_POLICY_APPROVAL_MATRIX.md).
That approval-preparation document does not approve any metric or PIT policy.

## 1. Scope and evidence boundary

This document defines proposed internal metric meanings and a versioned
Company Facts mapping registry. It does not parse SEC data, approve a concept
mapping, establish a historical PIT policy, or authorize database changes.

Repository facts below were verified from the current source tree:

- `SECFundamentalCollector` preserves Company Facts as a JSON response and
  stores its original response bytes. It does not normalize facts or create
  Fundamental Observations. See
  [sec_fundamental_collector.py](../app/services/sec_fundamental_collector.py)
  and [SEC_EDGAR_COLLECTION_FOUNDATION.md](./SEC_EDGAR_COLLECTION_FOUNDATION.md).
- The Company Facts validator checks the top-level object, `cik`, and `facts`
  shape and CIK identity. It does not validate each taxonomy, concept, unit, or
  fact row. See
  [sec_response_validator.py](../app/services/sec_response_validator.py).
- The synthetic fixture illustrates `cik`, `entityName`, `facts`, taxonomy,
  concept, `label`, `units`, `val`, `start`, `end`, `filed`, `accn`, `fy`, and
  `form`. It does not include `description` or `frame` and is not evidence of
  the complete production schema. See
  [companyfacts_CIK0000000001.json](../tests/fixtures/sec_edgar/companyfacts_CIK0000000001.json).
- The repository contains no official SEC or FASB US-GAAP taxonomy definition
  files or linkbases. The official 2026 taxonomy-property evidence is now in
  section 4.1; internal mapping equivalence remains unverified and unapproved.

Candidate names are taken from the requested list. FASB 2026 schema and
linkbase attributes were reviewed below, but neither a taxonomy property nor a
taxonomy relationship by itself approves the candidate as an internal metric
mapping. Industry usage and issuer reporting behavior were not tested against
SEC filings. The requested SEC documentation pages returned HTTP 403; no SEC
API endpoint or issuer data was accessed.

## 2. Existing data model and behavior

`FundamentalObservationRecord` is in
[models.py](../app/db/models.py), with writes in
[fundamental_repository.py](../app/services/fundamental_repository.py).
Existing column names are:

- Metric and source identity: `metric`, `source_metric`, `taxonomy`,
  `xbrl_concept`, `context_id`, `provider_record_id`.
- Value and measurement: `value_numeric` or `value_text`, `unit`, `currency`.
- Period and filing: `fiscal_period_start`, `fiscal_period_end`,
  `period_type`, `form_type`, `accession_number`, `filed_at`, `accepted_at`,
  `published_at`.
- Availability and policy: `available_at`, `pit_usable_at`, `pit_mode`,
  `pit_policy_version`, `timestamp_precision`, `availability_basis`.
- Versioning and provenance: `revision`, `supersedes_id`,
  `source_payload_uri`, `payload_hash`, `normalization_version`,
  `quality`, `quality_reason`, `collection_run_id`.

The model calls the source columns `taxonomy` and `xbrl_concept`, not
`source_taxonomy` or `source_concept`. Period columns are named
`fiscal_period_start` and `fiscal_period_end`.

The database permits `INSTANT`, `DURATION`, and `UNKNOWN`. It requires exactly
one of numeric/text value. Existing Observation quality values are
`VALID`, `DEGRADED`, `AMBIGUOUS`, `INVALID`, `UNAVAILABLE`, and
`PENDING_REVIEW`; the normalization statuses listed later in this document
are not currently persisted as a dedicated status field.

Observation revisions are append-only. `revision` and `supersedes_id` identify
a revision of the same provider record; database validation requires stable
source identity and increasing availability/revision. The separate
`fundamental_observation_lineage` stores `logical_fact_id`,
`logical_revision`, identity payload and a logical supersedes link. It is not
a general many-input-to-one-output normalization lineage.

`feature_run_fundamental_inputs` records an Observation ID and revision. Its
database trigger validates the revision, PIT availability at the
`feature_runs.data_cutoff_at`, and asset mapping. However,
[feature_engineering.py](../app/services/feature_engineering.py) and
[feature_repository.py](../app/services/feature_repository.py) currently
calculate and persist price features from market bars; no Fundamental Feature
calculation pipeline was found.

The Repository currently declares no approved PIT policy versions. A
non-null `pit_usable_at` is rejected unless its policy version is explicitly
approved. No historical PIT timestamp policy is approved by this design.

## 3. Internal metric definitions (proposed)

These are internal working definitions, not claims about the official meaning
of a named taxonomy concept. They define what the application intends to
measure. All concepts remain unusable until separately verified and approved.

| metric_key | Statement | Intended measurement | Expected unit | Period type | Sign and period policy | Variant / unresolved scope |
|---|---|---|---|---|---|---|
| `revenue` | Income | Issuer-reported revenue for the stated reporting interval | Monetary unit; preserve currency | DURATION | Preserve reported value/sign. Sum only verified, non-overlapping standalone intervals. | Revenue recognition and industry presentation require concept review. |
| `cost_of_revenue` | Income | Reported cost directly associated with recognized revenue | Monetary unit; preserve currency | DURATION | Preserve source sign. Do not negate or sum overlapping YTD values. | Cost of goods, services, and broader cost-of-revenue labels may differ. |
| `gross_profit` | Income | Reported gross profit for the stated interval | Monetary unit; preserve currency | DURATION | Direct reported fact preferred. Derived revenue less cost is a distinct, versioned calculation. | Derivation allowed only with matching period, currency, and reporting basis. |
| `operating_income` | Income | Reported operating income/loss for the stated interval | Monetary unit; preserve currency | DURATION | Preserve reported sign; only standalone non-overlapping intervals may be summed. | Do not substitute operating cash flow or a similarly named subtotal. |
| `net_income` | Income | Net income/loss under a specifically approved attribution basis | Monetary unit; preserve currency | DURATION | Preserve reported sign; sum only standalone compatible intervals. | Consolidated, parent-attributable, and common-shareholder amounts must not be conflated. Basis is still open. |
| `eps_basic` | Income | Basic earnings per share | Monetary unit per share | DURATION | Preserve reported value. Never sum quarterly or annual EPS. | Basic variant only. |
| `eps_diluted` | Income | Diluted earnings per share | Monetary unit per share | DURATION | Preserve reported value. Never sum quarterly or annual EPS. | Diluted variant only; never substitute basic EPS. |
| `total_assets` | Balance sheet | Reported total assets at the reporting date | Monetary unit; preserve currency | INSTANT | No sign transform; never sum across dates. | Require an end date and instant-compatible concept. |
| `total_liabilities` | Balance sheet | Reported total liabilities at the reporting date | Monetary unit; preserve currency | INSTANT | No sign transform; never sum across dates. | Do not infer this as assets less equity when absent. |
| `stockholders_equity` | Balance sheet | Reported stockholders' equity at the reporting date | Monetary unit; preserve currency | INSTANT | No sign transform; never sum across dates. | Whether the selected definition includes NCI is unresolved; not feature-eligible until defined. |
| `stockholders_equity_incl_nci` | Balance sheet | Reported stockholders' equity including noncontrolling interests | Monetary unit; preserve currency | INSTANT | No sign transform; never sum across dates. | Must remain distinct from parent-attributable equity. |
| `cash_and_equivalents` | Balance sheet | Cash and cash equivalents at the reporting date | Monetary unit; preserve currency | INSTANT | No sign transform; never sum across dates. | Restricted cash inclusion is not assumed. |
| `current_assets` | Balance sheet | Reported current assets at the reporting date | Monetary unit; preserve currency | INSTANT | No sign transform; never sum across dates. | Require a current-asset concept with verified semantics. |
| `current_liabilities` | Balance sheet | Reported current liabilities at the reporting date | Monetary unit; preserve currency | INSTANT | No sign transform; never sum across dates. | Require a current-liability concept with verified semantics. |
| `long_term_debt` | Balance sheet | Debt classified as noncurrent, excluding current maturities | Monetary unit; preserve currency | INSTANT | No sign transform; never sum across dates. | Lease inclusion and debt component scope are unresolved; `LongTermDebt` is not an automatic fallback. |
| `operating_cash_flow` | Cash flow | Net cash provided by/used in operating activities over the interval | Monetary unit; preserve currency | DURATION | Preserve reported cash-flow sign; sum only compatible standalone intervals. | Do not use a balance-sheet cash change as a substitute. |
| `capital_expenditures` | Cash flow | Cash payments for acquisition of property, plant, and equipment under an approved scope | Monetary unit; preserve currency | DURATION | Preserve the source value/sign. No global sign inversion or absolute value. | Scope of productive assets and capitalized items needs review. |
| `investing_cash_flow` | Cash flow | Net cash provided by/used in investing activities over the interval | Monetary unit; preserve currency | DURATION | Preserve reported cash-flow sign; sum only compatible standalone intervals. | Not equivalent to CAPEX. |
| `financing_cash_flow` | Cash flow | Net cash provided by/used in financing activities over the interval | Monetary unit; preserve currency | DURATION | Preserve reported cash-flow sign; sum only compatible standalone intervals. | Do not infer from financing balance-sheet changes. |

### Unit and period acceptance rules

- Read unit from the fact's `units` key. Do not assume every issuer reports USD.
- A monetary unit must be compatible with the metric and currency. No FX
  conversion is implied by this registry.
- EPS uses a per-share unit, not a monetary-total unit. Basic and diluted
  variants are independent metrics.
- `start` plus `end` is a Duration candidate; `end` without `start` is an
  Instant candidate. These are structural candidates only; validate against
  the metric's expected period type and available filing context.
- Do not infer a fiscal period or XBRL context from `frame`, `fy`, or `fp`
  alone. Preserve these source fields when present, but require compatible
  period dates and filing identity.
- Balance-sheet instant values are never summed. Income and cash-flow
  durations can be summed only after proving the values represent adjacent,
  non-overlapping standalone periods.
- YTD values are not standalone quarters. A YTD subtraction is allowed only
  when the two inputs match issuer, fiscal year, metric definition, approved
  concept mapping, taxonomy, unit/currency, reporting basis, and compatible
  filing vintage. Persist both inputs and the exact calculation version.
- Prefer a directly reported annual value. A four-quarter sum is a derived
  alternative only when all four compatible standalone quarters are present.

## 4. SEC US-GAAP concept mapping review

### Status and priority

Every listed candidate's **internal mapping decision** remains
`UNVERIFIED`, with no priority. The independent 2026 taxonomy evidence status
and reviewed properties are in section 4.1. Names below remain candidates;
taxonomy evidence does not imply `APPROVED`, `CONDITIONAL`,
`REVIEW_REQUIRED`, or `REJECTED` semantic equivalence.

| metric_key | taxonomy | Candidate concept | Status | Priority | Review note |
|---|---|---|---|---|---|
| `revenue` | `us-gaap` | `RevenueFromContractWithCustomerExcludingAssessedTax` | UNVERIFIED | none | Verify definition and scope; no preferred status yet. |
| `revenue` | `us-gaap` | `RevenueFromContractWithCustomerIncludingAssessedTax` | UNVERIFIED | none | Tax treatment may change comparability; do not merge without review. |
| `revenue` | `us-gaap` | `SalesRevenueNet` | UNVERIFIED | none | Verify scope and industry use. |
| `revenue` | `us-gaap` | `Revenues` | UNVERIFIED | none | Verify whether its definition is equivalent for the intended metric. |
| `cost_of_revenue` | `us-gaap` | `CostOfRevenue` | UNVERIFIED | none | Verify statement placement, scope, and sign. |
| `cost_of_revenue` | `us-gaap` | `CostOfGoodsAndServicesSold` | UNVERIFIED | none | Verify whether it is comparable to the internal definition. |
| `cost_of_revenue` | `us-gaap` | `CostOfGoodsSold` | UNVERIFIED | none | Goods-only wording requires scope review. |
| `cost_of_revenue` | `us-gaap` | `CostOfServices` | UNVERIFIED | none | Services scope requires industry review. |
| `gross_profit` | `us-gaap` | `GrossProfit` | UNVERIFIED | none | Verify official definition, unit, and period type. |
| `operating_income` | `us-gaap` | `OperatingIncomeLoss` | UNVERIFIED | none | Verify definition and income-statement scope. |
| `net_income` | `us-gaap` | `NetIncomeLoss` | UNVERIFIED | none | Verify attribution basis before approval. |
| `net_income` | `us-gaap` | `ProfitLoss` | UNVERIFIED | none | Explicitly not an automatic substitute for `NetIncomeLoss`. |
| `eps_basic` | `us-gaap` | `EarningsPerShareBasic` | UNVERIFIED | none | Verify per-share unit and duration semantics. |
| `eps_diluted` | `us-gaap` | `EarningsPerShareDiluted` | UNVERIFIED | none | Verify per-share unit and duration semantics. |
| `total_assets` | `us-gaap` | `Assets` | UNVERIFIED | none | Verify definition and instant period type. |
| `total_liabilities` | `us-gaap` | `Liabilities` | UNVERIFIED | none | Verify definition and instant period type. |
| `stockholders_equity` | `us-gaap` | `StockholdersEquity` | UNVERIFIED | none | Verify NCI treatment; do not infer from the name. |
| `stockholders_equity_incl_nci` | `us-gaap` | `StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest` | UNVERIFIED | none | Verify official definition and whether it is distinct from the other equity metric. |
| `cash_and_equivalents` | `us-gaap` | `CashAndCashEquivalentsAtCarryingValue` | UNVERIFIED | none | Verify restricted-cash scope and instant type. |
| `current_assets` | `us-gaap` | `AssetsCurrent` | UNVERIFIED | none | Verify definition and instant period type. |
| `current_liabilities` | `us-gaap` | `LiabilitiesCurrent` | UNVERIFIED | none | Verify definition and instant period type. |
| `long_term_debt` | `us-gaap` | `LongTermDebtNoncurrent` | UNVERIFIED | none | Verify exclusion of current maturities and debt scope. |
| `long_term_debt` | `us-gaap` | `LongTermDebtAndFinanceLeaseObligationsNoncurrent` | UNVERIFIED | none | Lease inclusion may differ; do not equate without policy. |
| `long_term_debt` | `us-gaap` | `LongTermDebt` | UNVERIFIED | none | Explicitly not an automatic fallback; verify current/noncurrent scope. |
| `operating_cash_flow` | `us-gaap` | `NetCashProvidedByUsedInOperatingActivities` | UNVERIFIED | none | Verify definition, unit, period type, and sign interpretation. |
| `capital_expenditures` | `us-gaap` | `PaymentsToAcquirePropertyPlantAndEquipment` | UNVERIFIED | none | Verify scope and reported sign; no automatic sign reversal. |
| `capital_expenditures` | `us-gaap` | `PaymentsToAcquireProductiveAssets` | UNVERIFIED | none | Verify asset scope and whether equivalent to the internal definition. |
| `investing_cash_flow` | `us-gaap` | `NetCashProvidedByUsedInInvestingActivities` | UNVERIFIED | none | Verify definition, unit, period type, and sign interpretation. |
| `financing_cash_flow` | `us-gaap` | `NetCashProvidedByUsedInFinancingActivities` | UNVERIFIED | none | Verify definition, unit, period type, and sign interpretation. |

The registry must not assign priority based on this table's row order. A
priority is meaningful only after an authoritative definition and equivalence
decision are recorded. Multiple candidate values for one metric and period
must not be summed. If simultaneously eligible approved candidates disagree,
return `AMBIGUOUS_CONCEPT` and preserve each source.

### 4.1 Official taxonomy evidence review

The evidence status below describes the requested candidate's presence and
properties in the **2026 FASB US-GAAP taxonomy package only**:

- `VERIFIED`: the 2026 schema declaration and connected label/documentation
  and presentation, calculation, or definition linkbase evidence were
  inspected. It is not approval for an internal metric.
- `NOT_FOUND`: no declaration was found in the 2026 US-GAAP schema. Residual
  references in other package files, if noted, do not establish a current
  concept definition or replacement.
- No requested candidate is marked `DEPRECATED`: none was found as the
  deprecated-concept endpoint in the 2026 US-GAAP deprecated definition
  network. Absence from the schema alone is not proof of deprecation.

#### Concept evidence table

All taxonomy links cited in the table are members of the official ZIP listed
in the source inventory. `P`, `C`, and `D` counts are the number of connected
presentation, calculation, and definition relationships found for the
candidate across the package; examples show one inspected role/relationship.
The relationship samples are evidence of taxonomy structure, not proof that a
registrant reports the concept or that calculation-linkbase arithmetic
reconstructs the registrant's reported amount.

| Candidate | Evidence | 2026 XSD type / period / balance | Official label and documentation meaning (abridged) | Linkbase evidence (sample role / relationship) |
|---|---|---|---|---|
| `RevenueFromContractWithCustomerExcludingAssessedTax` | VERIFIED | monetary / duration / credit | Revenue from customer contracts, excluding assessed tax collected from customers. | P10, C2, D16; P `RevenuefromContractswithCustomers`: `DisaggregationOfRevenueLineItems` → concept; C `StatementOfOtherComprehensiveIncome`: `Revenues` → concept (+1); D `RevenuefromContractswithCustomersDisaggregationOfRevenueTable`: `DisaggregationOfRevenueLineItems` → concept. |
| `RevenueFromContractWithCustomerIncludingAssessedTax` | VERIFIED | monetary / duration / credit | Revenue from customer contracts, including assessed tax collected from customers. | P10, C2, D14; P `InterimReporting`: `SelectedQuarterlyFinancialInformationAbstract` → concept; C `RevenuefromContractswithCustomers`: `Revenues` → concept (+1); D collaborative-arrangements table: line items → concept. |
| `SalesRevenueNet` | NOT_FOUND | — | No 2026 schema declaration or connected standard label/documentation found. Residual references occur in certain industry linkbase files; no replacement was established. | No connected P/C/D relationship resolved for this candidate. |
| `Revenues` | VERIFIED | monetary / duration / credit | Revenue from goods, services, insurance premiums, or other activities constituting an earning process. | P19, C29, D19; P `DerivativeInstrumentsAndHedgingActivities`: `ReclassificationAdjustmentOutOfAccumulatedOtherComprehensiveIncomeOnDerivativesLineItems` → concept; C `RevenuefromContractswithCustomers`: concept → `RevenueFromContractWithCustomerIncludingAssessedTax` (+1); D same derivatives role/parent → concept. |
| `CostOfRevenue` | VERIFIED | monetary / duration / debit | Aggregate cost of goods produced and sold and services rendered during the period. | P12, C15, D12; P `InvestmentsEquityMethodAndJointVentures`: `GrossProfitAbstract` → concept; C `StatementOfIncome`: `GrossProfit` → concept (-1); D equity-method schedule: `GrossProfitAbstract` → concept. |
| `CostOfGoodsAndServicesSold` | VERIFIED | monetary / duration / debit | Costs of goods produced and sold and services rendered; documentation excludes financial-services costs. | P8, C3, D9; P `DerivativeInstrumentsAndHedgingActivities`: reclassification line items → concept; C `StatementOfIncome`: `CostOfRevenue` → concept (+1); D same derivatives role/parent → concept. |
| `CostOfGoodsSold` | NOT_FOUND | — | No 2026 schema declaration or connected standard label/documentation found. Residual references occur in industry/lease-related package files; no replacement was established. | No connected P/C/D relationship resolved for this candidate. |
| `CostOfServices` | NOT_FOUND | — | No 2026 schema declaration or connected standard label/documentation found. Residual references occur in industry and reference files; no replacement was established. | No connected P/C/D relationship resolved for this candidate. |
| `GrossProfit` | VERIFIED | monetary / duration / credit | Aggregate revenue less cost of goods and services sold or directly attributable operating expenses. | P8, C3, D7; P `InvestmentsEquityMethodAndJointVentures`: `GrossProfitAbstract` → concept; C `StatementOfIncome`: `GrossProfit` → `Revenues` (+1) and `CostOfRevenue` (-1); D equity-method schedule: `GrossProfitAbstract` → concept. |
| `OperatingIncomeLoss` | VERIFIED | monetary / duration / credit | Net result after deducting operating expenses from operating revenues. | P7, C6, D5; P `InterimReporting`: `SelectedQuarterlyFinancialInformationAbstract` → concept; C `StatementOfIncome`: `OperatingIncomeLoss` → `GrossProfit` (+1); D `SegmentReporting`: `SegmentReportingInformationOperatingIncomeLossAbstract` → concept. |
| `NetIncomeLoss` | VERIFIED | monetary / duration / credit | Portion of after-tax profit or loss attributable to the parent. | P16, C6, D15; P `EarningsPerShare`: `NetIncomeLossAbstract` → concept; C minority-interest consolidation role → concept (+1); D EPS schedule: `NetIncomeLossAbstract` → concept. |
| `ProfitLoss` | VERIFIED | monetary / duration / credit | Consolidated after-tax profit or loss, including the portion attributable to noncontrolling interests. | P28, C9, D26; P `AccountingChangesAndErrorCorrections`: `NewAccountingPronouncementsOrChangeInAccountingPrincipleLineItems` → concept; C investment-company equity role: `StockholdersEquityPeriodIncreaseDecrease` → concept (+1); D same accounting-changes role/parent → concept. |
| `EarningsPerShareBasic` | VERIFIED | per-share / duration / no balance attribute | Basic net income or loss per common share or unit for the reporting period. | P12, C4, D11; P `AccountingChangesAndErrorCorrections`: `NewAccountingPronouncementsOrChangeInAccountingPrincipleLineItems` → concept; C `StatementOfIncome`: `EarningsPerShareBasic` → `IncomeLossFromContinuingOperationsPerBasicShare` (+1); D same accounting-changes role/parent → concept. |
| `EarningsPerShareDiluted` | VERIFIED | per-share / duration / no balance attribute | Diluted net income or loss available per common share or unit for the reporting period. | P12, C4, D11; P `AccountingChangesAndErrorCorrections`: `NewAccountingPronouncementsOrChangeInAccountingPrincipleLineItems` → concept; C `StatementOfIncome`: `EarningsPerShareDiluted` → `IncomeLossFromContinuingOperationsPerDilutedShare` (+1); D same accounting-changes role/parent → concept. |
| `Assets` | VERIFIED | monetary / instant / debit | Asset recognized for a present right to economic benefit. | P15, C63, D15; P `AccountingPolicies`: `AssetsAbstract` → concept; C `StatementOfFinancialPositionClassified`: `Assets` → `AssetsCurrent` (+1); D variable-interest-entities table: `AssetsAbstract` → concept. |
| `Liabilities` | VERIFIED | monetary / instant / credit | Liability recognized for a present obligation requiring transfer or other economic benefit. | P11, C56, D12; P `AccountingPolicies`: `LiabilitiesAbstract` → concept; C classified statement: `LiabilitiesAndStockholdersEquity` → `Liabilities` (+1); D variable-interest-entities table: `LiabilitiesAbstract` → concept. |
| `StockholdersEquity` | VERIFIED | monetary / instant / credit | Parent-attributable equity; excludes temporary equity and NCI-attributable equity. | P11, C37, D11; P equity-method role: NCI equity abstract → concept; C classified statement: NCI-including equity → concept (+1); D equity-method table: NCI equity abstract → concept. |
| `StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest` | VERIFIED | monetary / instant / credit | Parent and noncontrolling-interest equity; excludes temporary equity. | P15, C4, D13; P equity-method role: NCI equity abstract → concept; C regulated-operations role: capitalization → concept (+1); D equity-method table: NCI equity abstract → concept. |
| `CashAndCashEquivalentsAtCarryingValue` | VERIFIED | monetary / instant / debit | Cash and cash equivalents, including demand deposits; exact restricted-cash scope needs separate review. | P12, C9, D9; P cash-and-cash-equivalents role: abstract → concept; C cash-flow role: discontinued-operations balance → concept (+1); D cash-and-cash-equivalents table: abstract → concept. |
| `AssetsCurrent` | VERIFIED | monetary / instant / debit | Asset recognized for a present right to economic benefit and classified as current. | P7, C25, D8; P `AccountingPolicies`: `AssetsAbstract` → concept; C classified statement: `Assets` → concept (+1); D variable-interest-entities table: `AssetsAbstract` → concept. |
| `LiabilitiesCurrent` | VERIFIED | monetary / instant / credit | Normal-operation obligations expected to be paid within twelve months or the longer operating cycle. | P7, C28, D8; P `AccountingPolicies`: `LiabilitiesAbstract` → concept; C classified statement: `Liabilities` → concept (+1); D variable-interest-entities table: `LiabilitiesAbstract` → concept. |
| `LongTermDebtNoncurrent` | VERIFIED | monetary / instant / credit | Long-term debt, net of specified premium/discount and issuance costs, classified noncurrent; excludes leases. | P5, C17, D3; P `Debt`: `LongTermDebtNoncurrentAbstract` → concept; C regulated-operations capitalization role: capitalization → concept (+1); D real-estate classified-position role: abstract → concept. |
| `LongTermDebtAndFinanceLeaseObligationsNoncurrent` | NOT_FOUND | — | No matching declaration or reference found in the 2026 package. | No connected P/C/D relationship found. |
| `LongTermDebt` | VERIFIED | monetary / instant / credit | Long-term debt net of specified premium/discount and issuance costs; excludes leases; definition does not establish noncurrent-only scope. | P14, C27, D8; P debt maturity role: `LongTermDebtByMaturityAbstract` → concept; C alternative classified-position role: debt including current maturities → concept (+1); D debt-instrument table: combined debt abstract → concept. |
| `NetCashProvidedByUsedInOperatingActivities` | VERIFIED | monetary / duration / no balance attribute | Cash inflow/outflow from operating activities, including discontinued operations. | P6, C5, D6; P indirect-deposit-operations cash-flow role: abstract → concept; C direct cash-flow role: concept → continuing-operations component (+1); D cash-flow statement table: abstract → concept. |
| `PaymentsToAcquirePropertyPlantAndEquipment` | VERIFIED | monetary / duration / credit | Cash outflow to acquire long-lived physical assets used in operations and not held for resale. | P4, C10, D4; P indirect-deposit-operations cash-flow role: abstract → concept; C indirect cash-flow role: `PaymentsToAcquireProductiveAssets` → concept (+1); D cash-flow statement table: abstract → concept. |
| `PaymentsToAcquireProductiveAssets` | VERIFIED | monetary / duration / credit | Cash outflow for PP&E, capital improvements, software, and other intangible assets. | P6, C10, D6; P business-combinations role: asset-acquisition consideration abstract → concept; C same role: consideration → concept (+1); D asset-acquisition table: abstract → concept. |
| `NetCashProvidedByUsedInInvestingActivities` | VERIFIED | monetary / duration / debit | Cash inflow/outflow from investing activities, including discontinued operations. | P5, C3, D5; P indirect-deposit-operations cash-flow role: abstract → concept; C indirect cash-flow role: restricted-cash period change → concept (+1); D cash-flow statement table: abstract → concept. |
| `NetCashProvidedByUsedInFinancingActivities` | VERIFIED | monetary / duration / debit | Cash inflow/outflow from financing activities, including discontinued operations. | P5, C3, D5; P indirect-deposit-operations cash-flow role: abstract → concept; C indirect cash-flow role: restricted-cash period change → concept (+1); D cash-flow statement table: abstract → concept. |

#### Official source inventory

Retrieved 2026-12-15. Artifacts remain in isolated session storage and were
read directly or inspected without modifying the ZIP; no source artifact was
added to the repository.

| Official source | Artifact / result | Size | SHA-256 |
|---|---|---:|---|
| [FASB 2026 US-GAAP Taxonomy directory](https://xbrl.fasb.org/us-gaap/2026/) and [taxonomy ZIP](https://xbrl.fasb.org/us-gaap/2026/us-gaap-2026.zip) | `us-gaap-2026.zip` (624 entries; namespace `http://fasb.org/us-gaap/2026`) | 7,387,980 bytes | `F4C8B8B5697BA7D825A8614B159611CD25A46640E98A9737CDA1E4A672BD4C81` |
| [FASB 2025 taxonomy ZIP](https://xbrl.fasb.org/us-gaap/2025/us-gaap-2025.zip) | `us-gaap-2025.zip` | 7,101,405 bytes | `A3B835925AD74030EB5BE865A26D7DFE44013081C4AB7204B6122316A685FFF4` |
| [FASB 2024 taxonomy ZIP](https://xbrl.fasb.org/us-gaap/2024/us-gaap-2024.zip) | `us-gaap-2024.zip` | 7,115,653 bytes | `DECDD417D86FF7BFB5CA166C0CA1001017AEA873673544A8D7F91C34BF5D82DF` |
| [FASB 2023 taxonomy ZIP](https://xbrl.fasb.org/us-gaap/2023/us-gaap-2023.zip) | `us-gaap-2023.zip` | 6,607,657 bytes | `B48FBB7BE5CBAEF5532EBFF51394176CA6E7241FFCE5FC88812485B8E6F9D6FD` |
| [FASB 2022 taxonomy ZIP](https://xbrl.fasb.org/us-gaap/2022/us-gaap-2022.zip) | `us-gaap-2022.zip` | 6,485,888 bytes | `8AF6FBBCEC3818CD372F391CECE9E62018E115B7B65EA75A6A38B9709AF3AB37` |
| [FASB 2021 taxonomy ZIP](https://xbrl.fasb.org/us-gaap/2021/us-gaap-2021-01-31.zip) | `us-gaap-2021-01-31.zip` | 6,526,936 bytes | `2E4309134CF62FF7AD61A371333FE52C6002279706BBA244B63B4E64B8274843` |
| [FASB 2020 taxonomy ZIP](https://xbrl.fasb.org/us-gaap/2020/us-gaap-2020-01-31.zip) | `us-gaap-2020-01-31.zip` | 6,345,468 bytes | `043D45481D7BAACB2F04EBD97DBCFECDC6706B74E38FE002C4B4703EF7A0A4D2` |
| [FASB 2019 taxonomy ZIP](https://xbrl.fasb.org/us-gaap/2019/us-gaap-2019-01-31.zip) | `us-gaap-2019-01-31.zip` | 5,728,252 bytes | `16EA8C9F25E61A3D2E824AB917067F787683C9EEFF2147CBE3B0463508D1D667` |
| [FASB 2018 taxonomy ZIP](https://xbrl.fasb.org/us-gaap/2018/us-gaap-2018-01-31.zip) | `us-gaap-2018-01-31.zip` | 5,554,418 bytes | `1C1DAC3D1CF8575C3E0F425A8DD6D800D8989FEBBDDFC3F42C62F802715D3D7F` |
| FASB 2026 package file inventory, listed from the release directory | `USGAAP2026FileList.xml` | 56,238 bytes | `AA7E115B29BB69CC0FD0E3165BAC9CB9502284C9963A8C8FC04248B633FE9BD6` |
| [FASB technical guide](https://xbrl.fasb.org/resources/annualrelease/2026/GAAP_Financial_Reporting_Taxonomy_and_Data_Quality_Committee_Rules_Taxonomy_Technical_Guide.pdf); actual filename differs from the proposed URL | `GAAP_Financial_Reporting_Taxonomy_and_Data_Quality_Committee_Rules_Taxonomy_Technical_Guide.pdf` | 907,356 bytes | `5A0307F2C1DF596A5CBBFF3042AA4C4D645E7A53B0BC04EC1B14059E46884794` |
| [SEC 2026 taxonomy update](https://www.sec.gov/newsroom/whats-new/2603-2026-xbrl-taxonomies-update) | HTTP 403; content not reviewed | — | — |
| [SEC Company Facts API documentation](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) | HTTP 403; content not reviewed | — | — |

The archive contains the core schema
(`us-gaap-2026/elts/us-gaap-2026.xsd`), label and documentation linkbases,
statement and disclosure presentation/calculation/definition linkbases,
deprecated-concept definition/presentation files, and entry points including
`us-gaap-2026/entire/us-gaap-entryPoint-std-2026.xsd` and
`us-gaap-2026/entire/us-gaap-entryPoint-all-2026.xsd`. No separate manifest
file was identified by name; the official file list and entry points were
inspected. The technical guide's actual directory-listed name and artifact
hash are recorded above; it was not used to infer candidate-specific
definitions.

#### Taxonomy version policy

The 2026 package is an evidence version for this review, not a universal
mapping version. A future registry must pin taxonomy family, release,
namespace, package SHA-256, and entry point for each review. Select the release
applicable to the filing rather than applying the latest release to historical
facts. A taxonomy upgrade requires a new evidence review and registry version;
do not silently carry forward a previous release's mapping or status. Which
historical releases to support, and how to identify a filing's applicable
release when source metadata is incomplete, remain open decisions.

#### Period, unit, balance, and linkbase interpretation

- The schema declares the 25 `VERIFIED` candidates as monetary or per-share
  items and marks them `instant` or `duration` as shown. EPS has
  `dtr-types:perShareItemType`; monetary concepts use
  `xbrli:monetaryItemType`. The fact's actual currency/unit still comes from
  the filed fact and must be checked; the taxonomy type does not establish a
  common currency across issuers.
- The schema's `balance` attribute is recorded exactly in the table. It is an
  XBRL balance attribute, not an instruction to invert reported facts or a
  standalone cash-flow sign convention. In particular, both CAPEX candidates
  are `credit` balance concepts despite describing cash outflows. Preserve
  reported sign and inspect facts/contexts before any derived sign policy.
- Instant concepts are balance-sheet-date candidates; duration concepts
  represent interval facts. `fy`, `fp`, and `frame` do not replace `start`,
  `end`, context, or filing-vintage validation. The taxonomy does not establish
  whether a reported duration is standalone-quarter or YTD.
- Presentation roles vary across statement, industry, and disclosure
  networks. A concept's presence in a role is not evidence that every issuer
  reports it in that statement position. Definition relationships may carry
  dimensions; dimensionally distinct facts must not be collapsed without an
  approved scope rule.
- Calculation relationships are taxonomy relationships, not guaranteed
  issuer-specific equations. For example, the 2026 statement-of-income
  calculation network links `GrossProfit` to `Revenues` with weight +1 and
  `CostOfRevenue` with weight -1. This does not authorize synthesizing a
  missing filed `GrossProfit`, nor prove every issuer's presentation uses
  precisely those components.

#### Deprecation and metric-equivalence review

The package's `us-gaap-depcon-def-2026.xml` declares deprecation arcroles for
deprecated concepts and related concept relationships. Arc direction matters:
a concept appearing as the source of a dimensionally-qualified-concept to
deprecated-concept relationship is not thereby itself deprecated. None of the
requested candidates is identified as a deprecated-concept endpoint in the
2026 network. This is a release-specific result: section 4.2 records historical
deprecated labels and qualified relationships for three candidates absent
from the 2026 schema.

Taxonomy evidence establishes these distinctions but does not approve any
mapping:

- The two customer-contract revenue concepts explicitly differ on assessed
  tax included versus excluded. `Revenues` has a broader documented activity
  scope. They are not interchangeable by name or row order.
- `NetIncomeLoss` is parent-attributable; `ProfitLoss` includes the NCI
  portion. Keep the concepts and any corresponding internal metrics distinct.
- `StockholdersEquity` excludes NCI-attributable equity; the
  NCI-inclusive concept includes it. They must not be substituted for each
  other.
- Basic and diluted EPS are separate per-share duration concepts; neither is
  a fallback for the other.
- `LongTermDebtNoncurrent` expressly excludes leases and is noncurrent.
  `LongTermDebt` excludes leases but its definition does not establish
  noncurrent-only scope. The requested finance-lease concept was not found;
  a capital-lease concept is not an established replacement for that exact
  missing name.
- `CostOfRevenue` and `CostOfGoodsAndServicesSold` are both current concepts
  but have different definitions and calculation placements. The goods-only
  and services-only candidate names are deprecated in the reviewed historical
  releases and absent from the current schema.
- The CAPEX concepts have different asset scopes: PP&E versus productive
  assets including software and other intangibles. Neither taxonomy balance
  attributes nor calculation relationships settle an internal CAPEX sign or
  scope rule.

Accordingly, all candidate rows in the mapping table above retain mapping
status `UNVERIFIED` and priority `none`. The 2026 taxonomy evidence status
must be stored separately from registry approval status.

#### Unresolved evidence and verification limits

1. SEC Company Facts documentation and SEC's 2026 taxonomy-update page could
   not be reviewed because both returned HTTP 403. Do not infer Company Facts
   field guarantees or SEC taxonomy-acceptance policy from the FASB package.
2. No representative issuer filing, live SEC response, context instance, or
   Company Facts record was examined. This review verifies taxonomy artifacts,
   not actual reported facts, industry coverage, dimensions in issuer filings,
   or issuer-specific presentation.
3. Historical evidence confirms 2018 deprecation labels for three candidates;
   see section 4.2 for the qualified Cost concept relationships. No direct
   replacement was identified for `SalesRevenueNet` or the missing
   finance-lease debt concept.
4. The FASB 2026 release is an evidence version for this review, not a decision
   that 2026 is the correct release for every filing. Filing taxonomy
   applicability and historical release support remain open.

### 4.2 NOT_FOUND historical investigation

The official annual taxonomy snapshots from 2018 through 2026 were searched
for the four exact names from the 2026 evidence table. "First" and "last"
below mean the earliest and latest **reviewed annual snapshots** containing
the exact schema declaration; they do not claim a complete search of
pre-2018 releases.

| Exact candidate | 2026 result | Historical presence and first/last confirmed | Historical attributes, label, and relationships | Replacement evidence | Conclusion for internal use |
|---|---|---|---|---|---|
| `SalesRevenueNet` | NOT_FOUND | Present in 2018, 2019, and 2020; first reviewed: 2018, latest: 2020. Absent from 2021–2026. | `monetaryItemType`, DURATION, credit. Label: “Revenue, Net (Deprecated 2018-01-31)”. Documentation defines goods/services revenue reduced by returns, allowances, and discounts. The 2020 deprecated presentation places it under `DeprecatedItems`. | No direct replacement relationship for this concept was found in the reviewed deprecation definition links. `Revenues` has a broader definition; customer-contract revenue concepts have different scopes. Neither is an approved one-to-one replacement. | DEPRECATED historically; do not activate for Registry v1. Preserve it as a source concept for historical observations, but do not rewrite it to a current Revenue concept without a separately approved semantic rule. |
| `CostOfGoodsSold` | NOT_FOUND | Present in 2018, 2019, and 2020; first reviewed: 2018, latest: 2020. Absent from 2021–2026. | `monetaryItemType`, DURATION, debit. Label: “Cost of Goods Sold (Deprecated 2018-01-31)”. Documentation covers costs related to goods produced and sold. | In the 2020 deprecated definition network, `CostOfGoodsAndServicesSold` is related to this deprecated concept using `dep-dimensionallyQualifiedConcept-deprecatedConcept`; `ProductOrServiceAxis` and `ProductMember` relationships also occur. This is a dimension-qualified relation, not a pure rename or an unconditional equivalent. | DEPRECATED historically. The current aggregate concept is only a possible dimension-aware route when the required context is available and semantics are approved. Do not use the old tag as a current fallback. |
| `CostOfServices` | NOT_FOUND | Present in 2018, 2019, and 2020; first reviewed: 2018, latest: 2020. Absent from 2021–2026. | `monetaryItemType`, DURATION, debit. Label: “Cost of Services (Deprecated 2018-01-31)”. Documentation covers costs related to services rendered. | The 2020 deprecated definition network relates `CostOfGoodsAndServicesSold` to this deprecated concept through `dep-dimensionallyQualifiedConcept-deprecatedConcept`; `ProductOrServiceAxis` and `ServiceMember` relationships also occur. This is not a one-to-one replacement. | DEPRECATED historically. Do not treat `CostOfGoodsAndServicesSold` as an unconditional replacement; require validated dimension/context support and an approved scope rule. |
| `LongTermDebtAndFinanceLeaseObligationsNoncurrent` | NOT_FOUND | No exact schema declaration or exact-name reference in the reviewed 2018–2026 annual packages; no first or last confirmed version. | No exact-name label, documentation, data type, period type, balance attribute, presentation, or definition relationship was found. | No deprecation or replacement relationship was found. `LongTermDebtAndCapitalLeaseObligations` is a distinct, present concept in 2020 and 2026, typed monetary/INSTANT/credit and documented as noncurrent debt and lease obligations. No official relationship connects it to the missing finance-lease name; do not infer equivalence. | NOT_FOUND within the reviewed range, not DEPRECATED. Keep the requested metric scope unresolved; decide separately whether a capital/finance-lease-inclusive metric is wanted. |

For the first three names, the label and documentation text were consistent in
the reviewed 2018, 2019, and 2020 schema packages. Their 2018 deprecation date
is explicit in the standard labels. Their continued presence in the 2020
schema does not mean they were current or recommended; the label and
deprecated presentation say otherwise. None was declared in the 2021–2026
core schema.

The replacement relationships for the two historical cost tags are
dimension-qualified relationships from the 2020 deprecation linkbase, not
proof that a dimensionless Company Facts value is semantically equivalent.
The accessibility and representation of those dimensions in the intended
source must be verified before any such fallback is considered. No actual
issuer filing or Company Facts data was inspected.

### 4.3 Metric approval matrix and approval criteria

This matrix distinguishes taxonomy evidence from an internal metric decision.
`CONDITIONAL` is a design recommendation with explicit constraints, not
permission to activate the row. `REVIEW_REQUIRED` means an accounting or
industry decision remains. No metric is currently `APPROVED`. Even rows with
conditional semantic fit are blocked from Registry v1 until the independent
PIT policy and implementation gates are satisfied.

| Metric | Candidate concept and semantic fit | Unit, period, sign, and variant policy | Direct/derived rule; approval conditions and no-go cases | Design approval status | Registry v1 readiness |
|---|---|---|---|---|---|
| `revenue` | `RevenueFromContractWithCustomerExcludingAssessedTax` is the closest narrow candidate for customer-contract revenue excluding assessed tax. The including-tax concept differs; `Revenues` is broader. `SalesRevenueNet` is historically deprecated and has no direct replacement. | Monetary in reported currency; DURATION; preserve fact sign. Do not combine tax-included and tax-excluded concepts. | Direct reported fact only. Approve only after defining contract versus non-contract revenue, tax and returns treatment, consolidated/continuing scope, and eligible industries. Reject silent substitution among the candidates or summing conflicting concepts. | REVIEW_REQUIRED | BLOCKED: revenue scope and PIT |
| `cost_of_revenue` | `CostOfRevenue` and `CostOfGoodsAndServicesSold` have distinct definitions and calculation placements; the latter excludes financial-services costs. `CostOfGoodsSold` and `CostOfServices` are historically deprecated. | Monetary in reported currency; DURATION; preserve reported sign. | Direct current concept only after defining covered cost classes and industries. Use as a Gross Profit input only when metric, period, currency, reporting basis, filing vintage, and dimensions match. No historical deprecated tag fallback without explicit qualification. | REVIEW_REQUIRED | BLOCKED: cost scope and PIT |
| `gross_profit` | `GrossProfit` is the direct reported subtotal. Its statement calculation relationship is evidence of taxonomy structure, not a guarantee of issuer arithmetic. | Monetary in reported currency; DURATION; preserve reported sign. | Prefer direct `GrossProfit`. A derived value may be separate and conditional: approved Revenue minus approved cost, same issuer/context scope, period, currency, taxonomy/mapping version, filing vintage, and dimension; record formula version and all inputs. Never derive from mismatched or overlapping YTD facts. | CONDITIONAL | BLOCKED: PIT and calculation lineage |
| `operating_income` | `OperatingIncomeLoss` is net operating revenues less operating expenses; industry presentation can differ. It is not operating cash flow. | Monetary in reported currency; DURATION; preserve reported sign. | Direct reported concept only. Require a compatible income-statement context and approved discontinued/continuing-operation basis. Do not substitute similarly named subtotals or cash-flow concepts. | CONDITIONAL | BLOCKED: PIT and scope gate |
| `net_income` | `NetIncomeLoss` is attributable to the parent; `ProfitLoss` includes NCI. Neither establishes a common-shareholder basis. | Monetary in reported currency; DURATION; preserve reported sign. | Direct only after the product defines parent-attributable, consolidated including NCI, or common-shareholder income. Keep EPS numerator concepts separate; never choose by availability or derive one basis from another without explicit inputs. | REVIEW_REQUIRED | BLOCKED: attribution and PIT |
| `eps_basic` | `EarningsPerShareBasic` is the basic variant only. | Reported currency per share; DURATION; preserve the reported value. | Direct fact only, with the per-share unit and share/class context checked. Never sum quarterly EPS, split annual EPS into quarters, or substitute diluted EPS. Derivation requires a separate formula and weighted-average share lineage. | CONDITIONAL | BLOCKED: PIT and unit/context gate |
| `eps_diluted` | `EarningsPerShareDiluted` is the diluted variant only. | Reported currency per share; DURATION; preserve the reported value. | Direct fact only, with diluted share/class context checked. Never sum quarterly EPS, split annual EPS into quarters, or substitute basic EPS. Any calculation needs a separate formula and diluted weighted-average share lineage. | CONDITIONAL | BLOCKED: PIT and unit/context gate |
| `total_assets` | `Assets` matches reported total assets, subject to entity and context scope. | Monetary in reported currency; INSTANT; no sign transform. | Direct fact at the reporting date. Require the correct issuer/entity, non-segment scope, currency, and instant context. Never sum reporting dates or infer from liabilities plus equity. | CONDITIONAL | BLOCKED: PIT and context gate |
| `total_liabilities` | `Liabilities` matches reported total liabilities, subject to entity and context scope. | Monetary in reported currency; INSTANT; no sign transform. | Direct fact at the reporting date. Require the correct issuer/entity, non-segment scope, currency, and instant context. Never sum reporting dates or infer as assets less equity. | CONDITIONAL | BLOCKED: PIT and context gate |
| `stockholders_equity` | `StockholdersEquity` is parent-attributable and excludes NCI-attributable and temporary equity. The existing generic key has not yet been ratified to that basis. | Monetary in reported currency; INSTANT; no sign transform; parent attribution must be explicit. | Do not activate until the product owner confirms the parent-attributable definition. Never substitute the NCI-inclusive concept or derive by subtraction without a separately versioned calculation. | REVIEW_REQUIRED | BLOCKED: NCI policy and PIT |
| `stockholders_equity_incl_nci` | `StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest` includes parent and NCI equity and excludes temporary equity. | Monetary in reported currency; INSTANT; no sign transform; NCI inclusion explicit. | Direct reported fact only when the context and equity scope match. Keep separate from parent-attributable equity; do not infer it from assets less liabilities. | CONDITIONAL | BLOCKED: PIT and context gate |
| `cash_and_equivalents` | `CashAndCashEquivalentsAtCarryingValue` is the candidate; taxonomy evidence does not settle restricted-cash inclusion for this internal key. | Monetary in reported currency; INSTANT; no sign transform. | Direct fact only after defining restricted cash and cash-equivalent treatment and validating the context. Do not infer cash from cash-flow changes or silently include/exclude restricted balances. | REVIEW_REQUIRED | BLOCKED: restricted-cash policy and PIT |
| `current_assets` | `AssetsCurrent` is the current-asset candidate. | Monetary in reported currency; INSTANT; no sign transform. | Direct fact at the reporting date with current classification and entity scope verified. Do not sum components or infer from total assets when missing. | CONDITIONAL | BLOCKED: PIT and context gate |
| `current_liabilities` | `LiabilitiesCurrent` is the current-liability candidate. | Monetary in reported currency; INSTANT; no sign transform. | Direct fact at the reporting date with current classification and entity scope verified. Do not sum components or infer from total liabilities when missing. | CONDITIONAL | BLOCKED: PIT and context gate |
| `long_term_debt` | `LongTermDebtNoncurrent` is noncurrent and excludes leases. `LongTermDebt` does not establish noncurrent-only scope. The requested finance-lease name was not found; the capital-lease concept is not a verified replacement. | Monetary in reported currency; INSTANT; preserve reported balance/value; no sign transform. | First ratify whether this key excludes leases and current maturities. If it does, prefer direct `LongTermDebtNoncurrent`; do not use `LongTermDebt` or the capital-lease concept as an automatic fallback. Prevent current-maturity double count. | REVIEW_REQUIRED | BLOCKED: debt/lease policy and PIT |
| `operating_cash_flow` | `NetCashProvidedByUsedInOperatingActivities` reports operating cash inflow/outflow and includes discontinued operations in its documentation. | Monetary in reported currency; DURATION; preserve the filed cash-flow sign. | Direct reported fact only after approving discontinued-operation and dimension scope. Separate YTD from standalone quarters; do not use balance-sheet cash changes as a substitute. | CONDITIONAL | BLOCKED: PIT and reporting-basis gate |
| `capital_expenditures` | `PaymentsToAcquirePropertyPlantAndEquipment` is PP&E scope. `PaymentsToAcquireProductiveAssets` also covers software and other intangible assets and is not equivalent. | Monetary in reported currency; DURATION; preserve source sign even though taxonomy balance is credit. | Ratify PP&E-only versus broader productive-asset scope before approval. Direct facts only; any positive-outflow analytical transform must be a separate calculation/version with source value preserved. No global sign inversion or absolute value. | REVIEW_REQUIRED | BLOCKED: CAPEX scope/sign and PIT |
| `investing_cash_flow` | `NetCashProvidedByUsedInInvestingActivities` is net investing cash flow, not CAPEX. | Monetary in reported currency; DURATION; preserve the filed cash-flow sign. | Direct reported fact only after discontinued-operation and dimension scope approval. Separate YTD and quarter facts; do not derive from asset balance changes. | CONDITIONAL | BLOCKED: PIT and reporting-basis gate |
| `financing_cash_flow` | `NetCashProvidedByUsedInFinancingActivities` is net financing cash flow. | Monetary in reported currency; DURATION; preserve the filed cash-flow sign. | Direct reported fact only after discontinued-operation and dimension scope approval. Separate YTD and quarter facts; do not derive from financing balance changes. | CONDITIONAL | BLOCKED: PIT and reporting-basis gate |

#### Accounting policy decisions and remaining approvals

| Policy | Proposed rule for registry design | Still required before activation |
|---|---|---|
| Revenue tax treatment | Prefer excluding assessed tax collected from customers. This does not make customer-contract revenue equivalent to all issuer revenue; keep contract and non-contract revenue scope explicit. | Approve whether `revenue` means customer-contract revenue only, how returns/allowances are treated, and which industries/reporting contexts qualify. |
| Net income attribution | Keep parent-attributable `NetIncomeLoss`, consolidated `ProfitLoss` including NCI, and any common-shareholder measure distinct. Do not infer a basis from EPS relationships. | Select the intended `net_income` basis or split it into separately named metrics. |
| NCI equity basis | Proposed: generic `stockholders_equity` is parent-attributable; `stockholders_equity_incl_nci` is separate and includes NCI. | Product/accounting owner must ratify the generic key's basis; until then the first key remains `REVIEW_REQUIRED`. |
| Debt and leases | Proposed: `long_term_debt` means noncurrent debt excluding lease obligations and current maturities; a lease-inclusive amount is a separate metric, not a fallback. | Ratify the scope and whether a separate lease-liability metric is required. |
| Cash and restricted cash | Do not assume the candidate includes or excludes restricted cash solely from its name. | Define treatment and confirm the source concept/context supports it. |
| CAPEX scope and sign | Proposed: base CAPEX is cash paid for PP&E; broader productive assets including software/intangibles are distinct. Store filed sign; any analytical sign conversion is a separate versioned output. | Ratify PP&E-only versus broader scope and the downstream analytical sign convention. |
| EPS variants | Keep basic and diluted EPS as separate metrics and units; neither is a fallback or additive quarterly component. | Validate class/unit/context and reporting periods in the future normalization source. |
| Gross Profit calculation | Direct `GrossProfit` takes precedence. A derived Revenue minus Cost value is a different result with explicit formula and input lineage. | Approve exact input mappings and dimension/reporting-basis match rules before enabling derivation. |

#### Filing vintage, YTD, and PIT approval gates

- Preserve original, amended, and restated filings as separate accession-level
  source records. Never overwrite an original Observation with an amendment.
- Do not combine facts from different accessions merely because `end`, `fy`,
  or `fp` match. A vintage-selection rule must be approved and evaluated as
  of the feature cutoff; unresolved conflicts remain
  `RESTATEMENT_CONFLICT` or `PIT_UNAVAILABLE`.
- YTD subtraction requires the same issuer, fiscal year, metric definition,
  approved concept, taxonomy release, unit/currency, reporting basis,
  compatible interval, and compatible filing vintage. Otherwise emit no
  standalone-quarter value and use `INSUFFICIENT_DATA`,
  `PERIOD_MISMATCH`, or `RESTATEMENT_CONFLICT` as appropriate.
- EPS is not additive: never sum quarterly EPS or divide annual EPS into
  quarters.
- `available_at` is not a historical publication timestamp. Never synthesize
  `pit_usable_at` from collection time or filing date alone. Until an explicit
  PIT policy is approved, no metric may be enabled for historical backtests
  or Registry v1.

#### Registry v1 readiness

No metric is `Ready` for Registry v1. The repository has no approved PIT
policy, and the normalization pipeline and its multi-input lineage are not
implemented. The matrix's `CONDITIONAL` rows are design candidates only;
`REVIEW_REQUIRED` rows also have unresolved accounting gates. Activate only
the subset that later satisfies concept evidence, semantic approval, unit and
period validation, sign/attribution rules, industry scope, lineage, and the
separate PIT approval. Keep unavailable metrics absent, not zero.

### Evidence required before mapping approval

Before changing a candidate's mapping status or assigning priority, pin the
taxonomy release applicable to the filing, review accessible SEC Company
Facts documentation, and inspect approved issuer filing/context evidence for
industry-, dimension-, or attribution-sensitive candidates. Record source,
release, retrieval date, artifact hash, scope, and reviewer decision. The
current 2026 taxonomy review alone is insufficient; every candidate remains
`UNVERIFIED` as an internal metric mapping.

## 5. Normalization policy

| Condition | Result | Required behavior |
|---|---|---|
| No fact for a requested metric | `NO_DATA` | Record absence distinctly; never create numeric zero. |
| Concept absent from the approved registry, or candidate mapping remains unverified | `UNSUPPORTED_CONCEPT` | Preserve source payload; do not emit a usable normalized value. |
| More than one eligible concept yields conflicting values | `AMBIGUOUS_CONCEPT` | Do not select by row order or priority unless the approved registry resolves the candidate set. |
| Required source identity/context is malformed or insufficient | `INVALID_CONTEXT` | Reject the candidate; do not fill absent dates or context from `frame`, `fy`, or `fp`. |
| Unit or currency differs from the metric or companion inputs | `UNIT_MISMATCH` | Do not add or convert values without an approved conversion policy. |
| Fact period type, dates, or reporting interval do not match the metric | `PERIOD_MISMATCH` | Reject the candidate or derivation. |
| A derived metric lacks a required prior YTD/quarter input | `INSUFFICIENT_DATA` | Emit no value; retain the reason and available input references. |
| Historical availability cannot be proven by cutoff | `PIT_UNAVAILABLE` | Exclude it from historical feature runs. |
| Original and amended/restated candidates cannot be reconciled as of cutoff | `RESTATEMENT_CONFLICT` | Preserve both; do not overwrite or choose silently. |

A numeric zero is valid only when explicitly reported or produced by an
approved calculation with complete inputs. Absence, unsupported concepts,
invalid contexts, and PIT failure are never represented as zero.

These are proposed normalization statuses, not current database enums. Current
Observation quality constraints and Feature result statuses are narrower and
must not be described as already supporting this complete state set.

## 6. Registry versioning and reproducibility

An immutable registry snapshot should contain at least:

- `registry_version`
- `metric_key`
- `taxonomy` and exact taxonomy release
- `concept`
- `mapping_status`
- `priority` (nullable; only assign after approval)
- `expected_unit`
- `expected_period_type`
- `valid_from`, `valid_until` (exclusive end; applicability dates, not a
  substitute for approval time)
- `definition_source` (official artifact reference and hash)
- `review_note`

Recommended additional metadata:

- Stable mapping row ID, mapping scope/industry where required, reviewer,
  `approved_at`, and an explicit superseding registry version.
- Immutable registry content hash and release timestamp.
- Normalization run reference to exact registry version/hash, normalizer
  version, payload manifest/hash, PIT policy version, and calculation
  specification.
- For derived values, immutable input links with input role, source fact
  selector, source accession, and calculation/formula version.

Never edit a published registry snapshot. A change creates a new version.
Previous normalization outputs remain immutable and reproducible with their
original registry, normalizer, source payload, and inputs. Re-running with a
new registry creates a new result lineage; it does not update or delete old
results.

Applicability time (`valid_from`/`valid_until`) and knowledge/approval time
(`approved_at`/registry release) are different. Historical backtests must pin
the registry version used and must not silently apply a mapping approved only
after the historical cutoff.

## 7. Open decisions

1. Which official taxonomy releases will be supported and retained locally?
2. What evidence and reviewer approval are required to move a mapping from
   `UNVERIFIED` to `APPROVED` or `CONDITIONAL`?
3. Should revenue/cost mappings vary by industry or be limited to a narrower
   issuer cohort?
4. What exact net-income attribution basis does `net_income` represent?
5. What NCI basis is intended for `stockholders_equity`?
6. Should long-term debt exclude finance leases, and which maturity buckets
   are included?
7. Does `cash_and_equivalents` exclude restricted cash for every accepted
   concept?
8. What sign convention, if any, should a derived CAPEX metric use while
   retaining the original reported value?
9. Which fiscal-period source is authoritative when dates, `fy`/`fp`, form,
   or `frame` disagree?
10. Which YTD filing vintages can be paired for quarter derivation without
    introducing restatement or PIT leakage?
11. What event source and policy could ever justify historical
    `pit_usable_at`? It remains unapproved and null by default.
12. Should normalized status/result rows and multi-input lineage be stored in
    additive tables rather than extending the current Observation semantics?

## 8. Suggested next steps

1. Retain the pinned 2026 evidence artifacts in the approved project evidence
   store if long-term reproducibility is required; they currently remain in
   isolated session storage.
2. Resolve the open metric semantics, especially revenue/cost scope,
   net-income attribution, equity/NCI, debt/leases, and CAPEX sign.
3. The four exact `NOT_FOUND` concepts have been compared across the reviewed
   2018–2026 annual releases. Extend the historical search before 2018 only if
   an older filing is in scope, and confirm each filing's applicable taxonomy
   version before mapping its facts.
4. Review SEC Company Facts documentation when it is accessible through an
   approved source; the current documentation requests returned HTTP 403.
5. Freeze registry version 1 only when each enabled mapping has explicit
   taxonomy evidence and a separate reviewer decision. Unresolved metrics
   remain unavailable.
6. Design parser, normalized result, input lineage, and PIT schema only after
   the registry and status semantics are approved.

## 9. Change and safety record

- This file is a design document only.
- No Python source, tests, models, Repository, or Alembic migration was
  changed.
- No database was accessed.
- Official FASB annual taxonomy packages for 2018–2026 were accessed and
  hashed; the two requested SEC documentation pages returned HTTP 403.
- All 19 metric approval rows are `CONDITIONAL` or `REVIEW_REQUIRED`; none is
  approved or ready for Registry v1. All 19 remain blocked from activation.
- No SEC API endpoint, issuer data, or brokerage service was accessed.
- The source artifacts remain in isolated session storage, not the repository.
- No commit or push was performed.
