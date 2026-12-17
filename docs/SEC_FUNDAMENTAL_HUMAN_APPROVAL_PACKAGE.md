# SEC Fundamental Human Approval Package

Status: decision preparation only. This package approves no accounting
policy, PIT policy, taxonomy mapping, metric, Registry entry, or historical
backtest use. Human reviewers must make and record each decision.

## 1. Purpose, references, and baseline

Use this package with the existing evidence and design records:

- [Metric Mapping Design](./SEC_FUNDAMENTAL_METRIC_MAPPING_DESIGN.md)
- [Policy Approval Matrix](./SEC_FUNDAMENTAL_POLICY_APPROVAL_MATRIX.md)
- [Policy Review Workflow](./SEC_FUNDAMENTAL_POLICY_REVIEW_WORKFLOW.md)
- [Evidence Register](./SEC_FUNDAMENTAL_EVIDENCE_REGISTER.md)

The documents above remain authoritative for the detailed candidate concepts,
taxonomy properties, code observations, and investigation history. This
package connects those records to human decisions; it does not replace,
shorten, or override them.

The preserved baseline is:

- 19 metrics: 7 `REVIEW_REQUIRED`, 12 `CONDITIONAL`, 0 `APPROVED`.
- All metrics remain `BLOCKED` for Registry v1 and historical backtests.
- No accounting or PIT policy is approved.
- `APPROVED_PIT_POLICY_VERSIONS` remains empty; `pit_usable_at` remains null
  unless an explicitly approved future policy and implementation permit it.
- V01–V08, E001–E013, A01–A11, and P01–P13 retain their existing meanings.
  No new tracking IDs are introduced here.

`CONDITIONAL` describes a candidate with limitations; it is not approval.
`APPROVED` requires an authorized human decision, sufficient evidence,
implementation controls, and validation. `BLOCKED` is the current execution
state, not a conclusion that a source fact is invalid.

### How to use this package

1. Assign accountable reviewer roles and the intended issuer cohort/use case.
2. Resolve official evidence gaps separately from internal product/accounting
   decisions.
3. Decide each applicable policy independently; retain unresolved items as
   unresolved.
4. Evaluate each metric against its own gates and shared PIT, entity, context,
   lineage, and quality gates.
5. Record an authorized decision using section 7. A review recommendation in
   this package is never a recorded decision.
6. Activate only an explicitly approved per-metric subset in a later,
   separately authorized implementation task.

No individual identity, decision, approval date, or effective date is
pre-filled.

## 2. Accounting policy decision package

The policy questions and options below are alternatives for human review,
not recommendations that have been approved. The "Review recommendation"
column identifies a conservative review path only; it must not be copied into
the decision field as if it were an approval.

| Policy ID | Decision question and alternatives | Accounting meaning, investment impact, comparability, and industry considerations | Official evidence needed | Related metrics | Review recommendation (not a decision) | Review order and roles | Until approved |
|---|---|---|---|---|---|---|---|
| `A01` | What does `revenue` measure, and are assessed taxes included? Options: customer-contract revenue excluding assessed tax; customer-contract revenue including assessed tax; broader issuer revenue; or unresolved pending a narrower definition. Do not merge options. | Excluding tax may aid comparison where tax is collected for authorities, but may omit other revenue. Including tax can make comparisons sensitive to jurisdiction and presentation. `Revenues` can represent a broader activity scope. Contract revenue and line-item presentation may vary by industry. Mismatched scopes distort margins and valuation ratios. | `V01` exact release, definitions and relationships; `V02` field contract; `V06` contexts/units; `V08` cohort-specific presentation. See `E001`–`E013` and `R001`–`R004`; SEC documentation gaps remain. | `revenue`; also `gross_profit` if revenue is an input. | First define the investment question, issuer cohort, treatment of taxes/returns, and whether broad issuer revenue is in scope. Keep candidate concepts separate until reviewed. | Product/investment owner defines the use; accounting policy reviewer decides scope; XBRL reviewer checks concept/context; quantitative reviewer assesses downstream ratios. | Keep `revenue` blocked. No candidate priority by row order/availability and no gross-profit derivation from an unapproved revenue input. |
| `A02` | Which attribution basis does `net_income` represent? Options: parent-attributable (`NetIncomeLoss`); consolidated including NCI (`ProfitLoss`); a separately evidenced common-shareholder basis; or unresolved. | Attribution changes earnings and ratio denominators. Mixing parent and NCI-inclusive income harms issuer comparability. EPS does not establish or repair the income attribution basis. Industry and group structures may affect presentation. | `V01` definitions and linkbases; `V02`, `V05`, `V06`, `V08` for fact fields, vintage, context, and cohort usage. See `E001`–`E013`, `R001`–`R004`. Common-shareholder mapping is not established by the current candidate set. | `net_income`; related EPS interpretation must remain separate. | Specify attribution in the metric definition before selecting a tag. Do not infer the basis from label similarity or EPS. | Product owner sets investment meaning; accounting reviewer confirms attribution; XBRL reviewer verifies concept and context. | Keep `net_income` blocked. No fallback between `NetIncomeLoss` and `ProfitLoss`; no EPS-based inference. |
| `A03` | Does generic `stockholders_equity` exclude or include NCI? Options: define it as parent-attributable and keep `stockholders_equity_incl_nci` distinct; redefine the generic key as NCI-inclusive through an explicit approved design; or leave it unresolved. | NCI changes equity and leverage/return denominators. Mixing bases or counting NCI twice distorts comparisons. Temporary equity and reporting-entity scope also require review. NCI significance varies by issuer structure and industry. | `V01` concept definitions; `V02`, `V05`, `V06`, `V08` for source fields, vintage, contexts, and issuer scope. See `E001`–`E013`, `R001`–`R004`. | `stockholders_equity`, `stockholders_equity_incl_nci`. | Keep both concepts distinct while the product owner decides the intended basis for each metric key. | Product owner ratifies metric names/meaning; accounting reviewer handles NCI and temporary equity; XBRL reviewer checks statement contexts. | Keep the generic metric blocked and the two equity bases separate. Do not derive either from assets less liabilities. |
| `A04` | Does `long_term_debt` include finance leases, and which maturity buckets qualify? Options: noncurrent debt excluding leases/current maturities; a separately scoped lease-inclusive measure under an approved design; or unresolved. | Lease and maturity scope affect leverage and cross-industry comparison. Counting current maturities twice or omitting lease obligations distorts debt. Lease practices vary by industry. The requested finance-lease concept was not found in reviewed 2018–2026 schemas; that does not prove a replacement. | `V01` exact taxonomy/deprecation/relationship evidence; `V02`, `V05`, `V06`, `V08` for source, vintage, context, and industry behavior. See `E001`–`E013`, `R001`–`R006`. | `long_term_debt`. | Define debt, lease, and maturity boundaries before comparing candidate concepts; do not infer replacement from a similar name. | Product owner states the analytical debt definition; accounting reviewer decides lease/maturity scope; XBRL reviewer verifies concept and context. | Keep blocked. No automatic substitution with `LongTermDebt`, a capital-lease concept, or a sum of overlapping components. |
| `A05` | Should `cash_and_equivalents` include restricted cash, and which restrictions qualify? Options: unrestricted cash equivalents only; explicitly specified restricted balances; or unresolved where the source cannot distinguish scope. | Including unavailable funds may overstate liquidity and understate net debt; excluding intended balances may understate cash. Restrictions and disclosures vary by issuer and industry, including regulated and customer funds. | `V01` definition; `V02`, `V05`, `V06`, `V08` plus issuer filing context/disclosure evidence. See `E001`–`E013`, `R001`–`R004`. | `cash_and_equivalents`. | Define liquidity use and restriction categories, then confirm the available fact/context can distinguish the chosen scope. | Product owner defines intended liquidity use; accounting reviewer defines restrictions; XBRL reviewer checks fact and disclosure context. | Keep blocked when restricted-cash scope cannot be established. Do not infer inclusion from the concept name. |
| `A06` | Which assets qualify as CAPEX? Options: PP&E acquisitions only (`PaymentsToAcquirePropertyPlantAndEquipment`); broader productive assets (`PaymentsToAcquireProductiveAssets`); or unresolved. | Broader scope is not equivalent to PP&E-only. Inconsistent inclusion of software, intangibles, or other productive assets can distort reinvestment/free-cash-flow comparison; industry capital structures differ. | `V01` exact concept definitions and relationships; `V02`, `V05`–`V08` for source fields, vintage, contexts, and cohort evidence. See `E001`–`E013`, `R001`–`R006`. | `capital_expenditures`. | Decide the investment question and asset classes; review both scopes against the target issuer cohort without combining them. | Product owner chooses the analytical scope; accounting reviewer evaluates classification; XBRL reviewer verifies tags and contexts. | Keep blocked. No aggregation or fallback between PP&E and productive-asset concepts. |
| `A07` | Which CAPEX sign is canonical, and may an analytical sign be transformed? Options: preserve source value/sign and define a separate versioned outflow transform; store a separate analytical sign with complete lineage; or reject/mark ambiguous if source behavior is not established. | Inversion or absolute value can reverse cash-flow direction or erase source meaning. Taxonomy balance attributes do not prove the numeric sign of a reported fact. Sign conventions and statement presentation may differ by issuer/cohort. | `V01` taxonomy attributes plus `V02`, `V05`–`V08` and later authorized source-fact examples. See `E001`–`E013`, `R001`–`R006`. | `capital_expenditures`. | Retain source bytes/value/sign and treat any transform as a distinct, versioned derived value with input lineage. This is a conservative review path, not approval of a transform. | Complete `A06` first; accounting reviewer and quantitative/product owner decide representation; XBRL reviewer verifies evidence. | Preserve source. No global negation, absolute value, or CAPEX-derived feature. |
| `A08` | Which cost classes and industries belong in `cost_of_revenue`? Options: validated goods/service cost classes only; broader cost concepts for explicitly bounded cohorts; or unresolved. | Goods, services, and financial-services presentation can differ. `CostOfGoodsSold`/`CostOfServices` are historically deprecated in reviewed packages; related dimension-qualified taxonomy relationships do not establish a universal replacement. A mismatched cost scope invalidates gross-margin comparisons and derivations. | `V01` exact release, deprecated labels, definition/presentation relationships; `V02`, `V06`, `V08` for official source fields, context, and industry practice. See `E001`–`E013`, `R001`–`R004`. | `cost_of_revenue`; affects `gross_profit`. | Decide cohort and cost scope before accepting candidate tags; separately validate any cost/revenue pairing. | Product owner selects use/cohort; accounting reviewer defines cost scope; XBRL reviewer verifies taxonomy and dimensions. | Keep blocked. No deprecated-concept fallback, row-order selection, or aggregation of unlike costs. |
| `A09` | Is `gross_profit` direct-report-only, or may a derived result be published separately? Options: direct `GrossProfit` only; or a separately versioned Revenue less cost calculation after both inputs are approved and compatible. | Derivation may differ from issuer presentation if tax, activity scope, period, currency, basis, discontinued operations, vintage, or dimensions differ. An unlineaged result cannot be reproduced. Industry statement structures vary. | `V01`, `V02`, `V05`–`V08`; direct-vs-derived issuer/context validation and immutable multi-input lineage. See `E001`–`E013`, `R001`–`R006`. | `gross_profit`; depends on `revenue` and `cost_of_revenue` when derived. | Prefer a directly reported fact for review; consider derivation only as a distinct metric/result with approved formula version and all compatible inputs. This does not authorize either path. | Resolve `A01` and `A08` first; accounting reviewer/product owner decide eligibility; engineering validates deterministic lineage after approval. | Keep blocked. No synthetic gross profit from missing, conflicting, or mismatched inputs. |
| `A10` | What statement scope applies to operating income and cash flows? Options: issuer-reported total as tagged; exclude discontinued operations only where a validated context allows; or restrict supported scope/cohort when separation is unavailable. | Inclusion/exclusion changes performance and cash-flow comparisons. Subtracting or inferring unqualified components can be wrong. Industry presentation and discontinued-operation reporting can differ. | `V01`, `V02`, `V05`–`V08`; relevant taxonomy relationships and issuer filing contexts. See `E001`–`E013`, `R001`–`R006`. | `operating_income`, `operating_cash_flow`, `investing_cash_flow`, `financing_cash_flow`. | State the intended scope, then verify the tagged total/context can support it. Do not treat operating income as operating cash flow. | Product owner defines economic scope; accounting reviewer assesses statement classification; XBRL reviewer validates context and industry examples. | Keep affected metrics blocked when scope cannot be distinguished. No inferred subtraction or cross-statement substitute. |
| `A11` | Which reporting entity, consolidation basis, and XBRL dimensions/contexts are eligible? Options: validated issuer-level facts only; explicitly approved dimensions/contexts for named cohorts; or reject unsupported contexts/restrict coverage. | Consolidated and segment facts are not interchangeable. Dimension aggregation can double count, omit segments, or introduce overlaps; strict filtering reduces coverage. Issuer-to-security mappings are not guaranteed one-to-one. | `V02`, `V05`–`V08`; official Company Facts/context documentation and filing-instance evidence for each supported cohort. See `E001`–`E013`, `R001`–`R006`. | All 19 metrics when entity, consolidation, segment, or dimensional scope applies. | Start with an explicit issuer/consolidation basis; permit a context only when its identity and non-overlap are evidenced. Do not assume Company Facts reconstructs every context. | Product/accounting owner selects eligible entity basis; XBRL reviewer validates contexts/dimensions; data owner validates CIK-to-entity/security mapping. | Reject or quarantine unsupported contexts. No dimension collapse, segment summing, or ticker-only identity inference. |

### Suggested review sequence

1. Define product use, issuer cohort, and comparison objective.
2. Decide entity and statement scope (`A11`, `A10`) and metric meaning
   (`A01`–`A09`) without treating tag labels as accounting conclusions.
3. Review official taxonomy/source evidence for each selected scope.
4. Evaluate ratio/ranking effects and edge cases with synthetic evidence;
   issuer-specific review requires separate authorization.
5. Record rationale, limitations, rejected alternatives, dissent, roles, and
   evidence before considering any state transition.

This sequence is a workflow suggestion, not a priority rule or policy
approval.

## 3. PIT policy decision package

P01–P13 are the existing workflow IDs. Each row describes review options,
not an approved rule. `filed_at`, `accepted_at`, `published_at`, and
`available_at` retain distinct meanings. `pit_usable_at` stays null until a
versioned policy is approved and implemented through a separately authorized
change.

| PIT ID | Policy question and possible handling | Current evidence and gap | Historical replay implication | Review recommendation (not a decision) | Approval condition | Unapproved block |
|---|---|---|---|---|---|---|
| `P01` Filing Date | What can date-only `filingDate` establish? Options: store only as date; permit a date-level cutoff only under a separately defined conservative boundary; or reject when the requested cutoff requires intraday ordering. | Resolver parses `filingDate` to date (`R003`); SEC field definition/accessibility remains unverified (`E012`). No timezone or time-of-day is established. | Filing date can be replayed as date metadata, not an exact release instant. | Do not synthesize midnight, close, or timezone. Specify date-only cutoff semantics and boundary tests. | Official field meaning, explicit date precision policy, cutoff tests before/on/after dates, reviewer approval. | No intraday PIT use; block date-only facts when ordering at the cutoff cannot be proven. |
| `P02` Accepted Timestamp | Is `acceptanceDateTime` merely acceptance metadata or sufficient evidence for a particular availability decision? Options: descriptive only; admissibility input only after official dissemination relation is established; otherwise unavailable. | Resolver parses offset-aware values to UTC and rejects naive values as usable timestamps (`R003`); official event/publication semantics are not verified (`E012`). | A historical timestamp can be replayed only if source semantics, precision, and record identity are proven. | Keep acceptance separate from publication; do not assume acceptance equals public access. | Official meaning, timezone/precision and any dissemination relationship; explicit use policy and tests. | Never treat `accepted_at` as `published_at` or `pit_usable_at` by default. |
| `P03` Published Timestamp | What authoritative source establishes when the relevant content became public? Options: use an official exact-time source when retained; use a coarser proven source only under an explicit precision policy; or leave unavailable. | No authoritative source is established; `published_at` is null in the resolver. SEC documentation has an earlier 403 record (`E012`). | Without historical publication evidence, the fact cannot be admitted to a past cutoff. | Require source, timezone, precision, correction behavior, coverage, and durable reference before use. | Official source record linked to the exact filing/fact and preserved with retrieval metadata/hash; approved policy. | Keep unavailable and block historical PIT use; do not infer. |
| `P04` Collection Available Timestamp | What does actual system receipt support? Options: observed-as-collected use from receipt time; use as evidence only that local receipt occurred no earlier than recorded; or reject if clock/provenance is uncertain. | Resolver records actual response receipt separately (`R003`); code behavior is local evidence, not proof of historic public time. Clock-source/operational audit evidence remains a separate requirement. | Establishes local availability no earlier than receipt, never earlier historical public availability. | Keep as observation time; validate UTC conversion and clock provenance. | Collector receipt-time provenance and deterministic tests, including timestamp precision. | Never backdate `available_at`; it cannot alone authorize historical availability before collection. |
| `P05` PIT Usable Timestamp | What rule derives the earliest admissible time for each fact? Options: derive only from an approved exact source/vintage rule; use a more conservative supported rule with lower precision; or leave null. | No approved PIT policy version exists; repository rejects non-null `pit_usable_at` without one (`R005`). | Past replay is possible only for facts whose admissibility evidence is demonstrable at each cutoff. | Keep null until every derivation input and fallback is explicit; never calculate from filing date or receipt time alone. | Versioned policy, evidence basis per fact, precision/vintage handling, human approval and implementation tests. | Null and block Registry/backtest use. |
| `P06` Timestamp Precision | How are `UNKNOWN`, `DATE`, and exact timestamp precision carried through eligibility? Options: preserve source precision and compare only at equal/coarser precision; conservatively downgrade; or block if cutoff needs finer precision. | Model tracks precision; resolver has date and offset-aware timestamp paths (`R003`, `R004`). Full official precision semantics remain unverified. | A lower-precision date cannot establish intraday ordering; precision must not be increased during normalization. | Preserve the weakest relevant precision and define equality behavior explicitly. | Precision decision table, timezone/DST/equality tests, and source precision evidence. | Retain unknown/downgrade; block comparison requiring finer precision. |
| `P07` Original Filing | How is an original accession recognized and used as of a cutoff? Options: preserve each accession and allow only proven-admissible original; or leave selection unresolved where identity/vintage is ambiguous. | Collector preserves accession/form metadata and separate records (`R006`); official accession/form semantics are incomplete (`E012`). | Reproducible only when exact accession, payload, and admissibility by cutoff are retained. | Treat an original as an immutable vintage, not a timeless current truth. | Official metadata, payload/hash linkage, and approved cutoff-specific selection tests. | Preserve source; do not select unless its admissibility at the historical cutoff is proven. |
| `P08` Amendment / Restatement / Same-period filings | How are amendment scope and competing accessions handled? Options: select only facts explicitly established by an approved scope rule; preserve candidates and block on conflict; or restrict unsupported forms/cohorts. | Local collector supports 10-K, 10-Q, 10-K/A, 10-Q/A and preserves accessions (`R006`); official amendment scope and restatement relationships remain unverified. | "Latest now" cannot be replayed at a prior cutoff. Same-period conflicting filings require a cutoff-aware rule. | Keep original, amendment, and restatement records separate; do not assume an amendment replaces all facts. | Official form/filing evidence, scope review, precedence/conflict rules, and tests at multiple cutoffs. | No overwrite or silent latest-filing selection; block conflicts as `RESTATEMENT_CONFLICT`, `AMBIGUOUS_CONCEPT`, or `PIT_UNAVAILABLE`. |
| `P09` YTD to standalone quarter | Should a quarter be directly reported or derived from cumulative facts? Options: prefer a compatible direct interval; derive only if all same-issuer, fiscal year, metric, approved concept, taxonomy, unit/currency, reporting basis, interval, and vintage conditions hold; otherwise no value. | Existing design gives these compatibility conditions; no issuer examples have been tested. Company Facts semantics remain unverified (`V02`, `V06`, `V07`). | Both inputs must be admissible by the cutoff; derived availability cannot predate either input. | Prefer direct standalone facts. Do not subtract across incompatible accessions or periods. | Official context/field semantics, vintage pairing decision, edge-case tests, formula version and immutable input lineage. | No derivation; use `INSUFFICIENT_DATA`, `PERIOD_MISMATCH`, or `RESTATEMENT_CONFLICT`. EPS is never summed/subtracted. |
| `P10` Non-standard accounting periods and Fiscal Year changes | How are stubs, year-end changes, and 52/53-week durations handled? Options: compare only compatible actual intervals; support named cases under validated rules; or block periods not covered by evidence. | No issuer data has been examined; `fy`/`fp`/`frame` are not sufficient period identity (`V07`). | Replay requires actual start/end and compatible reporting basis; calendar labels alone do not prove comparable duration. | Preserve source dates and isolate transition periods; do not annualize/split without approved rules. | Official context evidence, cohort-specific examples and tests for stubs, year-end changes, 52/53-week periods, and mismatches. | No unsupported quarter derivation, annualization, or comparison. |
| `P11` Backtest Cutoff | What timezone, equality boundary, and evidence-time precedence apply at a cutoff? Options: explicit inclusive/exclusive instant rule; date-only rule with a separate precision constraint; or exclude uncertain facts. | Current price-feature code enforces cutoff checks; no Fundamental Feature pipeline or approved PIT policy exists (`R007`, `R005`). | A historical result is reproducible only if every input's admissibility is no later than cutoff under the same policy version. | Define timezone-aware boundaries and test just-before/equal/just-after cases; do not borrow price-feature behavior as an approved fundamental rule. | Named cutoff, timezone, equality, precision, DST and vintage rules; deterministic tests and recorded approval. | Exclude facts with uncertain admissibility; Fundamental feature/backtest remains unavailable. |
| `P12` Evidence retention and reproducibility | What sources must be retained to reproduce each conclusion? Options: immutable source artifact/payload plus URL or identifier, retrieval metadata, hash, and exact locators; otherwise mark verification incomplete. | Evidence Register has local FASB hashes and repository evidence hashes; SEC docs/issuer examples are absent or access blocked. | Replay requires the evidence and source vintage used by the original result, not a mutable current page alone. | Retain source bytes or immutable identifiers and link them to policy, metric, Observation, and feature inputs. | Approved retention/access controls, hash verification, exact locator, and reproducibility procedure. | No verification claim based solely on an unretained or mutable source. |
| `P13` Approval, versioning, and activation | How are decisions versioned, effective, superseded, and associated with Registry content? Options: immutable, reviewed policy versions with explicit scope/effective applicability and supersession; otherwise remain unapproved. | Existing workflow defines an approval record template; no approved PIT version or activated Registry exists. | Historical replay needs the policy/Registry version that governed each original run. | Record one immutable decision per policy version, with affected metrics, evidence, limitations, and rejected alternatives. | Authorized reviewer roles, completed record, effective scope, policy/normalization version, Registry hash, and tests. | `CONDITIONAL` is not approval; do not populate approved version fields or activate metrics. |

### PIT invariants during review

- Preserve `filed_at` as filing-date metadata, `accepted_at` as acceptance
  metadata, and `available_at` as actual local receipt time. Do not conflate
  any of them with `published_at`.
- Do not backdate collection time or infer public availability from filing
  date, acceptance time, accession order, market hours, or current knowledge.
- If historical public availability cannot be proven for a cutoff, exclude
  the data from that historical backtest.
- Keep `pit_usable_at` null until the policy is approved and a separately
  authorized implementation enforces it.

## 4. Evidence gap register

The table classifies unresolved work without upgrading evidence status.
`E012` and `E013` record prior SEC access failures; access controls must not be
bypassed. Current SEC evidence access remains unverified unless a future
authorized review obtains an official source.

| Evidence / V ID | Gap type and unresolved question | Needed material and acquisition method | Accountable role | Completion criterion | If unavailable |
|---|---|---|---|---|---|
| `V01`; `E001`–`E011`, `E013` | **Official FASB evidence.** For the exact taxonomy release, are candidate definitions, period/type/balance properties, deprecation, replacement, and relationships complete and reproducible? SEC adoption/update notice remains separately inaccessible (`E013`). | Use already retained official FASB annual packages and connected schema/linkbases; for uncovered release details, obtain an authorized official package and preserve version, URL, file identity, hash, and locators. Do not infer replacement from label similarity. | Taxonomy/XBRL reviewer. | Exact release and property/relationship evidence reviewed for each candidate and filing vintage; limitations and missing releases explicitly recorded. | Keep that property/mapping `UNVERIFIED`; absent concepts remain `NOT_FOUND` only for the searched release/range. |
| `V02`; `E012`, `R001`, `R002`, `R004` | **Official SEC documentation.** What are Company Facts field definitions, optionality, unit/value/date semantics, and limits on contexts/dimensions? | SEC official API documentation/schema through an authorized accessible channel; compare with synthetic fixtures and validator behavior. Do not retry or bypass a blocked endpoint without authorization. | SEC data/API reviewer plus application data owner. | Retained official contract and tests distinguish required, optional, unsupported, and non-dimensional fields. | Keep unsupported fields optional/unverified; block normalization requiring them. |
| `V03`–`V04`; `E012`, `R003`–`R005` | **Official SEC timestamp/public-availability evidence.** Do filing and acceptance timestamps establish public availability? Is there an authoritative exact publication timestamp and precision? | Official SEC filing/dissemination documentation or records with semantics, timezone, precision, correction behavior, and historical retention; preserve the exact source. | PIT policy owner and SEC source reviewer. | Source proves the public event/time for the exact filing/fact and can be replayed; reviewer approves admissibility use. | Keep `published_at`/`pit_usable_at` null as applicable; block historical PIT. |
| `V05`; `E012`, `R003`, `R005`, `R006` | **Official filing vintage evidence.** How are original, amended, and restated submissions identified and scoped at a historical cutoff? | Official filing metadata/form guidance and, in an authorized later stage, separately retained filing artifacts that establish amendment scope. | SEC data reviewer, accounting reviewer, and PIT policy owner. | Accession/form relationship, amendment scope, and cutoff-specific conflict cases are tested and policy-approved. | Preserve accessions separately; block on conflicts; never overwrite or select the latest currently known filing. |
| `V06`; `E001`, `E012`, `R002`, `R004` | **Official XBRL/Company Facts context evidence.** Which context, unit, dimensions, and segment facts are represented or omitted in the consumed source? | Applicable taxonomy artifacts plus official Company Facts documentation; later authorized filing-instance/context examples for supported cohorts. | XBRL reviewer and source data owner. | Supported fact has verified QName, unit, interval/instant context, entity, accession, and dimension identity; negative cases reject ambiguity. | Reject/quarantine missing or unsupported contexts; do not collapse dimensions. |
| `V07`; `E012`, `R002`, `R003` | **YTD, fiscal-year, and non-standard-period evidence.** How do actual filings represent YTD, standalone intervals, stubs, fiscal-year changes, and 52/53-week periods? | Official documentation and authorized filing-instance evidence with actual dates, context, form, accession, and unit. Synthetic tests only prove software behavior, not issuer conventions. | Accounting reviewer, XBRL reviewer, and period-policy owner. | Approved period identity and vintage-pairing rules pass representative and mismatch tests. | No YTD subtraction, annualization, splitting, or incompatible-period comparison. |
| `V08`; `E001`, `E012` | **Industry/dimension evidence.** Are mappings comparable across the intended industry cohort, extensions, and segment structures? | Retained FASB linkbases and authorized official filing instances sampled for the explicitly approved issuer cohort; identify extensions and unsupported dimensions. | Industry accounting reviewer and XBRL reviewer. | Cohort, allowed contexts, exceptions, and unsupported cases are explicit and evidence-backed. | Narrow the cohort or leave mappings unverified; no universal claim. |
| `A01`–`A11` | **Internal policy decisions.** Which economic meanings, attribution, cost/revenue scopes, entity, statement, dimension, sign, and calculation choices serve the product objective? | No external source can make these choices. Use the alternatives in section 2, documented product objective, accounting review, and quantitative impact assessment. | Product/investment owner and designated accounting policy approver, with XBRL and quantitative reviewers. | Authorized human decision with rationale, evidence, limitations, rejected options, and versioned record. | Leave policy `UNRESOLVED`; affected metrics remain blocked. |
| `P01`–`P13` | **PIT and evidence-governance decisions.** Which timestamps, precision, vintages, cutoff, period derivations, evidence retention, and approval/version gates are acceptable? | Official source evidence for externally verifiable claims; internal authorized decision for cutoff semantics, admissibility rules, versioning, and risk tolerance. | PIT policy owner, accounting/product owner, data governance, and reviewer roles specified by the organization. | Every applicable P item has official evidence where needed, an explicit decision, record, version, and testable acceptance criteria. | Keep PIT policy unapproved, `pit_usable_at` null, and historical use blocked. |
| `R001`–`R007` and source models | **Technical limits.** Can current structures preserve source identity, dimensions, multiple inputs, timestamps, and policy lineage needed by an approved decision? | Read-only implementation review now; separately authorized implementation/test work after decisions. Do not treat code shape as official semantics. | Application/data engineering and test owner. | Each approved rule maps to enforceable validation, append-only lineage, and reproducible tests without silent fallback. | Do not claim support; keep affected metric/feature blocked pending a scoped implementation task. |

## 5. Metric-by-metric approval and partial activation

The status and dependencies below reproduce the existing design/workflow.
This package changes none of them. Evidence references are traceability
pointers; use the row's V IDs and section 6 crosswalk to determine each
artifact's exact scope. `E001`–`E011` are retained local FASB artifacts, not
SEC or issuer-filing evidence; `E012`/`E013` document prior SEC access blocks.
Repository evidence `R001`–`R007` establishes local code behavior only.

| Metric ID | Current status | Policy dependencies | V IDs | Evidence Register references (scope filtered by V ID) | Required approval conditions and additional validation | Potentially eligible function after separate approval and implementation | Independent Registry activation |
|---|---|---|---|---|---|---|---|
| `revenue` | `REVIEW_REQUIRED`; `BLOCKED` | `A01`, `A11`; `P01`–`P13` | `V01`, `V02`, `V05`–`V08` | `E001`, `E007`–`E009`, `E012`; `R001`–`R006` | Decide tax/activity scope; verify official concept and field contract; test issuer context, unit, vintage, and cohort; approve cutoff and lineage. | A scoped reported revenue fact only; no fallback, aggregation, or feature until gates pass. | No now. Could be considered per metric after own gates; shared PIT/entity/context gates remain. |
| `cost_of_revenue` | `REVIEW_REQUIRED`; `BLOCKED` | `A08`, `A11`; `P01`–`P13` | `V01`, `V02`, `V06`–`V08` | `E001`, `E007`–`E009`, `E012`; `R001`–`R006` | Decide goods/service/industry scope; verify current/historical concept status and dimensions; establish sign and any revenue-pair compatibility. | Scoped reported cost only; no deprecated fallback or cost-class merge. | No now. Per-metric review possible; deriving Gross Profit additionally depends on approved Revenue and `A09`. |
| `gross_profit` | `CONDITIONAL`; `BLOCKED` | `A01`, `A08`, `A09`, `A11`; `P01`–`P13` | `V01`, `V02`, `V05`–`V08` | `E001`, `E012`; `R001`–`R006` | Verify direct concept; decide direct/derived scope; derivation requires approved Revenue and cost, compatible unit/period/basis/context/vintage, formula version, and both input lineages. | Direct reported subtotal or a distinct, versioned derived result only under selected policy. | Not independent of `revenue` and `cost_of_revenue` if derived; direct path still needs its own mapping and shared gates. |
| `operating_income` | `CONDITIONAL`; `BLOCKED` | `A10`, `A11`; `P01`–`P13` | `V01`, `V02`, `V05`, `V06`, `V08` | `E001`, `E012`; `R001`–`R006` | Verify statement placement, scope, industry contexts, unit/period and cutoff; distinguish from operating cash flow. | Scoped reported operating income/loss only. | No current approval. No dependency on another metric's numeric value is established; shared `A10`/`A11`/PIT gates apply. |
| `net_income` | `REVIEW_REQUIRED`; `BLOCKED` | `A02`, `A11`; `P01`–`P13` | `V01`–`V06`, `V08` | `E001`, `E012`; `R001`–`R006` | Decide parent/NCI/common-shareholder meaning; verify concept/context and filing vintage; do not use EPS as a proxy. | Only the explicitly selected attribution basis; not an EPS numerator substitute absent separate evidence. | No now. Its own policy can be reviewed separately, but common PIT/entity/context gates remain. |
| `eps_basic` | `CONDITIONAL`; `BLOCKED` | Basic variant/share-class decision, `A11`; `P01`–`P13` | `V01`–`V07` | `E001`, `E012`; `R001`–`R005` | Verify per-share unit, class/context, duration and vintage; prohibit quarter summation, YTD subtraction, and annual splitting. | Basic EPS fact for a validated class/context only. | Separate from diluted EPS and may be assessed per metric; independent activation is not proven until shared PIT/context gates pass. |
| `eps_diluted` | `CONDITIONAL`; `BLOCKED` | Diluted variant/share-class decision, `A11`; `P01`–`P13` | `V01`–`V07` | `E001`, `E012`; `R001`–`R005` | Verify diluted per-share unit, class/context, duration and vintage; no substitution for basic EPS or period arithmetic. | Diluted EPS fact for a validated class/context only. | Separate from basic EPS and may be assessed per metric; independent activation is not proven until shared PIT/context gates pass. |
| `total_assets` | `CONDITIONAL`; `BLOCKED` | Entity/consolidation scope, `A11`; `P01`–`P08`, `P10`–`P13` | `V01`–`V06`, `V08` | `E001`, `E012`; `R001`–`R006` | Verify `INSTANT`, reporting date, unit/currency, issuer/consolidation context, accession and cutoff. | Reported issuer-scope instant value only. | No current approval. No numeric dependency on another metric is established; shared entity/context/PIT gates apply. |
| `total_liabilities` | `CONDITIONAL`; `BLOCKED` | Entity/consolidation scope, `A11`; `P01`–`P08`, `P10`–`P13` | `V01`–`V06`, `V08` | `E001`, `E012`; `R001`–`R006` | Verify `INSTANT`, reporting date, unit/currency, issuer/consolidation context, accession and cutoff. | Reported issuer-scope instant value only; no inference from assets and equity. | No current approval. No numeric dependency on another metric is established; shared entity/context/PIT gates apply. |
| `stockholders_equity` | `REVIEW_REQUIRED`; `BLOCKED` | `A03`, `A11`; `P01`–`P08`, `P10`–`P13` | `V01`–`V06`, `V08` | `E001`, `E012`; `R001`–`R006` | Ratify parent/NCI basis and temporary-equity treatment; verify instant context, unit, filing vintage and cutoff. | Explicitly scoped reported equity only. | No now. Keep distinct from NCI-inclusive equity; shared entity/context/PIT gates apply. |
| `stockholders_equity_incl_nci` | `CONDITIONAL`; `BLOCKED` | `A03`, `A11`; `P01`–`P08`, `P10`–`P13` | `V01`–`V06`, `V08` | `E001`, `E012`; `R001`–`R006` | Confirm total-equity/NCI scope and context; verify unit, instant period, vintage, and cutoff. | Reported NCI-inclusive equity only; not a substitute for parent equity. | May be assessed separately from parent-equity metric; common entity/context/PIT gates still apply. |
| `cash_and_equivalents` | `REVIEW_REQUIRED`; `BLOCKED` | `A05`, `A11`; `P01`–`P08`, `P10`–`P13` | `V01`–`V06`, `V08` | `E001`, `E012`; `R001`–`R006` | Decide restricted-cash scope; verify fact/disclosure/context can represent it, plus instant, unit, vintage and cutoff. | Cash fact only to the approved restriction scope. | No now. No numeric dependency on another metric established; shared source/context/PIT gates apply. |
| `current_assets` | `CONDITIONAL`; `BLOCKED` | Current classification and entity scope, `A11`; `P01`–`P08`, `P10`–`P13` | `V01`–`V06`, `V08` | `E001`, `E012`; `R001`–`R006` | Verify current classification, issuer context, unit, instant period, vintage and cutoff. | Reported current assets only; no component sum or fallback. | No current approval. No numeric dependency on another metric established; shared entity/context/PIT gates apply. |
| `current_liabilities` | `CONDITIONAL`; `BLOCKED` | Current classification and entity scope, `A11`; `P01`–`P08`, `P10`–`P13` | `V01`–`V06`, `V08` | `E001`, `E012`; `R001`–`R006` | Verify current classification, issuer context, unit, instant period, vintage and cutoff. | Reported current liabilities only; no component sum or fallback. | No current approval. No numeric dependency on another metric established; shared entity/context/PIT gates apply. |
| `long_term_debt` | `REVIEW_REQUIRED`; `BLOCKED` | `A04`, `A11`; `P01`–`P08`, `P10`–`P13` | `V01`–`V06`, `V08` | `E001`–`E009`, `E012`; `R001`–`R006` | Decide leases and maturity buckets; verify current concept status, scope, overlap, instant context, vintage and cutoff. No replacement for the absent finance-lease candidate is established. | Only the specifically approved debt/maturity definition; no automatic lease or current-debt fallback. | No now. No numeric dependency on another metric established; shared entity/context/PIT gates apply. |
| `operating_cash_flow` | `CONDITIONAL`; `BLOCKED` | `A10`, `A11`; `P01`–`P13` | `V01`–`V08` | `E001`, `E012`; `R001`–`R006` | Verify duration, unit/sign, statement scope, context, YTD/vintage pairing and cutoff. | Reported operating cash-flow interval only; no balance-change substitute. | No current approval. No numeric dependency on another metric established; common statement/context/PIT gates apply. |
| `capital_expenditures` | `REVIEW_REQUIRED`; `BLOCKED` | `A06`, `A07`, `A11`; `P01`–`P13` | `V01`–`V08` | `E001`, `E012`; `R001`–`R006` | Decide asset scope and source-vs-analytical sign; verify actual source facts/context, duration, unit, vintage and cutoff; version and lineage any transform. | Source CAPEX fact and, only if later approved, a distinct analytical transform. | No now. It does not depend on another metric's numeric value, but shared scope/context/PIT gates and sign evidence remain. |
| `investing_cash_flow` | `CONDITIONAL`; `BLOCKED` | `A10`, `A11`; `P01`–`P13` | `V01`–`V08` | `E001`, `E012`; `R001`–`R006` | Verify duration, unit/sign, statement scope, dimensions, YTD/vintage and cutoff; distinguish from CAPEX. | Reported investing cash-flow interval only. | No current approval. No numeric dependency on another metric established; common statement/context/PIT gates apply. |
| `financing_cash_flow` | `CONDITIONAL`; `BLOCKED` | `A10`, `A11`; `P01`–`P13` | `V01`–`V08` | `E001`, `E012`; `R001`–`R006` | Verify duration, unit/sign, statement scope, dimensions, YTD/vintage and cutoff. | Reported financing cash-flow interval only. | No current approval. No numeric dependency on another metric established; common statement/context/PIT gates apply. |

### Partial approval and Registry gate

Partial activation is allowed in principle: an approved metric need not wait
for an unrelated metric's approval. That does not make it independent of
shared gates. `A11`, applicable official source/context evidence, PIT
decisions, lineage, and quality controls can remain common prerequisites.
`gross_profit` is explicitly input-dependent if derived; basic and diluted
EPS remain separate metrics. For other metrics, independence from unrelated
metric values does not prove independent Registry readiness.

No metric is currently demonstrated to be ready for independent activation.
Treat each metric as blocked until its own and all shared applicable gates
are recorded and tested. Registry v1 may contain only the subset that passes;
it must not activate all 19 by default.

Minimum per-metric entry gates:

1. Internal meaning, unit/currency, and `INSTANT`/`DURATION` approved.
2. Exact taxonomy release/concept evidence and separate semantic mapping
   approved; no name-only replacement.
3. Sign, NCI/EPS, statement, entity, and dimension scope approved where
   applicable.
4. Filing vintage, cutoff, timestamp precision, and PIT admissibility approved.
5. Normalization/Registry version, raw payload and Observation lineage, and
   immutable formula/input lineage for derivations.
6. Missing, ambiguous, unsupported, and mismatched facts fail closed; no
   zero-fill or success-shaped fallback.
7. Testable acceptance criteria pass before a later implementation/activation
   task.

## 6. Evidence-to-decision routing

Use the existing Evidence Register rather than creating duplicate evidence
IDs:

| Existing IDs | Route to review |
|---|---|
| `E001`–`E011` | Local FASB taxonomy artifacts and guide for `V01` (and selected `V08` taxonomy relationships); not live SEC or issuer evidence. |
| `E012` | SEC EDGAR API/Company Facts documentation previously recorded as HTTP 403; relevant to `V02`–`V08`; do not retry or bypass absent authorization. |
| `E013` | SEC 2026 taxonomy update notice previously recorded as HTTP 403; `V01`; do not retry or bypass absent authorization. |
| `R001` | Company Facts validator behavior (`V02`). |
| `R002` | Synthetic Company Facts fixture only (`V02`, `V06`, `V07`); not an official response contract. |
| `R003` | Resolver parsing/receipt behavior (`V03`–`V05`); not official timestamp semantics. |
| `R004` | Local Observation/model fields and precision (`V02`, `V03`, `V06`). |
| `R005` | Local PIT policy guard (`V03`–`V05`); no approved policy version. |
| `R006` | Local collector scope/accession retention (`V05`); not official amendment semantics. |
| `R007` | Existing price-feature cutoff checks (`P11`); not a Fundamental PIT approval. |

An evidence item can support a factual claim without approving a metric.
Every human decision must point to the exact evidence and limitation it
relied on; references to a whole V ID alone may be too broad for an audit.

## 7. Human approval record template

Create a separate immutable record for each policy decision/version. Leave
`Decision`, reviewer identity, approval status, approval time, and effective
date blank until an authorized reviewer actually completes them. Do not copy
the review recommendations above into this record as approved decisions.

```text
Policy ID:
Policy Name:
Policy Version:
Decision:
Decision Rationale:
Supporting Evidence:
Source URL or document identifier:
Evidence Hash (algorithm and digest, where available):
Reviewer Role:
Reviewer Identity:
Approval Status:
Approved At:
Effective From:
Affected Metrics:
Rejected Alternatives:
Known Limitations:
Reassessment Trigger:
Related V IDs:
Related Evidence IDs:
Related Registry Version / Content Hash:
Supersedes Policy Version:
Recorded By / Record Timestamp:
```

Record requirements:

- `Decision` states the selected scope or explicitly records `UNRESOLVED`;
  `Approval Status` separately states the review lifecycle. Do not conflate
  recommendation, decision, and approval.
- Record official source title/version, exact locator, URL or document
  identifier, retrieval date, and hash where available. Hashes identify
  evidence bytes; they do not prove the evidence is authoritative or
  applicable.
- Identify reviewer roles and actual reviewer identity only after assignment.
  Do not invent a person, approval time, or effective date.
- Keep dissent, rejected alternatives, limitations, cohort, and
  reassessment triggers with the decision.
- Link the record to the affected Registry/normalization version and its
  content hash. A later policy version does not mutate an earlier record.

## 8. Policy change and result preservation

When an approved policy later changes:

1. Preserve existing Observations and raw payloads unchanged. Policy approval
   does not authorize rewriting source facts.
2. Preserve existing Feature Run inputs, outputs, cutoff, policy/Registry
   versions, and hashes. Never overwrite a historical run with a recalculated
   result.
3. Create a new immutable policy version and, where applicable, a new
   normalization/Registry version with effective applicability and
   supersession links.
4. Identify affected metric keys, concepts, issuers/cohorts, date ranges,
   downstream ratios/features, and backtests before implementation.
5. Recompute only as a new Run with its own inputs, formula/policy versions,
   lineage, cutoff, and output hash. Keep the prior result available for
   reproduction.
6. Compare old/new outputs and explain differences, coverage changes, and
   known limitations. Do not treat a changed result as evidence that the old
   run was erroneous without review.
7. Ensure a replay can reconstruct the exact source payload/vintage,
   Observation revision, policy and Registry versions, formula, and cutoff
   used by the original run.

If lineage or source vintage is insufficient to reproduce a prior result,
mark that limitation; do not manufacture a replacement historical input.

## 9. Change and safety record

- Created this approval-preparation document only.
- No metric status, accounting policy, PIT policy, taxonomy mapping, or
  Registry entry was approved or changed.
- No `pit_usable_at` value was created or populated.
- No code, model, migration, test, database, Observation, or Feature Run was
  changed.
- No SEC endpoint, issuer data, or brokerage service was accessed.
- No commit or push was performed.
