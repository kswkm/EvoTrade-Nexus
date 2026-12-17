# SEC Fundamental Metric Registry v1 Detailed Schema Design

Status: READ-ONLY schema design. This document proposes implementable
relational structures but creates no Registry, approval, metric activation,
policy decision, migration, or database object.

## 1. Scope, references, and baseline

Reviewed the existing:

- [Metric Mapping Design](./SEC_FUNDAMENTAL_METRIC_MAPPING_DESIGN.md)
- [Policy Approval Matrix](./SEC_FUNDAMENTAL_POLICY_APPROVAL_MATRIX.md)
- [Policy Review Workflow](./SEC_FUNDAMENTAL_POLICY_REVIEW_WORKFLOW.md)
- [Evidence Register](./SEC_FUNDAMENTAL_EVIDENCE_REGISTER.md)
- [Human Approval Package](./SEC_FUNDAMENTAL_HUMAN_APPROVAL_PACKAGE.md)
- [Registry v1 Architecture Design](./SEC_FUNDAMENTAL_REGISTRY_V1_DESIGN.md)
- SQLAlchemy models, Fundamental Repository, Feature Repository, and
  migrations 0004 and 0006

These are design inputs, not evidence that a policy or metric is approved.
Preserve the current state exactly:

- 19 metrics: 7 `REVIEW_REQUIRED`, 12 `CONDITIONAL`, 0 `APPROVED`.
- All metrics remain inactive and `BLOCKED`.
- PIT policy remains unapproved; `APPROVED_PIT_POLICY_VERSIONS` is empty.
- `pit_usable_at` remains NULL.
- Existing A01–A11, P01–P13, V01–V08, E001–E013 and R001–R007 identifiers
  retain their meanings.

No source, model, migration, database, Observation, Feature Run, or policy
state is changed by this design.

## 2. Verified current schema facts

The following is based on the checked-in model/repository/migration source;
no PostgreSQL session or schema introspection was used.

| Structure | Verified current fact relevant to this design |
|---|---|
| `fundamental_observations` | Has internal `metric` and source `source_metric`, `taxonomy`, `xbrl_concept`, `context_id`, exactly-one numeric/text value, unit/currency, dates/period type, `form_type`, `accession_number`, filed/accepted/published/available/PIT timestamps, precision, availability basis, PIT policy version, revision/supersedes, payload references/hash, normalization version, quality, and collection run. Database checks constrain period, value, PIT mode/precision, hash and quality. |
| Observation immutability | Migration 0004 installs UPDATE/DELETE prevention on fundamental observations and collection/run-input history. A source-record revision is inserted as a new row and validated against the prior source identity. |
| `fundamental_entities` / `fundamental_entity_assets` | Provider/entity identity is unique; SEC CIK format is checked. Entity-to-Asset mapping is time-valid, records source/quality, and has overlap validation. |
| `fundamental_collection_runs` | Records provider, run scope/status/version, payload hash and times; it is collection provenance, not Registry state. |
| Payload and lineage tables | Payload objects/manifests and their links preserve source payload references. `fundamental_observation_lineage` tracks logical-fact identity/revision, not a multi-input formula. |
| `feature_definitions` | Stores feature key, integer version, formula, lookback, unit, annualization factor and creation time; `(feature_key, version)` is unique. It does not carry a Registry or policy version. |
| `feature_runs` | Stores Asset, cutoff, timeframe/feed/adjustment, code/calendar versions, status and run times. It has no Registry Snapshot FK. |
| `asset_features` | Output rows reference a Feature Run and `feature_definitions` row; output status/value constraints are present. |
| `feature_run_fundamental_inputs` | Associates a run with Observation ID/revision; the trigger checks matching revision, PIT/observed availability against cutoff, and Asset/entity mapping. It does not pin a Registry Snapshot or mapping/policy version. |
| Fundamental feature pipeline | The inspected Feature code persists price features; the documents and source inspection report no Fundamental Feature calculation pipeline. Do not infer one from the input table alone. |
| PIT guard | Repository constant `APPROVED_PIT_POLICY_VERSIONS` is empty; it rejects a non-null `pit_usable_at` unless the supplied policy version is explicitly approved. The database check requires historical mode, policy version and basis for non-null PIT time. |

Important modeling consequence: the current Observation row contains both a
source fact and one `metric`/`normalization_version` interpretation. It is
immutable, so it cannot safely serve as the mutable current Registry entry or
as the only representation of multiple later interpretations of the same
source fact.

## 3. Registry, version, and Snapshot model

### 3.1 Chosen relationship

Use distinct concepts with non-overlapping responsibilities:

1. **Registry** is a stable catalog (`SEC_FUNDAMENTAL`); it is not a mutable
   “current approval” row.
2. **Metric Definition Version** is an immutable version of one metric's
   meaning and executable contract.
3. **Taxonomy Mapping Version** is an immutable, versioned mapping set
   attached to one metric definition version. It may contain multiple
   candidate concepts, each with a separate disposition.
4. **Accounting/PIT Policy Version** is an immutable version of an existing
   policy ID and its human decision/scope. Approval is recorded separately.
5. **Normalization Version** identifies a deterministic implementation
   contract and artifact/hash.
6. **Registry Snapshot** is a release Manifest table: it fixes a set of
   Snapshot Membership rows and all their exact version references. Its
   `snapshot_version` is the Registry Version label.
7. **Snapshot Membership** binds one metric key in one Snapshot to exactly
   one Metric Definition Version and its selected Mapping/Normalization
   versions. Policy references and dependencies are explicit child rows.
8. **Feature Definition Version** reuses `feature_definitions` where
   possible; Feature Run output already points to its feature definition,
   but complete attempted-run pinning may need an additional run-definition
   manifest.

Therefore Snapshot and Registry Version are not two copies of the same
record: the Snapshot is the immutable manifest; its version label identifies
that manifest. No separate `metric_registry_versions` table is required if
`registry_snapshots` provides that header.

### 3.2 Snapshot cardinality

- One Registry has many Snapshots.
- One Snapshot has zero or more Memberships while draft; a published
  Snapshot has the reviewed intended membership set.
- A Snapshot contains at most one Membership per stable metric key.
- Each Membership pins exactly one Metric Definition Version, at most one
  Mapping Version, and exactly one Normalization Version only when
  normalization is applicable.
- A Metric Definition Version can be reused by multiple Snapshots.
- A Mapping Version belongs to one Metric Definition Version and can be
  reused by multiple Snapshots that pin that definition.
- Policy versions are linked many-to-many to Snapshot Memberships; a shared
  A/P policy can apply to multiple metrics.
- Dependencies reference Memberships within the same Snapshot.
- No Registry Snapshot is seeded in this stage. In particular, do not create
  a fake initial Snapshot containing 19 “approved” entries.

### 3.3 Duplicate prevention and hash contract

Proposed idempotency rules:

- `UNIQUE (registry_id, snapshot_version)` prevents reusing a release label.
- `UNIQUE (registry_id, snapshot_hash)` prevents publishing identical
  content as multiple Snapshots.
- Repository canonicalizes and hashes the complete manifest before insert.
  On an exact hash conflict it returns/references the existing Snapshot only
  when the caller's requested release semantics match; it must not create
  duplicate memberships.
- To reissue with a new approval, evidence, policy, mapping, effective
  scope, status or other manifest content, create a new Snapshot with a new
  hash. Never edit the existing Snapshot.
- A hash collision or same version with different content is an integrity
  error, not an update.

Proposed canonical SHA-256 input includes:

- Stable Registry key and manifest/schema format version.
- Sorted Memberships: metric key, review state, definition version and
  definition content hash, mapping version and mapping-set hash,
  normalization version/hash, effective applicability, and limitations.
- Sorted policy references with stable policy ID/version and policy content
  hash.
- Sorted dependency edges and their roles/required flags.
- Approval decision content hashes needed to authorize the membership or
  release, including decision, reviewer identity/role, decision time,
  effective date, rationale and reassessment conditions.
- Evidence references with stable Evidence ID/version, artifact hash,
  locator/claim and evidence status.

Exclude database-generated UUIDs, insertion order, and `created_at` from the
canonical digest. Include approval/effective timestamps as part of approval
content because they affect authority and applicability. The display
`snapshot_version` is a label, not a substitute for the hash.

Canonical encoding (field order, UTF-8, null representation, decimal
formatting, and timezone-normalized timestamps) must be specified and
versioned before implementation. This document proposes canonical JSON plus
SHA-256 but does not choose a final serialization standard.

### 3.4 Change and replay semantics

- A changed Definition, Mapping, Policy, Normalization, dependency,
  Evidence status/hash, approval, or applicability produces new immutable
  version content and a new Snapshot hash.
- A Snapshot continues to reference the exact old versions and decisions;
  no “latest version” joins are allowed during replay.
- If only a Feature Definition changes, existing Registry Snapshots remain
  unchanged; the new Feature Run pins the new Feature Definition Version and
  the appropriate Registry Snapshot.
- Prior Snapshot and Run data is retained. A recomputation creates a new
  Run/result, not an update to old output.

## 4. Proposed relational schema

Names below are proposed physical names for review, not confirmed migrations.
Constraints marked “Repository” require transaction-level validation in
addition to database constraints. All foreign keys to published/audit data
should use `ON DELETE RESTRICT`.

### 4.1 `metric_registries` — stable Registry catalog

- **Responsibility:** stable identity and description of a Registry family;
  no current state, approval, or mutable active version.
- **PK:** `registry_id UUID`.
- **Fields:** `registry_key` (e.g. `SEC_FUNDAMENTAL`), display name,
  description, `created_at`.
- **FK:** none.
- **Unique:** `registry_key`.
- **Checks:** non-empty key/name; key format if one is standardized.
- **Mutation:** append-only identity; no delete after referenced.
- **Version/revision:** no revision; changes to Registry behavior belong to
  a new Snapshot/schema version.
- **Repository:** get/create stable Registry identity; never “activate” by
  updating this row.
- **Tests:** duplicate key rejected; immutable/deletion restriction.

### 4.2 `registry_metrics` — stable metric identity

- **Responsibility:** stable metric keys within one Registry, independent of
  versioned meanings.
- **PK:** `(registry_id, metric_key)`.
- **Fields:** Registry FK, immutable key, creation time; optional
  non-semantic display metadata only.
- **FK:** `registry_id -> metric_registries`.
- **Unique:** the composite PK; no surrogate identity is required for this
  stable key catalog.
- **Checks:** non-empty key; current key set is the existing 19 only unless a
  separately approved design adds a new metric.
- **Mutation:** append-only; do not rename/reuse keys in place.
- **Version/revision:** semantic change gets a new Metric Definition
  Version; key retirement is represented by later version/Snapshot status.
- **Repository:** resolve stable identity; metric identity is not evidence
  of approval.
- **Tests:** duplicate key, attempted key reuse/rename, foreign Registry.

### 4.3 `metric_definition_versions` — immutable metric contract

- **Responsibility:** versioned name, description, accounting meaning and
  executable constraints for one metric.
- **PK:** `definition_version_id UUID`.
- **Fields:** Registry/metric key, `definition_version`, name, description,
  accounting meaning, value origin (`REPORTED` or `DERIVED`), expected unit
  family, currency rule, period type, sign convention, entity scope,
  context/dimension scope, filing-vintage policy requirement, limitations,
  content hash, created time.
- **FK:** `(registry_id, metric_key) -> registry_metrics`.
- **Unique:** `(registry_id, metric_key, definition_version)`,
  `(definition_version_id, registry_id, metric_key)` for composite
  membership FKs, and optionally `(registry_id, metric_key, content_hash)`
  if duplicate semantics are forbidden.
- **Checks:** value origin and `period_type IN ('INSTANT','DURATION')` are
  valid for executable versions; valid unit/sign enums; non-empty name;
  valid hash; applicable fields required for executable status. Draft
  incompleteness does not make the row executable.
- **Mutation:** immutable after insert; do not update a published version.
- **Version/revision:** increment/version label per metric; correction or
  meaning change creates a new row.
- **Repository:** validate the contract, canonicalize/hash content, and
  publish exact version references.
- **Tests:** duplicate version, invalid period/unit/sign, missing approved
  scope, hash mismatch, update/delete rejection.

### 4.4 `taxonomy_mapping_versions` and `taxonomy_mapping_concepts`

`taxonomy_mapping_versions` is the immutable mapping-set header:

- **PK:** `mapping_version_id UUID`.
- **Fields:** `definition_version_id`, `mapping_version`, mapping-set
  status/hash, taxonomy release scope, selection/conflict rule reference,
  created time.
- **FK:** `definition_version_id -> metric_definition_versions`.
- **Unique:** `(definition_version_id, mapping_version)`.
- **Unique:** `(mapping_version_id, definition_version_id)` for membership
  consistency FKs.
- **Checks:** non-empty version/release; valid hash and mapping state.
- **Mutation/version:** append-only; a changed candidate set or selection
  rule is a new mapping version.
- **Repository/tests:** resolve only the version pinned by Snapshot
  Membership; test duplicate version and mapping hash mismatch.

`taxonomy_mapping_concepts` contains candidate/accepted concept rows:

- **PK:** `mapping_concept_id UUID`.
- **Fields:** mapping version, taxonomy QName/namespace, exact taxonomy
  release, disposition (`CANDIDATE`, `APPROVED`, `REJECTED`,
  `DEPRECATED`), applicability scope, allowed unit/period/context
  constraints, optional explicit priority, evidence/limitation summary.
- **FK:** `mapping_version_id -> taxonomy_mapping_versions`.
- **Unique:** `(mapping_version_id, taxonomy_release, qname,
  applicability_key)`; unique non-null priority within a selection scope if
  the approved mapping policy requires priority.
- **Checks:** QName/release non-empty; disposition valid; approved rows must
  have a separately recorded approval and evidence; candidate rows cannot
  be returned as executable mappings.
- **Mutation/version:** append-only inside a published Snapshot; corrections
  create a new Mapping Version.
- **Repository/tests:** select only an approved concept matching exact
  release and context; reject ambiguity, unsupported taxonomy, deprecated
  fallback, and unapproved replacement.

No direct `GrossProfit` mapping is executable for the derived
`gross_profit` metric under this design. It may remain a source/evidence
candidate; A09 remains unresolved, so neither direct nor derived behavior is
approved.

### 4.5 `policy_versions` — A/P policy content

- **Responsibility:** immutable content/version for an existing policy ID
  (`A01`–`A11`, `P01`–`P13`), including decision, rationale, scope,
  limitations and effective applicability.
- **PK:** `policy_version_id UUID`.
- **Fields:** `policy_id`, policy type, `policy_version`, decision/content,
  rationale, scope, effective-from/to, content hash, reassessment trigger,
  created time.
- **FK:** none to code; optional FK to stable policy catalog if one is added.
- **Unique:** `(policy_id, policy_version)`,
  `(policy_version_id, policy_id)` for composite policy-reference FKs, and
  optionally `(policy_id, content_hash)`.
- **Checks:** known existing Policy ID/type; valid effective range/hash;
  unresolved draft cannot be used as approved.
- **Mutation:** append-only; decision change creates a new version.
- **Approval:** approval is not stored as a mutable boolean here; it is
  derived from an append-only `registry_approvals` event.
- **Repository/tests:** resolve exact policy version and verify approval,
  scope and effective date. Test missing/unapproved/out-of-scope/superseded
  references.

### 4.6 `normalization_versions`

- **Responsibility:** immutable deterministic transformation contract and
  executable artifact identity.
- **PK:** `normalization_version_id UUID`.
- **Fields:** version string, schema/algorithm version, code/artifact hash,
  configuration/content hash, supported metric/scope summary, created time.
- **FK:** none required; Snapshot Membership references this version.
- **Unique:** version string; content hash uniqueness may deduplicate
  identical normalizers.
- **Checks:** non-empty version; SHA-256 shape; supported contract is
  documented.
- **Mutation/version:** append-only; behavior change gets a new version.
- **Repository/tests:** require exact version and matching artifact hash;
  verify repeatable output and reject a run whose requested version is
  absent.

### 4.7 `registry_snapshots` — Registry release Manifest

- **Responsibility:** immutable Registry version/release header and
  canonical hash.
- **PK:** `snapshot_id UUID`.
- **Fields:** `registry_id`, `snapshot_version`, manifest schema version,
  hash algorithm/digest, publication state (`DRAFT`, `PUBLISHED`),
  created/published timestamps, creator identity, release note.
- **FK:** `registry_id -> metric_registries`.
- **Unique:** `(registry_id, snapshot_version)` and
  `(registry_id, snapshot_hash)`, plus `(snapshot_id, registry_id)` for
  composite membership/run references.
- **Checks:** supported hash algorithm/digest; `published_at` required only
  on publication; publication cannot be earlier than creation.
- **Mutation:** draft authoring strategy must be decided; once published,
  UPDATE/DELETE are rejected by trigger. Withdrawal/revocation is an
  appended decision event, not a mutable Snapshot state.
- **Version/revision:** `snapshot_version` identifies the release; any
  content change requires a new version and hash.
- **Repository:** assemble membership/policy/dependency/evidence records,
  validate all references, canonicalize, hash, and publish atomically.
- **Tests:** deterministic hash, same-hash insert idempotency, duplicate
  version/hash, publish with incomplete membership, immutable published
  release.

Snapshot state does not imply any metric is approved. A release may include
blocked/review-only entries for traceability, but only separately approved
members can pass the runtime gate.

### 4.8 `registry_snapshot_memberships` — exact metric pins

- **Responsibility:** select the exact definition, mapping and normalizer
  versions for one metric in one Snapshot; capture the review state at
  release time.
- **PK:** `(snapshot_id, metric_key)`.
- **Fields:** snapshot, registry ID, metric key, `definition_version_id`,
  `mapping_version_id` nullable where not applicable,
  `normalization_version_id`, review status, effective-from/to, limitations
  digest.
- **FK:** `(snapshot_id, registry_id) -> registry_snapshots` (backed by a
  unique constraint); `(registry_id, metric_key) -> registry_metrics`;
  `(definition_version_id, registry_id, metric_key) ->
  metric_definition_versions`; `(mapping_version_id, definition_version_id)
  -> taxonomy_mapping_versions`; normalization version FK.
- **Unique:** one membership per `(snapshot_id, metric_key)`; and
  `(snapshot_id, metric_key, definition_version_id,
  normalization_version_id)` to pin those exact versions in run manifests.
- **Checks:** review status is one of `DRAFT`, `REVIEW_REQUIRED`,
  `CONDITIONAL`, `APPROVED`, `REJECTED`, `DEPRECATED`; effective range is
  valid. An approved `REPORTED` metric requires an approved mapping; an
  approved `DERIVED` metric instead requires approved same-Snapshot
  dependencies and a pinned formula. Both require approved definitions and
  policy refs. Runtime `BLOCKED` is derived separately, not stored as an
  approval state.
- **Mutation:** immutable after Snapshot publication.
- **Repository/tests:** resolve exact membership by Snapshot+metric key;
  reject absent member, mismatched mapping/definition, or unapproved state.

### 4.9 `registry_snapshot_policy_refs` and `registry_snapshot_dependencies`

`registry_snapshot_policy_refs`:

- **Purpose:** pin exact A/P policy versions applicable to a metric.
- **PK:** `(snapshot_id, metric_key, policy_id)`.
- **Fields:** `policy_version_id` plus the stable Policy ID, so the
  constraint can prevent two versions of the same policy for one metric.
- **FK:** Membership `(snapshot_id, metric_key)` and
  `(policy_version_id, policy_id) -> policy_versions`.
- **Unique:** the composite PK guarantees exactly one version per policy
  per metric per Snapshot.
- **Checks:** policy type/ID is applicable; executable Membership requires
  approved, effective policy version.
- **Mutation/version:** immutable with the published Snapshot.
- **Repository/tests:** verify policy approval and scope. Test missing,
  duplicate, unapproved, or out-of-period policy.

`registry_snapshot_dependencies`:

- **Purpose:** declare required metric-to-metric inputs, role and formula
  requirements in a Snapshot.
- **PK:** `(snapshot_id, metric_key, dependency_metric_key, input_role)`.
- **FK:** both `(snapshot_id, metric_key)` and
  `(snapshot_id, dependency_metric_key)` reference Memberships in the same
  Snapshot.
- **Unique:** PK; `input_role` and optional order are unique within a metric.
- **Checks:** no self-edge; dependency must be executable for an executable
  consumer; acyclic graph validated in Repository transaction.
- **Mutation/version:** immutable with Snapshot.
- **Repository/tests:** topological validation; test missing/inactive
  dependency, cross-Snapshot reference, duplicate role and cycle.

For `gross_profit`, the proposed dependency roles are `revenue` and
`cost_of_revenue`. They remain non-executable while A09 and the input
definitions/policies are unapproved.

The 19 stable keys and their current logical input relationships are:

| Metric key | Registry value dependency | Policy/scope gates that the definition must pin |
|---|---|---|
| `revenue` | None | A01/A11; mapping, unit/period, PIT, vintage and context |
| `cost_of_revenue` | None | A08/A11; cost scope/sign; revenue-scope compatibility if used by Gross Profit |
| `gross_profit` | `revenue` + `cost_of_revenue` | A01/A08/A09/A11; same Snapshot, PIT, vintage, scope, unit and compatible context |
| `operating_income` | None | A10/A11; statement, entity and context scope |
| `net_income` | None | A02/A11; attribution, NCI and context; never infer from EPS |
| `eps_basic` | None | Basic share/class, per-share unit, duration and PIT |
| `eps_diluted` | None | Diluted share/class, per-share unit, duration and PIT |
| `total_assets` | None | Entity/consolidation and instant context |
| `total_liabilities` | None | Entity/consolidation and instant context; do not infer from assets/equity |
| `stockholders_equity` | None | A03/A11; attribution, NCI and temporary-equity scope |
| `stockholders_equity_incl_nci` | None | A03/A11; total-equity and NCI scope, distinct from parent equity |
| `cash_and_equivalents` | None | A05/A11; restricted-cash and entity/context scope |
| `current_assets` | None | Current classification and instant context |
| `current_liabilities` | None | Current classification and instant context |
| `long_term_debt` | None | A04/A11; lease, maturity, noncurrent, overlap and entity/context scope |
| `operating_cash_flow` | None | A10/A11; statement, duration, sign, vintage and PIT |
| `capital_expenditures` | None | A06/A07/A11; asset scope, source sign, dimensions and PIT |
| `investing_cash_flow` | None | A10/A11; statement scope; distinguish from CAPEX |
| `financing_cash_flow` | None | A10/A11; statement scope and duration/sign validation |

These are schema-level dependencies and gates, not approvals or executable
Registry rows. `registry_snapshot_dependencies` stores only actual
metric-to-metric value edges; policy gates are pinned through
`registry_snapshot_policy_refs`. Thus the proposed graph has one known
derived edge (`gross_profit`) and does not invent dependencies among reported
metrics.

### 4.10 `registry_approvals` — append-only decision events

- **Responsibility:** immutable human decision/audit trail for a Policy
  Version, Mapping Version, Snapshot Membership, or Snapshot release.
- **PK:** `approval_id UUID`.
- **Fields:** target kind; nullable `policy_version_id`,
  `mapping_version_id`, `snapshot_id`, and `metric_key` target columns;
  decision (`APPROVE`, `REJECT`, `REQUEST_CHANGES`, `REVOKE`,
  `SUPERSEDE`); rationale; reviewer identity and role; `decided_at`;
  `effective_from`; reassessment trigger; superseded approval ID; optional
  idempotency key.
- **FK:** target columns to policy, mapping, Snapshot, or the composite
  Membership key. `target_kind` is exactly one of `POLICY_VERSION`,
  `MAPPING_VERSION`, `SNAPSHOT_MEMBERSHIP`, `SNAPSHOT`; the matching target
  column(s) must be populated and all other target columns NULL.
  `supersedes_approval_id -> registry_approvals`.
- **Unique:** idempotency key when supplied; event sequence per target if
  ordered sequence is material.
- **Checks:** target-kind columns are mutually exclusive and match target
  kind; reviewer identity/role and decision time required for a human
  decision; `APPROVE` requires effective scope and attached evidence before
  transaction commit.
- **Mutation:** append-only. Never update status in place or delete prior
  decisions. Current decision is derived from applicable events as of the
  Snapshot/run.
- **Repository:** authorize reviewer role, validate evidence and required
  gates, insert event atomically, derive approval state.
- **Tests:** missing reviewer/evidence, invalid target, duplicate event,
  invalid transition, effective date error, update/delete rejection.

The database can store claimed reviewer identity/role but cannot by itself
prove that a person is authorized; the Repository/service authorization
boundary must be defined before implementation.

### 4.11 `registry_evidence` and `registry_evidence_links`

`registry_evidence` stores immutable artifacts or references:

- **PK:** `evidence_record_id UUID`.
- **Fields:** existing Evidence ID (e.g. E001/R001), artifact version,
  source institution/title, URL or local document identifier, locator,
  retrieval time, verification status, hash algorithm/digest, limitations.
- **Unique:** `(evidence_key, artifact_version, digest)`; hash may be NULL
  only when unavailable and status/limitation explains why.
- **Checks:** known status vocabulary; valid hash when present; `ACCESS_BLOCKED`
  is never `VERIFIED`.
- **Mutation/version:** immutable; changed artifact or claim creates a new
  evidence record/version.

`registry_evidence_links` associates evidence with exactly one target:
definition version, mapping concept, policy version, approval event, Snapshot,
or Snapshot Membership. Store nullable typed target columns and require
exactly one complete target shape via a CHECK: definition version ID;
mapping concept ID; policy version ID; approval ID; snapshot ID alone; or
`(snapshot_id, metric_key)`. Add an FK for each shape.

- **PK:** `evidence_link_id UUID`.
- **FK:** evidence record plus exactly one target FK/group.
- **Unique:** target + evidence record + claim/locator key.
- **Checks:** target columns are mutually exclusive; a claim/locator is
  non-empty; approval of a decision has at least one adequate evidence link.
- **Mutation:** append-only; new evidence creates a new link.
- **Repository/tests:** resolve existing E/R IDs without changing them;
  verify digest against retained bytes where applicable. Test missing ID,
  changed hash, unresolved locator, blocked evidence treated as verified,
  and evidence-link mutation.

Evidence hashes prove byte identity only, not authority or semantic fit.
Existing `E012`/`E013` access-block records remain blocked evidence.

## 5. Feature Run and Snapshot connection

### 5.1 Run-to-Snapshot FK

Add a nullable `registry_snapshot_id` FK on `feature_runs` with
`ON DELETE RESTRICT`.

- NULL remains valid for existing and future price-only runs.
- A run that consumes any Fundamental input must have a published Snapshot.
- Repository validation and a DB trigger on new
  `feature_run_fundamental_inputs` rows enforce that a Fundamental run has a
  Snapshot. Existing price path inputs do not require one.
- Do not backfill historical Feature Runs to an invented Snapshot.
- A Snapshot is immutable; its membership resolves exact Metric Definition,
  Mapping, Policy and Normalization Versions.

### 5.2 Pin the metric versions actually used

Snapshot FK alone says which catalogue was available, not which metrics a
particular run used. Add a run-level selection manifest, provisionally
`feature_run_registry_metrics`:

- PK `(feature_run_id, metric_key)`.
- Store `snapshot_id`, `definition_version_id`, selected
  `mapping_version_id`, `normalization_version_id`.
- Add `UNIQUE (feature_runs.id, feature_runs.registry_snapshot_id)` so a
  composite FK `(feature_run_id, snapshot_id)` binds the row to that run's
  pinned Snapshot. FK `(snapshot_id, metric_key)` to Snapshot Membership;
  composite FK `(snapshot_id, metric_key, definition_version_id,
  normalization_version_id)` to the exact membership versions. A non-NULL
  mapping version must also match the Membership's mapping version; enforce
  this with a composite FK or trigger (NULL means no mapping is applicable).
- Unique one selected version tuple per run and metric.
- Append-only once the run starts; rejected/failed runs keep the attempted
  selection and failure reason.

The exact feature formula remains referenced through
`asset_features.feature_definition_id` and its `feature_definitions` version.
For complete replay of failed runs or runs with no output row, add an optional
`feature_run_definition_inputs` manifest that records every intended
Feature Definition Version before computation. This does not replace the
existing successful-output FK.

The existing `feature_run_fundamental_inputs` stores Observation
ID/revision but does not assign a Registry metric role. Add
`feature_run_metric_observation_inputs` with PK
`(feature_run_id, metric_key, observation_id, observation_revision,
input_role)`, FK to `feature_run_registry_metrics` and the immutable
Observation, plus nullable FKs to the exact interpretation and PIT
assessment. A trigger/Repository transaction must verify that the same
Observation ID/revision is present in `feature_run_fundamental_inputs` for
the run; the existing input table need not be re-keyed. Required roles,
interpretation membership, policy version, and PIT assessment must match the
run's pinned Snapshot. Do not infer the metric role from Observation ordering.

### 5.3 Replay and price compatibility

- Fundamental replay requires the exact Snapshot, Metric Definition/Mapping/
  Normalization Versions, policy versions, Feature Definition Version,
  cutoff, code version and Observation IDs/revisions.
- If the Snapshot is absent, unpublished, hash-invalid, or differs from the
  run's selected Memberships, block the run.
- Existing price-only Feature Runs remain Snapshot-NULL and keep their
  current market-bar cutoff/input behavior.
- A mixed price/fundamental run pins one Snapshot for its Fundamental
  inputs; it must not change price inputs or cutoff semantics.
- Current `FeatureRunFundamentalInput` trigger validates cutoff/Observation
  revision/entity mapping but does not validate Registry Snapshot or metric
  approval. Future trigger/Repository rules add these checks without
  weakening the existing ones.

## 6. Observation interpretation, PIT assessment, and derived results

Keep five concepts separate:

1. **Source Observation:** immutable observed value/source metadata and
   payload links.
2. **Metric Interpretation:** decision applying an exact Registry
   Membership/Mapping/Normalization Version to one source Observation.
3. **PIT Assessment:** policy-version-specific determination of
   admissibility; it never edits the Observation.
4. **Feature Run Input:** exact Observation revision and selected
   interpretation/PIT assessment consumed by a run.
5. **Derived Result:** formula output with a complete multi-input manifest;
   never mislabel it as a raw SEC Observation.

### 6.1 Candidate `fundamental_observation_interpretations`

- PK UUID; unique `(observation_id, snapshot_id, metric_key)` for the
  interpretation contract.
- FK to immutable Observation and exact Snapshot Membership (composite
  snapshot/metric/definition/mapping/normalization references).
- Store interpretation status, validation reason, selected concept/unit/
  period/context signature, and optional normalized value only when a
  versioned transform actually changes the source value.
- Source value remains on Observation; store a source-value hash/reference
  rather than silently copying a second canonical source value.
- Append-only. A new Snapshot/normalizer creates a new interpretation; never
  update or delete an old one.
- Repository verifies Observation revision, source concept, unit, period,
  entity/context and Snapshot mapping. Test candidate concept, wrong
  Snapshot, mismatch, retry idempotency and immutability.

Because existing Observations already carry `metric` and
`normalization_version`, treat prior rows as legacy captured interpretations.
Do not backfill or relabel them as Registry-approved.

### 6.2 Candidate `fundamental_observation_pit_assessments`

- PK UUID; FK to Observation and exact approved PIT Policy Version.
- Store assessment state (`USABLE`, `UNAVAILABLE`, `UNVERIFIED`,
  `BLOCKED`), `pit_usable_at` nullable, precision, availability basis,
  evidence links, decision time and policy version.
- Unique `(observation_id, pit_policy_version_id)` for one deterministic
  assessment per policy version; if reassessments under the same policy are
  needed, add an explicit assessment revision/event rather than overwriting.
- Check: `USABLE` requires approved policy/evidence, usable timestamp,
  supported precision and basis; non-usable outcomes have no usable time.
- Append-only. A new PIT policy produces a new assessment; older assessment
  and Observation remain unchanged.
- In the current baseline no assessment is `USABLE`; no new PIT version is
  approved and Observation `pit_usable_at` remains NULL.
- Repository resolves the assessment matching the Run's policy version and
  verifies `pit_usable_at <= data_cutoff_at`. Test NULL, precision, policy
  mismatch, changed policy, and cutoff boundaries.

Whether this table or an immutable assessment-event pair is preferable is
not yet decided. The unique-per-policy form is sufficient only if one
assessment per Observation/policy is deterministic and any correction uses
a new assessment revision.

### 6.3 Derived Metric and Gross Profit

`gross_profit` is currently `CONDITIONAL` and blocked. A09 is unresolved.
Therefore this design does not select direct reported `GrossProfit` or
authorize the derived formula.

For a future approved derived path:

- Registry dependency rows require `revenue` and `cost_of_revenue` in the
  same Snapshot, with both entries independently approved.
- Formula belongs to a versioned `Feature Definition`; the exact definition
  ID/version/hash is linked to the Feature Run output.
- Direct `us-gaap:GrossProfit` facts remain source evidence only unless A09
  approves a separate direct-subtotal definition. They cannot silently
  substitute for the derived metric.
- Inputs must share issuer/entity and reporting basis; have matching
  `DURATION` start/end; compatible unit/currency; and compatible
  filing-vintage and Context/Dimension profiles. Different segment and
  consolidated contexts are never mixed.
- Sign convention is explicitly approved. Candidate arithmetic
  `revenue - cost_of_revenue` is valid only under a cost-sign convention that
  makes it so; no balance-attribute inference, global negation, or
  absolute-value fallback.
- Every consumed input is identified by Observation ID/revision and
  interpretation ID, with role (`REVENUE` or `COST_OF_REVENUE`), Snapshot,
  mapping/normalization versions, formula version and cutoff.
- Missing, ambiguous, or incompatible input produces no value and an
  explicit reason such as `INSUFFICIENT_DATA`, `UNIT_MISMATCH`,
  `PERIOD_MISMATCH`, `ENTITY_MISMATCH`, `CONTEXT_MISMATCH`,
  `PIT_UNAVAILABLE`, or `AMBIGUOUS_CONCEPT`.

If Gross Profit is emitted as a Feature, use `asset_features` for the
immutable output and add a `feature_run_derived_metric_inputs` join:

- PK `(asset_feature_id, input_role)` (or add a stable input ordinal if
  policy permits multiple inputs with the same role).
- FK output to `asset_features`; FK input Observation/revision and selected
  interpretation; each input must also be in the run's input manifest.
- Required roles are exactly Revenue and Cost for the approved formula.
- Add unique input identity where duplicate Observation use is forbidden.
- Append-only; a recomputation inserts a new Feature Run/output/lineage.

If derived outputs must exist outside Feature Runs, define a separate
versioned derived-result table and retain the same input-lineage contract.
Do not place a derived Gross Profit in `fundamental_observations` as though
it were an SEC-reported source fact.

## 7. Approval and Evidence history

### 7.1 Approval events

Approval subjects are explicitly typed: a Policy Version, Mapping Version,
Snapshot Membership, or Snapshot. The target FK must match the subject type;
avoid a free-form `(target_type, target_id)` with no referential integrity.

An event records:

- Reviewer identity and role.
- Decision and rationale.
- Related Evidence links and hashes.
- Policy Version where relevant.
- `decided_at`/approval timestamp, `effective_from` and optional end.
- Rejected alternatives, limitations and reassessment trigger.
- Superseded approval/event reference.

An `APPROVE` event is valid only with authorized reviewer, complete
decision/rationale, required evidence, and applicable version/scope. Database
checks can enforce presence and FK validity; the Repository must enforce
reviewer authorization and evidence adequacy. No row without an approval
event may be treated as approved.

Approval status is the applicable event result, not a mutable boolean.
Runtime eligibility is evaluated separately from approval. For this release
baseline there are no approval events to seed.

### 7.2 Evidence records

Evidence rows preserve existing IDs (`E...`, `R...`) and add an artifact
version when a source changes. Store institution/title, exact URL or local
identifier, locator, retrieval time, hash algorithm/digest, evidence status,
claim supported, and limitations. A new artifact or verification status
creates a new immutable evidence record/version.

Evidence links identify which metric definition, mapping concept, policy,
approval, or Snapshot Membership a reference supports. Access-blocked or
unverified evidence remains so; it cannot be promoted because an approval
record exists. Snapshot hashing includes evidence references and hashes that
the decision relied upon.

## 8. Fail-closed Repository and DB rules

| Failure condition | Required behavior |
|---|---|
| Snapshot absent, unpublished, revoked, or hash mismatch | Reject Registry-dependent run; never resolve a “latest” Snapshot. |
| Metric absent from Snapshot Membership | Return explicit `REGISTRY_METRIC_NOT_FOUND`; no fallback metric or concept. |
| Metric status is not approved or effective runtime state is blocked | Return `REGISTRY_NOT_APPROVED`/`DEPENDENCY_BLOCKED`; no numeric result. |
| Accounting/vintage policy reference missing, unapproved, out of scope, or not effective | Block Membership/use with `POLICY_NOT_APPROVED`. |
| Mapping is candidate, rejected, deprecated, unverified, or wrong taxonomy release/QName | Reject mapping with `MAPPING_UNVERIFIED`/`UNSUPPORTED_CONCEPT`; no similar-name substitute. |
| PIT policy unapproved, assessment absent, or PIT time NULL | Block historical use with `PIT_UNAVAILABLE`; keep source observation. |
| Feature Run input revision differs from stored Observation revision | Reject input manifest; do not substitute current revision. |
| Entity-to-Asset mapping is absent, overlapping, or invalid at cutoff | Reject with `ENTITY_MISMATCH`; no ticker-only inference. |
| Required dependency missing/inactive or graph cyclic | Reject Snapshot publication or calculation with `DEPENDENCY_BLOCKED`. |
| Unit/currency incompatible | No conversion or value; `UNIT_MISMATCH`. |
| Period type/date/context/dimensions incompatible | No aggregation/selection; `PERIOD_MISMATCH` or `CONTEXT_MISMATCH`. |
| Gross Profit input missing, duplicated, conflicting or mismatched | No result; explicit insufficiency/ambiguity reason. |
| Evidence ID/hash/reference missing or changed | Reject approval/publication; preserve prior Snapshot. |
| Definition/mapping/policy/normalizer/feature version inconsistent with Snapshot | Reject as `VERSION_MISMATCH`; do not reinterpret using latest. |

Database constraints/FKs protect identity and referential integrity;
Repository validation handles semantic and release-wide rules; triggers
enforce immutability and critical cross-row invariants. None may produce
zero, fill missing values, or choose an arbitrary candidate.

## 9. Migration plan (design only)

No migration is created or executed. If later approved, use a new migration
after existing 0001–0006; do not edit prior migration files.

### 9.1 Creation order

1. Create stable Registry and metric identity tables.
2. Create Metric Definition Version, Policy Version and Normalization
   Version tables.
3. Create Taxonomy Mapping Version and concept-candidate tables.
4. Create Registry Snapshot header and Snapshot Membership.
5. Create Snapshot policy-reference and dependency tables.
6. Create Evidence artifacts and Approval events, then evidence links (to
   avoid cyclic FK creation, add deferred/late FKs after target tables).
7. Create Observation interpretation/PIT assessment tables only after the
   product resolves those design gaps.
8. Add nullable `feature_runs.registry_snapshot_id` FK with
   `ON DELETE RESTRICT`; create run-to-metric-version and optional
   run-to-definition manifests.
9. Create derived-input lineage and add/extend future input triggers.
10. Add indexes, immutability triggers, publication validation, and
    Repository APIs in a controlled subsequent implementation.

### 9.2 Existing data and compatibility

- Existing `feature_runs.registry_snapshot_id` is NULL after adding the
  nullable column. Do not assign an invented Snapshot.
- Existing price Feature Runs continue with NULL Snapshot and current
  `feature_definitions`/price-input behavior.
- Existing Feature Runs with Fundamental input rows, if present, remain
  legacy and unpinned; do not label them Registry-approved or PIT-approved.
- Existing `asset_features` keep their `feature_definition_id`; no synthetic
  Registry membership is inferred from it.
- Existing Observations and payloads are not updated, backfilled,
  reinterpreted, or assigned approval records. Their recorded metric and
  normalization version remain historical attributes only.
- Do not seed 19 approved memberships. Any future seed/catalog entries must
  be clearly draft/blocked and require human approval before use; this
  design itself creates no seed rows.
- Backfill is not required for safety. If a later report needs legacy
  visibility, use a read-only view showing `LEGACY_UNPINNED`/`BLOCKED`, not a
  fabricated approval or Snapshot.

### 9.3 Price Feature preservation

The Feature Run FK is nullable so price-only runs remain compatible.
Fundamental input insertion requires a non-null valid Snapshot only for new
Registry-aware runs. Do not change price-bar cutoff logic, price input
manifests, or existing `feature_definitions` references. Run focused price
feature regression tests and an existing-run compatibility test before
shipping any migration.

### 9.4 Downgrade and data retention

Published Registry, approval, evidence, interpretation, assessment and
lineage data are audit history. A downgrade must not cascade-delete it.
Prefer a forward-only migration or a downgrade that refuses when immutable
Registry records or run references exist. Any test-database rollback must
operate only on explicitly disposable test data and must not weaken the
production retention policy.

## 10. Future test design (not executed)

1. **Snapshot creation/idempotency:** same canonical content returns the
   existing snapshot; changed content requires a new version; duplicate
   label/hash fails safely.
2. **Snapshot hash:** order-independent canonical serialization; changes to
   membership, policy, approval, dependency, evidence hash, scope or status
   change the digest; UUID/insertion order does not.
3. **Metric Definition Version immutability:** updates/deletes rejected;
   changed meaning creates a new version.
4. **Approval immutability:** missing reviewer/evidence rejected; append
   event retained; invalid target/transition and UPDATE/DELETE rejected.
5. **Evidence hash:** digest matches retained bytes; changed bytes require
   new artifact version; `ACCESS_BLOCKED` cannot satisfy a verified
   evidence gate.
6. **Snapshot Membership:** absent metric, wrong definition/mapping/normalizer
   version, and duplicate metric membership rejected.
7. **Feature Run Snapshot FK:** new Fundamental input with NULL, unpublished,
   revoked or mismatched Snapshot fails; price-only run with NULL remains
   valid.
8. **Run version pinning:** exact Metric Definition/Mapping/Policy versions
   are recoverable from the run manifest and Snapshot Membership.
9. **Unapproved Metric:** `REVIEW_REQUIRED`, `CONDITIONAL`, `REJECTED`,
   `DEPRECATED`, or effectively `BLOCKED` metric produces no value.
10. **Unapproved PIT:** missing policy, NULL assessment time, unsupported
    precision or time after cutoff blocks historical run.
11. **Observation revision:** mismatched revision, wrong input membership,
    changed Observation or unavailable interpretation is rejected.
12. **Entity mapping:** missing, conflicting, overlapping or out-of-validity
    Entity/Asset mapping fails at the cutoff.
13. **Dependency:** missing/inactive/cross-Snapshot/cyclic dependency fails
    publication or calculation.
14. **Gross Profit:** missing Revenue/Cost, unequal dates, Entity mismatch,
    context/dimension mismatch, incompatible unit/currency/sign, different
    unapproved vintage, or formula-version mismatch yields no output.
15. **Derived lineage:** output links both source Observation IDs/revisions,
    roles, interpretations, Snapshot and formula version; recomputation
    creates a new Run/output.
16. **Price Feature regression:** existing price-only runs and cutoff/input
    behavior pass unchanged with NULL Registry Snapshot.
17. **Existing Feature Run compatibility:** legacy rows remain readable with
    NULL Snapshot and are not given fabricated approvals/backfills.
18. **Migration/trigger tests:** run only in a dedicated isolated test
    database after implementation authorization; never against production.

## 11. Unresolved design decisions

- Whether the proposed separate `metric_registries` and composite-key
  `registry_metrics` catalogs should instead be collapsed into one table.
- Exact immutable definition/mapping/policy version serialization and
  content-hash format.
- Whether a Snapshot can include draft/blocked entries or only approved
  memberships; either way, no unapproved entry may execute.
- Whether approval events target Mapping Versions and Snapshot Memberships
  independently, and how reviewer authorization is supplied.
- Whether policy version records require a separate stable policy catalog
  and whether effective intervals are dates or precise instants.
- Whether one Feature Run may pin exactly one Snapshot; this design assumes
  one and proposes a bridge only if multi-Snapshot runs are required.
- Whether `feature_run_definition_inputs` is needed for failed/empty Runs;
  existing `asset_features` only proves definitions that produced outputs.
- Whether to create Observation interpretation and PIT assessment tables in
  v1, given the current Observation row already includes one metric and
  normalization version.
- Where to persist derived Metric outputs if not represented as
  `asset_features`; the design prefers Feature Run outputs and explicit
  input lineage.
- Exact DB treatment of approval revocation, snapshot withdrawal, and
  reassessment without mutating historical approval state.
- All accounting, mapping, and PIT decisions remain unresolved; schema
  presence does not approve any of them.

## 12. Change and safety record

- Created this schema design document only.
- No metric was approved or activated; no Registry Snapshot or approval row
  was created.
- No PIT policy was approved and no `pit_usable_at` value was changed.
- No Python, SQLAlchemy model, migration, test, database, Observation, or
  Feature Run was changed.
- No SEC endpoint, external network, issuer data, or brokerage service was
  accessed.
- No commit or push was performed.
