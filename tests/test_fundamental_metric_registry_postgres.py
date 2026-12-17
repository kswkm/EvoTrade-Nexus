from datetime import datetime, timezone
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError


@pytest.fixture
def postgres_registry_db(postgres_test_database):
    return postgres_test_database[1]


def _assert_rejected(session, statement, params, constraint_name):
    with pytest.raises(DBAPIError) as exc_info:
        with session.begin_nested():
            session.execute(text(statement), params)
    assert exc_info.value.orig.sqlstate == "23514"
    assert exc_info.value.orig.diag.constraint_name == constraint_name


def test_approval_lifecycle_and_unverified_hash_writes_are_denied(postgres_registry_db):
    with postgres_registry_db() as session:
        _assert_rejected(
            session,
            "INSERT INTO registry_approvals (id) VALUES (:id)",
            {"id": str(uuid4())},
            "ck_registry_approval_authority_disabled",
        )
        _assert_rejected(
            session,
            "INSERT INTO registry_snapshot_lifecycle_events (id) VALUES (:id)",
            {"id": str(uuid4())},
            "ck_registry_lifecycle_authority_disabled",
        )
        _assert_rejected(
            session,
            "INSERT INTO registry_snapshots (id, snapshot_hash) VALUES (:id, :digest)",
            {"id": str(uuid4()), "digest": "a" * 64},
            "ck_registry_snapshot_hash_unavailable",
        )
        _assert_rejected(
            session,
            "INSERT INTO registry_evidence (id, verification_status) VALUES (:id, 'VERIFIED_OFFICIAL')",
            {"id": str(uuid4())},
            "ck_registry_evidence_verifier_unavailable",
        )


def test_policy_effective_interval_requires_start_and_excludes_end(postgres_registry_db):
    now = datetime.now(timezone.utc)
    with postgres_registry_db() as session:
        _assert_rejected(
            session,
            """
            INSERT INTO policy_versions
                (id, policy_id, policy_type, policy_version, decision_content,
                 scope, effective_from, effective_until, created_at)
            VALUES
                (:id, 'P05', 'PIT', 'v1', 'candidate', 'draft', NULL, :end_at, :created_at)
            """,
            {"id": str(uuid4()), "end_at": now, "created_at": now},
            "ck_policy_versions_effective_range",
        )


def test_registry_snapshot_headers_are_append_only(postgres_registry_db):
    now = datetime.now(timezone.utc)
    registry_id = uuid4()
    snapshot_id = uuid4()
    with postgres_registry_db() as session:
        session.execute(
            text(
                """
                INSERT INTO metric_registries (id, registry_key, display_name, created_at)
                VALUES (:id, 'SEC_FUNDAMENTAL_TEST', 'Test Registry', :created_at)
                """
            ),
            {"id": str(registry_id), "created_at": now},
        )
        session.execute(
            text(
                """
                INSERT INTO registry_snapshots
                    (id, registry_id, snapshot_version, manifest_schema_version,
                     canonicalization_profile, hash_algorithm, snapshot_hash, created_at)
                VALUES
                    (:id, :registry_id, 'draft-1', 'v1',
                     'sec-fundamental-registry-manifest/v1', 'SHA-256', NULL, :created_at)
                """
            ),
            {"id": str(snapshot_id), "registry_id": str(registry_id), "created_at": now},
        )
        _assert_rejected(
            session,
            "UPDATE registry_snapshots SET release_note = 'changed' WHERE id = :id",
            {"id": str(snapshot_id)},
            "ck_registry_append_only",
        )


def test_registry_pinned_feature_run_cannot_start_without_active_snapshot(postgres_registry_db):
    now = datetime.now(timezone.utc)
    with postgres_registry_db() as session:
        _assert_rejected(
            session,
            """
            INSERT INTO feature_runs
                (id, asset_id, registry_snapshot_id, data_cutoff_at, timeframe, feed,
                 adjustment_type, code_version, calendar_version, status, started_at, completed_at)
            VALUES
                (:id, :asset_id, :snapshot_id, :cutoff, '1Day', 'test', 'raw',
                 'test', 'test', 'SUCCEEDED', :started_at, :completed_at)
            """,
            {
                "id": str(uuid4()),
                "asset_id": str(uuid4()),
                "snapshot_id": str(uuid4()),
                "cutoff": now,
                "started_at": now,
                "completed_at": now,
            },
            "ck_feature_run_registry_snapshot_active",
        )


def test_approved_membership_requires_an_exact_approval_event(postgres_registry_db):
    now = datetime.now(timezone.utc)
    registry_id = uuid4()
    snapshot_id = uuid4()
    definition_id = uuid4()
    with postgres_registry_db() as session:
        with pytest.raises(DBAPIError) as exc_info:
            with session.begin_nested():
                session.execute(
                    text(
                        """
                        INSERT INTO metric_registries (id, registry_key, display_name, created_at)
                        VALUES (:id, 'SEC_FUNDAMENTAL_TEST', 'Test Registry', :created_at)
                        """
                    ),
                    {"id": str(registry_id), "created_at": now},
                )
                session.execute(
                    text(
                        """
                        INSERT INTO registry_metrics (registry_id, metric_key, created_at)
                        VALUES (:registry_id, 'revenue', :created_at)
                        """
                    ),
                    {"registry_id": str(registry_id), "created_at": now},
                )
                session.execute(
                    text(
                        """
                        INSERT INTO metric_definition_versions
                            (id, registry_id, metric_key, definition_version, name, description,
                             accounting_meaning, value_origin, expected_unit_family, currency_rule,
                             period_type, sign_convention, entity_scope, context_dimension_scope,
                             filing_vintage_policy_requirement, created_at)
                        VALUES
                            (:id, :registry_id, 'revenue', 'v1', 'Revenue', 'candidate',
                             'candidate', 'REPORTED', 'CURRENCY', 'USD', 'DURATION', 'AS_REPORTED',
                             'issuer', 'consolidated', 'filing vintage', :created_at)
                        """
                    ),
                    {"id": str(definition_id), "registry_id": str(registry_id), "created_at": now},
                )
                session.execute(
                    text(
                        """
                        INSERT INTO registry_snapshots
                            (id, registry_id, snapshot_version, manifest_schema_version,
                             canonicalization_profile, hash_algorithm, created_at)
                        VALUES
                            (:id, :registry_id, 'draft-1', 'v1',
                             'sec-fundamental-registry-manifest/v1', 'SHA-256', :created_at)
                        """
                    ),
                    {"id": str(snapshot_id), "registry_id": str(registry_id), "created_at": now},
                )
                session.execute(
                    text(
                        """
                        INSERT INTO registry_snapshot_memberships
                            (snapshot_id, registry_id, metric_key, definition_version_id,
                             review_state, effective_from, created_at)
                        VALUES
                            (:snapshot_id, :registry_id, 'revenue', :definition_id,
                             'APPROVED', :effective_from, :created_at)
                        """
                    ),
                    {
                        "snapshot_id": str(snapshot_id),
                        "registry_id": str(registry_id),
                        "definition_id": str(definition_id),
                        "effective_from": now,
                        "created_at": now,
                    },
                )
                session.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
        assert exc_info.value.orig.sqlstate == "23514"
        assert exc_info.value.orig.diag.constraint_name == "ck_registry_membership_approval_required"
