from collections.abc import Mapping
from typing import Protocol


CANONICALIZATION_PROFILE = "sec-fundamental-registry-manifest/v1"
HASH_ALGORITHM = "SHA-256"


class RegistrySnapshotHashUnavailable(RuntimeError):
    """Raised until a verified RFC 8785 implementation is selected."""


class RegistrySnapshotHasher(Protocol):
    def digest(self, manifest: Mapping[str, object], /) -> str:
        """Return the SHA-256 digest of the canonical manifest bytes."""


def compute_registry_snapshot_hash(
    manifest: Mapping[str, object],
) -> str:
    del manifest
    raise RegistrySnapshotHashUnavailable(
        "Snapshot hashing is disabled until a conforming JCS dependency "
        "passes the RFC 8785 test vectors."
    )
