"""Create the blocked Fundamental Metric Registry v1 foundation.

Revision ID: 0007_fundamental_metric_registry
Revises: 0006_collect_store
"""

from alembic import op
import sqlalchemy as sa

revision = "0007_fundamental_metric_registry"
down_revision = "0006_collect_store"
branch_labels = None
depends_on = None


_REGISTRY_TABLES = (
    "metric_registries",
    "registry_metrics",
    "metric_definition_versions",
    "taxonomy_mapping_versions",
    "taxonomy_mapping_concepts",
    "policy_versions",
    "normalization_versions",
    "registry_snapshots",
    "registry_snapshot_memberships",
    "registry_snapshot_policy_refs",
    "registry_snapshot_dependencies",
    "registry_approvals",
    "registry_evidence",
    "registry_snapshot_lifecycle_events",
    "fundamental_observation_pit_assessments",
    "registry_evidence_links",
    "feature_run_registry_metrics",
    "feature_run_metric_observation_inputs",
    "feature_run_derived_metric_inputs",
)


def upgrade() -> None:
    op.create_table(
        "metric_registries",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("registry_key", sa.String(64), nullable=False),
        sa.Column("display_name", sa.String(128), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("length(trim(registry_key)) > 0", name="ck_metric_registries_key_nonempty"),
        sa.CheckConstraint("length(trim(display_name)) > 0", name="ck_metric_registries_name_nonempty"),
        sa.UniqueConstraint("registry_key", name="uq_metric_registries_key"),
        sa.UniqueConstraint("id", "registry_key", name="uq_metric_registries_id_key"),
    )
    op.create_table(
        "registry_metrics",
        sa.Column("registry_id", sa.Uuid(as_uuid=True), sa.ForeignKey("metric_registries.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("metric_key", sa.String(64), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("length(trim(metric_key)) > 0", name="ck_registry_metrics_key_nonempty"),
    )
    op.create_table(
        "metric_definition_versions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("registry_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("metric_key", sa.String(64), nullable=False),
        sa.Column("definition_version", sa.String(32), nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("accounting_meaning", sa.Text(), nullable=False),
        sa.Column("value_origin", sa.String(16), nullable=False),
        sa.Column("expected_unit_family", sa.String(32), nullable=False),
        sa.Column("currency_rule", sa.String(32), nullable=False),
        sa.Column("period_type", sa.String(16), nullable=False),
        sa.Column("sign_convention", sa.String(32), nullable=False),
        sa.Column("entity_scope", sa.Text(), nullable=False),
        sa.Column("context_dimension_scope", sa.Text(), nullable=False),
        sa.Column("filing_vintage_policy_requirement", sa.Text(), nullable=False),
        sa.Column("limitations", sa.Text()),
        sa.Column("content_hash", sa.String(64)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("length(trim(definition_version)) > 0 AND length(trim(name)) > 0", name="ck_metric_definition_versions_labels"),
        sa.CheckConstraint("value_origin IN ('REPORTED', 'DERIVED')", name="ck_metric_definition_versions_origin"),
        sa.CheckConstraint("period_type IN ('INSTANT', 'DURATION')", name="ck_metric_definition_versions_period"),
        sa.CheckConstraint("content_hash IS NULL OR content_hash ~ '^[0-9a-f]{64}$'", name="ck_metric_definition_versions_hash"),
        sa.ForeignKeyConstraint(["registry_id", "metric_key"], ["registry_metrics.registry_id", "registry_metrics.metric_key"], name="fk_metric_definition_versions_metric", ondelete="RESTRICT"),
        sa.UniqueConstraint("registry_id", "metric_key", "definition_version", name="uq_metric_definition_versions_label"),
        sa.UniqueConstraint("id", "registry_id", "metric_key", name="uq_metric_definition_versions_identity"),
    )
    op.create_table(
        "policy_versions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("policy_id", sa.String(8), nullable=False),
        sa.Column("policy_type", sa.String(16), nullable=False),
        sa.Column("policy_version", sa.String(32), nullable=False),
        sa.Column("decision_content", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text()),
        sa.Column("scope", sa.Text(), nullable=False),
        sa.Column("effective_from", sa.DateTime(timezone=True)),
        sa.Column("effective_until", sa.DateTime(timezone=True)),
        sa.Column("content_hash", sa.String(64)),
        sa.Column("reassessment_trigger", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("(policy_type = 'ACCOUNTING' AND policy_id IN ('A01','A02','A03','A04','A05','A06','A07','A08','A09','A10','A11')) OR (policy_type = 'PIT' AND policy_id IN ('P01','P02','P03','P04','P05','P06','P07','P08','P09','P10','P11','P12','P13'))", name="ck_policy_versions_id_type"),
        sa.CheckConstraint("length(trim(policy_version)) > 0 AND length(trim(decision_content)) > 0 AND length(trim(scope)) > 0", name="ck_policy_versions_content"),
        sa.CheckConstraint("effective_until IS NULL OR (effective_from IS NOT NULL AND effective_until > effective_from)", name="ck_policy_versions_effective_range"),
        sa.CheckConstraint("content_hash IS NULL OR content_hash ~ '^[0-9a-f]{64}$'", name="ck_policy_versions_hash"),
        sa.UniqueConstraint("policy_id", "policy_version", name="uq_policy_versions_label"),
        sa.UniqueConstraint("id", "policy_id", name="uq_policy_versions_identity"),
    )
    op.create_table(
        "normalization_versions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("normalization_version", sa.String(64), nullable=False),
        sa.Column("schema_version", sa.String(32), nullable=False),
        sa.Column("code_artifact_sha256", sa.String(64)),
        sa.Column("configuration_sha256", sa.String(64)),
        sa.Column("supported_scope", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("length(trim(normalization_version)) > 0 AND length(trim(schema_version)) > 0 AND length(trim(supported_scope)) > 0", name="ck_normalization_versions_labels"),
        sa.CheckConstraint("code_artifact_sha256 IS NULL OR code_artifact_sha256 ~ '^[0-9a-f]{64}$'", name="ck_normalization_versions_code_hash"),
        sa.CheckConstraint("configuration_sha256 IS NULL OR configuration_sha256 ~ '^[0-9a-f]{64}$'", name="ck_normalization_versions_config_hash"),
        sa.UniqueConstraint("normalization_version", name="uq_normalization_versions_label"),
        sa.UniqueConstraint("id", "normalization_version", name="uq_normalization_versions_identity"),
    )
    op.create_table(
        "taxonomy_mapping_versions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("definition_version_id", sa.Uuid(as_uuid=True), sa.ForeignKey("metric_definition_versions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("mapping_version", sa.String(32), nullable=False),
        sa.Column("mapping_status", sa.String(24), nullable=False),
        sa.Column("taxonomy_release_scope", sa.Text(), nullable=False),
        sa.Column("selection_rule", sa.Text()),
        sa.Column("mapping_hash", sa.String(64)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("length(trim(mapping_version)) > 0 AND length(trim(taxonomy_release_scope)) > 0", name="ck_taxonomy_mapping_versions_labels"),
        sa.CheckConstraint("mapping_status IN ('CANDIDATE', 'REVIEW_REQUIRED', 'CONDITIONAL', 'REJECTED', 'DEPRECATED')", name="ck_taxonomy_mapping_versions_status"),
        sa.CheckConstraint("mapping_hash IS NULL OR mapping_hash ~ '^[0-9a-f]{64}$'", name="ck_taxonomy_mapping_versions_hash"),
        sa.UniqueConstraint("definition_version_id", "mapping_version", name="uq_taxonomy_mapping_versions_label"),
        sa.UniqueConstraint("id", "definition_version_id", name="uq_taxonomy_mapping_versions_identity"),
    )
    op.create_table(
        "taxonomy_mapping_concepts",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("mapping_version_id", sa.Uuid(as_uuid=True), sa.ForeignKey("taxonomy_mapping_versions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("taxonomy_namespace", sa.String(128), nullable=False),
        sa.Column("taxonomy_release", sa.String(64), nullable=False),
        sa.Column("qname", sa.String(256), nullable=False),
        sa.Column("applicability_key", sa.String(128), nullable=False),
        sa.Column("disposition", sa.String(16), nullable=False),
        sa.Column("applicability_scope", sa.Text(), nullable=False),
        sa.Column("allowed_unit_constraints", sa.Text()),
        sa.Column("allowed_period_constraints", sa.Text()),
        sa.Column("context_dimension_constraints", sa.Text()),
        sa.Column("explicit_priority", sa.Integer()),
        sa.Column("limitations", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("length(trim(taxonomy_namespace)) > 0 AND length(trim(taxonomy_release)) > 0 AND length(trim(qname)) > 0 AND length(trim(applicability_key)) > 0", name="ck_taxonomy_mapping_concepts_labels"),
        sa.CheckConstraint("disposition IN ('CANDIDATE', 'APPROVED', 'REJECTED', 'DEPRECATED')", name="ck_taxonomy_mapping_concepts_disposition"),
        sa.CheckConstraint("explicit_priority IS NULL OR explicit_priority > 0", name="ck_taxonomy_mapping_concepts_priority"),
        sa.UniqueConstraint("mapping_version_id", "taxonomy_release", "qname", "applicability_key", name="uq_taxonomy_mapping_concepts_applicability"),
        sa.UniqueConstraint("id", "mapping_version_id", name="uq_taxonomy_mapping_concepts_identity"),
    )
    op.create_table(
        "registry_snapshots",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("registry_id", sa.Uuid(as_uuid=True), sa.ForeignKey("metric_registries.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("snapshot_version", sa.String(32), nullable=False),
        sa.Column("manifest_schema_version", sa.String(32), nullable=False),
        sa.Column("canonicalization_profile", sa.String(64), nullable=False),
        sa.Column("hash_algorithm", sa.String(16), nullable=False),
        sa.Column("snapshot_hash", sa.String(64)),
        sa.Column("release_note", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("length(trim(snapshot_version)) > 0 AND length(trim(manifest_schema_version)) > 0", name="ck_registry_snapshots_labels"),
        sa.CheckConstraint("canonicalization_profile = 'sec-fundamental-registry-manifest/v1' AND hash_algorithm = 'SHA-256'", name="ck_registry_snapshots_hash_profile"),
        sa.CheckConstraint("snapshot_hash IS NULL OR snapshot_hash ~ '^[0-9a-f]{64}$'", name="ck_registry_snapshots_hash"),
        sa.UniqueConstraint("registry_id", "snapshot_version", name="uq_registry_snapshots_label"),
        sa.UniqueConstraint("registry_id", "snapshot_hash", name="uq_registry_snapshots_digest"),
        sa.UniqueConstraint("id", "registry_id", name="uq_registry_snapshots_identity"),
    )
    op.create_table(
        "registry_snapshot_memberships",
        sa.Column("snapshot_id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("registry_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("metric_key", sa.String(64), primary_key=True),
        sa.Column("definition_version_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("mapping_version_id", sa.Uuid(as_uuid=True)),
        sa.Column("normalization_version_id", sa.Uuid(as_uuid=True)),
        sa.Column("review_state", sa.String(24), nullable=False),
        sa.Column("effective_from", sa.DateTime(timezone=True)),
        sa.Column("effective_until", sa.DateTime(timezone=True)),
        sa.Column("limitations", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["snapshot_id", "registry_id"], ["registry_snapshots.id", "registry_snapshots.registry_id"], name="fk_registry_snapshot_memberships_snapshot", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["registry_id", "metric_key"], ["registry_metrics.registry_id", "registry_metrics.metric_key"], name="fk_registry_snapshot_memberships_metric", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["definition_version_id", "registry_id", "metric_key"], ["metric_definition_versions.id", "metric_definition_versions.registry_id", "metric_definition_versions.metric_key"], name="fk_registry_snapshot_memberships_definition", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["mapping_version_id", "definition_version_id"], ["taxonomy_mapping_versions.id", "taxonomy_mapping_versions.definition_version_id"], name="fk_registry_snapshot_memberships_mapping", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["normalization_version_id"], ["normalization_versions.id"], name="fk_registry_snapshot_memberships_normalization", ondelete="RESTRICT"),
        sa.CheckConstraint("review_state IN ('DRAFT', 'REVIEW_REQUIRED', 'CONDITIONAL', 'APPROVED', 'REJECTED', 'DEPRECATED')", name="ck_registry_snapshot_memberships_review_state"),
        sa.CheckConstraint("effective_until IS NULL OR (effective_from IS NOT NULL AND effective_until > effective_from)", name="ck_registry_snapshot_memberships_effective_range"),
        sa.UniqueConstraint("snapshot_id", "metric_key", "definition_version_id", name="uq_registry_snapshot_memberships_definition"),
        sa.UniqueConstraint("snapshot_id", "metric_key", "definition_version_id", "normalization_version_id", name="uq_registry_snapshot_memberships_run_versions"),
        sa.UniqueConstraint("snapshot_id", "metric_key", "definition_version_id", "mapping_version_id", "normalization_version_id", name="uq_registry_snapshot_memberships_all_versions"),
    )
    op.create_table(
        "registry_snapshot_policy_refs",
        sa.Column("snapshot_id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("metric_key", sa.String(64), primary_key=True),
        sa.Column("policy_id", sa.String(8), primary_key=True),
        sa.Column("policy_version_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["snapshot_id", "metric_key"], ["registry_snapshot_memberships.snapshot_id", "registry_snapshot_memberships.metric_key"], name="fk_registry_snapshot_policy_refs_membership", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["policy_version_id", "policy_id"], ["policy_versions.id", "policy_versions.policy_id"], name="fk_registry_snapshot_policy_refs_policy", ondelete="RESTRICT"),
    )
    op.create_table(
        "registry_snapshot_dependencies",
        sa.Column("snapshot_id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("metric_key", sa.String(64), primary_key=True),
        sa.Column("dependency_metric_key", sa.String(64), primary_key=True),
        sa.Column("input_role", sa.String(32), primary_key=True),
        sa.Column("is_required", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["snapshot_id", "metric_key"], ["registry_snapshot_memberships.snapshot_id", "registry_snapshot_memberships.metric_key"], name="fk_registry_snapshot_dependencies_consumer", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["snapshot_id", "dependency_metric_key"], ["registry_snapshot_memberships.snapshot_id", "registry_snapshot_memberships.metric_key"], name="fk_registry_snapshot_dependencies_input", ondelete="RESTRICT"),
        sa.CheckConstraint("metric_key <> dependency_metric_key", name="ck_registry_snapshot_dependencies_not_self"),
        sa.CheckConstraint("length(trim(input_role)) > 0", name="ck_registry_snapshot_dependencies_role"),
    )
    op.create_table(
        "registry_approvals",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("target_kind", sa.String(24), nullable=False),
        sa.Column("policy_version_id", sa.Uuid(as_uuid=True)),
        sa.Column("mapping_version_id", sa.Uuid(as_uuid=True)),
        sa.Column("snapshot_id", sa.Uuid(as_uuid=True)),
        sa.Column("metric_key", sa.String(64)),
        sa.Column("decision", sa.String(24), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("reviewer_issuer", sa.String(256), nullable=False),
        sa.Column("reviewer_subject", sa.String(256), nullable=False),
        sa.Column("reviewer_role", sa.String(128), nullable=False),
        sa.Column("authorization_reference", sa.Text(), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_from", sa.DateTime(timezone=True)),
        sa.Column("effective_until", sa.DateTime(timezone=True)),
        sa.Column("retroactive_authorization_reference", sa.Text()),
        sa.Column("reassessment_trigger", sa.Text()),
        sa.Column("supersedes_approval_id", sa.Uuid(as_uuid=True)),
        sa.Column("idempotency_key", sa.String(128)),
        sa.Column("decision_sha256", sa.String(64)),
        sa.ForeignKeyConstraint(["policy_version_id"], ["policy_versions.id"], name="fk_registry_approvals_policy", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["mapping_version_id"], ["taxonomy_mapping_versions.id"], name="fk_registry_approvals_mapping", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["snapshot_id", "metric_key"], ["registry_snapshot_memberships.snapshot_id", "registry_snapshot_memberships.metric_key"], name="fk_registry_approvals_membership", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["supersedes_approval_id"], ["registry_approvals.id"], name="fk_registry_approvals_supersedes", ondelete="RESTRICT"),
        sa.CheckConstraint("(target_kind = 'POLICY_VERSION' AND policy_version_id IS NOT NULL AND mapping_version_id IS NULL AND snapshot_id IS NULL AND metric_key IS NULL) OR (target_kind = 'MAPPING_VERSION' AND policy_version_id IS NULL AND mapping_version_id IS NOT NULL AND snapshot_id IS NULL AND metric_key IS NULL) OR (target_kind = 'SNAPSHOT_MEMBERSHIP' AND policy_version_id IS NULL AND mapping_version_id IS NULL AND snapshot_id IS NOT NULL AND metric_key IS NOT NULL)", name="ck_registry_approvals_target_shape"),
        sa.CheckConstraint("decision IN ('APPROVE', 'REJECT', 'REQUEST_CHANGES', 'REVOKE_APPROVAL')", name="ck_registry_approvals_decision"),
        sa.CheckConstraint("length(trim(rationale)) > 0 AND length(trim(reviewer_issuer)) > 0 AND length(trim(reviewer_subject)) > 0 AND length(trim(reviewer_role)) > 0 AND length(trim(authorization_reference)) > 0", name="ck_registry_approvals_actor_and_reason"),
        sa.CheckConstraint("decision <> 'APPROVE' OR effective_from IS NOT NULL", name="ck_registry_approvals_approval_requires_effective_from"),
        sa.CheckConstraint("effective_until IS NULL OR (effective_from IS NOT NULL AND effective_until > effective_from)", name="ck_registry_approvals_effective_range"),
        sa.CheckConstraint("effective_from IS NULL OR effective_from >= decided_at OR COALESCE(length(trim(retroactive_authorization_reference)), 0) > 0", name="ck_registry_approvals_retroactive_basis"),
        sa.CheckConstraint("decision_sha256 IS NULL OR decision_sha256 ~ '^[0-9a-f]{64}$'", name="ck_registry_approvals_decision_hash"),
        sa.UniqueConstraint("idempotency_key", name="uq_registry_approvals_idempotency"),
    )
    op.create_table(
        "registry_evidence",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("evidence_key", sa.String(32), nullable=False),
        sa.Column("artifact_version", sa.String(32), nullable=False),
        sa.Column("source_institution", sa.String(128), nullable=False),
        sa.Column("title", sa.String(256), nullable=False),
        sa.Column("source_uri", sa.Text()),
        sa.Column("locator", sa.Text()),
        sa.Column("retrieved_at", sa.DateTime(timezone=True)),
        sa.Column("verification_status", sa.String(24), nullable=False),
        sa.Column("hash_algorithm", sa.String(16)),
        sa.Column("evidence_hash", sa.String(64)),
        sa.Column("claim_supported", sa.Text(), nullable=False),
        sa.Column("limitations", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("length(trim(evidence_key)) > 0 AND length(trim(artifact_version)) > 0 AND length(trim(source_institution)) > 0 AND length(trim(title)) > 0", name="ck_registry_evidence_labels"),
        sa.CheckConstraint("verification_status IN ('VERIFIED_OFFICIAL', 'VERIFIED_INTERNAL', 'UNVERIFIED', 'ACCESS_BLOCKED', 'PENDING_REVIEW')", name="ck_registry_evidence_status"),
        sa.CheckConstraint("(evidence_hash IS NULL AND hash_algorithm IS NULL) OR (evidence_hash IS NOT NULL AND evidence_hash ~ '^[0-9a-f]{64}$' AND hash_algorithm = 'SHA-256')", name="ck_registry_evidence_hash_pair"),
        sa.CheckConstraint("verification_status <> 'ACCESS_BLOCKED' OR evidence_hash IS NULL", name="ck_registry_evidence_access_blocked_no_hash"),
        sa.UniqueConstraint("evidence_key", "artifact_version", "evidence_hash", name="uq_registry_evidence_artifact_digest"),
    )
    op.create_table(
        "registry_snapshot_lifecycle_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("snapshot_id", sa.Uuid(as_uuid=True), sa.ForeignKey("registry_snapshots.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("related_snapshot_id", sa.Uuid(as_uuid=True), sa.ForeignKey("registry_snapshots.id", ondelete="RESTRICT")),
        sa.Column("event_type", sa.String(16), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("actor_issuer", sa.String(256), nullable=False),
        sa.Column("actor_subject", sa.String(256), nullable=False),
        sa.Column("actor_role", sa.String(128), nullable=False),
        sa.Column("authorization_reference", sa.Text(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("evidence_digest", sa.String(64)),
        sa.CheckConstraint("event_type IN ('ACTIVATE', 'SUPERSEDE', 'REVOKE', 'REACTIVATE')", name="ck_registry_snapshot_lifecycle_event_type"),
        sa.CheckConstraint("snapshot_id IS DISTINCT FROM related_snapshot_id", name="ck_registry_snapshot_lifecycle_not_self"),
        sa.CheckConstraint("length(trim(reason)) > 0 AND length(trim(actor_issuer)) > 0 AND length(trim(actor_subject)) > 0 AND length(trim(actor_role)) > 0 AND length(trim(authorization_reference)) > 0", name="ck_registry_snapshot_lifecycle_actor_reason"),
        sa.CheckConstraint("evidence_digest IS NULL OR evidence_digest ~ '^[0-9a-f]{64}$'", name="ck_registry_snapshot_lifecycle_evidence_hash"),
    )
    op.create_unique_constraint(
        "uq_fundamental_observations_id_revision",
        "fundamental_observations",
        ["id", "revision"],
    )
    op.create_table(
        "fundamental_observation_pit_assessments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("observation_id", sa.Integer(), nullable=False),
        sa.Column("observation_revision", sa.Integer(), nullable=False),
        sa.Column("policy_version_id", sa.Uuid(as_uuid=True), sa.ForeignKey("policy_versions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("assessment_revision", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("pit_usable_at", sa.DateTime(timezone=True)),
        sa.Column("timestamp_precision", sa.String(16), nullable=False),
        sa.Column("availability_basis", sa.String(64)),
        sa.Column("reason", sa.Text()),
        sa.Column("assessed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("content_sha256", sa.String(64)),
        sa.ForeignKeyConstraint(["observation_id", "observation_revision"], ["fundamental_observations.id", "fundamental_observations.revision"], name="fk_fundamental_pit_assessments_observation_revision", ondelete="RESTRICT"),
        sa.CheckConstraint("assessment_revision > 0 AND observation_revision > 0", name="ck_fundamental_pit_assessments_revisions"),
        sa.CheckConstraint("status IN ('ELIGIBLE', 'UNAVAILABLE', 'UNVERIFIED', 'BLOCKED')", name="ck_fundamental_pit_assessments_status"),
        sa.CheckConstraint("timestamp_precision IN ('UNKNOWN', 'DATE', 'SECOND')", name="ck_fundamental_pit_assessments_precision"),
        sa.CheckConstraint("(status = 'ELIGIBLE' AND pit_usable_at IS NOT NULL AND timestamp_precision = 'SECOND' AND availability_basis IS NOT NULL) OR (status <> 'ELIGIBLE' AND pit_usable_at IS NULL)", name="ck_fundamental_pit_assessments_usable_fields"),
        sa.CheckConstraint("content_sha256 IS NULL OR content_sha256 ~ '^[0-9a-f]{64}$'", name="ck_fundamental_pit_assessments_hash"),
        sa.UniqueConstraint("observation_id", "policy_version_id", "assessment_revision", name="uq_fundamental_pit_assessments_revision"),
        sa.UniqueConstraint("id", "observation_id", "observation_revision", name="uq_fundamental_pit_assessments_identity"),
    )
    op.create_table(
        "registry_evidence_links",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("evidence_record_id", sa.Uuid(as_uuid=True), sa.ForeignKey("registry_evidence.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("target_kind", sa.String(32), nullable=False),
        sa.Column("definition_version_id", sa.Uuid(as_uuid=True)),
        sa.Column("mapping_concept_id", sa.Uuid(as_uuid=True)),
        sa.Column("policy_version_id", sa.Uuid(as_uuid=True)),
        sa.Column("approval_id", sa.Uuid(as_uuid=True)),
        sa.Column("snapshot_id", sa.Uuid(as_uuid=True)),
        sa.Column("metric_key", sa.String(64)),
        sa.Column("pit_assessment_id", sa.Uuid(as_uuid=True)),
        sa.Column("claim_key", sa.String(128), nullable=False),
        sa.Column("locator", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["definition_version_id"], ["metric_definition_versions.id"], name="fk_registry_evidence_links_definition", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["mapping_concept_id"], ["taxonomy_mapping_concepts.id"], name="fk_registry_evidence_links_mapping_concept", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["policy_version_id"], ["policy_versions.id"], name="fk_registry_evidence_links_policy", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["approval_id"], ["registry_approvals.id"], name="fk_registry_evidence_links_approval", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["snapshot_id", "metric_key"], ["registry_snapshot_memberships.snapshot_id", "registry_snapshot_memberships.metric_key"], name="fk_registry_evidence_links_membership", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["pit_assessment_id"], ["fundamental_observation_pit_assessments.id"], name="fk_registry_evidence_links_pit_assessment", ondelete="RESTRICT"),
        sa.CheckConstraint("(target_kind = 'METRIC_DEFINITION_VERSION' AND definition_version_id IS NOT NULL AND mapping_concept_id IS NULL AND policy_version_id IS NULL AND approval_id IS NULL AND snapshot_id IS NULL AND metric_key IS NULL AND pit_assessment_id IS NULL) OR (target_kind = 'MAPPING_CONCEPT' AND definition_version_id IS NULL AND mapping_concept_id IS NOT NULL AND policy_version_id IS NULL AND approval_id IS NULL AND snapshot_id IS NULL AND metric_key IS NULL AND pit_assessment_id IS NULL) OR (target_kind = 'POLICY_VERSION' AND definition_version_id IS NULL AND mapping_concept_id IS NULL AND policy_version_id IS NOT NULL AND approval_id IS NULL AND snapshot_id IS NULL AND metric_key IS NULL AND pit_assessment_id IS NULL) OR (target_kind = 'APPROVAL' AND definition_version_id IS NULL AND mapping_concept_id IS NULL AND policy_version_id IS NULL AND approval_id IS NOT NULL AND snapshot_id IS NULL AND metric_key IS NULL AND pit_assessment_id IS NULL) OR (target_kind = 'SNAPSHOT' AND definition_version_id IS NULL AND mapping_concept_id IS NULL AND policy_version_id IS NULL AND approval_id IS NULL AND snapshot_id IS NOT NULL AND metric_key IS NULL AND pit_assessment_id IS NULL) OR (target_kind = 'SNAPSHOT_MEMBERSHIP' AND definition_version_id IS NULL AND mapping_concept_id IS NULL AND policy_version_id IS NULL AND approval_id IS NULL AND snapshot_id IS NOT NULL AND metric_key IS NOT NULL AND pit_assessment_id IS NULL) OR (target_kind = 'PIT_ASSESSMENT' AND definition_version_id IS NULL AND mapping_concept_id IS NULL AND policy_version_id IS NULL AND approval_id IS NULL AND snapshot_id IS NULL AND metric_key IS NULL AND pit_assessment_id IS NOT NULL)", name="ck_registry_evidence_links_target_shape"),
        sa.CheckConstraint("length(trim(claim_key)) > 0", name="ck_registry_evidence_links_claim"),
    )
    for index_name, columns, predicate in (
        ("uq_registry_evidence_links_definition", ["evidence_record_id", "definition_version_id", "claim_key"], "target_kind = 'METRIC_DEFINITION_VERSION'"),
        ("uq_registry_evidence_links_mapping", ["evidence_record_id", "mapping_concept_id", "claim_key"], "target_kind = 'MAPPING_CONCEPT'"),
        ("uq_registry_evidence_links_policy", ["evidence_record_id", "policy_version_id", "claim_key"], "target_kind = 'POLICY_VERSION'"),
        ("uq_registry_evidence_links_approval", ["evidence_record_id", "approval_id", "claim_key"], "target_kind = 'APPROVAL'"),
        ("uq_registry_evidence_links_snapshot", ["evidence_record_id", "snapshot_id", "claim_key"], "target_kind = 'SNAPSHOT'"),
        ("uq_registry_evidence_links_membership", ["evidence_record_id", "snapshot_id", "metric_key", "claim_key"], "target_kind = 'SNAPSHOT_MEMBERSHIP'"),
        ("uq_registry_evidence_links_pit_assessment", ["evidence_record_id", "pit_assessment_id", "claim_key"], "target_kind = 'PIT_ASSESSMENT'"),
    ):
        op.create_index(index_name, "registry_evidence_links", columns, unique=True, postgresql_where=sa.text(predicate))

    op.add_column("feature_runs", sa.Column("registry_snapshot_id", sa.Uuid(as_uuid=True)))
    op.add_column("feature_runs", sa.Column("replay_of_run_id", sa.Uuid(as_uuid=True)))
    op.create_foreign_key("fk_feature_runs_registry_snapshot", "feature_runs", "registry_snapshots", ["registry_snapshot_id"], ["id"], ondelete="RESTRICT")
    op.create_foreign_key("fk_feature_runs_replay_of_run", "feature_runs", "feature_runs", ["replay_of_run_id"], ["id"], ondelete="RESTRICT")
    op.create_check_constraint("ck_feature_runs_not_self_replay", "feature_runs", "replay_of_run_id IS NULL OR replay_of_run_id <> id")
    op.create_unique_constraint("uq_feature_runs_id_registry_snapshot", "feature_runs", ["id", "registry_snapshot_id"])
    op.create_unique_constraint("uq_feature_run_fundamental_inputs_revision", "feature_run_fundamental_inputs", ["feature_run_id", "fundamental_observation_id", "revision"])
    op.create_unique_constraint("uq_asset_features_id_run", "asset_features", ["id", "feature_run_id"])
    op.create_table(
        "feature_run_registry_metrics",
        sa.Column("feature_run_id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("metric_key", sa.String(64), primary_key=True),
        sa.Column("snapshot_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("definition_version_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("mapping_version_id", sa.Uuid(as_uuid=True)),
        sa.Column("normalization_version_id", sa.Uuid(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["feature_run_id", "snapshot_id"], ["feature_runs.id", "feature_runs.registry_snapshot_id"], name="fk_feature_run_registry_metrics_run_snapshot", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["snapshot_id", "metric_key", "definition_version_id"], ["registry_snapshot_memberships.snapshot_id", "registry_snapshot_memberships.metric_key", "registry_snapshot_memberships.definition_version_id"], name="fk_feature_run_registry_metrics_membership", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["mapping_version_id"], ["taxonomy_mapping_versions.id"], name="fk_feature_run_registry_metrics_mapping", ondelete="RESTRICT"),
    )
    op.create_table(
        "feature_run_metric_observation_inputs",
        sa.Column("feature_run_id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("metric_key", sa.String(64), primary_key=True),
        sa.Column("observation_id", sa.Integer(), primary_key=True),
        sa.Column("observation_revision", sa.Integer(), primary_key=True),
        sa.Column("input_role", sa.String(32), primary_key=True),
        sa.Column("pit_assessment_id", sa.Uuid(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["feature_run_id", "metric_key"], ["feature_run_registry_metrics.feature_run_id", "feature_run_registry_metrics.metric_key"], name="fk_feature_run_metric_observation_inputs_metric", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["feature_run_id", "observation_id", "observation_revision"], ["feature_run_fundamental_inputs.feature_run_id", "feature_run_fundamental_inputs.fundamental_observation_id", "feature_run_fundamental_inputs.revision"], name="fk_feature_run_metric_observation_inputs_manifest", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["observation_id", "observation_revision"], ["fundamental_observations.id", "fundamental_observations.revision"], name="fk_feature_run_metric_observation_inputs_observation", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["pit_assessment_id", "observation_id", "observation_revision"], ["fundamental_observation_pit_assessments.id", "fundamental_observation_pit_assessments.observation_id", "fundamental_observation_pit_assessments.observation_revision"], name="fk_feature_run_metric_observation_inputs_pit", ondelete="RESTRICT"),
        sa.CheckConstraint("length(trim(input_role)) > 0", name="ck_feature_run_metric_observation_inputs_role"),
    )
    op.create_table(
        "feature_run_derived_metric_inputs",
        sa.Column("asset_feature_id", sa.Integer(), primary_key=True),
        sa.Column("feature_run_id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("metric_key", sa.String(64), primary_key=True),
        sa.Column("observation_id", sa.Integer(), primary_key=True),
        sa.Column("observation_revision", sa.Integer(), primary_key=True),
        sa.Column("input_role", sa.String(32), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["asset_feature_id", "feature_run_id"], ["asset_features.id", "asset_features.feature_run_id"], name="fk_feature_run_derived_metric_inputs_output", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["feature_run_id", "metric_key", "observation_id", "observation_revision", "input_role"], ["feature_run_metric_observation_inputs.feature_run_id", "feature_run_metric_observation_inputs.metric_key", "feature_run_metric_observation_inputs.observation_id", "feature_run_metric_observation_inputs.observation_revision", "feature_run_metric_observation_inputs.input_role"], name="fk_feature_run_derived_metric_inputs_input", ondelete="RESTRICT"),
    )

    op.execute("""
        CREATE FUNCTION reject_registry_mutation() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_registry_append_only',
                MESSAGE='Fundamental Registry history is append-only';
        END;
        $$ LANGUAGE plpgsql
    """)
    for table_name in _REGISTRY_TABLES:
        op.execute(
            f"CREATE TRIGGER trg_immutable_{table_name} "
            f"BEFORE UPDATE OR DELETE ON {table_name} "
            "FOR EACH ROW EXECUTE FUNCTION reject_registry_mutation()"
        )

    op.execute("""
        CREATE FUNCTION reject_registry_approval_insert() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_registry_approval_authority_disabled',
                MESSAGE='Registry approval writes are disabled until trusted authorization is configured';
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER trg_deny_registry_approval_insert
        BEFORE INSERT ON registry_approvals FOR EACH ROW
        EXECUTE FUNCTION reject_registry_approval_insert()
    """)
    op.execute("""
        CREATE FUNCTION reject_registry_lifecycle_insert() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_registry_lifecycle_authority_disabled',
                MESSAGE='Snapshot lifecycle writes are disabled until trusted authorization is configured';
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER trg_deny_registry_lifecycle_insert
        BEFORE INSERT ON registry_snapshot_lifecycle_events FOR EACH ROW
        EXECUTE FUNCTION reject_registry_lifecycle_insert()
    """)
    op.execute("""
        CREATE FUNCTION reject_unverified_snapshot_hash() RETURNS trigger AS $$
        BEGIN
            IF NEW.snapshot_hash IS NOT NULL THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_registry_snapshot_hash_unavailable',
                    MESSAGE='Snapshot hashing is disabled until a conforming JCS implementation is verified';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER trg_reject_unverified_snapshot_hash
        BEFORE INSERT ON registry_snapshots FOR EACH ROW
        EXECUTE FUNCTION reject_unverified_snapshot_hash()
    """)
    op.execute("""
        CREATE FUNCTION reject_unverified_evidence_promotion() RETURNS trigger AS $$
        BEGIN
            IF NEW.verification_status IN ('VERIFIED_OFFICIAL', 'VERIFIED_INTERNAL') THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_registry_evidence_verifier_unavailable',
                    MESSAGE='Evidence verification is disabled until a trusted verifier is configured';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER trg_reject_unverified_evidence_promotion
        BEFORE INSERT ON registry_evidence FOR EACH ROW
        EXECUTE FUNCTION reject_unverified_evidence_promotion()
    """)
    op.execute("""
        CREATE FUNCTION validate_registry_approval_projection() RETURNS trigger AS $$
        BEGIN
            IF NEW.review_state = 'APPROVED' AND (
                NEW.effective_from IS NULL OR NOT EXISTS (
                SELECT 1 FROM registry_approvals approval
                WHERE approval.target_kind = 'SNAPSHOT_MEMBERSHIP'
                  AND approval.snapshot_id = NEW.snapshot_id
                  AND approval.metric_key = NEW.metric_key
                  AND approval.decision = 'APPROVE'
                )
            ) THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_registry_membership_approval_required',
                    MESSAGE='An approved membership requires a scoped effective date and exact approval event';
            END IF;
            RETURN NULL;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE CONSTRAINT TRIGGER trg_validate_registry_approval_projection
        AFTER INSERT ON registry_snapshot_memberships
        DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW EXECUTE FUNCTION validate_registry_approval_projection()
    """)
    op.execute("""
        CREATE FUNCTION validate_registry_mapping_approval() RETURNS trigger AS $$
        BEGIN
            IF NEW.disposition = 'APPROVED' AND NOT EXISTS (
                SELECT 1 FROM registry_approvals approval
                WHERE approval.target_kind = 'MAPPING_VERSION'
                  AND approval.mapping_version_id = NEW.mapping_version_id
                  AND approval.decision = 'APPROVE'
            ) THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_registry_mapping_approval_required',
                    MESSAGE='An approved mapping concept requires an exact mapping approval event';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER trg_validate_registry_mapping_approval
        BEFORE INSERT ON taxonomy_mapping_concepts FOR EACH ROW
        EXECUTE FUNCTION validate_registry_mapping_approval()
    """)
    op.execute("""
        CREATE FUNCTION registry_snapshot_is_active(target_snapshot_id uuid) RETURNS boolean AS $$
        DECLARE latest_event text;
        BEGIN
            SELECT event_type INTO latest_event
            FROM registry_snapshot_lifecycle_events
            WHERE snapshot_id = target_snapshot_id
            ORDER BY recorded_at DESC, id DESC
            LIMIT 1;
            RETURN latest_event IN ('ACTIVATE', 'REACTIVATE');
        END;
        $$ LANGUAGE plpgsql STABLE
    """)
    op.execute("""
        CREATE FUNCTION validate_registry_pit_assessment() RETURNS trigger AS $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM policy_versions policy
                WHERE policy.id = NEW.policy_version_id
                  AND policy.policy_type = 'PIT'
            ) THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_fundamental_pit_assessments_policy_type',
                    MESSAGE='PIT assessment must reference a PIT Policy Version';
            END IF;
            IF NEW.status = 'ELIGIBLE' AND NOT EXISTS (
                SELECT 1
                FROM registry_approvals approval
                JOIN policy_versions policy ON policy.id = approval.policy_version_id
                WHERE approval.target_kind = 'POLICY_VERSION'
                  AND approval.policy_version_id = NEW.policy_version_id
                  AND approval.decision = 'APPROVE'
                  AND policy.policy_type = 'PIT'
                  AND approval.effective_from <= NEW.assessed_at
                  AND (approval.effective_until IS NULL OR NEW.assessed_at < approval.effective_until)
            ) THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_registry_pit_policy_not_approved',
                    MESSAGE='PIT eligibility requires an effective approved PIT policy version';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER trg_validate_registry_pit_assessment
        BEFORE INSERT ON fundamental_observation_pit_assessments FOR EACH ROW
        EXECUTE FUNCTION validate_registry_pit_assessment()
    """)
    op.execute("""
        CREATE FUNCTION require_evidence_for_registry_pit_assessment() RETURNS trigger AS $$
        BEGIN
            IF NEW.status = 'ELIGIBLE' AND NOT EXISTS (
                SELECT 1
                FROM registry_evidence_links link
                JOIN registry_evidence evidence ON evidence.id = link.evidence_record_id
                WHERE link.target_kind = 'PIT_ASSESSMENT'
                  AND link.pit_assessment_id = NEW.id
                  AND evidence.verification_status IN ('VERIFIED_OFFICIAL', 'VERIFIED_INTERNAL')
            ) THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_registry_pit_assessment_evidence_required',
                    MESSAGE='Eligible PIT assessment requires verified evidence linked to the exact assessment';
            END IF;
            RETURN NULL;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE CONSTRAINT TRIGGER trg_require_evidence_for_registry_pit_assessment
        AFTER INSERT ON fundamental_observation_pit_assessments
        DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW EXECUTE FUNCTION require_evidence_for_registry_pit_assessment()
    """)
    op.execute("""
        CREATE FUNCTION validate_feature_run_registry_snapshot() RETURNS trigger AS $$
        DECLARE original_run feature_runs%ROWTYPE;
        DECLARE original_snapshot_event text;
        BEGIN
            IF NEW.registry_snapshot_id IS NOT NULL
               AND registry_snapshot_is_active(NEW.registry_snapshot_id) IS NOT TRUE
               AND NEW.replay_of_run_id IS NULL THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_registry_snapshot_active',
                    MESSAGE='A Feature Run requires an ACTIVE Registry Snapshot';
            END IF;
            IF NEW.replay_of_run_id IS NOT NULL THEN
                SELECT * INTO original_run FROM feature_runs WHERE id = NEW.replay_of_run_id;
                IF original_run.id IS NULL
                   OR original_run.asset_id IS DISTINCT FROM NEW.asset_id
                   OR original_run.data_cutoff_at IS DISTINCT FROM NEW.data_cutoff_at
                   OR original_run.timeframe IS DISTINCT FROM NEW.timeframe
                   OR original_run.feed IS DISTINCT FROM NEW.feed
                   OR original_run.adjustment_type IS DISTINCT FROM NEW.adjustment_type
                   OR original_run.code_version IS DISTINCT FROM NEW.code_version
                   OR original_run.calendar_version IS DISTINCT FROM NEW.calendar_version
                   OR original_run.registry_snapshot_id IS DISTINCT FROM NEW.registry_snapshot_id THEN
                    RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_replay_identity',
                        MESSAGE='Replay must preserve the original run identity and Registry Snapshot';
                END IF;
                IF original_run.registry_snapshot_id IS NOT NULL
                   AND registry_snapshot_is_active(original_run.registry_snapshot_id) IS NOT TRUE THEN
                    SELECT event_type INTO original_snapshot_event
                    FROM registry_snapshot_lifecycle_events
                    WHERE snapshot_id = original_run.registry_snapshot_id
                    ORDER BY recorded_at DESC, id DESC
                    LIMIT 1;
                    IF original_snapshot_event IS DISTINCT FROM 'SUPERSEDE' THEN
                        RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_replay_snapshot_state',
                            MESSAGE='Only an exact replay of a superseded, non-revoked Snapshot may be recorded';
                    END IF;
                END IF;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER trg_validate_feature_run_registry_snapshot
        BEFORE INSERT ON feature_runs FOR EACH ROW
        EXECUTE FUNCTION validate_feature_run_registry_snapshot()
    """)
    op.execute("""
        CREATE FUNCTION validate_feature_run_replay_manifest() RETURNS trigger AS $$
        BEGIN
            IF NEW.replay_of_run_id IS NULL THEN
                RETURN NULL;
            END IF;
            IF EXISTS (
                SELECT market_bar_id, revision FROM feature_run_inputs WHERE feature_run_id = NEW.id
                EXCEPT
                SELECT market_bar_id, revision FROM feature_run_inputs WHERE feature_run_id = NEW.replay_of_run_id
            ) OR EXISTS (
                SELECT market_bar_id, revision FROM feature_run_inputs WHERE feature_run_id = NEW.replay_of_run_id
                EXCEPT
                SELECT market_bar_id, revision FROM feature_run_inputs WHERE feature_run_id = NEW.id
            ) THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_replay_price_inputs',
                    MESSAGE='Replay must preserve the exact market-bar input revisions';
            END IF;
            IF EXISTS (
                SELECT fundamental_observation_id, revision
                FROM feature_run_fundamental_inputs WHERE feature_run_id = NEW.id
                EXCEPT
                SELECT fundamental_observation_id, revision
                FROM feature_run_fundamental_inputs WHERE feature_run_id = NEW.replay_of_run_id
            ) OR EXISTS (
                SELECT fundamental_observation_id, revision
                FROM feature_run_fundamental_inputs WHERE feature_run_id = NEW.replay_of_run_id
                EXCEPT
                SELECT fundamental_observation_id, revision
                FROM feature_run_fundamental_inputs WHERE feature_run_id = NEW.id
            ) THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_replay_fundamental_inputs',
                    MESSAGE='Replay must preserve the exact Fundamental Observation revisions';
            END IF;
            IF EXISTS (
                SELECT metric_key, snapshot_id, definition_version_id, mapping_version_id, normalization_version_id
                FROM feature_run_registry_metrics WHERE feature_run_id = NEW.id
                EXCEPT
                SELECT metric_key, snapshot_id, definition_version_id, mapping_version_id, normalization_version_id
                FROM feature_run_registry_metrics WHERE feature_run_id = NEW.replay_of_run_id
            ) OR EXISTS (
                SELECT metric_key, snapshot_id, definition_version_id, mapping_version_id, normalization_version_id
                FROM feature_run_registry_metrics WHERE feature_run_id = NEW.replay_of_run_id
                EXCEPT
                SELECT metric_key, snapshot_id, definition_version_id, mapping_version_id, normalization_version_id
                FROM feature_run_registry_metrics WHERE feature_run_id = NEW.id
            ) THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_replay_registry_metrics',
                    MESSAGE='Replay must preserve the exact Registry metric versions';
            END IF;
            IF EXISTS (
                SELECT metric_key, observation_id, observation_revision, input_role, pit_assessment_id
                FROM feature_run_metric_observation_inputs WHERE feature_run_id = NEW.id
                EXCEPT
                SELECT metric_key, observation_id, observation_revision, input_role, pit_assessment_id
                FROM feature_run_metric_observation_inputs WHERE feature_run_id = NEW.replay_of_run_id
            ) OR EXISTS (
                SELECT metric_key, observation_id, observation_revision, input_role, pit_assessment_id
                FROM feature_run_metric_observation_inputs WHERE feature_run_id = NEW.replay_of_run_id
                EXCEPT
                SELECT metric_key, observation_id, observation_revision, input_role, pit_assessment_id
                FROM feature_run_metric_observation_inputs WHERE feature_run_id = NEW.id
            ) THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_replay_metric_inputs',
                    MESSAGE='Replay must preserve exact metric roles and PIT assessment references';
            END IF;
            IF EXISTS (
                SELECT feature_definition_id FROM asset_features WHERE feature_run_id = NEW.id
                EXCEPT
                SELECT feature_definition_id FROM asset_features WHERE feature_run_id = NEW.replay_of_run_id
            ) OR EXISTS (
                SELECT feature_definition_id FROM asset_features WHERE feature_run_id = NEW.replay_of_run_id
                EXCEPT
                SELECT feature_definition_id FROM asset_features WHERE feature_run_id = NEW.id
            ) THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_replay_feature_definitions',
                    MESSAGE='Replay must preserve the exact Feature Definition versions';
            END IF;
            RETURN NULL;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE CONSTRAINT TRIGGER trg_validate_feature_run_replay_manifest
        AFTER INSERT ON feature_runs
        DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW EXECUTE FUNCTION validate_feature_run_replay_manifest()
    """)
    op.execute("""
        CREATE FUNCTION validate_feature_run_registry_metric() RETURNS trigger AS $$
        DECLARE run_row feature_runs%ROWTYPE;
        DECLARE member_row registry_snapshot_memberships%ROWTYPE;
        BEGIN
            SELECT * INTO run_row FROM feature_runs WHERE id = NEW.feature_run_id;
            SELECT * INTO member_row FROM registry_snapshot_memberships
            WHERE snapshot_id = NEW.snapshot_id AND metric_key = NEW.metric_key;
            IF run_row.id IS NULL
               OR run_row.registry_snapshot_id IS DISTINCT FROM NEW.snapshot_id
               OR member_row.snapshot_id IS NULL
               OR member_row.definition_version_id IS DISTINCT FROM NEW.definition_version_id
               OR member_row.mapping_version_id IS DISTINCT FROM NEW.mapping_version_id
               OR member_row.normalization_version_id IS DISTINCT FROM NEW.normalization_version_id
               OR member_row.review_state <> 'APPROVED'
               OR member_row.effective_from IS NULL
               OR member_row.effective_from > run_row.data_cutoff_at
               OR (member_row.effective_until IS NOT NULL AND run_row.data_cutoff_at >= member_row.effective_until)
               OR registry_snapshot_is_active(NEW.snapshot_id) IS NOT TRUE
               OR NOT EXISTS (
                    SELECT 1 FROM registry_approvals approval
                    WHERE approval.target_kind = 'SNAPSHOT_MEMBERSHIP'
                      AND approval.snapshot_id = NEW.snapshot_id
                      AND approval.metric_key = NEW.metric_key
                      AND approval.decision = 'APPROVE'
                      AND approval.effective_from <= run_row.data_cutoff_at
                      AND (approval.effective_until IS NULL OR run_row.data_cutoff_at < approval.effective_until)
               ) THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_registry_metric_membership',
                    MESSAGE='Run metric must match an approved Membership in its ACTIVE Snapshot';
            END IF;
            IF NEW.mapping_version_id IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM registry_approvals approval
                WHERE approval.target_kind = 'MAPPING_VERSION'
                  AND approval.mapping_version_id = NEW.mapping_version_id
                  AND approval.decision = 'APPROVE'
                  AND approval.effective_from <= run_row.data_cutoff_at
                  AND (approval.effective_until IS NULL OR run_row.data_cutoff_at < approval.effective_until)
            ) THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_registry_metric_mapping_approval',
                    MESSAGE='Run mapping requires an effective approval for its exact mapping version';
            END IF;
            IF EXISTS (
                SELECT 1
                FROM registry_snapshot_policy_refs policy_ref
                WHERE policy_ref.snapshot_id = NEW.snapshot_id
                  AND policy_ref.metric_key = NEW.metric_key
                  AND NOT EXISTS (
                      SELECT 1 FROM registry_approvals approval
                      JOIN policy_versions policy ON policy.id = approval.policy_version_id
                      WHERE approval.target_kind = 'POLICY_VERSION'
                        AND approval.policy_version_id = policy_ref.policy_version_id
                        AND approval.decision = 'APPROVE'
                        AND approval.effective_from <= run_row.data_cutoff_at
                        AND (approval.effective_until IS NULL OR run_row.data_cutoff_at < approval.effective_until)
                        AND policy.effective_from <= run_row.data_cutoff_at
                        AND (policy.effective_until IS NULL OR run_row.data_cutoff_at < policy.effective_until)
                  )
            ) THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_registry_metric_policy_approval',
                    MESSAGE='Run metric requires effective approvals for all pinned policy versions';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER trg_validate_feature_run_registry_metric
        BEFORE INSERT ON feature_run_registry_metrics FOR EACH ROW
        EXECUTE FUNCTION validate_feature_run_registry_metric()
    """)

    op.execute("""
        CREATE OR REPLACE FUNCTION validate_feature_fundamental_input() RETURNS trigger AS $$
        DECLARE run_row feature_runs%ROWTYPE;
        DECLARE observation fundamental_observations%ROWTYPE;
        BEGIN
            SELECT * INTO run_row FROM feature_runs WHERE id = NEW.feature_run_id;
            SELECT * INTO observation FROM fundamental_observations WHERE id = NEW.fundamental_observation_id;
            IF run_row.id IS NULL OR observation.id IS NULL OR observation.revision <> NEW.revision THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_fundamental_inputs_trigger_integrity',
                    MESSAGE='feature input run, observation, or revision is invalid';
            END IF;
            IF run_row.registry_snapshot_id IS NULL AND observation.pit_mode = 'HISTORICAL' THEN
                IF observation.pit_usable_at IS NULL OR observation.pit_usable_at > run_row.data_cutoff_at THEN
                    RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_fundamental_inputs_trigger_integrity',
                        MESSAGE='historical observation is not PIT-usable by feature cutoff';
                END IF;
            ELSIF observation.pit_mode = 'OBSERVED' AND observation.available_at > run_row.data_cutoff_at THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_fundamental_inputs_trigger_integrity',
                    MESSAGE='observed data was not acquired by feature cutoff';
            END IF;
            IF observation.asset_id IS NOT NULL AND observation.asset_id <> run_row.asset_id THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_fundamental_inputs_trigger_integrity',
                    MESSAGE='observation belongs to a different asset';
            END IF;
            IF observation.asset_id IS NULL AND NOT EXISTS (
                SELECT 1 FROM fundamental_entity_assets mapping
                WHERE mapping.fundamental_entity_id = observation.fundamental_entity_id
                  AND mapping.asset_id = run_row.asset_id
                  AND mapping.valid_from <= run_row.data_cutoff_at
                  AND (mapping.valid_to IS NULL OR run_row.data_cutoff_at < mapping.valid_to)
            ) THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_fundamental_inputs_trigger_integrity',
                    MESSAGE='issuer observation has no valid asset mapping at feature cutoff';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE FUNCTION validate_feature_run_metric_observation_input() RETURNS trigger AS $$
        DECLARE run_row feature_runs%ROWTYPE;
        DECLARE observation fundamental_observations%ROWTYPE;
        DECLARE assessment fundamental_observation_pit_assessments%ROWTYPE;
        BEGIN
            SELECT * INTO run_row FROM feature_runs WHERE id = NEW.feature_run_id;
            SELECT * INTO observation FROM fundamental_observations WHERE id = NEW.observation_id;
            IF run_row.id IS NULL OR run_row.registry_snapshot_id IS NULL
               OR observation.id IS NULL OR observation.revision <> NEW.observation_revision THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_metric_observation_identity',
                    MESSAGE='Registry metric input must match a pinned run and immutable Observation revision';
            END IF;
            IF observation.asset_id IS NOT NULL AND observation.asset_id <> run_row.asset_id THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_metric_observation_entity',
                    MESSAGE='Registry Observation belongs to a different Asset';
            END IF;
            IF observation.asset_id IS NULL AND NOT EXISTS (
                SELECT 1 FROM fundamental_entity_assets mapping
                WHERE mapping.fundamental_entity_id = observation.fundamental_entity_id
                  AND mapping.asset_id = run_row.asset_id
                  AND mapping.valid_from <= run_row.data_cutoff_at
                  AND (mapping.valid_to IS NULL OR run_row.data_cutoff_at < mapping.valid_to)
            ) THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_metric_observation_entity',
                    MESSAGE='Registry issuer Observation has no valid Asset mapping at the run cutoff';
            END IF;
            IF observation.pit_mode = 'HISTORICAL' THEN
                IF NEW.pit_assessment_id IS NULL THEN
                    RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_metric_observation_pit',
                        MESSAGE='Historical Registry input requires a pinned PIT assessment';
                END IF;
                SELECT * INTO assessment FROM fundamental_observation_pit_assessments
                WHERE id = NEW.pit_assessment_id;
                IF assessment.status IS DISTINCT FROM 'ELIGIBLE'
                   OR assessment.observation_id IS DISTINCT FROM NEW.observation_id
                   OR assessment.observation_revision IS DISTINCT FROM NEW.observation_revision
                   OR assessment.pit_usable_at IS NULL
                   OR assessment.pit_usable_at > run_row.data_cutoff_at
                   OR NOT EXISTS (
                       SELECT 1 FROM registry_approvals approval
                       JOIN policy_versions policy ON policy.id = approval.policy_version_id
                       WHERE approval.target_kind = 'POLICY_VERSION'
                         AND approval.policy_version_id = assessment.policy_version_id
                         AND approval.decision = 'APPROVE'
                         AND policy.policy_type = 'PIT'
                           AND policy.effective_from <= run_row.data_cutoff_at
                           AND (policy.effective_until IS NULL OR run_row.data_cutoff_at < policy.effective_until)
                         AND approval.effective_from <= run_row.data_cutoff_at
                         AND (approval.effective_until IS NULL OR run_row.data_cutoff_at < approval.effective_until)
                   ) THEN
                    RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_metric_observation_pit',
                        MESSAGE='Historical Registry input is not eligible by the Feature Run cutoff';
                END IF;
            ELSIF NEW.pit_assessment_id IS NOT NULL OR observation.available_at > run_row.data_cutoff_at THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_metric_observation_pit',
                    MESSAGE='Observed Registry input must use available_at and cannot carry a historical assessment';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER trg_validate_feature_run_metric_observation_input
        BEFORE INSERT ON feature_run_metric_observation_inputs FOR EACH ROW
        EXECUTE FUNCTION validate_feature_run_metric_observation_input()
    """)
    op.execute("""
        CREATE FUNCTION require_registry_metric_input_bridge() RETURNS trigger AS $$
        DECLARE run_snapshot uuid;
        BEGIN
            SELECT registry_snapshot_id INTO run_snapshot FROM feature_runs WHERE id = NEW.feature_run_id;
            IF run_snapshot IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM feature_run_metric_observation_inputs bridge
                WHERE bridge.feature_run_id = NEW.feature_run_id
                  AND bridge.observation_id = NEW.fundamental_observation_id
                  AND bridge.observation_revision = NEW.revision
            ) THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_feature_run_registry_input_bridge_required',
                    MESSAGE='Registry-pinned Fundamental input requires a metric-role bridge row';
            END IF;
            RETURN NULL;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE CONSTRAINT TRIGGER trg_require_registry_metric_input_bridge
        AFTER INSERT ON feature_run_fundamental_inputs
        DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW EXECUTE FUNCTION require_registry_metric_input_bridge()
    """)
    op.execute("""
        CREATE FUNCTION require_evidence_for_registry_approval() RETURNS trigger AS $$
        BEGIN
            IF NEW.decision = 'APPROVE' AND NOT EXISTS (
                SELECT 1
                FROM registry_evidence_links link
                JOIN registry_evidence evidence ON evidence.id = link.evidence_record_id
                WHERE link.target_kind = 'APPROVAL'
                  AND link.approval_id = NEW.id
                  AND evidence.verification_status IN ('VERIFIED_OFFICIAL', 'VERIFIED_INTERNAL')
            ) THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_registry_approval_evidence_required',
                    MESSAGE='Approval requires verified evidence linked to the exact approval event';
            END IF;
            IF NEW.effective_from < NEW.decided_at AND NOT EXISTS (
                SELECT 1
                FROM registry_evidence_links link
                JOIN registry_evidence evidence ON evidence.id = link.evidence_record_id
                WHERE link.target_kind = 'APPROVAL'
                  AND link.approval_id = NEW.id
                  AND link.claim_key = 'RETROACTIVE_AUTHORIZATION'
                  AND evidence.verification_status IN ('VERIFIED_OFFICIAL', 'VERIFIED_INTERNAL')
            ) THEN
                RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_registry_retroactive_approval_evidence',
                    MESSAGE='Retroactive approval requires separately verified authorization evidence';
            END IF;
            RETURN NULL;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE CONSTRAINT TRIGGER trg_require_evidence_for_registry_approval
        AFTER INSERT ON registry_approvals
        DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW EXECUTE FUNCTION require_evidence_for_registry_approval()
    """)


def downgrade() -> None:
    raise RuntimeError(
        "Fundamental Registry versions and audit history are forward-only; "
        "preserve all Registry records and Feature Run references."
    )
