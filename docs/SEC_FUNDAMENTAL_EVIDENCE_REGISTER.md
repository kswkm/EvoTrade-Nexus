# SEC Fundamental Evidence Register

Status: evidence register and validation plan only. No accounting metric,
taxonomy mapping, filing-vintage rule, or PIT policy is approved here.
Registry v1 remains blocked for all 19 metrics.

Related design records:

- [SEC_FUNDAMENTAL_METRIC_MAPPING_DESIGN.md](./SEC_FUNDAMENTAL_METRIC_MAPPING_DESIGN.md)
- [SEC_FUNDAMENTAL_POLICY_APPROVAL_MATRIX.md](./SEC_FUNDAMENTAL_POLICY_APPROVAL_MATRIX.md)
- [SEC_FUNDAMENTAL_POLICY_REVIEW_WORKFLOW.md](./SEC_FUNDAMENTAL_POLICY_REVIEW_WORKFLOW.md)
- [SEC_EDGAR_COLLECTION_FOUNDATION.md](./SEC_EDGAR_COLLECTION_FOUNDATION.md)

No external requests were made for this register. It uses existing local
documents, repository source, synthetic fixtures, and the already-retained
official FASB packages. SEC pages previously recorded as HTTP 403 were not
retried or bypassed.

## 1. Evidence state and baseline

Evidence labels used here:

- `VERIFIED_OFFICIAL`: directly checked against an accessible official source
  during this review. **None assigned in this review; no external source was
  contacted.**
- `VERIFIED_LOCAL`: checked in an already-retained official artifact or local
  repository file. For repository files, this verifies the code/document fact
  only, not an external SEC/FASB claim.
- `PARTIALLY_VERIFIED`: some properties are supported but required source,
  context, filing-vintage, or scope evidence is missing.
- `NOT_VERIFIED`: insufficient evidence to substantiate the claim.
- `ACCESS_BLOCKED`: the existing evidence record reports access blocked; no
  retry or alternative access was attempted here.
- `NOT_APPLICABLE`: the claim does not apply to the stated evidence item.

The current policy state is unchanged:

| State | Count / value |
|---|---:|
| `REVIEW_REQUIRED` metrics | 7 |
| `CONDITIONAL` metrics | 12 |
| `APPROVED` metrics | 0 |
| Registry v1 eligible metrics | 0; all 19 `BLOCKED` |
| Approved PIT policy versions | 0 |
| `pit_usable_at` | Remains null until a versioned policy is approved |

`VERIFIED_LOCAL` taxonomy evidence is not semantic metric approval. A
taxonomy declaration, type, relationship, or label cannot by itself approve
an internal investment metric.

## 2. Evidence artifact register

The FASB ZIPs below were already retained in isolated session storage, not
the repository. Their original bytes were hashed locally during this review.
The SHA-256 values match those recorded in the existing mapping design.
`Retrieved` refers to the previous evidence acquisition recorded in that
design; this review only read local files and recomputed hashes.

| Evidence ID | V ID | Source institution / title / version | Original local filename | Official URL | Retrieved / issued | Size | SHA-256 | Status and scope |
|---|---|---|---|---|---|---:|---|---|
| `E001` | `V01`, `V08` | FASB US-GAAP Financial Reporting Taxonomy 2026 | `us-gaap-2026.zip` | [2026 release ZIP](https://xbrl.fasb.org/us-gaap/2026/us-gaap-2026.zip) | Retrieved 2026-12-15; release 2026 | 7,387,980 bytes | `F4C8B8B5697BA7D825A8614B159611CD25A46640E98A9737CDA1E4A672BD4C81` | `VERIFIED_LOCAL`; current candidate declaration/property and connected linkbase review recorded in the companion design. |
| `E002` | `V01` | FASB US-GAAP Taxonomy 2025 | `us-gaap-2025.zip` | [2025 release ZIP](https://xbrl.fasb.org/us-gaap/2025/us-gaap-2025.zip) | Retrieved 2026-12-15; release 2025 | 7,101,405 bytes | `A3B835925AD74030EB5BE865A26D7DFE44013081C4AB7204B6122316A685FFF4` | `VERIFIED_LOCAL`; historical core-schema declaration search. |
| `E003` | `V01` | FASB US-GAAP Taxonomy 2024 | `us-gaap-2024.zip` | [2024 release ZIP](https://xbrl.fasb.org/us-gaap/2024/us-gaap-2024.zip) | Retrieved 2026-12-15; release 2024 | 7,115,653 bytes | `DECDD417D86FF7BFB5CA166C0CA1001017AEA873673544A8D7F91C34BF5D82DF` | `VERIFIED_LOCAL`; historical core-schema declaration search. |
| `E004` | `V01` | FASB US-GAAP Taxonomy 2023 | `us-gaap-2023.zip` | [2023 release ZIP](https://xbrl.fasb.org/us-gaap/2023/us-gaap-2023.zip) | Retrieved 2026-12-15; release 2023 | 6,607,657 bytes | `B48FBB7BE5CBAEF5532EBFF51394176CA6E7241FFCE5FC88812485B8E6F9D6FD` | `VERIFIED_LOCAL`; historical core-schema declaration search. |
| `E005` | `V01` | FASB US-GAAP Taxonomy 2022 | `us-gaap-2022.zip` | [2022 release ZIP](https://xbrl.fasb.org/us-gaap/2022/us-gaap-2022.zip) | Retrieved 2026-12-15; release 2022 | 6,485,888 bytes | `8AF6FBBCEC3818CD372F391CECE9E62018E115B7B65EA75A6A38B9709AF3AB37` | `VERIFIED_LOCAL`; historical core-schema declaration search. |
| `E006` | `V01` | FASB US-GAAP Taxonomy 2021 | `us-gaap-2021-01-31.zip` | [2021 release ZIP](https://xbrl.fasb.org/us-gaap/2021/us-gaap-2021-01-31.zip) | Retrieved 2026-12-15; release 2021-01-31 | 6,526,936 bytes | `2E4309134CF62FF7AD61A371333FE52C6002279706BBA244B63B4E64B8274843` | `VERIFIED_LOCAL`; historical core-schema declaration search. |
| `E007` | `V01` | FASB US-GAAP Taxonomy 2020 | `us-gaap-2020-01-31.zip` | [2020 release ZIP](https://xbrl.fasb.org/us-gaap/2020/us-gaap-2020-01-31.zip) | Retrieved 2026-12-15; release 2020-01-31 | 6,345,468 bytes | `043D45481D7BAACB2F04EBD97DBCFECDC6706B74E38FE002C4B4703EF7A0A4D2` | `VERIFIED_LOCAL`; historical declarations, deprecated labels, and definition-link relationships rechecked locally. |
| `E008` | `V01` | FASB US-GAAP Taxonomy 2019 | `us-gaap-2019-01-31.zip` | [2019 release ZIP](https://xbrl.fasb.org/us-gaap/2019/us-gaap-2019-01-31.zip) | Retrieved 2026-12-15; release 2019-01-31 | 5,728,252 bytes | `16EA8C9F25E61A3D2E824AB917067F787683C9EEFF2147CBE3B0463508D1D667` | `VERIFIED_LOCAL`; historical core-schema declaration search. |
| `E009` | `V01` | FASB US-GAAP Taxonomy 2018 | `us-gaap-2018-01-31.zip` | [2018 release ZIP](https://xbrl.fasb.org/us-gaap/2018/us-gaap-2018-01-31.zip) | Retrieved 2026-12-15; release 2018-01-31 | 5,554,418 bytes | `1C1DAC3D1CF8575C3E0F425A8DD6D800D8989FEBBDDFC3F42C62F802715D3D7F` | `VERIFIED_LOCAL`; historical core-schema declaration search. |
| `E010` | `V01` | FASB 2026 taxonomy package file inventory | `USGAAP2026FileList.xml` | [2026 release inventory](https://xbrl.fasb.org/us-gaap/2026/USGAAP2026FileList.xml) | Retrieved 2026-12-15; inventory for 2026 | 56,238 bytes | `AA7E115B29BB69CC0FD0E3165BAC9CB9502284C9963A8C8FC04248B633FE9BD6` | `VERIFIED_LOCAL`; inventory identity only, not a substitute for linked schema/linkbase review. |
| `E011` | `V01` | FASB 2026 Taxonomy Technical Guide | `GAAP_Financial_Reporting_Taxonomy_and_Data_Quality_Committee_Rules_Taxonomy_Technical_Guide.pdf` | [2026 Technical Guide](https://xbrl.fasb.org/resources/annualrelease/2026/GAAP_Financial_Reporting_Taxonomy_and_Data_Quality_Committee_Rules_Taxonomy_Technical_Guide.pdf) | Retrieved 2026-12-15; 2026 guide | 907,356 bytes | `5A0307F2C1DF596A5CBBFF3042AA4C4D645E7A53B0BC04EC1B14059E46884794` | `VERIFIED_LOCAL` for file identity/hash. The companion design says it was not used to infer candidate-specific definitions. |
| `E012` | `V02`–`V08` | SEC EDGAR API / Company Facts documentation | No local source file | [SEC API documentation](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) | Prior request recorded HTTP 403; not retried | — | — | `ACCESS_BLOCKED`; field contract, timestamp semantics, and official context limitations remain unverified. |
| `E013` | `V01` | SEC 2026 XBRL Taxonomies Update | No local source file | [SEC 2026 taxonomy update](https://www.sec.gov/newsroom/whats-new/2603-2026-xbrl-taxonomies-update) | Prior request recorded HTTP 403; not retried | — | — | `ACCESS_BLOCKED`; SEC adoption/update notice was not reviewed. |

The retained FASB evidence directory is
`c:\Users\kswkm\.copilot\session-state\446d2f7e-e744-4986-a335-9e10870333f5\files\stage-2-3c-2a-official`
for 2026 materials and
`c:\Users\kswkm\.copilot\session-state\446d2f7e-e744-4986-a335-9e10870333f5\files\stage-2-3c-2b-history`
for 2018–2025 ZIPs. These are session-local evidence files, not project
artifacts.

### Local repository evidence (not official-source evidence)

| Evidence ID | V ID | Local source | SHA-256 | Status | What it establishes | What it does not establish |
|---|---|---|---|---|---|---|
| `R001` | `V02` | [sec_response_validator.py](../app/services/sec_response_validator.py) | `A60802A1E3D14DB1AAD4BBECFA9146E3C69CBFF5162E98896D50CDFFF1C2BD0B` | `VERIFIED_LOCAL` | Current Company Facts validation checks an object, `cik`, and `facts`; optional row fields are not comprehensively validated. | Official field definitions, completeness, or all Company Facts response variants. |
| `R002` | `V02`, `V06`, `V07` | [companyfacts_CIK0000000001.json](../tests/fixtures/sec_edgar/companyfacts_CIK0000000001.json) | `04359CF2EA5A75CCF47170CAA6C2BD1AC48202AB0336324F608B75E56D9A0360` | `VERIFIED_LOCAL` | Synthetic sample has `cik`, `entityName`, `facts`, taxonomy/concept keys, `label`, `units`, `val`, `end`, `start` on a duration fact, `accn`, `form`, `filed`, `fy`, and `fp`; it demonstrates multiple units. It includes a synthetic taxonomy. | SEC's live schema, real issuer data, `description`, `frame`, dimensions, full XBRL contexts, or actual field semantics. |
| `R003` | `V03`–`V05` | [sec_filing_resolver.py](../app/services/sec_filing_resolver.py) | `7326B70A0EC33766762A63330AD8006DD0DC6A792ABA044BFFF8A47B6F3007CB` | `VERIFIED_LOCAL` | Parser treats `filingDate` as date, accepts offset-aware `acceptanceDateTime` and normalizes to UTC, records payload receipt separately, preserves accession/form metadata, and leaves `published_at`/`pit_usable_at` null. | Official meaning of fields, public dissemination time, formal amendment scope, or historical PIT eligibility. |
| `R004` | `V02`, `V03`, `V06` | [models.py](../app/db/models.py) | `4ED10C1767B044809B41FC5AF7588615FDAF3B931D35A7B0936F7D2B8A23F077` | `VERIFIED_LOCAL` | Observation fields separately store metric/source, unit/currency, period, accession/form, filed/accepted/published/available/PIT timestamps, precision, lineage and payload references; period types include `INSTANT`, `DURATION`, `UNKNOWN`. | That all fields are populated accurately or that data is already normalized/approved. |
| `R005` | `V03`–`V05` | [fundamental_repository.py](../app/services/fundamental_repository.py) | `57307BB3CE2735D183C428A835226F86D5E62E4D80ECC0926653B87C740EE915` | `VERIFIED_LOCAL` | `APPROVED_PIT_POLICY_VERSIONS` is empty; repository rejects non-null `pit_usable_at` without an approved version. | Which future timestamp derivation rule should be approved. |
| `R006` | `V05` | [SEC_EDGAR_COLLECTION_FOUNDATION.md](./SEC_EDGAR_COLLECTION_FOUNDATION.md), [sec_fundamental_collector.py](../app/services/sec_fundamental_collector.py) | `SEC_EDGAR_COLLECTION_FOUNDATION.md`: `A49FE17615307BDFA663A8C17A338C3F87EAFCAD3BBF144F10FB9ED236EEC35E`; `sec_fundamental_collector.py`: `D330F9186F9448EE2A00FBE0E8BE6FC39EA885024797561331EF957CC235DF4C` | `VERIFIED_LOCAL` | Planned collector scope is 10-K, 10-Q, 10-K/A, 10-Q/A; accession-level filings are retained separately; source payloads remain raw. | Official semantics of amendment completeness or whether a later filing supersedes a prior fact for a given cutoff. |
| `R007` | `P11` | [feature_engineering.py](../app/services/feature_engineering.py), [feature_repository.py](../app/services/feature_repository.py) | `feature_engineering.py`: `91396AED293B334B159E6E3BA6A4BB6148F49F13386431C463E212BF2E07A5BF`; `feature_repository.py`: `EAB3C155C4EA21BC84F37CAE8150D63EC60A197AEC6223CFF934D178F56F7371` | `VERIFIED_LOCAL` | Existing price-feature path validates timezone-aware cutoff and rejects bars whose market timestamp or availability is later than cutoff. | A Fundamental Feature pipeline or an approved Fundamental PIT rule; none was found. |

## 3. V01–V08 findings

Overall evidence states below apply to the named claim, not to an entire
metric. `VERIFIED_LOCAL` means the claim was checked against retained FASB
artifacts or repository files; it is not represented as a live official SEC
verification.

### V01 — US-GAAP Taxonomy

**Overall: `PARTIALLY_VERIFIED`; local package properties are
`VERIFIED_LOCAL`.**

The 29 exact candidate names in the companion design were rechecked against
the core schemas inside the cached annual ZIPs for 2018–2026. The 2026 schema
contains 25 exact declarations; the four names absent are:

- `SalesRevenueNet`
- `CostOfGoodsSold`
- `CostOfServices`
- `LongTermDebtAndFinanceLeaseObligationsNoncurrent`

In the reviewed 2018–2020 core schemas, the first three are present; they are
absent from 2021–2026. The finance-lease name was not declared in any reviewed
2018–2026 core schema. This search does not cover releases before 2018 and
does not establish the history of filings using extensions.

The 2020 label linkbase locally confirms the labels
`Revenue, Net (Deprecated 2018-01-31)`,
`Cost of Goods Sold (Deprecated 2018-01-31)`, and
`Cost of Services (Deprecated 2018-01-31)`. In the 2020 deprecated definition
linkbase, `CostOfGoodsAndServicesSold` has
`dep-dimensionallyQualifiedConcept-deprecatedConcept` relationships to the
two cost concepts; `ProductOrServiceAxis` and product/service members also
occur in these relationships. This is dimension-qualified evidence, not proof
of a pure rename or an unconditional replacement. No direct replacement
relationship for `SalesRevenueNet` was established in the reviewed links.
There is no deprecation or replacement finding for the absent finance-lease
name; absence alone is not deprecation.

Representative properties rechecked from the 2026 evidence table in the
companion design:

| Concept / family | Local schema evidence | Linkbase meaning and limit |
|---|---|---|
| Customer-contract revenue concepts | Monetary, `duration`, credit; including/excluding assessed tax remain separate concepts. | Presentation/calculation relationships do not establish that the internal `revenue` scope matches. |
| `NetIncomeLoss` / `ProfitLoss` | Both monetary, `duration`, credit; the documented attribution differs (parent vs including NCI). | Keep attribution variants separate; neither is an automatic fallback for the other. |
| Basic / diluted EPS | Per-share type, `duration`, no balance attribute. | The variants are distinct and not additive across quarters. |
| `Assets`, `Liabilities`, equity and debt candidates | Monetary, `instant`; balance attributes are recorded per concept in the companion evidence table. | Balance attributes are not sign-conversion rules. `LongTermDebtNoncurrent` excludes leases; `LongTermDebt` does not establish noncurrent-only scope. |
| Operating, investing and financing cash flow | Monetary, `duration`; the companion table records each concept's balance attribute or absence. | Cash-flow sign must be verified from fact/reporting evidence; presentation and calculation relations are not issuer-specific guarantees. |
| CAPEX candidates | Monetary, `duration`, credit balance attribute in the reviewed table. | PP&E versus broader productive-asset scope differs; a credit balance attribute does not establish reported numeric sign. |
| `GrossProfit` | Monetary, `duration`, credit. | Calculation link to Revenue/Cost is not permission to synthesize an unreported Gross Profit. |

The per-concept labels, abridged documentation, type, period, balance, and
sample presentation/calculation/definition relationships remain in the
companion design's section 4.1. The schema search and hashes were recomputed
from local ZIPs during this review; the previous cross-link property analysis
is cited as existing local evidence, not claimed as a fresh SEC filing
validation. No SEC taxonomy-update page was accessed in this stage.

### V02 — Company Facts structure

**Overall: `ACCESS_BLOCKED` for official field semantics;
`PARTIALLY_VERIFIED` for local code/fixture shape.**

The SEC Company Facts documentation URL is `E012`; it was previously recorded
as HTTP 403 and was not retried. The validator and synthetic fixture establish
only what current project code/sample handles.

| Field | Local evidence | Meaning/limit that can safely be stated now | Evidence still needed |
|---|---|---|---|
| `cik` | Present in synthetic fixture; validator compares response `cik` with expected CIK. | Local identity check exists; the fixture does not establish official padding/type guarantees. | Official response contract and issuer identity semantics. |
| `entityName` | Present in fixture; Company Facts shape validator does not require it. | Optional in the tested local fixture only. | Official definition and optionality. |
| `facts` | Top-level object required by validator; fixture nests `us-gaap` and a synthetic taxonomy. | Current code requires an object, but does not validate every taxonomy/concept/fact row. | Official taxonomy key, concept key and coverage contract. |
| Taxonomy | Fixture keys include `us-gaap` and `synthetic-taxonomy`. | The local example shows a taxonomy-keyed structure only. It does not certify extension support or official inclusion rules. | SEC documentation for standard/custom taxonomy coverage. |
| Concept | Fixture has `Assets`, a Revenue concept and `ExampleConcept`. | A concept-keyed local structure exists; label resemblance is not semantic approval. | Official concept and custom-tag handling documentation. |
| `label` / `description` | `label` occurs in fixture; `description` does not. | The fixture proves only that `label` was represented in that sample. | Official optionality, language/label behavior, and whether `description` is returned. |
| `units` / unit key | Fixture groups observations under `USD`, `EUR`, and `shares`. | Multiple unit groups can appear in the sample; do not combine unlike units or infer currency conversion. | Official unit encoding, supported unit identifiers and all-item behavior. |
| `val` | Synthetic scalar values are included. | Numeric example only; official precision, sign, nullability and scale behavior are not established by the fixture. | Official fact-value semantics and exact value representation rules. |
| `start` / `end` | `end` appears for an instant-like sample; both appear for a duration-like sample. | Local shape examples only; not a full XBRL context reconstruction. | Official mapping to XBRL instant/duration contexts and omitted-date behavior. |
| `filed` | Synthetic fact row includes a filing date string. | It is separate in the example from `accn`; no official timestamp precision can be inferred. | Official meaning and relationship to filing metadata. |
| `accn` | Synthetic row contains an accession-like identifier. | The sample demonstrates an accession field; source identity and vintage completeness still require official documentation. | Official accession and fact-vintage semantics. |
| `form` | Synthetic fact row includes `10-K`. | Example only; no official scope or amendment-selection guarantee from fixture alone. | Official supported values, amendment semantics and fact inclusion rules. |
| `fy` / `fp` | Synthetic annual row includes `fy` and `fp`. | Labels are present in fixture; they do not replace verified period dates/context. | Official field definitions, transitions and error/absence behavior. |
| `frame` | Absent from the synthetic fixture; not required by validator. | Current local artifacts do not establish availability or semantics. | Official definition and coverage. |
| Dimension / full Context | Not represented in the fixture; `context_id` is an Observation field, not evidence that Company Facts supplies full contexts. | Cannot claim that Company Facts alone reconstructs every XBRL context or dimension. | Official API documentation and a separately authorized filing-instance/context validation. |

No absence in this synthetic fixture is evidence that SEC omits the field in
production; no presence is a guarantee that every response contains it.

### V03 — Filing and acceptance timestamps

**Overall: `PARTIALLY_VERIFIED` for repository parsing;
`ACCESS_BLOCKED` for official external semantics.**

| Item | Locally verified behavior | External claim not verified |
|---|---|---|
| Filing Date | Resolver parses `filingDate` into a date and stores it in `filed_at`; model column is date-only. | Official definition, timezone semantics, and whether filing date alone determines public availability. It cannot provide intraday precision in the current model. |
| Accepted Timestamp | Resolver parses `acceptanceDateTime`; timezone-aware values are normalized to UTC, while a naive timestamp is returned as unavailable. | Official event semantics, time-zone guarantee, rounding precision, and whether acceptance equals public dissemination. |
| Filing Accession | Resolver requires a format matching ten digits, two digits, and six digits and checks the prefix against the requested CIK. | This parser rule is not a complete official definition of accession semantics or an official amendment relation. |
| Form Type | Current collection policy supports 10-K, 10-Q, 10-K/A, and 10-Q/A and preserves accession/form metadata. | Official meaning/completeness of amendment forms and scope of each amendment. |
| Public vs collection time | Resolver assigns `available_at` from actual response receipt and leaves `published_at` and `pit_usable_at` null. | Neither parser code nor receipt time proves the original public availability instant. |

`E012` is `ACCESS_BLOCKED`; no external meaning is upgraded to
`VERIFIED_OFFICIAL`.

### V04 — Historical public availability

**Overall: `NOT_VERIFIED`; candidate SEC documentation remains
`ACCESS_BLOCKED`.**

- `filed_at` is date-only and cannot establish an exact intraday release
  instant.
- `accepted_at`, when present, records a separately parsed event; its use as
  public availability has not been officially verified.
- `available_at` is actual local receipt time. It proves local receipt no
  earlier than that time, not historical publication at an earlier time.
- No local source establishes exact historical publication time for each
  filing/fact. `published_at` is null in the current resolver.
- No precise time may be generated from filing date, collection time,
  accession ordering, or assumed market hours.

**Required future evidence:** an accessible official SEC source defining a
public dissemination timestamp, timestamp precision/time zone, correction
behavior, historical coverage and durable record identity. If such evidence
cannot be obtained for an observation, leave `pit_usable_at` null and classify
it as unavailable for historical use.

### V05 — Filing vintage

**Overall: `PARTIALLY_VERIFIED` for local collector behavior;
official amendment/restatement scope is `NOT_VERIFIED`.**

The local collector design and code preserve accession/form metadata for
10-K, 10-Q, 10-K/A, and 10-Q/A. Resolver deduplicates repeated metadata for
the same accession and rejects conflicting basic metadata. This supports
accession-level source preservation; it does not mean an amendment replaces
every fact in the original filing, nor that restatement is recognized
automatically.

No official filing-form guidance or actual amendment contents were reviewed
in this stage. No current policy selects a preferred same-period accession.
Keep original, amendment and later restatement as separate append-only source
vintages. At cutoff, use only a vintage whose admissibility is proven by the
approved policy; otherwise preserve candidates and block the result.

### V06 — Context, unit and period

**Overall: `PARTIALLY_VERIFIED`.**

- FASB schema evidence in `E001` verifies concept-level `periodType`,
  data-type/unit family and `balance` properties for the 25 present
  candidates as recorded in the companion evidence table.
- A fact's actual unit/currency comes from the source fact. Taxonomy
  `monetaryItemType` does not imply USD or establish a common currency.
- The taxonomy identifies concepts as `instant` or `duration`; the actual
  fact period still requires source dates/context. `start`/`end` from a
  Company Facts row are not proof that all dimensions or full XBRL contexts
  are represented.
- Same concept with different units represents distinct measurements;
  never add or compare them without an approved conversion policy.
- Same concept/period can occur in multiple contexts, units, accessions or
  dimensional scopes. Do not select by row order or aggregate segment facts
  into consolidated values without an approved, non-overlapping rule.
- The source schema/fixture does not prove that every Company Facts response
  allows full XBRL context/dimension reconstruction. SEC documentation was
  inaccessible and no issuer filing instance was examined.

If period type does not match the metric, use a period/context failure state;
if unit/currency differs, do not convert or combine; if context/dimension
cannot be established, reject or quarantine the fact. No numeric zero
substitute is allowed.

### V07 — YTD and non-standard accounting periods

**Overall: `NOT_VERIFIED` for issuer data behavior; policy conditions are
design-only.**

The existing design correctly refuses to infer fiscal period from `fy`,
`fp`, or `frame` alone and requires verified dates and a compatible filing
vintage before YTD subtraction. No issuer filing or Company Facts row was
examined for standalone-quarter/YTD behavior, fiscal-year changes, stubs, or
52/53-week calendars.

Required future sample coverage:

- directly reported standalone interval versus cumulative YTD interval;
- same fiscal year with compatible versus incompatible accession vintage;
- fiscal year end change and short transition period;
- 52/53-week annual duration;
- mismatched `start`/`end` despite matching `fy`/`fp`;
- exact unit, currency, concept, taxonomy and reporting-basis mismatches.

If any prerequisite fails, emit no derived value; use the relevant
`INSUFFICIENT_DATA`, `PERIOD_MISMATCH`, `RESTATEMENT_CONFLICT`, or
`PIT_UNAVAILABLE` state. EPS is not additive and must not be derived by YTD
subtraction or annual division.

### V08 — Industry dimensions and extensions

**Overall: `PARTIALLY_VERIFIED` for taxonomy relationships;
issuer/industry application is `NOT_VERIFIED`.**

The 2026 package includes presentation, definition and calculation networks
with industry/disclosure roles and dimension-related relationships. The
companion evidence table records sampled connected roles. Those relationships
show taxonomy structure only; they do not prove that an issuer uses a role,
that a fact is consolidated, or that a segment value can be combined with
another.

The collection foundation plans standard non-dimensional Company Facts as an
initial boundary and requires separate parsing/identity review for
dimensional facts and custom taxonomies. The local synthetic fixture includes
a synthetic taxonomy but no actual extension taxonomy filing. No financial
company/standard company filing comparison was performed.

Future validation must define an industry cohort, inspect the applicable
taxonomy and filing-instance context for that cohort, record extension QName
and mapping rationale, and explicitly reject unsupported dimensions or
overlapping segments. If evidence does not establish equivalence, keep the
mapping unverified or restrict the supported cohort.

## 4. XBRL interpretation guardrails

| XBRL item | Evidence-based interpretation | Prohibited inference |
|---|---|---|
| QName / namespace | Use the taxonomy namespace and exact concept name from the applicable release; preserve custom namespace identity. | Same local name across taxonomies is not proof of same definition. |
| Label / documentation | Human-readable taxonomy resources linked to a concept in the release. | A label alone does not establish economic equivalence or issuer usage. |
| Data type / unit | Schema type constrains expected fact type; actual unit/currency is in the fact/context. | A monetary type does not mean USD; different unit groups are not interchangeable. |
| Period type | Taxonomy `instant` or `duration` property is a concept-level expectation. | `fy`, `fp`, or `frame` alone does not prove context interval or standalone quarter. |
| Balance attribute | Taxonomy property recorded per concept. | It is not a general numeric sign transform, especially for cash flows/CAPEX. |
| Presentation relationship | Placement in a particular taxonomy role/network. | Presence in a role does not prove every issuer reports there or in the same scope. |
| Calculation relationship | Taxonomy calculation arc and weight in a specified network. | It does not guarantee every issuer's calculation or authorize filling a missing fact. |
| Definition/dimension relationship | Taxonomy relation describing dimensional or other definition structure. | It does not prove a Company Facts row retains all dimensions or permit segment aggregation. |
| Accession and context | Filing-vintage and fact context identity must be preserved where available. | Same concept/end date is not sufficient identity for merging or superseding. |

## 5. Synthetic issuer-validation test plan

Every case below is `DESIGNED_NOT_EXECUTED`. No real issuer, SEC API, filing
document, or issuer-specific fact was used. A future authorized test stage
should use synthetic fixtures for parser behavior; issuer-specific validation
requires separately approved, locally retained official filing evidence.

| Case | Validation purpose | Required raw inputs | Expected Observation/source representation | Expected handling | Reject or hold when | PIT evidence needed | Invariant to prove | Status |
|---|---|---|---|---|---|---|---|---|
| `T01` Single 10-K | Verify annual instant and duration facts, units, CIK, accession and payload lineage. | Synthetic Company Facts plus synthetic Submissions metadata for one 10-K; if testing full contexts, a matching synthetic filing instance. | Separate source fact records per concept/unit/period, keyed to one accession and payload hash; no automatic normalization approval. | Preserve raw payload; map only after a separately approved registry; distinguish instant balance facts from annual duration facts. | CIK/accession mismatch, missing required source identity, malformed dates/unit, or context unsupported. | Filing date, optional acceptance timestamp, actual synthetic receipt time; PIT remains null absent policy. | Same accession facts remain immutable; instant values are never summed; annual duration isn't treated as a quarter. | `DESIGNED_NOT_EXECUTED` |
| `T02` Single 10-Q | Verify interim facts and standalone/YTD distinction. | Synthetic 10-Q metadata, facts with start/end, units, `fy`/`fp`, accession; context instance where available. | Preserve each fact's own interval and accession; represent YTD and standalone periods separately. | Prefer directly reported compatible period; derive only under approved same-basis and vintage conditions. | `fy`/`fp` conflict with dates, period type mismatch, or duration/context cannot be established. | Fact filing vintage and exact permissible time evidence for cutoff. | A YTD value is never mislabeled as a standalone quarter. | `DESIGNED_NOT_EXECUTED` |
| `T03` 10-K/A | Verify annual amendment is a new filing vintage. | Synthetic original 10-K and separate 10-K/A with distinct accession and selected changed/unchanged facts. | Preserve original and amendment records separately; each references its own payload and accession. | Apply only an approved cutoff-aware amendment scope; do not overwrite original observations. | Amendment scope is unknown, identity is ambiguous, or source facts conflict without a policy. | Original and amendment admissibility evidence independently. | A later amendment cannot alter an earlier cutoff's selected information. | `DESIGNED_NOT_EXECUTED` |
| `T04` 10-Q/A | Verify quarterly amendment and YTD impact remain accession-specific. | Synthetic original 10-Q and 10-Q/A with changed YTD and/or standalone fact values. | Preserve both filing vintages and input lineage; no silent supersedes across accessions. | Recompute only as a new version after an approved vintage rule; block derived quarter if pairing is not approved. | Amendment changes a prior YTD input but vintage compatibility is unknown. | Both filing times and cutoff-specific selection for all inputs. | No old quarter result is mutated; revised result has a new lineage/version. | `DESIGNED_NOT_EXECUTED` |
| `T05` Multiple filings for same period | Test competing concepts/accessions and same end date. | Two or more synthetic filings for one issuer/period, including conflicting values and one later accession. | Separate records with filing/vintage identity intact. | Select only under approved PIT/vintage policy; otherwise return ambiguity/conflict and no usable value. | Row order/latest current filing would be the only selection rationale. | Admissibility timestamp for every candidate relative to cutoff. | A past cutoff never sees a filing that became available later; conflicts are not overwritten. | `DESIGNED_NOT_EXECUTED` |
| `T06` YTD and standalone quarter | Prove subtraction gate and direct-fact preference. | Synthetic Q1/Q2 YTD, directly reported standalone fact if available, compatible/incompatible units and filing vintages. | Preserve raw YTD and standalone observations; any derived result is a separate record linked to both inputs/formula. | Prefer direct standalone. Derive only if issuer, fiscal year, metric, approved concept, taxonomy, unit, basis, interval and vintage all match. | Any prerequisite mismatches or either input fails PIT cutoff. | Usable times for both inputs; derived availability cannot predate either input. | No EPS summation/subtraction; no derivation from mismatched YTD vintages. | `DESIGNED_NOT_EXECUTED` |
| `T07` Non-standard fiscal year | Test fiscal year-end change, stub and 52/53-week periods. | Synthetic actual start/end dates, issuer fiscal calendar metadata and filings spanning transition. | Observations retain actual periods; `fy`/`fp` retained only as source metadata. | Compare only compatible intervals; do not annualize or infer calendar period without an approved rule. | Dates missing, period lengths incompatible, or fiscal labels contradict context. | Filing vintage and cutoff for every interval. | `fy`/`fp`/`frame` do not override start/end or manufacture period dates. | `DESIGNED_NOT_EXECUTED` |
| `T08` Instant/duration mixture | Verify metric expected period type rejects incompatible facts. | Synthetic same-concept or candidate fact with `end` only and another with `start`+`end`; expected metric types. | Preserve both source rows, with period type explicitly derived only after valid context parsing. | Accept only type-compatible fact for metric; reject mismatch. | Missing/contradictory dates or `UNKNOWN` period cannot be resolved. | Filing availability and cutoff; period ending before cutoff is not enough. | Instant facts are not summed; duration is not treated as an instant. | `DESIGNED_NOT_EXECUTED` |
| `T09` Multiple units for same concept | Prevent mixed currency/share/unit aggregation. | Synthetic concept facts under two monetary currencies and one non-monetary unit; identical and differing periods. | Separate unit-specific source observations; unit and currency identity retained. | Compare/add only under an approved unit-conversion policy; none is currently approved. | Currency/unit mismatch or conversion basis missing. | Each fact's own accession and admissibility timestamp. | No silent FX conversion and no aggregation across unit groups. | `DESIGNED_NOT_EXECUTED` |
| `T10` Segment dimension | Prevent segment facts from being confused with consolidated totals or double counted. | Synthetic filing instance with contexts for consolidated fact, one segment, multiple segments, and explicit axes/members; Company Facts representation if documented. | Preserve context/dimension signature alongside each fact; do not assume aggregate fact can be reconstructed from subset segments. | Accept only context scope covered by approved `A11`; otherwise quarantine/block. | Company Facts row lacks needed dimension identity or segment overlap is uncertain. | Filing vintage and cutoff for each context and raw instance. | Segment and consolidated facts are not merged; no dimension collapse or double count. | `DESIGNED_NOT_EXECUTED` |
| `T11` Extension taxonomy concept | Verify namespace/version and no name-only standard mapping. | Synthetic extension schema, label/documentation linkbase, filing instance, standard concept with similar local name. | Store exact extension QName/taxonomy and source payload; keep mapping unsupported absent review. | Require concept-specific semantic review and versioned mapping; do not map by label/local name alone. | Extension schema/linkbase unavailable, namespace identity unclear, or taxonomy version not retained. | Filing accession and cutoff evidence for extension filing. | Custom concepts remain distinct and traceable; no automatic standard-tag substitution. | `DESIGNED_NOT_EXECUTED` |
| `T12` Multiple securities and CIK mapping | Verify issuer entity vs listed Asset identity. | Synthetic ticker map with multiple securities for one CIK and/or ambiguous ticker candidates; CIK and entity/asset mapping records. | One issuer entity may relate to separate Assets using explicit mapping; source facts remain issuer-level unless source provides security-level semantics. | Require approved entity-asset mapping; no ticker-only match or automatic replication to multiple assets. | Ambiguous CIK, conflicting entity name, unsupported issuer/security mapping, or unapproved CIK. | Filing PIT evidence belongs to issuer filing; asset mapping must be valid at feature cutoff. | CIK identifies issuer, not a unique listed security; no cross-asset fact duplication without a rule. | `DESIGNED_NOT_EXECUTED` |

## 6. Per-metric evidence and Registry readiness

The current status is copied from the approval matrix and has not been
changed. `Registry entry possible` is `NO` for every metric. `Verified
evidence` means available local taxonomy evidence, not approved internal
mapping. Every row still needs human policy decisions and PIT approval.

| Metric | Current status | V IDs | Confirmed official/local evidence | Missing official or issuer evidence | Issuer validation needed? | Human policy decision needed? | Registry v1 |
|---|---|---|---|---|---|---|---|
| `revenue` | `REVIEW_REQUIRED` | `V01`, `V02`, `V05`–`V08` | Local 2026 taxonomy evidence for three current candidates; `SalesRevenueNet` absent in 2026 and historically deprecated in reviewed 2018–2020 archives. | Company Facts contract, tax/returns source behavior, industry/context equivalence, exact filing vintage. | YES | YES — `A01`, `A11` | NO — `BLOCKED` |
| `cost_of_revenue` | `REVIEW_REQUIRED` | `V01`, `V02`, `V06`–`V08` | Current aggregate candidate taxonomy properties; 2020 dimension-qualified deprecation relationships for historical goods/services tags. | Official Company Facts dimensions and industry-specific semantics; no direct universal replacement proof. | YES | YES — `A08`, `A11` | NO — `BLOCKED` |
| `gross_profit` | `CONDITIONAL` | `V01`, `V02`, `V05`–`V08` | `GrossProfit` taxonomy properties and calculation relationships in local 2026 package. | Issuer arithmetic, contexts and direct-vs-derived comparability; no multi-input normalization lineage. | YES | YES — `A01`, `A08`, `A09`, `A11` | NO — `BLOCKED` |
| `operating_income` | `CONDITIONAL` | `V01`, `V02`, `V05`, `V06`, `V08` | `OperatingIncomeLoss` schema/linkbase properties. | Issuer statement scope, discontinued-operation contexts and industry presentation. | YES | YES — `A10`, `A11` | NO — `BLOCKED` |
| `net_income` | `REVIEW_REQUIRED` | `V01`–`V06`, `V08` | `NetIncomeLoss` and `ProfitLoss` taxonomy properties distinguish parent vs NCI-inclusive concepts. | Official Company Facts contract, real contexts, intended net-income attribution and PIT. | YES | YES — `A02`, `A11` | NO — `BLOCKED` |
| `eps_basic` | `CONDITIONAL` | `V01`–`V07` | Basic EPS is a per-share duration concept in the local taxonomy evidence. | Company Facts unit/context coverage, share class, actual vintage/period behavior. | YES | YES — Basic variant/share-class scope; `A11` | NO — `BLOCKED` |
| `eps_diluted` | `CONDITIONAL` | `V01`–`V07` | Diluted EPS is a separate per-share duration concept in local taxonomy evidence. | Company Facts unit/context coverage, diluted share class, actual vintage/period behavior. | YES | YES — Diluted variant/share-class scope; `A11` | NO — `BLOCKED` |
| `total_assets` | `CONDITIONAL` | `V01`–`V06`, `V08` | `Assets` is locally verified as monetary/instant with taxonomy relationships. | Issuer-level context/dimensions, currency and PIT evidence. | YES | YES — entity/context scope; `A11` | NO — `BLOCKED` |
| `total_liabilities` | `CONDITIONAL` | `V01`–`V06`, `V08` | `Liabilities` is locally verified as monetary/instant with taxonomy relationships. | Issuer-level context/dimensions, currency and PIT evidence. | YES | YES — entity/context scope; `A11` | NO — `BLOCKED` |
| `stockholders_equity` | `REVIEW_REQUIRED` | `V01`–`V06`, `V08` | `StockholdersEquity` local definition distinguishes parent equity and excludes NCI/temporary equity per the companion evidence. | Issuer contexts, temporary-equity treatment, selected generic-key meaning and PIT. | YES | YES — `A03`, `A11` | NO — `BLOCKED` |
| `stockholders_equity_incl_nci` | `CONDITIONAL` | `V01`–`V06`, `V08` | NCI-inclusive taxonomy concept properties verified locally. | Issuer contexts and evidence for intended total-equity scope. | YES | YES — `A03`, `A11` | NO — `BLOCKED` |
| `cash_and_equivalents` | `REVIEW_REQUIRED` | `V01`–`V06`, `V08` | Candidate is monetary/instant in local taxonomy evidence. | Restricted-cash meaning, actual context and industry disclosure behavior. | YES | YES — `A05`, `A11` | NO — `BLOCKED` |
| `current_assets` | `CONDITIONAL` | `V01`–`V06`, `V08` | `AssetsCurrent` locally verified as monetary/instant. | Issuer context, current classification and PIT evidence. | YES | YES — current classification/entity context; `A11` | NO — `BLOCKED` |
| `current_liabilities` | `CONDITIONAL` | `V01`–`V06`, `V08` | `LiabilitiesCurrent` locally verified as monetary/instant. | Issuer context, current classification and PIT evidence. | YES | YES — current classification/entity context; `A11` | NO — `BLOCKED` |
| `long_term_debt` | `REVIEW_REQUIRED` | `V01`–`V06`, `V08` | `LongTermDebtNoncurrent` and `LongTermDebt` locally verified; requested finance-lease candidate absent across reviewed 2018–2026 schemas. | Official replacement relation (none found), maturity/lease contexts, issuer evidence and PIT. | YES | YES — `A04`, `A11` | NO — `BLOCKED` |
| `operating_cash_flow` | `CONDITIONAL` | `V01`–`V08` | Candidate taxonomy duration and linkbase evidence; docs note discontinued operations. | Company Facts context, actual sign, dimensional and industry behavior, YTD/vintage. | YES | YES — `A10`, `A11` | NO — `BLOCKED` |
| `capital_expenditures` | `REVIEW_REQUIRED` | `V01`–`V08` | Both candidate concepts locally verified; PP&E vs productive-asset definitions differ; both carry credit balance attributes in the evidence table. | Actual fact signs, industry context, approved asset scope and PIT. | YES | YES — `A06`, `A07`, `A11` | NO — `BLOCKED` |
| `investing_cash_flow` | `CONDITIONAL` | `V01`–`V08` | Candidate taxonomy duration and linkbase evidence; docs note discontinued operations. | Company Facts context, actual sign, dimensional/industry and YTD/vintage behavior. | YES | YES — `A10`, `A11` | NO — `BLOCKED` |
| `financing_cash_flow` | `CONDITIONAL` | `V01`–`V08` | Candidate taxonomy duration and linkbase evidence; docs note discontinued operations. | Company Facts context, actual sign, dimensional/industry and YTD/vintage behavior. | YES | YES — `A10`, `A11` | NO — `BLOCKED` |

## 7. Registry v1 evidence gate

The evidence register does not make any metric Registry-ready. Entry requires
all applicable checks below, plus recorded human policy approval:

1. Exact applicable taxonomy release, retained artifact and hash.
2. Cross-linked schema, label/documentation and relevant presentation,
   calculation, definition and deprecation evidence.
3. Separate internal metric-to-concept semantic approval; similar names and
   taxonomy presence alone are insufficient.
4. Official Company Facts/source-field contract for every consumed field;
   unsupported dimensions/custom taxonomies remain excluded.
5. Verified units/currency, period type, context, filing accession/vintage,
   and reporting-entity scope.
6. Human-approved sign, NCI/EPS, revenue/cost/debt/cash/CAPEX policies.
7. Cutoff-safe filing-vintage and timestamp policy; no inferred
   `pit_usable_at`.
8. Append-only observation and payload lineage; multi-input derivations link
   every input and calculation version.
9. Fail-closed handling for missing, ambiguous, invalid, unit/period
   mismatch, unsupported context, restatement conflict and PIT unavailable.
10. Synthetic test evidence for the 12 cases above; issuer-specific checks
    require a later authorized evidence acquisition/review.

Until every applicable gate passes, keep the metric out of the active
Registry and historical backtests. `CONDITIONAL` remains blocked.

## 8. Outstanding evidence requests and limits

No external access was attempted in this stage. If an authorized future
review permits access, the following are the outstanding official-source
requests; do not bypass access controls:

| Request | Official URL / material needed | V IDs | Current status |
|---|---|---|---|
| SEC Company Facts and EDGAR API field documentation, including fact row, unit, dimensions and accession semantics | `https://www.sec.gov/search-filings/edgar-application-programming-interfaces` | `V02`, `V03`, `V05`–`V07` | `ACCESS_BLOCKED` in prior review (HTTP 403); no retry in this stage. |
| SEC 2026 taxonomy update/adoption note | `https://www.sec.gov/newsroom/whats-new/2603-2026-xbrl-taxonomies-update` | `V01` | `ACCESS_BLOCKED` in prior review (HTTP 403); no retry in this stage. |
| Exact official public availability timestamp definition and historical evidence | SEC official filing/dissemination documentation to be identified by a future authorized reviewer; do not assume acceptance timestamp qualifies. | `V03`, `V04`, `V05` | `NOT_VERIFIED`; no authoritative local artifact. |
| Filing-instance/context evidence for target industry cohort, including dimensions, extension taxonomy and amendment scope | Official SEC filing artifacts and applicable official taxonomy packages, acquired only in a separately authorized stage. | `V05`–`V08` | `NOT_VERIFIED`; no issuer records used here. |

The following limitations remain:

- Taxonomy artifacts establish taxonomy facts, not filing acceptance policy
  by SEC, actual issuer tagging behavior, or metric equivalence.
- Company Facts field definitions and dimension/context completeness remain
  unverified from an official SEC source.
- No exact historical publication timestamp source has been established.
- Local fixture values and accession strings are synthetic; they do not
  validate actual issuer data.
- Historical FASB search starts at 2018; older taxonomy history is outside
  this register's verified scope.
- No accounting, PIT, amendment precedence, YTD pairing, or industry
  dimension rule has been approved.

## 9. Change and safety record

- Created this evidence register only; existing design and workflow documents
  were not modified.
- Read-only local examination and hash/schema checks only.
- No SEC endpoint or other external network request was made; previous 403
  was not retried or bypassed.
- No actual issuer data, database, brokerage, source code, model, migration,
  test, or Observation was accessed or changed.
- No metric or PIT approval was made; all 19 remain `BLOCKED`.
- No commit or push was performed.
