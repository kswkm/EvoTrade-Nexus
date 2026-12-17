# SEC Fundamental Metric Registry v1 Implementation Freeze

Status: design decisions for a future implementation. This document changes
no code, model, migration, database row, metric status, or policy approval.

## 1. Scope and preserved baseline

Reviewed:

- [Metric Mapping Design](./SEC_FUNDAMENTAL_METRIC_MAPPING_DESIGN.md)
- [Policy Approval Matrix](./SEC_FUNDAMENTAL_POLICY_APPROVAL_MATRIX.md)
- [Policy Review Workflow](./SEC_FUNDAMENTAL_POLICY_REVIEW_WORKFLOW.md)
- [Evidence Register](./SEC_FUNDAMENTAL_EVIDENCE_REGISTER.md)
- [Human Approval Package](./SEC_FUNDAMENTAL_HUMAN_APPROVAL_PACKAGE.md)
- [Registry v1 Architecture Design](./SEC_FUNDAMENTAL_REGISTRY_V1_DESIGN.md)
- [Registry v1 Detailed Schema Design](./SEC_FUNDAMENTAL_REGISTRY_V1_SCHEMA_DESIGN.md)
- Current SQLAlchemy models, Fundamental and Feature repositories, Feature
  calculation/persistence path, and Alembic migrations 0001–0006.

The design baseline remains exactly:

- 19 metrics: 7 `REVIEW_REQUIRED`, 12 `CONDITIONAL`, 0 `APPROVED`.
- Every metric is `BLOCKED`; no Registry Snapshot is active.
- No accounting or PIT policy is approved.
- `APPROVED_PIT_POLICY_VERSIONS` remains empty.
- `pit_usable_at` remains NULL.

No evidence or recommendation below constitutes a human policy decision.
Registry activation and approval writes are unavailable until the authority
gate in section 4.B is implemented and approved.

## 2. Verified implementation facts and consistency findings

- `feature_runs` currently has no Registry Snapshot reference. It stores a
  cutoff, code/calendar versions, run status and times.
- `asset_features` stores the exact `feature_definition_id` used for each
  output. The current price pipeline writes one output row per requested
  feature, including unavailable/error outcomes, and persists the input bar
  revisions separately.
- `feature_run_fundamental_inputs` stores Observation ID/revision. Its
  current trigger validates Observation revision, cutoff/PIT fields and
  Entity/Asset mapping. It does not validate Registry versions or approvals.
- Fundamental Observations and Feature Runs, outputs, and input manifests
  have append-only protections in migrations 0003/0004. Fundamental
  Observation revisions identify changes to source records; the logical-fact
  lineage is not a general calculation-input graph.
- The Observation currently contains `metric`, `normalization_version`,
  source values, and PIT timestamp fields. It is not a Registry versioned
  interpretation table.
- The Fundamental Repository's approved PIT version set is empty and rejects
  non-null `pit_usable_at` without an explicitly approved version.
- No Fundamental Feature calculation pipeline was found. Price Feature
  behavior must continue to work with a NULL Registry Snapshot.
- No user authentication or RBAC boundary was found in the application.
  `/api/v1/strategy/approve` evaluates strategy data; it does not authenticate
  an approver. `requirements.txt` contains no RFC 8785/JCS implementation.
- Existing migration history ends at 0006. This design does not inspect a
  live database.

### Cross-document adjustments fixed by this freeze

1. Use a Snapshot lifecycle event log instead of a mutable `ACTIVE` flag on
   an immutable Snapshot header.
2. Keep Snapshot lifecycle events outside the content hash. Membership and
   policy approval evidence are in the manifest, but activation/revocation
   events occur after hashing and cannot hash themselves.
3. Keep authorization evidence separate from reviewer identity/role claims.
   The current application cannot verify those claims.
4. Include policy-specific PIT assessment rows, but do not add a reusable
   Observation-interpretation/value table in v1. Exact interpretation is
   pinned by a Feature Run's Snapshot and input manifest.
5. A Feature Run may pin exactly one Snapshot. A multi-Snapshot run is not
   supported in v1.
6. Preserve current `feature_run_fundamental_inputs` as the Observation
   revision manifest. Add a Registry metric/input bridge for metric role,
   Snapshot membership and PIT assessment, with a deferred consistency check
   against the existing manifest.
7. Refine the previous hash proposal: include the release label in the
   manifest digest, exclude generated IDs and lifecycle events, and require
   a new applicable approval basis for a different release label. This
   removes ambiguity about duplicate content and avoids nondeterminism from
   database-generated membership/approval IDs.

## 3. Five decisions

### A. Snapshot hash serialization: RFC 8785 JCS

**Candidates and trade-offs**

| Candidate | Advantages | Risks / compatibility |
|---|---|---|
| RFC 8785 JSON Canonicalization Scheme (JCS) | Published cross-language rules; deterministic object-key ordering and string escaping; implementable in Python through a conforming library; test vectors enable interoperability. | JCS numbers follow ECMAScript/IEEE-754 serialization and do not directly preserve arbitrary-precision `Decimal`; timestamps and set ordering still need a schema profile. No JCS package is currently declared in this repository. |
| Project-defined canonical JSON | Can encode Python `Decimal`, nulls and timestamps exactly as desired. | The project would own key ordering, Unicode, escaping, numbers, arrays and long-term compatibility; easy to diverge across implementations. |
| Deterministic CBOR or another binary format | Can be compact and deterministic when a fully specified profile is used. | Adds a less familiar representation and its own decimal/time/tag profile; no current project support. |

**v1 decision:** use RFC 8785 JCS over a versioned, typed JSON manifest and
SHA-256. Do not write an ad-hoc JCS implementation. Before implementation,
select and pin a conforming Python library, run the RFC test vectors, and
record the library/version in the build lock. If no conforming dependency is
approved, hashing and publication fail closed; there is no fallback
serializer.

**Canonical profile `sec-fundamental-registry-manifest/v1`:**

1. Construct every schema-defined field in a fixed manifest model.
   Represent every optional field explicitly as JSON `null`; do not omit
   nullable fields or use implicit defaults.
2. Let JCS perform JSON object property ordering and escaping. Strings must be
   valid Unicode scalar sequences. Reject unpaired surrogates. Do not perform
   NFC/NFD normalization, trimming, or case folding during hashing.
3. Prohibit binary floating-point values. Encode `Decimal` fields as strings
   using the profile's canonical base-10 form: no exponent or leading plus,
   no unnecessary leading/trailing zeros, and negative zero as `"0"`. If
   scale itself is meaningful, include it as a separate integer field.
   Encode integers outside the exact IEEE-754 safe range as decimal strings.
4. Encode dates as `YYYY-MM-DD`. Encode offset-aware instants in UTC as
   `YYYY-MM-DDTHH:mm:ss.ffffffZ`; never infer an instant from a date. Keep
   source timestamp precision as a separate manifest field.
5. Sort collections that semantically represent sets before JCS:
   memberships by metric key; policy refs by policy ID/version; concepts by
   taxonomy/release/QName/applicability; dependencies by consumer/input
   role/dependency key; evidence and approvals by stable evidence/decision
   digest. Preserve order only where the schema defines meaningful order,
   and include an explicit ordinal in that case.
6. Include the canonicalization profile and manifest schema version, registry
   key, `snapshot_version`, exact metric definition/mapping/normalization/
   policy versions, member states and scope, dependency edges, approval
   decision digests, and linked evidence identifiers/statuses/hashes.
7. Exclude database-generated UUIDs, insertion order, database `created_at`,
   and lifecycle events. Lifecycle state is not content. The release label
   is included but is not a substitute for the digest. Approval-event
   digests bind to stable target descriptors (Registry key, Snapshot
   version and metric/policy version), never generated row IDs. An identical
   version+manifest hash is idempotent; a different release label is a new
   release and requires its own applicable approval evidence.
8. Hash the exact UTF-8 JCS output bytes with SHA-256; store profile ID,
   algorithm and lowercase digest. A changed policy approval, evidence
   digest, applicability or manifest field creates a different content hash.

**Compatibility and implementation cautions:** JCS provides deterministic
keys/strings, but it does not define business array order, decimal semantics,
timestamp semantics or which fields belong in the manifest. Those are fixed
above. Snapshot activation/revocation is intentionally excluded from the
digest to avoid a self-reference and because it does not change the pinned
metric content.

**Remaining risk:** the Python library and its exact version must be chosen
and tested before code is written. Cross-language reproduction also requires
the same profile and the RFC vectors.

### B. Approver identity and authorization: verified authority or deny

**Current state:** the inspected application has no authenticated principal,
user identity provider, permission service or reviewer-role authorization
boundary. Existing strategy approval is a calculation endpoint, not an
identity/authorization system.

**v1 decision:** approval data may be modeled, but `APPROVE`, `REJECT`,
`REVOKE_APPROVAL`, Snapshot activation, reactivation and revocation must fail
closed until an organization-approved `ApprovalAuthority` adapter can
authenticate the actor and authorize the exact action and target. No default
user, role, or identity provider is assumed. The actual identity provider,
role taxonomy and reviewer separation-of-duties matrix remain
implementation prerequisites.

Keep these concepts distinct:

| Concept | v1 representation / rule |
|---|---|
| Reviewer identity | Authenticated issuer plus stable subject identifier; display name is optional audit metadata, not identity proof. |
| Reviewer role | Role resolved from the trusted authority for this action at decision time; a request-supplied role string is not trusted. |
| Approval permission | A verified authorization decision covering action, target type, exact version, scope and time. No authorization decision means deny. |
| Approval basis | Rationale and immutable links to supporting evidence/approval artifacts. The rationale is not itself proof of authority. |
| Approval time | Authority-verified `decided_at`, plus separate server `recorded_at`; neither is fabricated or backfilled. |
| Approval target | Exact Policy Version, Mapping Version, or Snapshot Membership; never a floating “current” target. Snapshot lifecycle actions use the separate lifecycle event log. |

Store authority issuer/subject, resolved role, authorization-decision
reference, decision time, rationale, target version, evidence links and a
digest of any signed decision artifact. Never store bearer tokens, credentials
or secrets. Append-only approval events are evidence of a recorded decision,
not proof that an unauthorized claim was valid. `APPROVED` and runtime
eligibility remain separate.

Until authority and role mapping are configured and independently reviewed,
the Repository returns an explicit `APPROVAL_AUTHORITY_UNAVAILABLE` /
`APPROVAL_NOT_AUTHORIZED` error and creates no approval or lifecycle event.
No metric or policy can become executable through a manual database flag.

**Remaining risk:** organizational approval roles and whether accounting,
taxonomy and PIT decisions require separate reviewers are not established in
the repository. This freeze does not invent them.

### C. Snapshot lifecycle: append-only events

**v1 lifecycle states:** `DRAFT`, `ACTIVE`, `SUPERSEDED`, `REVOKED`.

- `DRAFT` is an unpublished working manifest. Draft membership may be
  edited; it cannot be referenced by a Feature Run.
- First authorized `ACTIVATE` publishes and activates a fully validated
  Snapshot. In v1, activation requires at least one executable metric and all
  required policy, evidence, approval and hash gates. The current baseline
  therefore has no `ACTIVE` Snapshot.
- Activating a replacement appends `SUPERSEDE` for the previous active
  Snapshot and `ACTIVATE` for the replacement in one transaction. At most
  one Snapshot per Registry may be active.
- `SUPERSEDED` Snapshots cannot serve new production Feature Runs. A
  superseded Snapshot may be reactivated only by a new authorized
  `REACTIVATE` event after the full gates are rechecked and no revocation
  exists. This does not edit or delete prior lifecycle events.
- `REVOKED` is terminal. A revoked Snapshot cannot be reactivated or used
  for recomputation. To correct it, create and review a replacement Snapshot
  with new approval/evidence decision digests; preserve the revoked history.

Persist events in append-only `registry_snapshot_lifecycle_events` with
event ID, Snapshot ID, event type, old/new or replacement Snapshot reference,
reason, verified actor/role, authorization-decision reference, event time,
and optional evidence digest. Do not store a mutable lifecycle status on the
Snapshot header. Derive current lifecycle from events; no event means
`DRAFT`. Serialize transitions by locking the Registry row in a transaction;
the Repository/DB transition guard must atomically validate and append the
old-Snapshot `SUPERSEDE` and new-Snapshot `ACTIVATE` events.

**Run and result behavior**

- `ACTIVE`: new production Fundamental runs may start, subject to
  metric-specific approval and PIT checks.
- `SUPERSEDED`: no new production run. A strictly exact replay of an
  existing run may be recorded as a new replay run, referencing the original
  run and preserving its Snapshot, cutoff, code/calendar/feature-definition
  versions and identical input IDs/revisions. Replay results are not eligible
  for production/backtest consumption.
- `REVOKED`: no new production or replay computation. Previously stored
  Feature Runs/results remain immutable and readable as historical records,
  visibly associated with the revoked Snapshot; never rewrite or delete them.
- `REVOKED` reason, actor, authorization and timestamp are append-only.
  A correction is a new release, not mutation of the old event.

The replay distinction requires a nullable `feature_runs.replay_of_run_id`
FK. NULL denotes a normal run (legacy rows remain NULL); a non-NULL value
marks a replay. Repository validation must prove identical Snapshot, cutoff,
code/calendar/feature versions and exact input revisions and prevent replay
outputs from entering production consumers.

**Remaining risk:** the identity authority and separation-of-duties rules
also gate lifecycle operations. The exact user-facing indication for
historical results from revoked Snapshots belongs to the consuming UI/API.

### D. Observation interpretation and PIT scope

**v1 decision:** add one separate PIT assessment table; do not add a reusable
`fundamental_observation_interpretations` table yet. Store derived metric
results as Feature outputs and add input lineage; do not store derived
metrics as raw SEC Observations.

| Responsibility | v1 storage / decision |
|---|---|
| Original Fundamental Observation | Reuse immutable `fundamental_observations` and payload/lineage tables. Preserve source bytes, values, accession, source concept and current legacy metadata. Do not rewrite `metric`, `normalization_version` or timestamps to simulate Registry approval. |
| Registry metric interpretation | No separate reusable normalized-value table in v1. The immutable Snapshot Membership supplies the exact definition, mapping and normalizer; the per-run input link records the metric key and selected source Observation. The transformation is performed under the pinned run and retained in output/lineage. |
| PIT Eligibility Evaluation | Add append-only `fundamental_observation_pit_assessments`, keyed by Observation, PIT Policy Version and assessment revision. Store outcome, `pit_usable_at` (nullable), precision, availability basis, evidence references, reason, assessed/recorded timestamps and content digest. |
| Feature Run input Observation | Reuse `feature_run_fundamental_inputs` for exact Observation ID/revision. Add `feature_run_registry_metrics` to pin each used metric to the Run's single Snapshot Membership, and `feature_run_metric_observation_inputs` to link that metric selection to the existing input row, input role and exact PIT assessment where required. |
| Derived Metric result | Reuse `asset_features` for the versioned feature result. Add `feature_run_derived_metric_inputs` linking each output to its exact metric-observation input rows; no separate derived Observation/result table in v1. |

PIT assessment rules:

- Each assessment is immutable. New evidence or a reassessment, even under
  the same Policy Version, creates a new assessment revision; a Run pins the
  exact assessment ID rather than resolving “latest” during replay.
- `ELIGIBLE` requires an approved PIT Policy Version, authorized decision,
  adequate evidence, valid precision/basis and a non-null PIT timestamp.
  `UNAVAILABLE`, `UNVERIFIED` and `BLOCKED` cannot supply a historical input.
- Historical eligibility requires `pit_usable_at <= data_cutoff_at`, with
  precision adequate for that cutoff. A date-only or unknown timestamp cannot
  satisfy an intraday comparison.
- For observed-as-collected inputs, retain the existing `available_at <=
  cutoff` behavior; a historical PIT assessment is not inferred from
  `available_at`.
- The existing Observation `pit_usable_at` column remains untouched and NULL
  under the current baseline. For future Registry-aware historical inputs,
  the assessment row is authoritative; the Feature input trigger must be
  updated to validate it. Preserve legacy behavior for legacy/unpinned rows.
- The current in-memory approved-policy set remains empty until a human
  approves a policy. Do not populate it as a substitute for the versioned
  authorization/evidence gate.

No reusable interpretation table avoids storing the same source value again
for every Snapshot. The per-run membership/input links are sufficient for
the current Feature-run scope. Add a separate interpretation table only if a
future approved workflow needs a reusable normalized Fundamental dataset
outside Feature Runs; it must store its own exact versions and append-only
lineage.

**Gross Profit:** preserve the existing architecture decision that the
derived `gross_profit` depends on approved `revenue` and `cost_of_revenue` in
the same Snapshot. Require identical entity, duration, compatible
unit/currency, context/dimensions, filing vintage and PIT eligibility. Store
the formula through `feature_definitions` and connect output to both
input-manifest rows. Direct `us-gaap:GrossProfit` is not a fallback for the
derived metric. A09 remains unresolved; therefore both paths remain blocked.

**Remaining risk:** the existing trigger reads PIT fields from the
Observation. A future migration must revise this trigger carefully so
Registry-aware runs use the assessment row without weakening revision,
entity/Asset, cutoff or append-only checks for legacy and price-only paths.

### E. Feature Run cardinality: exactly one Snapshot

| Option | Benefits | Costs / compatibility |
|---|---|---|
| One Snapshot per Run | Simple FK and transaction invariants; every Fundamental metric in a Run shares one version set; simple replay and approval checks; price-only runs remain NULL. | A Run cannot combine metrics from independently released Registries/Snapshots. |
| Multiple Snapshots per Run | More flexible for future composite products or independent Registry releases. | Requires a run-to-Snapshot bridge, cross-snapshot metric collision rules, more complex replay, approval validation and output lineage. |

**v1 decision:** exactly one nullable `registry_snapshot_id` on
`feature_runs`. Any Run with Fundamental inputs must pin one active Snapshot;
all metric selections and PIT Policy references must resolve through it.
Price-only runs keep NULL and their current price input/cutoff behavior.
Mixed price/Fundamental Runs use one Snapshot for all Fundamental inputs;
price feature definitions remain independently pinned by
`asset_features.feature_definition_id`.

Do not silently choose “latest” or mix Snapshot versions within a Run. A
future multi-Snapshot design requires a new run-to-Snapshot association table
and an explicit, reviewed cross-Registry consistency contract; it is not an
in-place widening of v1.

## 4. Frozen v1 schema and version relationships

### New tables

1. `metric_registries` — stable Registry identity.
2. `registry_metrics` — stable metric keys; composite key within Registry.
3. `metric_definition_versions` — immutable meaning, unit/period/sign and
   scope contract; reported/derived origin.
4. `taxonomy_mapping_versions` and `taxonomy_mapping_concepts` — exact
   taxonomy release/QName candidates and dispositions.
5. `policy_versions` — immutable versions for existing A01–A11/P01–P13
   policy IDs; decision content is separate from approval events.
6. `normalization_versions` — immutable code/artifact/configuration identity.
7. `registry_snapshots` — release manifest header, version label and content
   hash; no mutable active-state column.
8. `registry_snapshot_memberships` — one metric key per Snapshot, pinning
   its exact definition, applicable mapping/normalizer and frozen review
   state.
9. `registry_snapshot_policy_refs` — exact Policy Version per applicable
   metric and Snapshot.
10. `registry_snapshot_dependencies` — same-Snapshot metric input edges.
11. `registry_approvals` — append-only authorization-backed decisions for
    exact Policy, Mapping or Membership targets. No Snapshot lifecycle
    decisions in this table.
12. `registry_evidence` and `registry_evidence_links` — immutable evidence
    identifiers/artifact hashes and typed target links.
13. `registry_snapshot_lifecycle_events` — append-only activate/supersede/
    revoke/reactivate history.
14. `fundamental_observation_pit_assessments` — append-only
    policy-version-specific eligibility decisions/revisions.
15. `feature_run_registry_metrics` — per-Run metric selection to Membership
    in the Run's sole Snapshot.
16. `feature_run_metric_observation_inputs` — metric/role/PIT-assessment
    link to an existing `feature_run_fundamental_inputs` row.
17. `feature_run_derived_metric_inputs` — lineage from an `asset_features`
    result to input-manifest rows.

### Existing structures reused or altered

- Reuse `feature_definitions` and `asset_features`; no
  `feature_run_definition_inputs` table is needed for v1 because the current
  pipeline persists a definition-linked output row for each requested
  feature, including unavailable/error outcomes. A Fundamental implementation
  must preserve that behavior.
- Reuse `fundamental_observations`, payload objects/manifests, source
  revisions and entity/Asset mappings. No normalized Observation copy is
  created.
- Add nullable `feature_runs.registry_snapshot_id` with `ON DELETE RESTRICT`
  and nullable `feature_runs.replay_of_run_id` self-FK.
- Add unique `(feature_runs.id, feature_runs.registry_snapshot_id)` if
  required by composite run/Snapshot FKs.
- Keep the existing Observation ID/revision primary key and append-only
  behavior of `feature_run_fundamental_inputs`. Add deferred validation for
  Registry-aware rows requiring a corresponding metric-input bridge; legacy
  rows remain unpinned and unmodified.
- No `metric_registry_versions` duplicate header table, no separate
  `fundamental_observation_interpretations`, no independent derived-result
  table, and no multi-Snapshot bridge in v1.

`review_state` on a Snapshot Membership is an immutable release-time
projection, not the authority source. The Repository must verify it against
the exact included approval events and gates at publication. Runtime
eligibility is derived separately; `BLOCKED` is never an approval decision.

### Snapshot and version pinning

`registry_snapshots.snapshot_version` is the Registry release label. The
Snapshot row is the immutable manifest. A Membership pins one exact Metric
Definition Version, at most one Taxonomy Mapping Version when applicable,
one Normalization Version when applicable, and exact policy references.
Dependencies point to Memberships within that Snapshot. Versions can be
reused by later Snapshots but never edited.

A Feature Run pins one Snapshot ID. `feature_run_registry_metrics` stores
`(feature_run_id, metric_key, snapshot_id)` and has composite FKs to the Run
and Membership. It does not copy definition/mapping/policy values: those are
resolved through the immutable Membership and its exact child references.
Each Fundamental input link refers to a metric selection and existing
Observation ID/revision; a historical link also identifies its exact PIT
assessment. No replay path may join to “latest”.

`asset_features.feature_definition_id` pins the Feature Definition Version
for each output. A replay Run records its original Run and must match its
cutoff, code/calendar versions, Snapshot, Feature Definition IDs and exact
input revisions. Old Run/results remain immutable; replay creates new rows.

## 5. Approval, activation and revocation rules

1. A versioned policy/definition/mapping is a candidate until an
   authorization-backed approval event targets that exact immutable version
   or Membership.
2. `CONDITIONAL`, `REVIEW_REQUIRED`, `REJECTED`, missing/invalid evidence,
   unapproved policy/mapping, absent PIT assessment, incompatible context,
   and any failed dependency are non-executable.
3. `APPROVED` means only that the specified subject/scope/version received a
   verified decision. It does not bypass mapping, dependency, data-quality,
   entity, cutoff or PIT gates.
4. Snapshot activation checks the complete manifest and requires at least
   one executable Membership. Metric-by-metric partial activation is
   allowed; shared A/P policy approval and PIT eligibility remain common
   gates where applicable.
5. Approval events and lifecycle events are append-only. Corrections append
   a new event; no status field is updated in place.
6. Revoke a Snapshot by appending an authorized event with reason, actor,
   authorization reference and timestamp. Existing Feature Runs/outputs are
   retained. New production/replay computation using that Snapshot is
   blocked.
7. A revoked Snapshot is terminal. Replacement requires a new reviewed
   Snapshot and new approval/evidence decision digests. A superseded but
   non-revoked Snapshot may be reactivated only after full gate revalidation
   and a new authorized event.
8. If no trusted ApprovalAuthority is configured, every approval or
   lifecycle write is denied. Database storage of an identity/role claim
   alone is insufficient.

## 6. Migration and Repository implementation order

No migration is created or executed here. Implementation is a later,
separately authorized task; never edit migrations 0001–0006.

### Migration order

1. Create stable Registry/metric identity tables.
2. Create Metric Definition, Policy and Normalization Version tables.
3. Create Taxonomy Mapping Version/concept tables and Evidence artifact
   table.
4. Create Snapshot header, Membership, policy-reference and dependency
   tables.
5. Create typed Approval and Evidence link tables, followed by any late FKs.
   Do not add a lifecycle target to `registry_approvals`.
6. Create Snapshot lifecycle event table and its transition guard.
7. Create PIT assessment table and observation/policy/evidence FKs.
8. Add nullable Snapshot and replay references to `feature_runs`; create
   per-Run metric-selection table.
9. Create the metric-to-Observation input bridge and derived-output lineage
   table; add deferred constraints/triggers to verify it matches existing
   Fundamental inputs.
10. Replace/extend the Fundamental input trigger so Registry-aware
    historical inputs validate the selected PIT assessment, while legacy
    unpinned behavior, source revision checks, Entity/Asset mapping, cutoff
    rules and immutability remain intact.
11. Add indexes, append-only triggers and publication validation. Do not
    backfill historic Runs/Observations with invented Snapshot,
    interpretation, approval or PIT records.

Create referenced parent tables before child tables. There is no required
FK cycle: lifecycle events reference Snapshots; approvals reference exact
policy/mapping/membership targets; evidence links follow both; run selection
references Snapshot Membership; PIT assessments reference Observation and
Policy Version; input lineage references run outputs and inputs. Use
`ON DELETE RESTRICT` for published and historical records.

Existing Feature Runs retain NULL `registry_snapshot_id` and
`replay_of_run_id`. Price-only Runs remain valid and continue their current
cutoff/input rules. Existing Fundamental inputs remain legacy/unpinned; no
backfill or approval is inferred. Downgrade must refuse to cascade-delete
published/audit records or Runs referencing them.

### Repository responsibilities

- `RegistryRepository`: create/edit drafts, build the canonical manifest,
  validate all references, hash and publish; resolve exact Snapshot/member
  versions only.
- `ApprovalAuthority` adapter: authenticate principal, authorize action and
  exact scope, provide verified decision time/reference. No configured
  adapter means deny.
- `ApprovalRepository`: append authorized decisions and evidence links;
  derive status from exact events; never mutate prior approval.
- `SnapshotLifecycleRepository`: serialize transitions under a Registry
  lock, enforce one ACTIVE Snapshot, append paired lifecycle events, and
  block invalid transitions/reactivation after revocation.
- `PITAssessmentRepository`: append assessment revisions, validate policy
  approval/evidence/precision, and return a pinned assessment; never update
  the Observation.
- `FeatureRunRepository`: require one ACTIVE Snapshot for production
  Fundamental Runs; pin metric selections and Observation revisions; verify
  PIT cutoff; enforce replay equivalence and exclude replay outputs from
  production consumers. Price-only paths keep Snapshot NULL.
- DB constraints/triggers: protect FKs, uniqueness, append-only history,
  source revision identity and cross-row run/Snapshot/assessment invariants.
  Repository checks handle taxonomy semantics, approval authority, evidence
  adequacy and release-wide graph validation. Neither may substitute zero,
  fallback mappings or “latest”.

## 7. Required future tests (not executed)

### Hash and version integrity

- RFC 8785 published test vectors pass using the pinned Python implementation.
- Key order and set insertion order do not change bytes/hash; meaningful
  array order does.
- Unicode, invalid surrogate, explicit null, Decimal normalization,
  safe/unsafe integer, forbidden float and UTC timestamp cases match this
  profile.
- Hash changes for each semantic version, scope, policy, evidence digest,
  approval decision or dependency change; generated IDs and insertion order
  do not change it.
- Identical manifest/hash is idempotent; conflicting version label/hash is
  an explicit error. Published Snapshot rows and linked versions cannot be
  updated/deleted.

### Approval and lifecycle

- Missing authority, forged actor/role, unauthorized scope, absent evidence,
  or untrusted approval time cannot create an approval/activation event.
- Approval target must be an exact Policy/Mapping/Membership version;
  approval/lifecycle event history is append-only.
- DRAFT cannot run; activation requires the full gates and at least one
  executable Membership; only one ACTIVE Snapshot per Registry, including
  concurrent activation attempts.
- Replacement atomically supersedes old and activates new.
- REVOKED is terminal; superseded reactivation requires full revalidation
  and authorized event. Reasons, actors, evidence and timestamps are
  preserved.
- ACTIVE allows production; SUPERSEDED allows only exact linked replay;
  REVOKED permits no new computation. Existing results remain readable and
  unchanged. Replay outputs cannot feed production consumers.

### Observation, PIT and Feature compatibility

- PIT assessment is immutable; reassessment under one policy appends a new
  revision; a Run always references the exact assessment.
- Unapproved PIT policy, missing/non-eligible assessment, date-only
  precision for intraday cutoff, or `pit_usable_at > cutoff` blocks
  historical input. The Observation row stays unchanged and its
  `pit_usable_at` remains NULL in the current baseline.
- Observed-as-collected inputs use `available_at`; they cannot masquerade as
  historical public availability.
- Registry-aware Fundamental input without a matching Run metric selection,
  Snapshot Membership, Observation revision, PIT assessment where required,
  or Entity/Asset mapping fails at commit.
- No input is reinterpreted with a newer Snapshot during replay. Ambiguous
  concept, unit, period, context, vintage or dimension yields no value.
- Gross Profit requires approved Revenue and Cost inputs from one Snapshot
  with compatible entity, duration, unit/currency, sign, context, dimensions,
  vintage and PIT; output lineage links both input rows and the exact feature
  definition.
- Price-only Feature Runs with NULL Snapshot, their cutoff behavior, all
  output statuses, and existing immutable history remain unchanged.
- Legacy Feature Runs/Observations remain readable with NULL Registry
  references and are not fabricated into approved data.
- Migration and trigger tests run only against an explicitly isolated
  disposable test database after authorization.

## 8. Remaining implementation gates and risks

- Select and pin the RFC 8785 Python implementation; no such dependency is
  currently declared.
- An organization must select an identity provider, reviewer role mapping,
  target-scope authorization rules and separation-of-duties policy. Until
  then, no approval or lifecycle transition can be written.
- Final `registry_snapshot_lifecycle_events` constraint/trigger design must
  prove single-active serialization under concurrent transactions.
- The current Fundamental input trigger must be revised for assessment-backed
  historical eligibility without weakening its existing invariants.
- The actual SEC public-availability evidence and PIT policy remain
  unverified/unapproved; this freeze does not make `pit_usable_at` available.
- All 19 Metrics remain blocked; `gross_profit`/A09 remains unresolved.
- No live database was inspected, so migration compatibility must be proven
  later in an isolated test database.

## 9. Change and safety record

- Created this implementation-freeze document only; existing design documents
  are unchanged.
- No Python, SQLAlchemy model, migration, test or database was changed or
  executed.
- No SEC/API, issuer data, broker or external network was accessed.
- No metric/policy approval, activation, Snapshot, Observation, Feature Run
  or `pit_usable_at` value was created or changed.
- No commit or push was performed.
