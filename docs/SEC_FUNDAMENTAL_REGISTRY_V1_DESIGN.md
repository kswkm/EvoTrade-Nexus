# SEC Fundamental Metric Registry v1 Architecture Design

Status: architecture design only. No Registry instance is activated and no
metric, accounting policy, taxonomy mapping, or PIT policy is approved by
this document.

## 1. Purpose, source documents, and preserved baseline

This design connects the existing evidence and approval work:

- [Metric Mapping Design](./SEC_FUNDAMENTAL_METRIC_MAPPING_DESIGN.md)
- [Policy Approval Matrix](./SEC_FUNDAMENTAL_POLICY_APPROVAL_MATRIX.md)
- [Policy Review Workflow](./SEC_FUNDAMENTAL_POLICY_REVIEW_WORKFLOW.md)
- [Evidence Register](./SEC_FUNDAMENTAL_EVIDENCE_REGISTER.md)
- [Human Approval Package](./SEC_FUNDAMENTAL_HUMAN_APPROVAL_PACKAGE.md)

The linked documents remain authoritative for metric definitions, candidate
concepts, A/V/P/E/R IDs, and outstanding decisions. This architecture does
not alter their conclusions.

Preserved state:

- 19 metrics: 7 `REVIEW_REQUIRED`, 12 `CONDITIONAL`, 0 `APPROVED`.
- Every metric is inactive and `BLOCKED`.
- Accounting and PIT policies remain unapproved.
- `APPROVED_PIT_POLICY_VERSIONS` remains empty.
- `pit_usable_at` remains NULL unless a separately approved policy and
  implementation later permit its use.
- No Registry row, snapshot, approval, or active metric is created in this
  design stage.

## 2. Registry role and responsibility boundary

The Registry is the versioned control plane for internal metric meaning and
permitted interpretation. It records which definition, taxonomy mapping,
unit/period/sign/context rules, policy versions, evidence, and approval state
are intended for a metric in a particular release.

The Registry is not:

- A store of SEC response bytes or source facts.
- A replacement for `fundamental_observations`, payload manifests, or filing
  accession identity.
- A collector, taxonomy downloader, XBRL parser, or feature calculator.
- Evidence that an issuer actually reported a candidate concept.
- A PIT availability timestamp generator.
- An approval inferred from taxonomy presence, a `CONDITIONAL` status, or a
  Registry version string.

Responsibilities remain separated:

| Component | Responsibility |
|---|---|
| Raw Payload Store and manifests | Preserve original bytes, hashes, source identity, retrieval metadata, and payload references. |
| `fundamental_observations` | Preserve observed fact/value and source metadata, including provider, source metric, taxonomy/concept, context, period, filing identity, receipt/PIT fields, quality, and normalization version. |
| Metric Registry | Define internal meaning, allowed mappings, constraints, policy references, evidence links, approvals, dependencies, and immutable releases. |
| Fundamental Repository | Validate and persist source observations and run-input references; future Registry-aware paths must enforce snapshot and policy eligibility. |
| Feature definition and Feature Run | Define calculation behavior and record the exact input set, cutoff, code/formula and Registry snapshot used by a run. |

Registry decisions may authorize later interpretation; they do not rewrite
source observations or payloads.

## 3. Registry fields and candidate/approved value separation

Requiredness below is evaluated for an **approved executable entry**. Draft
and review entries may be incomplete but must be non-executable. Candidate
values must never be confused with accepted values.

| Field | Required for executable entry? | Meaning and design rule |
|---|---|---|
| Metric ID | Yes | Stable internal key, e.g. one of the existing 19 metric keys. Do not reuse an ID for a different economic meaning. |
| Metric Name | Yes | Human-readable, versioned label; not the source concept label. |
| Description | Yes | Concise intended use and exclusions. |
| Accounting Meaning | Yes | Approved economic/accounting meaning. Unresolved proposals belong in review evidence, not the effective definition. |
| Taxonomy | Yes for taxonomy-backed mappings | Namespace/taxonomy family and exact taxonomy release. Keep taxonomy identity separate from an internal mapping decision. |
| XBRL Concept | Conditional | Exact QName/concept and mapping role. Multiple candidates require separate mapping records and explicit candidate/approved/rejected states. Never select by row order or label similarity. |
| Unit | Yes | Expected unit family/dimension and allowed unit rules. Do not assume USD or convert currencies implicitly. |
| Currency | Conditional | Currency policy: preserve reported currency, allow a named set, or require an approved conversion. Actual fact currency remains on its observation. |
| Period Type | Yes | `INSTANT` or `DURATION` as appropriate. `UNKNOWN` is never executable. Exact period dates/context remain fact-level evidence. |
| Sign Convention | Yes | Source-sign preservation and any separately versioned analytical transform. Balance attributes alone do not set a transform. |
| Context / Dimension Scope | Yes | Allowed context profile, dimension policy, segment/consolidated scope, and unsupported cases. Must fail closed when context cannot be established. |
| Entity Scope | Yes | Issuer/entity and consolidation basis; mapping to a traded Asset is a separate time-valid relationship. |
| Filing Vintage Policy | Yes for filing-backed execution | Exact policy ID/version governing original, amended/restated, and same-period accession eligibility. No “latest known” default. |
| PIT Policy | Yes for historical use | Exact approved PIT policy ID/version and evidence basis. Metric approval alone never enables historical use. |
| Normalization Version | Yes for normalized output | Immutable transformation contract/version; changes create a new interpretation/run, not edits to prior records. |
| Mapping Version | Yes for taxonomy-backed mapping | Immutable mapping version tied to exact taxonomy release, QName, applicability and evidence. |
| Policy Version | Yes where policy applies | References to approved accounting and PIT policy decisions, not a free-form “approved” flag. |
| Approval Status | Yes | Review state stored in a snapshot/decision history; distinguish it from effective runtime eligibility. |
| Effective From | Yes for approved entry | Explicit applicability boundary with timezone/precision where relevant. It is not `Approved At` and does not prove historical availability. |
| Evidence References | Yes for approval | Stable Evidence IDs, exact source/artifact/version/locator, hash where available, verification state, and limitations. |
| Limitations | Yes | Supported cohort, exclusions, uncertainty, known failure conditions, and reassessment triggers. Empty only when reviewers explicitly confirm none. |
| Feature Definition Version | Required when consumed by a feature | Exact formula/feature definition version; separate from metric normalization and mapping versions. |

### Candidate versus accepted values

- Candidate concepts, possible units, interpretations, and proposed policy
  choices are stored as review material with their own evidence/status. They
  are not effective fields.
- An approved entry references only the accepted definition and mapping
  versions. Rejected candidates remain auditable but cannot be selected by
  fallback.
- A field can be null in a draft. Null/unknown in an approved executable
  entry is a validation failure unless the field is explicitly inapplicable.
- Do not use a JSON blob as the sole source of enforceable constraints.
  Canonical snapshot serialization may contain the full release, but
  query-critical values and relationships need structured records or
  validated projections.

## 4. Registry state and execution eligibility

Store review status and runtime eligibility as separate concepts. This
prevents an approved metric with an unmet PIT condition from appearing
executable.

| State | Meaning | Permitted action |
|---|---|---|
| `DRAFT` | Incomplete candidate definition; not submitted for decision. | Edit only in an unpublished working revision; no execution. |
| `REVIEW_REQUIRED` | Accounting, taxonomy, evidence, scope, or approval review is outstanding. | Review only; no execution. |
| `CONDITIONAL` | A reviewed candidate has explicit conditions/restrictions, but the conditions do not constitute blanket approval. | No execution until conditions are evidenced and separately approved into an executable version. |
| `APPROVED` | Authorized decision and all required evidence/implementation gates are recorded for the defined scope/version. | Eligible for non-PIT use only if all runtime validations pass; historical use still requires approved PIT admissibility for each input. |
| `BLOCKED` | Effective execution is prohibited because approval, evidence, dependency, configuration, PIT, or input conditions fail. This may overlay a review state, including `APPROVED`. | No calculation, Registry activation, or historical backtest use. |
| `REJECTED` | A reviewer explicitly rejected the definition or mapping. | Cannot be activated; preserve for audit. |
| `DEPRECATED` | A later version superseded this entry for new use. | Read-only access for reproducing runs pinned to the old snapshot; no new use unless an explicitly approved compatibility policy permits it. |

Operational rule: `REJECTED` and `DEPRECATED` are terminal for new
activation. `BLOCKED` is an effective eligibility result, not a substitute
for an approval decision. Store both the underlying review decision and the
gate result; do not overwrite `APPROVED` with `BLOCKED` and lose why it was
approved.

State and execution rules:

1. Any entry other than `APPROVED` is non-executable.
2. `CONDITIONAL` remains blocked until its stated conditions are met and the
   required approval is recorded; satisfying a condition does not itself
   change status.
3. `APPROVED` does not imply historical PIT eligibility. An absent,
   unapproved, or cutoff-incompatible PIT policy/input blocks the backtest.
4. `REJECTED` cannot be reactivated in place. A materially different
   definition requires a new version and review.
5. `DEPRECATED` remains readable only through a pinned historical snapshot
   for reproduction; never resolve new runs to it implicitly.
6. Every decision or gate transition is append-only history. Corrections
   append a superseding decision/event; do not edit approval history.
7. Published snapshots and their entries are immutable. A new state or
   definition is a new version/snapshot.
8. The current baseline remains unchanged; no entry is `APPROVED` or
   activated by this design.

Suggested transitions for a future approval workflow:

```text
DRAFT -> REVIEW_REQUIRED -> CONDITIONAL -> APPROVED
   |            |               |             |
   +----------> REJECTED <-------+             +--> DEPRECATED (new snapshot)
```

`REVIEW_REQUIRED` may proceed directly to `APPROVED` only when all gates and
authorized decisions are complete. `CONDITIONAL` may proceed to `APPROVED`
only after each condition is evidenced and an approval event is recorded.
`BLOCKED` is computed alongside these review states and clears only when the
blocking gates pass; it is not an approval transition. `REJECTED` and
`DEPRECATED` entries are never edited back to active. A correction or
reconsideration creates a new version and records its relationship to the
prior one.

## 5. Version model and dependency relationships

### Version types

| Version | Owns | Changes when |
|---|---|---|
| Registry Version / Snapshot | Exact set of metric entries, accepted mappings, dependency graph, policy references, evidence references, statuses, and content hash for one release. | Any included entry, mapping, dependency, policy reference, approval state, or evidence/limitation affecting the release changes. |
| Metric Definition Version | Meaning, description, unit/currency contract, period type, sign, entity/context scope, limitations, and applicability of one metric. | Intended economic meaning or an executable constraint changes. |
| Taxonomy Mapping Version | Exact taxonomy release, QName, semantic relationship, mapping scope, candidate disposition, and supporting evidence. | Taxonomy release or approved concept-to-metric relationship changes. |
| Accounting Policy Version | Human-approved A-policy choices and their scope/effective applicability. | Any accounting decision or scope changes. |
| PIT Policy Version | Timestamp semantics, precision, filing vintage, cutoff, derivation and admissibility rules. | Any PIT rule/evidence basis changes. |
| Normalization Version | Deterministic transformation from source observation to normalized metric, including sign/unit/context rules and validation behavior. | Code or transformation semantics change. |
| Feature Definition Version | Formula and feature-specific input/eligibility contract. | Formula, dependencies, window, or feature behavior changes. |

### Pinning and compatibility

- A Registry Snapshot pins exact metric-definition and mapping versions,
  policy decision versions, dependency versions, evidence references and
  limitations. It never means “use latest”.
- Each metric entry pins one normalization contract and required
  accounting/vintage policies. PIT policy is an explicit reference and may
  remain absent only in non-executable drafts.
- A Feature Definition pins its required Registry Snapshot or an explicit
  compatibility contract. A Feature Run records the exact Registry Snapshot,
  Feature Definition Version, code version, cutoff, and input Observation
  IDs/revisions.
- A change to taxonomy mapping or accounting scope creates a new mapping or
  policy version and a new Registry Snapshot. If normalized output changes,
  create a new Normalization Version and new interpretation/run.
- A PIT policy change never silently backdates old observations. Historical
  eligibility must be evaluated using the policy version pinned by the run.
- A formula change creates a new Feature Definition Version. Recalculation
  creates a new Feature Run; old results remain available and unchanged.
- Canonical serialization must be deterministic (stable ordering, explicit
  null/enum/number representation, normalized timestamps) before hashing.
  Store hash algorithm and digest; a hash is an integrity aid, not approval
  evidence by itself.

Dependency outline:

```text
Evidence artifacts + human decisions
        -> taxonomy mapping / accounting policy / PIT policy versions
        -> metric definition + normalization version
        -> immutable Registry Snapshot (content hash)
        -> Feature Definition Version
        -> Feature Run (snapshot + cutoff + exact inputs)
        -> immutable outputs and reproducible lineage
```

No artifact in this chain may inherit an unpinned “current” version during
historical replay.

## 6. Metric dependency design

The existing 19 metric IDs and statuses remain unchanged. The dependency
graph distinguishes logical metric inputs from shared policy gates. No row
below authorizes use.

| Metric | Value dependency | Shared gates / notes |
|---|---|---|
| `revenue` | None. | Own A01/A11, approved mapping, unit/period, PIT, vintage and context gates. |
| `cost_of_revenue` | None. | Own A08/A11; cost scope and sign; matching revenue scope is additionally required only if used by Gross Profit. |
| `gross_profit` | **Derived from approved `revenue` and `cost_of_revenue`.** | Requires A01/A08/A09/A11; both inputs must be active in the same pinned snapshot and pass common PIT, vintage, scope and unit checks. |
| `operating_income` | None. | A10/A11 statement and entity/context scope. |
| `net_income` | None. | A02/A11 attribution, NCI and context scope; do not infer from EPS. |
| `eps_basic` | None; do not use diluted EPS as a substitute. | Basic share/class, per-share unit, duration and PIT checks. |
| `eps_diluted` | None; do not use basic EPS as a substitute. | Diluted share/class, per-share unit, duration and PIT checks. |
| `total_assets` | None. | Entity/consolidation and instant context. |
| `total_liabilities` | None. | Entity/consolidation and instant context; no inference from assets/equity. |
| `stockholders_equity` | None. | A03/A11 attribution, NCI and temporary-equity scope. |
| `stockholders_equity_incl_nci` | None. | A03/A11 total-equity and NCI scope; distinct from parent equity. |
| `cash_and_equivalents` | None. | A05/A11 restricted-cash and entity/context scope. |
| `current_assets` | None. | Current classification and instant context. |
| `current_liabilities` | None. | Current classification and instant context. |
| `long_term_debt` | None. | A04/A11 lease, maturity, noncurrent, overlap and entity/context scope. |
| `operating_cash_flow` | None. | A10/A11 statement scope; duration, sign, vintage and PIT. |
| `capital_expenditures` | None. | A06/A07/A11 asset scope, source sign, dimensions and PIT. |
| `investing_cash_flow` | None. | A10/A11 statement scope; distinguish from CAPEX. |
| `financing_cash_flow` | None. | A10/A11 statement scope and duration/sign validation. |

### Gross Profit calculation contract

For Registry v1 design, `gross_profit` is a **derived metric**, not an
independent raw XBRL mapping. The existing `us-gaap:GrossProfit` candidate
may remain a source observation/evidence item but must not silently satisfy
the derived Registry metric. If the product later wants a separately
reported-subtotal metric, that is a policy/design reconciliation under A09,
not an implicit fallback.

A derived value may be produced only when all of the following hold:

1. `revenue` and `cost_of_revenue` are independently approved and executable
   in the same pinned Registry Snapshot.
2. Both observations are valid, non-ambiguous, within the same issuer/entity
   scope, and admissible under the same run cutoff and applicable filing
   vintage policy.
3. Period type is `DURATION` and start/end dates match exactly for the
   calculation interval. YTD-to-quarter subtraction requires the separate
   approved P09 rule; it is not implied by this formula.
4. Currency and unit are compatible without an implicit conversion.
5. Statement/reporting basis and dimension/context profiles are explicitly
   compatible. Different or missing contexts fail closed; do not mix
   consolidated and segment facts.
6. Cost and revenue sign semantics match the approved definitions. No
   unconditional absolute value or sign inversion.
7. Formula is explicitly versioned and input lineage records both
   Observation IDs/revisions, Registry Snapshot, mapping/normalization
   versions, formula version, and output identity.
8. All required inputs exist. Missing or conflicting input yields no numeric
   result (`INSUFFICIENT_DATA`, `CONTEXT_MISMATCH`,
   `PERIOD_MISMATCH`, `UNIT_MISMATCH`, or `AMBIGUOUS_CONCEPT` as applicable).

The candidate arithmetic is `revenue - cost_of_revenue` only when the
approved cost convention makes that expression valid. The formula version
must encode any explicitly approved sign normalization; it must not infer a
sign from a taxonomy balance attribute or silently negate/absolute-value a
source fact.

The generic `fundamental_observation_lineage` is a logical-fact revision
chain, not a multi-input formula lineage. A future derived-output design must
not misuse it as a substitute for input links.

## 7. PIT and filing-vintage linkage

Registry policy references define admissibility rules; observations retain
source-level metadata. Do not copy filing data into Registry definitions.

| Field | Source/meaning | Registry/run handling |
|---|---|---|
| `filed_at` | Filing date, date precision. | Preserve as date; never manufacture a time or timezone. |
| `accepted_at` | Parsed acceptance timestamp when source value is valid and offset-aware. | Preserve separately; not automatically public availability. |
| `published_at` | Authoritative public availability time, if established. | Null if unsupported; link evidence and precision. |
| `available_at` | Actual local response/payload receipt. | Preserve as observation/acquisition time; never backdate. |
| `pit_usable_at` | Policy-derived earliest admissibility time, if approved. | Null under current baseline. Historical feature use requires non-null, policy-valid, cutoff-safe admissibility. |
| `timestamp_precision` | `UNKNOWN`, `DATE`, or `SECOND` per current model. | Carry forward without increasing precision; block finer-grained cutoff comparisons. |
| `availability_basis` | Evidence basis used for a PIT determination. | Must reference an approved policy/evidence rule; cannot be a free-form substitute for proof. |
| `accession_number` | Filing identity on an observation. | Keep accession-specific; do not overwrite or merge vintages. |
| Filing `form_type` | Filing form metadata. | Preserve; form alone does not establish amendment scope. |
| Amendment relationship | Policy-defined relationship among distinct filings. | Keep source filings separate; resolve only under approved vintage policy. |
| Registry/PIT version | Exact policy version and snapshot governing a run. | Pin on the run and its input/admissibility records; never resolve “latest” during replay. |

Registry approval and PIT approval are independent gates. An approved
non-PIT definition may still be unusable for historical backtests. The
current model/repository records timestamp fields and requires an approved
PIT policy version for non-null `pit_usable_at`, but the approved-version
set is empty. The current feature-input trigger checks PIT timestamp against
cutoff and observed `available_at`; it does not establish the missing policy
semantics or Registry approval.

### PIT and re-normalization design gap

`fundamental_observations` is immutable and already carries
`normalization_version`, `pit_policy_version`, and `pit_usable_at`. A new
policy or normalization interpretation must not update a historical row.
The existing revision mechanism represents provider-record revisions and
logical-fact supersession; using it solely to change policy interpretation
would conflate separate histories.

Before implementation, decide whether to add append-only, policy-specific
assessment records, for example:

- `fundamental_observation_pit_assessments`: Observation ID + PIT policy
  version + admissibility status/time + precision + evidence reference.
- `fundamental_observation_interpretations`: Observation ID + Registry
  Snapshot/entry + mapping/normalization version + normalized key/value and
  validation status.

These are candidates, not committed schema. They preserve one raw
observation while allowing multiple versioned decisions. If instead the
existing Observation row is confirmed to be a complete immutable
interpretation for one version only, document that limitation and require a
new append-only interpretation record rather than overwriting it.

## 8. Registration, activation, and runtime validation

Validate all fields and cross-record relationships before publishing a
Registry Snapshot and again before each execution.

### Snapshot publication checks

- Stable unique metric IDs; no duplicate/conflicting executable definition
  for the same metric and scope.
- Required fields present; candidate and approved mapping records clearly
  separated.
- Mapping points to exact taxonomy release and QName; approved mapping has
  reproducible evidence and reviewer decision.
- Unit/currency, period type, sign, entity and dimension/context contracts
  are valid and internally consistent.
- Accounting and PIT policy references exist, are approved for the exact
  scope/version, and are effective for the entry.
- Mapping, definition, policy, normalization and Registry version
  dependencies are pinned and compatible.
- Every derived dependency exists, is approved/executable in the same
  snapshot, has no self-edge or cycle, and has a complete formula contract.
- Evidence references resolve to durable IDs and, where available, matching
  hashes/source versions.
- Status transition and approval history are complete; no `REJECTED`,
  unapproved `CONDITIONAL`, or `DEPRECATED` entry is published as active.
- Canonical content hash matches the serialized release.

### Run-time checks

- Run pins an immutable Registry Snapshot and Feature Definition Version.
- The requested metric is `APPROVED`, not rejected/deprecated, and not
  effectively blocked.
- Inputs reference the expected metric/mapping/normalization versions and
  exact Observation revision.
- Unit, period type/date, source sign, entity mapping valid-time, context,
  dimension and filing vintage satisfy the entry contract.
- For historical runs, PIT policy is approved, each input has a supported
  admissibility basis/precision, and `pit_usable_at <= data_cutoff_at`.
- For observed-as-collected use, `available_at <= data_cutoff_at`; this does
  not grant historical replay eligibility.
- All dependencies and formula inputs are present, compatible, and
  non-ambiguous.
- Missing, invalid, conflicting, or unsupported facts return an explicit
  unavailable/error status. Never substitute zero or a convenient candidate.

Any failed check fails closed: no output value and no “successful” fallback.
Use explicit reason codes such as `REGISTRY_NOT_APPROVED`,
`POLICY_NOT_APPROVED`, `PIT_UNAVAILABLE`, `MAPPING_UNVERIFIED`,
`UNIT_MISMATCH`, `PERIOD_MISMATCH`, `CONTEXT_MISMATCH`,
`AMBIGUOUS_CONCEPT`, `DEPENDENCY_BLOCKED`, and `INSUFFICIENT_DATA`.

## 9. Compatibility with existing DB structures

The following is a read-only model/repository/migration review. No database
was accessed.

| Existing structure | Current role and useful guarantees | Registry compatibility / remaining gap |
|---|---|---|
| `fundamental_observations` | Stores metric/source metric, taxonomy/concept/context, value/unit/currency, period, accession/form, filed/accepted/published/available/PIT timestamps, quality, revisions, payload references, `normalization_version`, and collection run. Database checks validate period/PIT shape; migrations add append-only/history validation. | Reuse for observed facts; do not store mutable Registry approval state here. It has no Registry Snapshot or mapping-version FK. Its `metric`/`normalization_version` make versioned re-interpretation of one source fact an open design gap. |
| `fundamental_entities` | Provider/entity identity, including SEC CIK format and unique provider ID. | Reuse entity identity; Registry defines meaning/scope, not CIK registration. |
| `fundamental_entity_assets` | Time-valid issuer/entity-to-Asset mapping with overlap validation and mapping quality. | Reuse for point-in-time entity/Asset association; do not duplicate or use ticker-only mapping in Registry. |
| `fundamental_collection_runs` and run items | Collection version, time, status, scope, payload hash, and per-entity result. | Reuse as collection provenance, not Registry version or policy approval. |
| Payload objects/manifests and observation links | Content-addressed payload metadata, source request identity, accession, retrieval time, and observation/run links. | Reuse for source evidence lineage. A payload hash alone does not prove public availability or accounting meaning. |
| `fundamental_observation_lineage` | Logical fact ID/revision identity and supersession chain. | Reuse for source-fact revision lineage only. It is not a Registry version history or multi-input calculation lineage. |
| `feature_run_fundamental_inputs` | Associates a Feature Run with Observation ID/revision; FK/check/trigger validates revision and cutoff/entity conditions. | Reuse input links. It does not record Registry Snapshot, metric entry, policy version, formula, or multi-input derived-output lineage. |
| `feature_definitions` | Versioned feature key/formula/lookback/unit. | Reuse feature-definition identity where appropriate, but its version does not replace Registry, mapping, policy, or normalization versions. |
| `feature_runs`, `asset_features`, `feature_run_inputs` | Record cutoff, code/calendar versions, run status, outputs, and price-bar inputs. | Extend future run metadata to pin Registry Snapshot for Fundamental-dependent runs. Existing `code_version` is not a Registry version. |

### Reuse versus new structures

Reuse existing Observation, entity, collection, payload, lineage, and
feature-input tables for their current responsibilities. No existing table
is a Metric Registry: `feature_definitions` describes feature formulas,
while `fundamental_observations.metric` is a fact/interpretation field, not
an approved definition catalog.

The future Registry requires versioned definition/snapshot and approval
metadata. It also needs an explicit decision on Registry Snapshot linkage to
Feature Runs, and on append-only interpretation/PIT assessment and
multi-input derived lineage. Avoid altering source observations to simulate
these relationships.

## 10. Candidate DB implementation plan

Names below are provisional logical candidates, not final table names or
approved migrations. Prefer the smallest design that enforces immutable
versions and run reproducibility. A Registry version header can be the
snapshot; do not create both `metric_registry_versions` and
`metric_registry_snapshots` unless they have demonstrably distinct roles.

| Candidate | Purpose and key fields | PK / FK and uniqueness | Checks, append-only, revision and triggers | Repository responsibility and focused tests |
|---|---|---|---|---|
| `metric_registry` (optional identity catalog) | Stable metric ID and creation metadata only; no mutable “current approval” state. | PK `metric_id`; unique stable key. No FK to Observation values. | Nonempty ID; prevent identity deletion/reuse. Append-only identity. | Resolve stable keys. Test duplicate ID and attempted deletion/reuse. Could be omitted if version entries own stable IDs. |
| `metric_registry_versions` (recommended immutable release/snapshot header) | Registry release ID/string, schema version, content hash/algorithm, status/publication metadata, effective scope/time, created time. One row denotes one complete snapshot. | PK UUID or surrogate; unique Registry version; unique content hash if identical releases are forbidden. | Valid release status/hash/time; immutable after publication; revisions create new release. Trigger rejects UPDATE/DELETE; hash recomputed by repository over canonical contents. | Build/verify canonical snapshot and resolve exact version. Test deterministic hash, mutation rejection, duplicate version/hash, invalid effective metadata. |
| `metric_registry_entries` (required) | Per-snapshot metric ID, definition version, name/meaning/description, unit/currency, period/sign, entity/context scopes, normalization/mapping versions, accounting/PIT/vintage policy refs, review/runtime states, effective dates, limitations. | PK entry ID; FK snapshot; unique `(snapshot_id, metric_id)`; optional FK stable catalog. | Status/period/unit enums; required fields by status enforced in repository plus selected DB checks; effective range valid. Immutable once snapshot is published. | Create draft/review entries and validate release-wide requirements. Test missing fields, duplicate metric per snapshot, invalid status/period and unavailable policy references. |
| `metric_registry_mappings` (required if multiple concepts/versions are queried) | One candidate/approved/rejected mapping per entry: taxonomy namespace/release, QName, mapping version, unit/period/context constraints, evidence and disposition. | PK mapping ID; FK entry; unique mapping identity including entry, taxonomy release, QName and mapping version. | Nonempty QName/version; approved mapping requires evidence and approval reference; immutable per published snapshot. | Resolve only approved mapping matching fact context. Test unverified candidate rejection, wrong release/QName, duplicate mapping, no fallback on ambiguity. |
| `metric_registry_dependencies` (required for derived metrics) | Entry-to-entry dependency, role, required flag, formula/input order and compatibility contract. | PK or unique `(entry_id, dependency_entry_id, role)`; both FKs to entries in same snapshot. | No self-edge; same-snapshot constraint; acyclic graph validated transactionally by repository (DB trigger only if required for race safety). Append-only per snapshot. | Build topological order and ensure dependencies active. Test missing/inactive dependency, cross-snapshot edge, cycle, Gross Profit missing or duplicate input. |
| `metric_registry_approvals` (required audit history) | Append-only decision event: target snapshot/entry/policy ID+version, decision/status, rationale, reviewer role/identity, timestamps, effective scope, rejected options, limitations, evidence and supersession. | PK event ID; FKs to snapshot/entry where possible; unique event sequence/idempotency key. | Decision/status enums; timezone-aware approved/effective timestamps; approved state requires reviewer/evidence; append-only trigger. No in-place status updates. | Append decision, derive current decision by event/snapshot, enforce authorized transitions. Test missing approver/evidence, duplicate event, invalid transition, UPDATE/DELETE rejection. |
| `metric_registry_evidence` (required provenance relation) | Entry/approval to Evidence ID, claim, source institution/title/version, URL or local identifier, locator, hash, evidence status, retrieval time and limitations. | PK relation ID; FK entry/approval as applicable; unique `(target, evidence_id, claim_key)`. | Hash format and evidence-status checks; append-only; new evidence/review creates a new relation/event. | Resolve evidence and verify stored digest where bytes are retained. Test missing required evidence, changed hash, unresolved ID, blocked source not treated as verified. |
| `metric_registry_policy_refs` (design option) | Many-to-many links from entry/snapshot to A/P policy ID and exact approved policy version/scope. | PK relation ID; FK entry and policy decision/version; unique `(entry, policy_id, policy_version)`. | Required references must be approved/effective for executable entry; immutable release association. | Validate multi-policy dependencies (`A11`, `P01`–`P13`) and policy scope. Test missing, unapproved, out-of-scope, and superseded policy references. |
| `fundamental_observation_interpretations` (candidate; resolve before implementation) | Versioned normalized interpretation of an immutable Observation under a Registry/mapping/normalization version. | PK relation ID; FK Observation, Registry entry/snapshot; unique `(observation_id, snapshot_id, normalization_version, metric_id)` as semantics require. | Valid output/status/unit/period; append-only; no overwrite of a prior interpretation. | Map raw fact through exact snapshot; test re-normalization leaves old interpretation unchanged and records new lineage. |
| `fundamental_observation_pit_assessments` (candidate; resolve before implementation) | Policy-specific admissibility assessment per Observation: PIT version, usable time/null, precision, basis, evidence, assessment status. | PK relation ID; FK Observation and PIT policy version; unique `(observation_id, pit_policy_version)`. | `pit_usable_at` cannot exceed evidence precision; approved policy/evidence required for usable status; append-only. | Evaluate cutoff eligibility; test NULL under current baseline, policy re-evaluation without Observation mutation, precision downgrade, and cutoff edge cases. |
| `fundamental_derived_observation_inputs` (candidate if derived metrics persist outside a Feature Run) | Multi-input lineage for derived output: output interpretation/record, each input Observation/interpretation/revision, role/order, formula version, snapshot. | Composite PK `(derived_output_id, input_id, role)`; FKs to output and all input records; unique role/order as appropriate. | Reject self-reference, duplicate inputs, cross-snapshot/version mismatch; immutable. Cycle/compatibility checked in repository and optionally trigger. | Calculate only after all inputs pass; test missing input, context/unit/period mismatch, immutable recomputation as new output. |

The initial physical design should avoid a mutable “current Registry” table.
Resolve an explicitly selected approved snapshot from immutable releases.
`metric_registry` may be a stable identity table or a view; it must not be a
mutable source of historical truth. Combining the snapshot header and
snapshot manifest is preferred to two duplicate tables.

### Feature Run reference

Before Fundamental-dependent Feature Runs can be reproduced, add a
versioned Registry reference to each such run. Preferred design: a nullable
FK such as `registry_snapshot_id` on `feature_runs`, required by repository
validation for runs that consume fundamental inputs; non-Fundamental legacy
runs may remain null. A bridge table is an alternative only if one run
legitimately needs multiple snapshots. This is a future migration decision,
not a change in this stage.

The run must also pin Feature Definition Version and code/formula version.
The existing `feature_run_fundamental_inputs` remains the exact Observation
ID/revision manifest; it does not replace the Registry reference or
derived-input lineage.

### Constraint and trigger principles

- Use database PK/FK/unique/check constraints for identity, valid enum/value
  ranges, hash format, non-null required references, and immutability.
- Use `ON DELETE RESTRICT` for published version/evidence/input references;
  published history is not cascade-deleted.
- Use append-only triggers for published snapshots, mapping/dependency/
  evidence/approval records, interpretation assessments, and lineage. Draft
  editing, if allowed, must be isolated from published records.
- Validate canonical hashes and complex release-wide compatibility in the
  Repository transaction; database triggers may enforce critical
  cross-row invariants and concurrency-sensitive graph/approval checks.
- Do not rely on DB triggers alone for taxonomy semantics, official evidence,
  accounting interpretation, or PIT sufficiency.
- Store approval events rather than updating an `approved` boolean in place.
  Runtime eligibility is resolved from the pinned snapshot plus current
  policy and input checks.

## 11. Future implementation sequence and test plan

No implementation is authorized by this design. A later implementation
proposal should proceed in bounded stages:

1. Resolve human policy/evidence blockers and approve only a per-metric
   subset.
2. Confirm whether interpretations and PIT assessments need separate
   append-only tables; confirm the Registry-to-FeatureRun link shape.
3. Finalize canonical version/hash format and schema; add a new migration
   only after schema review. Do not revise existing migrations.
4. Implement Repository APIs for draft creation, snapshot validation,
   approval event recording, immutable publication, exact-version lookup,
   and runtime eligibility.
5. Implement observation interpretation and dependency/lineage only for
   approved metrics, with explicit idempotency and fail-closed errors.
6. Add focused tests and migration/trigger tests in an isolated approved
   test database; do not connect to production or the configured PostgreSQL
   port unless separately authorized.

Minimum future test scenarios:

- Draft, review, conditional, approved, rejected, blocked and deprecated
  transitions; no conditional execution before explicit approval.
- Snapshot canonical hash determinism and immutability; historical snapshot
  reads remain unchanged after a new version.
- Exact mapping release/QName/unit/period matching; unknown and deprecated
  candidates never become fallback mappings.
- Required policy approval, policy scope/effective time, evidence/hash
  presence, and reviewer fields fail closed when absent.
- Registry approval does not bypass missing PIT policy, null
  `pit_usable_at`, unsupported precision, or cutoff mismatch.
- Filing accession/amendment conflicts preserve separate source versions;
  original historical run remains reproducible.
- Entity-Asset mapping is valid at cutoff; no ticker-only or ambiguous CIK
  resolution.
- Gross Profit requires both approved inputs in one snapshot and exact
  compatible periods, entity, unit/currency, sign basis and dimensions;
  missing/mismatched context produces no value.
- Multi-input lineage links every source Observation/revision and formula
  version; recomputation creates a new output/run.
- No missing fact is zero-filled; no duplicate/conflicting concept is
  selected by order; explicit error/status and no value are returned.
- Repository and DB both reject updates/deletes to published Registry and
  approval history.
- Feature Run pins Registry Snapshot, Feature Definition, cutoff, code
  version and exact Observation revisions.

## 12. Design decisions deliberately left open

- Final table names and whether to use an identity catalog plus per-metric
  versions or a smaller release-entry model.
- Whether policy approvals need a dedicated normalized policy-version
  catalog for strong foreign keys.
- Whether each Feature Run may pin exactly one Registry Snapshot or needs a
  bridge to multiple snapshots.
- Whether normalized interpretations and PIT assessments become separate
  tables or an explicitly limited immutable Observation revision model.
- Whether derived Gross Profit outputs persist as fundamental
  interpretations or only as Feature Run outputs, and where multi-input
  lineage belongs.
- Exact approval roles, status-transition authority, effective-time
  semantics, and canonical snapshot hashing format.
- Metric-specific policy choices, taxonomy mappings, issuer cohort, and PIT
  rules remain unresolved under the existing approval documents.

## 13. Change and safety record

- Created this architecture design document only.
- No Registry was activated or populated; no metric, accounting policy,
  mapping, or PIT policy was approved or changed.
- No `pit_usable_at` value was created or set.
- No Python, SQLAlchemy model, migration, test, Observation, or Feature Run
  was modified.
- No PostgreSQL, SEC endpoint, issuer data, or brokerage service was
  accessed.
- No commit or push was performed.
