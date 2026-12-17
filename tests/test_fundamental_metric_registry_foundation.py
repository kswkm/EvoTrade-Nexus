import pytest
from sqlalchemy import CheckConstraint

from app.db.base import Base
from app.db.models import FeatureRunRecord, RegistryApprovalRecord, RegistrySnapshotLifecycleEventRecord
from app.services.fundamental_metric_registry_repository import (
    RegistryGovernanceUnavailable,
    append_snapshot_lifecycle_event,
    record_approval,
)
from app.services.registry_snapshot_hash import (
    RegistrySnapshotHashUnavailable,
    compute_registry_snapshot_hash,
)


REGISTRY_TABLES = {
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
    "registry_evidence_links",
    "registry_snapshot_lifecycle_events",
    "fundamental_observation_pit_assessments",
    "feature_run_registry_metrics",
    "feature_run_metric_observation_inputs",
    "feature_run_derived_metric_inputs",
}


def test_frozen_registry_tables_are_registered_without_seed_data():
    assert REGISTRY_TABLES <= set(Base.metadata.tables)
    assert len(REGISTRY_TABLES) == 19


def test_price_feature_run_registry_references_remain_optional():
    assert FeatureRunRecord.__table__.c.registry_snapshot_id.nullable
    assert FeatureRunRecord.__table__.c.replay_of_run_id.nullable


def test_effective_scope_uses_half_open_aware_timestamp_fields():
    approval = RegistryApprovalRecord.__table__
    assert approval.c.decided_at.type.timezone
    assert approval.c.effective_from.type.timezone
    assert approval.c.effective_until.type.timezone
    checks = {
        constraint.name: str(constraint.sqltext)
        for constraint in approval.constraints
        if isinstance(constraint, CheckConstraint)
    }
    assert "effective_until > effective_from" in checks["ck_registry_approvals_effective_range"]
    assert "effective_from IS NOT NULL" in checks[
        "ck_registry_approvals_approval_requires_effective_from"
    ]


def test_snapshot_hash_and_governance_writes_fail_closed():
    with pytest.raises(RegistrySnapshotHashUnavailable):
        compute_registry_snapshot_hash({"manifest_schema_version": "v1"})
    with pytest.raises(RegistryGovernanceUnavailable, match="trusted authentication"):
        record_approval(RegistryApprovalRecord())
    with pytest.raises(RegistryGovernanceUnavailable, match="trusted authentication"):
        append_snapshot_lifecycle_event(RegistrySnapshotLifecycleEventRecord())
