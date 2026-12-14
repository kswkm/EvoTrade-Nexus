"""Immutable content-addressed storage for acquired provider payload bytes.

No network access is performed here. Callers must supply bytes they actually
received; this module never fabricates provider responses.
"""
from __future__ import annotations

import hashlib
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path


class RawPayloadStoreError(RuntimeError):
    """Raw payload could not be persisted or verified."""


@dataclass(frozen=True)
class StoredPayload:
    sha256: str
    uri: str
    byte_length: int


class LocalRawPayloadStore:
    def __init__(self, root: str | Path):
        self.root = Path(root).expanduser().resolve()

    def put(self, payload: bytes) -> StoredPayload:
        if not isinstance(payload, bytes):
            raise TypeError("payload must be bytes")
        digest = hashlib.sha256(payload).hexdigest()
        destination = self.root / "objects" / "sha256" / digest[:2] / digest
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.exists():
                self._verify(destination, digest, len(payload))
            else:
                fd, temp_name = tempfile.mkstemp(prefix=".incoming-", dir=destination.parent)
                temp = Path(temp_name)
                try:
                    with os.fdopen(fd, "wb") as stream:
                        stream.write(payload)
                        stream.flush()
                        os.fsync(stream.fileno())
                    try:
                        os.link(temp, destination)
                    except FileExistsError:
                        self._verify(destination, digest, len(payload))
                finally:
                    temp.unlink(missing_ok=True)
            self._verify(destination, digest, len(payload))
            return StoredPayload(digest, destination.as_uri(), len(payload))
        except Exception as exc:
            if isinstance(exc, RawPayloadStoreError):
                raise
            raise RawPayloadStoreError(f"raw payload write or verification failed: {exc}") from exc

    @staticmethod
    def _verify(path: Path, expected_hash: str, expected_length: int) -> None:
        hasher = hashlib.sha256()
        length = 0
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                hasher.update(chunk)
                length += len(chunk)
        if length != expected_length or hasher.hexdigest() != expected_hash:
            raise RawPayloadStoreError(f"stored payload verification failed: {path}")

    def find_orphans(self, referenced_hashes: set[str]) -> list[Path]:
        """List objects without DB references; never deletes or modifies them."""
        base = self.root / "objects" / "sha256"
        if not base.exists():
            return []
        return sorted(
            path for path in base.glob("[0-9a-f][0-9a-f]/*")
            if path.is_file() and path.name not in referenced_hashes
        )
