# SEC Fundamental Policy Review Workflow

Status: review workflow only. This document approves no accounting policy,
taxonomy mapping, metric, Registry entry, or PIT policy. It separates
decisions that require accountable human judgment from facts that require
official-source verification.

Reference documents:

- [SEC_FUNDAMENTAL_METRIC_MAPPING_DESIGN.md](./SEC_FUNDAMENTAL_METRIC_MAPPING_DESIGN.md)
- [SEC_FUNDAMENTAL_POLICY_APPROVAL_MATRIX.md](./SEC_FUNDAMENTAL_POLICY_APPROVAL_MATRIX.md)
- [SEC_EDGAR_COLLECTION_FOUNDATION.md](./SEC_EDGAR_COLLECTION_FOUNDATION.md)

## 1. Baseline and evidence boundary

The two Fundamental design documents currently record:

- `REVIEW_REQUIRED`: 7 metrics.
- `CONDITIONAL`: 12 metrics.
- `APPROVED`: 0 metrics.
- Registry v1: all 19 metrics are `BLOCKED`.
- PIT policy: unapproved; `pit_usable_at` remains null until a versioned
  policy is approved.
- Four exact 2026 taxonomy `NOT_FOUND` concepts are investigated in the
  mapping design. The historical investigation is limited to 2018–2026 and
  must not be interpreted as a replacement mapping.

The repository evidence reviewed in the companion approval matrix includes
`FundamentalObservationRecord`, `FeatureRunRecord`,
`FeatureRunFundamentalInputRecord`, the filing resolver, Fundamental
Repository, and price Feature code. The current model separates `filed_at`
(date), `accepted_at`, `published_at`, `available_at`, and `pit_usable_at`.
The resolver records filing date, a valid offset-aware acceptance timestamp
when present, and actual response receipt time. It leaves publication and PIT
timestamps null. The approved PIT policy version set is empty. Price Features
enforce their cutoff, but no Fundamental Feature calculation pipeline was
found.

These are existing implementation facts, not approval evidence for a
historical availability policy. The SEC documentation pages recorded in the
mapping design returned HTTP 403 during the earlier review. The Company Facts
fixture is synthetic and is not proof of the complete live response shape.
No actual issuer filing or Company Facts payload was reviewed for this
workflow.

## 2. Human accounting decisions

IDs in this section are tracking identifiers only. Their status is
`UNRESOLVED`; numbering does not imply priority or approval. A human approver
must choose the intended economic meaning and accept its analytical tradeoffs.
Official taxonomy evidence can inform, but cannot make, these product and
accounting choices. `A01`–`A07` are the seven central accounting decisions in
the approval matrix. `A08`–`A11` capture additional metric-specific scope
decisions already required by its review conditions; they do not add metrics
or taxonomy candidates.

| ID | Decision question and alternatives | Meaning and investment/comparability impact | Metrics / concepts | Review order and responsible roles | Until decided |
|---|---|---|---|---|---|
| `A01` | What does `revenue` represent, and are assessed taxes included? Options: narrow customer-contract revenue excluding tax; customer-contract revenue including tax; broader issuer revenue; or leave the generic metric unresolved pending a separate scope decision. Do not combine the options. | Excluding tax may improve comparability where tax is collected for authorities, but customer-contract revenue may omit other revenue sources. Including tax can distort comparisons across tax jurisdictions. Broad revenue includes a wider activity scope and may not be comparable to a customer-contract-only value. | `revenue`; affects use of Revenue as a `gross_profit` input. Concepts: `RevenueFromContractWithCustomerExcludingAssessedTax`, `RevenueFromContractWithCustomerIncludingAssessedTax`, `Revenues`, historically deprecated `SalesRevenueNet`. Industry and jurisdiction presentation may differ. | First agree the investment question and issuer/industry cohort; then accounting policy reviewer and product owner decide scope; XBRL reviewer checks candidate-to-scope fit. | `revenue` stays `BLOCKED`; no selection by candidate order, availability, or broadest label. |
| `A02` | Which attribution basis is intended for `net_income`? Options: parent-attributable (`NetIncomeLoss`), consolidated including NCI (`ProfitLoss`), or unresolved. A common-shareholder basis is not established by the current candidate set. | Parent-attributable and NCI-inclusive income produce different earnings and ratio denominators. Their mixture harms issuer comparability. EPS must not be used to infer which basis was reported. | `net_income`; concepts `NetIncomeLoss`, `ProfitLoss`. | Product owner specifies the investing definition; accounting reviewer confirms attribution; XBRL reviewer confirms concept/context. | `net_income` stays `BLOCKED`; no automatic substitution or EPS-based inference. |
| `A03` | Should generic `stockholders_equity` exclude or include NCI? Options: define it as parent-attributable and keep `stockholders_equity_incl_nci` distinct; redefine/rename the generic metric as NCI-inclusive; or leave the generic key unresolved. | The denominator in leverage and return ratios changes with NCI. Mixing bases can distort comparisons and double count NCI. Temporary-equity and reporting-entity scope also require review. | `stockholders_equity`, `stockholders_equity_incl_nci`; concepts `StockholdersEquity`, `StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest`. | Product owner selects the intended key semantics; accounting reviewer confirms NCI/temporary-equity treatment; XBRL reviewer confirms contexts. | Both metrics stay distinct; generic `stockholders_equity` remains `BLOCKED`. |
| `A04` | Does `long_term_debt` include finance leases, and which maturity buckets are included? Options: noncurrent debt excluding leases/current maturities; a separately scoped lease-inclusive measure; or unresolved. | Lease and current-maturity scope materially affect leverage and cross-industry comparisons. Counting current maturities twice or omitting lease obligations distorts debt. | `long_term_debt`; `LongTermDebtNoncurrent`, `LongTermDebt`, and the requested `LongTermDebtAndFinanceLeaseObligationsNoncurrent` (not found in the reviewed 2018–2026 releases). The distinct capital-lease concept documented in the companion file is not a verified replacement. | Product owner states the analytical debt definition; accounting reviewer defines debt/lease/maturity scope; XBRL reviewer verifies concepts and filing contexts. | `long_term_debt` stays `BLOCKED`; no similar-name or capital-lease fallback. |
| `A05` | Does `cash_and_equivalents` include restricted cash, and if so which restrictions? Options: unrestricted cash equivalents only; include specified restricted balances; or unresolved when the source cannot distinguish them. | Treating unavailable funds as liquid can inflate liquidity and understate net debt; excluding intended balances can understate cash. Materiality and restrictions differ by industry and issuer. | `cash_and_equivalents`; `CashAndCashEquivalentsAtCarryingValue`. | Product owner identifies the liquidity use case; accounting reviewer defines restricted-cash scope; XBRL reviewer checks source concept/context and disclosure evidence. | `cash_and_equivalents` stays `BLOCKED` where scope cannot be established. |
| `A06` | Which asset classes qualify as CAPEX? Options: PP&E payments only (`PaymentsToAcquirePropertyPlantAndEquipment`); broader productive assets (`PaymentsToAcquireProductiveAssets`, including software/other intangibles per the reviewed design); or unresolved. | Broader scope can improve coverage for some issuers but is not equivalent to PP&E-only. Inconsistent scope distorts reinvestment and free-cash-flow comparisons, especially across industries. | `capital_expenditures`; the two concepts above. | Product owner chooses the investment definition and target cohort; accounting reviewer assesses asset scope; XBRL reviewer validates taxonomy and issuer contexts. | `capital_expenditures` stays `BLOCKED`; no aggregation or fallback between scopes. |
| `A07` | Which CAPEX sign is stored and which sign, if any, is shown analytically? Options: preserve reported source sign and create a distinct versioned positive-outflow transform; define a separately stored analytical sign with complete lineage; or reject/mark ambiguous when evidence is insufficient. | Global sign reversal or absolute value can reverse cash-flow direction or erase source meaning. Taxonomy balance attributes do not alone prove the sign of a Company Facts value. | `capital_expenditures`; both CAPEX concepts. | First complete `A06`; then accounting reviewer and quantitative/product owner approve source-vs-analytical representation; XBRL reviewer checks evidence. | Preserve source bytes/value; no global inversion, absolute value, or CAPEX feature. |
| `A08` | What cost classes and industries belong in `cost_of_revenue`? Options: narrow goods/service cost classes only where validated; accept a broader cost concept under explicitly limited industries; or leave unresolved. This is an additional metric-specific decision already required by the companion matrix, not a new metric. | Goods, services, and financial-services cost presentation can differ. A broader tag may not be comparable to a narrower one and can invalidate Gross Profit derivation. | `cost_of_revenue`; `CostOfRevenue`, `CostOfGoodsAndServicesSold`, historical `CostOfGoodsSold` and `CostOfServices`. | Product owner identifies cohort and use; accounting reviewer defines cost scope; XBRL reviewer validates concept and dimensional context. | `cost_of_revenue` stays `BLOCKED`; deprecated concepts are not current fallbacks. |
| `A09` | Is `gross_profit` direct-report-only, or may a derived result be published separately? Options: direct `GrossProfit` only; or a separately versioned Revenue minus cost calculation after both inputs and matching context are approved. | Derivation can improve coverage but may not reproduce issuer presentation if inputs differ in taxonomy, tax treatment, dimensions, discontinued operations, period, currency, or filing vintage. | `gross_profit`; depends on decisions `A01`, `A08`, plus both input concepts and formula lineage. | Approve Revenue and cost semantics first; then accounting reviewer and product owner approve formula eligibility; engineering validates lineage and reproducibility. | `gross_profit` stays `BLOCKED`; no synthetic result from missing or mismatched components. |
| `A10` | For operating income and cash flows, which statement inclusion basis applies? Options: use the issuer-reported total as tagged; exclude discontinued-operation amounts only where a validated context permits; or limit supported scope/cohort when facts cannot be separated. | Inclusion changes operating performance and cash-flow comparisons; exclusions can also break comparability if issuers report scope differently. | `operating_income`, `operating_cash_flow`, `investing_cash_flow`, `financing_cash_flow`; their reviewed subtotal concepts and filing contexts. | Product owner defines the intended economic scope; accounting reviewer considers discontinued operations; XBRL reviewer verifies contexts and industry presentation. | Keep affected metric blocked when the selected scope cannot be distinguished. Never infer or subtract a scope from an unqualified total. |
| `A11` | Which reporting-entity and dimensional contexts are eligible? Options: accept only the standard issuer-level fact when validated; allow explicitly approved dimensions/contexts; or reject unsupported dimensional facts and restrict coverage. | Consolidated and segment facts are not interchangeable. Broad dimensional aggregation can double count, omit segments, or introduce overlap; strict filtering can reduce coverage. | All 19 metrics where entity, segment, or dimensional contexts are relevant; no additional taxonomy concept is introduced by this decision. | First document the intended issuer/consolidation basis; accounting/product reviewer approves scope; XBRL reviewer validates context identity and dimensional relationships for each supported cohort. | Reject or quarantine contexts not covered by an approved rule; do not aggregate dimensions or assume dimensionless facts are universally comparable. |

### Recommended human review sequence

1. Product/investment owner writes the intended economic question, target
   issuer cohort, and comparison use for each metric.
2. Accounting reviewer resolves attribution, scope, classification, and sign
   choices without relying on candidate tag names alone.
3. XBRL/taxonomy reviewer maps each approved meaning to specific concepts,
   units, period types, contexts, and taxonomy releases; unresolved
   equivalence stays unapproved.
4. Quantitative/model validation reviews the effect on ratios, rankings, and
   portfolio signals, including a sample of edge cases after evidence access
   is separately authorized.
5. Record a decision only after dissent, limitations, and rejected options
   are documented. A reviewer role is not a named approval and does not
   authorize populating `Approved At`.

## 3. Official-source verification work

These work items establish external facts; they do not choose the internal
investment metric. Use official source artifacts, retain retrieval metadata
and hashes where possible, and distinguish taxonomy verification from
semantic approval.

| ID / verification question | Official material and method | Expected evidence | Evidence currently recorded | Remaining gap / completion criterion | If verification fails |
|---|---|---|---|---|---|
| `V01` Taxonomy identity and properties: does each candidate exist in the applicable release, and what are its QName, label/documentation, type, unit family, period type, balance, deprecation and relationships? | Official FASB annual US-GAAP packages, including the applicable schema and connected label, documentation, presentation, calculation, definition, and deprecation linkbases. Verify exact release and cross-link locators/arcs; record package URL, size, hash, and inspected files. | Cross-file evidence for each concept and release; a taxonomy property is evidence only for that property, not internal metric equivalence. | The companion design records official 2026 package evidence and 2018–2025 archive sizes/hashes. It records 25 candidates verified in the 2026 package and four exact candidates not found; three of those have 2018–2020 deprecated evidence. | Re-pin the release for each filing vintage and verify any concepts/relationships relevant to the specific metric. Complete only when the exact source release and connected evidence are reproducible and reviewed. Current generic mapping approval remains unverified. | Mark the property `UNVERIFIED`/`NOT_FOUND` as applicable; do not activate that concept or infer replacement from similarity. |
| `V02` What is the official Company Facts response contract for taxonomy, concept, unit, value, dates, filing metadata, dimensions, and optional fields? | SEC's official EDGAR API/Company Facts documentation and official API schema or equivalent documentation. Compare the documented payload with a separately authorized, non-production evidence sample; inspect collector/validator coverage. | Authoritative field definitions, optionality, unit representation, fact-row dimensions and accession semantics, plus a schema-bound test fixture. | The Company Facts endpoint is used by existing collector code; validator checks top-level shape, CIK, and `facts`. Companion design's synthetic fixture includes `cik`, `entityName`, `facts`, taxonomy/concept, units, `val`, dates, filed, accn, fy, form; it omits `description` and `frame`. SEC API documentation previously returned HTTP 403. | Official documentation/schema has not been reviewed in the recorded evidence; synthetic fixture is not a live contract. Complete only with an accessible official source and documented tests covering required/optional fields and supported variants. | Keep unverified fields optional/unsupported; do not expand accepted semantics from a fixture or assume absent fields are errors. |
| `V03` What do `filingDate` and `acceptanceDateTime` mean, and are they public-availability timestamps? | SEC official filing/API documentation defining fields, submission processing, time zone/precision, correction behavior, and relation to public dissemination. Check implementation parser behavior separately. | Source definition for date vs acceptance instant and explicit evidence about whether either establishes public availability at an exact point. | Resolver parses `filingDate` as date and valid offset-aware `acceptanceDateTime` as UTC; it stores them separately. Official SEC documentation was not accessible in the prior review. | The code's parsing is verified; external/public-availability meaning is not. Complete only when an official source supports the asserted event and a reviewer approves its use. | Keep `filed_at` date-only and `accepted_at` descriptive; do not use either as `pit_usable_at`. |
| `V04` Is there an authoritative timestamp proving public availability for a filing or fact? | SEC official dissemination/filing records or official API documentation that specifies an exact public timestamp and its precision; document source lineage and corrections. | Evidence of when the relevant content became publicly accessible, not merely when accepted, filed by date, downloaded, or observed locally. | `published_at` is currently null; no authoritative exact publication-time source is recorded. SEC documentation page returned HTTP 403 in prior review. | No source has been established. Complete only if the timestamp's semantics, precision, coverage, and historical retention are proven for the facts in scope. | Mark PIT unavailable; do not create or impute a public timestamp. |
| `V05` How are original, amended, and later restated filing vintages identified and scoped? | Official SEC filing metadata and form documentation, official accession identity, plus amendment contents for scope semantics. Verify form type, accession, filing/acceptance metadata, report period, and whether the amendment covers all or part of prior statements. | Distinct accession-level records and an authoritative way to identify filing form and amendment relationship, without assuming complete replacement. | Collector supports 10-K, 10-Q, 10-K/A, 10-Q/A, preserves accession, and keeps each filing distinct. Source records and payload manifests are append-oriented. | Official semantics of amendment scope and restatement identification are not fully established; no vintage precedence policy is approved. Complete with official evidence and reviewed edge cases. | Preserve separate vintages; report conflicts; do not overwrite or choose the latest currently-known filing for a historical cutoff. |
| `V06` How do Company Facts/filing XBRL facts represent units, instant/duration, contexts, dimensions, start/end and accession? | FASB taxonomy plus official SEC Company Facts documentation and the applicable filing instance/context records. Verify schema/linkbase properties separately from actual context values; inspect dimensions and unit signatures only in an authorized validation stage. | Facts linked to issuer, taxonomy/concept, unit, interval/instant context, accession and dimensions with no inferred context. | FASB taxonomy attributes are documented for candidates; the collection design plans standard non-dimensional Company Facts first and treats dimensional/custom facts as requiring separate review. No issuer instance was examined. | Live/issuer context behavior, dimensional coverage, and Company Facts omission rules remain unverified. Complete per supported source path and metric cohort, with negative tests for missing/mismatched context. | Reject or quarantine unsupported context; do not collapse dimensions, infer from `frame`/`fy`/`fp`, or emit a normalized value. |
| `V07` How are YTD, standalone quarter, annual, fiscal-year transition, and 52/53-week periods represented? | Official SEC Company Facts documentation and filing XBRL instances; official taxonomy period type; relevant SEC/FASB filing guidance. Compare actual `start`/`end`, fiscal labels, forms, and accession vintages. | Evidence distinguishing duration shape and YTD accumulation from standalone quarters, with verified dates and filing vintage. | Companion policy explicitly says `fy`, `fp`, and `frame` do not establish period/context. YTD subtraction constraints are proposed, not tested on issuer records. | No official data semantics or issuer examples have been verified for supported periods. Complete with approved specimen coverage including fiscal-year changes and stubs, plus testable selection rules. | Keep non-comparable periods unavailable; no quarter subtraction, annualization, or splitting. |
| `V08` Do the candidate concepts have consistent industry statement roles/dimensional scopes for the intended issuers? | FASB presentation/definition/calculation linkbases and official filing instances for the approved industry cohort; compare calculation relationships without treating them as issuer guarantees. | Taxonomy relationship evidence and issuer-context evidence showing permitted scope; explicit list of unsupported industries/dimensions. | Companion design reviews taxonomy roles/relationships and notes that no actual issuer filing or Company Facts record was examined. | Industry usage, dimension patterns, and real reporting differences remain unverified. Complete for the exact target cohort with reviewed samples and exceptions. | Restrict cohort or keep affected mapping unverified; do not claim universal equivalence. |

### Verification result vocabulary

- `VERIFIED`: the specific external claim has reproducible official-source
  evidence and reviewer signoff. It does not imply internal metric approval.
- `PARTIALLY_VERIFIED`: some official taxonomy/source properties are checked,
  but required documentation, live structure, context, or vintage coverage is
  incomplete.
- `UNVERIFIED`: no adequate official evidence or reproducible review exists.
- `NOT_FOUND`: an exact concept was not found in the specified release/range;
  this does not prove deprecation or replacement.
- `DEPRECATED`: official deprecation evidence was found for the specified
  release/range; it does not identify a safe current replacement.

Every verification result must state the exact claim, release/document,
retrieval date, file path/section, hash where applicable, reviewer role, and
known limits. Never mark an entire concept/metric `VERIFIED` when only one
taxonomy attribute was checked.

## 4. Metric dependency matrix

Decision IDs refer to section 2 (`A01`–`A09`), evidence IDs to section 3
(`V01`–`V08`), and PIT review IDs to section 5 (`P01`–`P13`). IDs indicate
dependencies, not a conclusion or priority. Taxonomy evidence status is
separate from semantic mapping status.

| Metric | Accounting policy dependencies | Taxonomy verification | PIT dependencies | Additional verification | Current status |
|---|---|---|---|---|---|
| `revenue` | `A01`, `A11` | `V01`: customer-contract excluding/including tax and `Revenues` verified in 2026; `SalesRevenueNet` not found in 2026, deprecated historically. Semantic equivalence not approved. | `P01`–`P13` | `V02`, `V05`, `V06`, `V08`; revenue tax/returns and industry context. | `REVIEW_REQUIRED`; `BLOCKED` |
| `cost_of_revenue` | `A08`, `A11` | `V01`: current aggregate candidates verified; `CostOfGoodsSold` and `CostOfServices` absent in 2026 and historically deprecated per companion evidence. | `P01`–`P13` | `V02`, `V06`, `V08`; cost class/industry and match to revenue for any gross-profit input. | `REVIEW_REQUIRED`; `BLOCKED` |
| `gross_profit` | `A01`, `A08`, `A09`, `A11` | `V01`: `GrossProfit` taxonomy evidence verified; calculation link does not approve derivation. | `P01`–`P13` | `V02`, `V06`–`V08`; direct vs derived formula and immutable inputs. | `CONDITIONAL`; `BLOCKED` |
| `operating_income` | `A10`, `A11` | `V01`: `OperatingIncomeLoss` attributes verified; mapping remains separate. | `P01`–`P13` | `V02`, `V05`, `V06`, `V08`; statement placement and industry context. | `CONDITIONAL`; `BLOCKED` |
| `net_income` | `A02`, `A11` | `V01`: `NetIncomeLoss` and `ProfitLoss` properties verified; different attribution, no fallback. | `P01`–`P13` | `V02`, `V05`, `V06`, `V08`; confirm parent/NCI/common-shareholder basis. | `REVIEW_REQUIRED`; `BLOCKED` |
| `eps_basic` | Basic variant and intended share/class scope must be confirmed; do not use `A02` to infer numerator basis. `A11` applies to context. | `V01`: `EarningsPerShareBasic` verified. | `P01`–`P13` | `V02`, `V05`, `V06`, `V07`; per-share unit, class/context, non-additivity. | `CONDITIONAL`; `BLOCKED` |
| `eps_diluted` | Diluted variant and intended share/class scope must be confirmed; `A11` applies to context. | `V01`: `EarningsPerShareDiluted` verified. | `P01`–`P13` | `V02`, `V05`, `V06`, `V07`; per-share unit, class/context, non-additivity. | `CONDITIONAL`; `BLOCKED` |
| `total_assets` | Confirm issuer/consolidation and non-segment reporting scope; `A11`. | `V01`: `Assets` verified. | `P01`–`P08`, `P10`–`P13` | `V02`, `V05`, `V06`, `V08`; instant context and currency. | `CONDITIONAL`; `BLOCKED` |
| `total_liabilities` | Confirm issuer/consolidation and non-segment reporting scope; `A11`. | `V01`: `Liabilities` verified. | `P01`–`P08`, `P10`–`P13` | `V02`, `V05`, `V06`, `V08`; instant context and currency. | `CONDITIONAL`; `BLOCKED` |
| `stockholders_equity` | `A03`, `A11` | `V01`: `StockholdersEquity` verified; NCI and temporary-equity scope must be maintained. | `P01`–`P08`, `P10`–`P13` | `V02`, `V05`, `V06`, `V08`; equity attribution/context. | `REVIEW_REQUIRED`; `BLOCKED` |
| `stockholders_equity_incl_nci` | `A03`, `A11` | `V01`: NCI-inclusive equity concept verified; not interchangeable with parent equity. | `P01`–`P08`, `P10`–`P13` | `V02`, `V05`, `V06`, `V08`; confirm context and separation. | `CONDITIONAL`; `BLOCKED` |
| `cash_and_equivalents` | `A05`, `A11` | `V01`: `CashAndCashEquivalentsAtCarryingValue` verified; restricted-cash inclusion not established by the name alone. | `P01`–`P08`, `P10`–`P13` | `V02`, `V05`, `V06`, `V08`; restricted-cash disclosure/context. | `REVIEW_REQUIRED`; `BLOCKED` |
| `current_assets` | Confirm issuer and current classification scope; `A11`. | `V01`: `AssetsCurrent` verified. | `P01`–`P08`, `P10`–`P13` | `V02`, `V05`, `V06`, `V08`; instant classification and currency. | `CONDITIONAL`; `BLOCKED` |
| `current_liabilities` | Confirm issuer and current classification scope; `A11`. | `V01`: `LiabilitiesCurrent` verified. | `P01`–`P08`, `P10`–`P13` | `V02`, `V05`, `V06`, `V08`; instant classification and currency. | `CONDITIONAL`; `BLOCKED` |
| `long_term_debt` | `A04`, `A11` | `V01`: `LongTermDebtNoncurrent` and `LongTermDebt` verified; `LongTermDebtAndFinanceLeaseObligationsNoncurrent` not found in reviewed 2018–2026 packages. No replacement approved. | `P01`–`P08`, `P10`–`P13` | `V02`, `V05`, `V06`, `V08`; maturity bucket and lease overlap. | `REVIEW_REQUIRED`; `BLOCKED` |
| `operating_cash_flow` | `A10`, `A11` | `V01`: `NetCashProvidedByUsedInOperatingActivities` verified. | `P01`–`P13` | `V02`, `V05`–`V08`; duration, unit, sign, reporting basis. | `CONDITIONAL`; `BLOCKED` |
| `capital_expenditures` | `A06`, `A07`, `A11` | `V01`: both CAPEX candidates verified as taxonomy concepts, but asset scopes differ. | `P01`–`P13` | `V02`, `V05`–`V08`; actual source sign and asset scope in authorized evidence review. | `REVIEW_REQUIRED`; `BLOCKED` |
| `investing_cash_flow` | `A10`, `A11` | `V01`: `NetCashProvidedByUsedInInvestingActivities` verified. | `P01`–`P13` | `V02`, `V05`–`V08`; duration, unit, sign; distinguish from CAPEX. | `CONDITIONAL`; `BLOCKED` |
| `financing_cash_flow` | `A10`, `A11` | `V01`: `NetCashProvidedByUsedInFinancingActivities` verified. | `P01`–`P13` | `V02`, `V05`–`V08`; duration, unit, sign. | `CONDITIONAL`; `BLOCKED` |

The shared PIT dependencies expand as follows: `P01` filing date,
`P02` acceptance timestamp, `P03` published timestamp, `P04` collection
availability, `P05` PIT usable time, `P06` precision, `P07` original vintage,
`P08` amendments/restatements and same-period filings, `P09` YTD subtraction,
`P10` fiscal-year/non-standard periods, `P11` cutoff boundary,
`P12` evidence retention/reproducibility, and `P13` approval/versioning and
activation. Every metric depends on timestamp evidence, filing-vintage
handling, cutoff, evidence retention, and activation review. Duration metrics
also require `P09` period derivation rules; all metric periods require the
relevant `P10` context check. This does not imply all filing classes or
periods are supported.

## 5. PIT policy review procedure

Each PIT item is reviewed independently. The procedure records meaning,
source and precision, replay consequence, approval evidence, and fail-closed
behavior. None of the review IDs is approved.

| ID | Review item and review steps | Evidence required to close | Unresolved/failure behavior |
|---|---|---|---|
| `P01` | **Filing Date.** Confirm official `filingDate` definition and that repository storage is date-only. Decide whether date-only information can support any daily cutoff without an invented timezone/time. | SEC official field definition; approved date-only boundary rule and tests for before/on/after dates. | Never derive midnight/market-close time. No intraday PIT use; block where cutoff ordering cannot be proven. |
| `P02` | **Accepted Timestamp.** Verify source field, timezone, precision, missing/naive handling, and whether acceptance equals public access for the intended use. | SEC official semantics and evidence of dissemination relationship; explicit policy if it can inform admissibility. | Store as descriptive acceptance metadata only; do not equate to `published_at` or `pit_usable_at`. |
| `P03` | **Published Timestamp.** Identify an authoritative source for actual public availability, including precision, timezone, corrections, and historical retention. | Official source record plus captured immutable reference and reproducibility evidence. | Keep null; historical availability unproven means `PIT_UNAVAILABLE`. |
| `P04` | **Collection Available Timestamp.** Verify that the collector records response receipt, clock source and UTC conversion; define observed-data semantics. | Collector timestamp provenance, clock/UTC behavior, and tests; treat it as no earlier than local receipt. | Never backdate to filing/publication. Cannot alone establish pre-collection historical availability. |
| `P05` | **PIT Usable Timestamp.** Define a versioned rule deriving earliest admissibility from supported evidence, filing vintage, precision, and policy. | Approved versioned policy, reviewer record, source basis for every derivation, immutable evidence link. | Keep null while no policy version is approved; no Registry/backtest use. |
| `P06` | **Timestamp Precision.** Define propagation for `UNKNOWN`, `DATE`, `SECOND`; confirm timezone normalization, precision loss and equality boundary. | Precision decision table and tests; no conversion may increase source precision. | Downgrade/retain unknown and block comparisons that require finer precision. |
| `P07` | **Original Filing.** Confirm accession identity, form, period and initial filing vintage. Define source selection as of cutoff. | SEC official accession/form metadata and exact payload/manifest lineage. | Preserve original source record; only use if its admissibility by cutoff is proven. |
| `P08` | **Amendment, restatement, same-period filings.** Identify form/accession relationship and amendment scope; decide whether it changes only specified facts or a larger statement set. Resolve conflicting accessions as of cutoff. | Official forms/filing metadata and filing-content review; explicit vintage-selection rule and conflict tests. | Preserve all accessions; never overwrite. Conflicts remain blocked (`RESTATEMENT_CONFLICT`, `AMBIGUOUS_CONCEPT`, or `PIT_UNAVAILABLE`). |
| `P09` | **YTD to standalone quarter.** First search for a directly reported standalone interval. If deriving, verify same issuer, fiscal year, metric, approved concept, taxonomy, unit/currency, reporting basis, interval and compatible vintage; retain both inputs and formula. | Official field/context evidence, decision on filing-vintage pairing, unit/period checks, synthetic edge-case tests. | Do not subtract incompatible YTD facts; return no value with `INSUFFICIENT_DATA`, `PERIOD_MISMATCH`, or `RESTATEMENT_CONFLICT`. |
| `P10` | **Fiscal-year change and non-standard duration.** Establish periods from supported dates/context; inspect stubs and 52/53-week reporting; do not trust `fy`/`fp`/`frame` alone. | Official XBRL/context evidence and approved period identity/transition rule with tested examples. | Preserve actual dates; do not annualize, split, or compare incompatible durations. |
| `P11` | **Backtest cutoff.** Define timezone-aware cutoff semantics, inclusive/exclusive equality, source-time precedence, and treatment of date-only or uncertain inputs. Require each input's admissibility time not later than cutoff. | Policy decision plus deterministic tests at just-before, equal-to, and just-after cutoff; include DST/timezone and date-precision cases where applicable. | Exclude any fact whose admissibility cannot be proven at cutoff. Fundamental features remain unavailable. |
| `P12` | **Evidence retention/reproducibility.** Link source document, URL/identifier, retrieval time, hash and exact filing payload/vintage to policy and normalized input. | Immutable evidence inventory, hashes, source access rights and a reproducible audit procedure. | No assertion based solely on mutable pages or unretained response; mark verification incomplete. |
| `P13` | **Approval and versioning.** Record approver, decision, policy version, approval time, effective applicability, supersession, limitations, affected metrics and Registry hash. | Completed approval record with all required fields and explicit status transition approved by authorized roles. | No approval inferred from `CONDITIONAL`; do not populate timestamps or add policy version to code. |

### PIT approval sequence

1. Close `V02`–`V05` enough to establish the authoritative sources and their
   meanings; parsing behavior alone is not public-availability evidence.
2. Resolve `P01`–`P06` timestamp definitions and precision without assigning
   synthetic values.
3. Resolve `P07`–`P10` filing vintage and period pairing independently of
   metric taxonomy approval.
4. Approve cutoff rule `P11` and reproducibility/evidence retention `P12`.
5. Record a named PIT policy version under `P13`; only a later implementation
   task may add it to the repository's approved-policy set.
6. Test the rule with synthetic filing timelines and cutoff boundaries. Do
   not perform live SEC requests as part of this document workflow.

## 6. Human approval record template

Create one immutable record per policy decision. Do not fill the approver,
approval status, `Approved At`, or effective date until a real authorized
review occurs. `Effective From` is policy applicability, not the approval
timestamp. If a decision is unresolved, record `UNRESOLVED` and leave
approval-only fields blank.

```text
Policy ID:
Policy Name:
Decision: [UNRESOLVED until a reviewer selects an option]
Decision Rationale:
Supporting Evidence:
Source URL or document identifier:
Evidence Hash (algorithm and digest, where available):
Reviewer Role:
Named Reviewer (only when actually assigned):
Approval Status: [UNRESOLVED | IN_REVIEW | APPROVED | REJECTED | SUPERSEDED]
Approved At: [blank unless actually approved; timezone-aware]
Effective From: [blank unless decided; applicability date/time and timezone]
Policy Version:
Supersedes Policy Version:
Affected Metrics:
Rejected Alternatives and Rationale:
Limitations / Unsupported Cohorts:
Related Verification IDs:
Related Registry Version / Content Hash:
Recorded By / Record Timestamp:
```

Approval record requirements:

- Evidence references identify exact official artifacts, taxonomy release,
  sections/locators, retrieval date, and hashes where possible.
- Record dissent, constraints, and review scope; do not overstate a narrow
  approval as universal across industries.
- A new decision creates a new immutable policy version. Do not edit the
  historic approval or apply a later policy to an earlier backtest unless the
  policy's applicability and knowledge time both permit it.
- `APPROVED` requires authorized reviewer signoff and all applicable
  verification and implementation gates. `CONDITIONAL` remains blocked.
- When a policy is rejected or superseded, preserve the prior record and
  explain which metrics/Registry version are affected.

## 7. Registry v1 entry gates

Activate a metric only after every applicable gate has an explicit, recorded
pass. The approved subset may contain fewer than 19 metrics.

1. **Metric meaning:** accounting/product owner approves the economic
   definition and scope.
2. **Taxonomy mapping:** exact applicable taxonomy release and concept
   properties have evidence; internal semantic equivalence is separately
   approved.
3. **Unit and period:** currency/unit, `INSTANT`/`DURATION`, context and
   allowed interval rules are approved and testable.
4. **Sign:** source sign is preserved; any transformation is a separate
   versioned calculation with inputs and rationale.
5. **NCI/EPS:** attribution and equity basis are explicit; Basic and Diluted
   EPS remain separate.
6. **Filing vintage:** original, amended, restated, and same-period
   multi-accession selection is defined as of the feature cutoff.
7. **PIT:** timestamp sources, precision, `pit_usable_at`, cutoff boundaries,
   and missing-evidence behavior have an approved version.
8. **Normalization version:** immutable Registry/normalizer version and hash,
   applicability, reviewer and supersession rules are established.
9. **Observation lineage:** normalized output traces to the exact source
   Observation, accession/context, payload manifest/hash; derived outputs
   trace all inputs and formula version.
10. **Missing and ambiguous data:** statuses and fail-closed behavior are
    defined; missing data is never zero-filled.
11. **Acceptance tests:** synthetic fixtures test mapping, units, period,
    filing vintages, cutoffs, ambiguity, and lineage; no live SEC access is
    required for these tests.
12. **Metric activation approval:** authorized reviewer signs the specific
    metric and Registry version. An unmet or unverified gate keeps that
    metric out of the active Registry.

Current outcome remains unchanged: all 19 metrics are `BLOCKED`, no metric is
`APPROVED`, no PIT policy version is approved, and `pit_usable_at` remains
null.

## 8. Change and safety record

- This is a review workflow and evidence plan; it makes no policy decision.
- No metric status, concept mapping, Registry entry, or PIT policy was
  approved or changed.
- No existing design document, code, test, model, Repository, migration, or
  Observation was modified by this workflow.
- No database, SEC endpoint, issuer data, or brokerage service was accessed.
- No commit or push was performed.
