from datetime import datetime
from typing import NoReturn
from uuid import UUID

from sqlalchemy.orm import Session

from app.db.models import (
    RegistryApprovalRecord,
    RegistrySnapshotLifecycleEventRecord,
    RegistrySnapshotRecord,
)
from app.services.registry_snapshot_hash import CANONICALIZATION_PROFILE, HASH_ALGORITHM


class RegistryGovernanceUnavailable(RuntimeError):
    """Raised when an approval or lifecycle action lacks trusted authorization."""


def create_draft_snapshot(
    session: Session,
    *,
    registry_id: UUID,
    snapshot_version: str,
    manifest_schema_version: str,
    created_at: datetime,
    release_note: str | None = None,
) -> UUID:
    if created_at.tzinfo is None or created_at.utcoffset() is None:
        raise ValueError("created_at must be timezone-aware")
    if not snapshot_version.strip() or not manifest_schema_version.strip():
        raise ValueError("snapshot and manifest schema versions must be non-empty")

    record = RegistrySnapshotRecord(
        registry_id=registry_id,
        snapshot_version=snapshot_version,
        manifest_schema_version=manifest_schema_version,
        canonicalization_profile=CANONICALIZATION_PROFILE,
        hash_algorithm=HASH_ALGORITHM,
        snapshot_hash=None,
        release_note=release_note,
        created_at=created_at,
    )
    session.add(record)
    session.flush()
    return record.id


def record_approval(approval: RegistryApprovalRecord) -> NoReturn:
    del approval
    raise RegistryGovernanceUnavailable(
        "Registry approval writes are disabled until trusted authentication "
        "and target-scoped authorization are configured."
    )


def append_snapshot_lifecycle_event(
    event: RegistrySnapshotLifecycleEventRecord,
) -> NoReturn:
    del event
    raise RegistryGovernanceUnavailable(
        "Snapshot lifecycle writes are disabled until trusted authentication "
        "and target-scoped authorization are configured."
    )
