"""Immutable content-addressed storage for acquired provider payload bytes.

No network access is performed here. Callers must supply bytes they actually
received; this module never fabricates provider responses.
"""
from __future__ import annotations

import errno
import hashlib
import os
import re
import tempfile
import threading
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from app.core.config import Settings


class RawPayloadStoreError(RuntimeError):
    """Raw payload could not be persisted or verified."""


class RawPayloadQuotaExceededError(RawPayloadStoreError):
    """Writing the payload would exceed the configured storage quota."""


class RawPayloadStorageFullError(RawPayloadStoreError):
    """The underlying filesystem does not have enough space for a payload."""


@dataclass(frozen=True)
class StoredPayload:
    sha256: str
    uri: str
    byte_length: int


@dataclass(frozen=True)
class RawPayloadAudit:
    orphan_payloads: tuple[Path, ...]
    missing_payload_hashes: tuple[str, ...]
    corrupt_payload_hashes: tuple[str, ...]


_ROOT_LOCKS: dict[Path, threading.Lock] = {}
_ROOT_LOCKS_GUARD = threading.Lock()


@contextmanager
def _exclusive_store_lock(root: Path) -> Generator[None, None, None]:
    root.mkdir(parents=True, exist_ok=True)
    with _ROOT_LOCKS_GUARD:
        thread_lock = _ROOT_LOCKS.setdefault(root, threading.Lock())
    with thread_lock:
        lock_path = root / ".payload-store.lock"
        with lock_path.open("a+b") as lock_file:
            if os.name == "nt":
                import msvcrt

                lock_file.seek(0, os.SEEK_END)
                if lock_file.tell() == 0:
                    lock_file.write(b"\0")
                    lock_file.flush()
                lock_file.seek(0)
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_LOCK, 1)
                try:
                    yield
                finally:
                    lock_file.seek(0)
                    msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def _is_temporary_path(path: Path) -> bool:
    temporary_root = Path(tempfile.gettempdir()).resolve()
    try:
        path.relative_to(temporary_root)
        return True
    except ValueError:
        pass
    for part in path.parts:
        normalized = part.casefold()
        if normalized in {"tmp", "temp"} or normalized.startswith(
            ("pytest", ".pytest")
        ):
            return True
    return False


class LocalRawPayloadStore:
    def __init__(self, root: str | Path, *, max_bytes: int | None = None):
        if max_bytes is not None and (
            isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1
        ):
            raise ValueError("max_bytes must be a positive integer when configured")
        self.root = Path(root).expanduser().resolve()
        self.max_bytes = max_bytes

    @classmethod
    def from_settings(cls, settings: Settings) -> "LocalRawPayloadStore":
        configured_root = settings.sec_raw_payload_root.strip()
        if not configured_root:
            raise RawPayloadStoreError("SEC raw payload storage root is not configured")
        root = Path(configured_root).expanduser()
        if settings.app_env == "production":
            if not root.is_absolute():
                raise RawPayloadStoreError(
                    "SEC raw payload storage root must be absolute in production"
                )
            root = root.resolve()
            if _is_temporary_path(root):
                raise RawPayloadStoreError(
                    "temporary and pytest paths cannot be used for production payload storage"
                )
        return cls(root, max_bytes=settings.sec_raw_payload_max_bytes)

    def put(self, payload: bytes) -> StoredPayload:
        if not isinstance(payload, bytes):
            raise TypeError("payload must be bytes")
        digest = hashlib.sha256(payload).hexdigest()
        destination = self.root / "objects" / "sha256" / digest[:2] / digest
        try:
            with _exclusive_store_lock(self.root):
                if destination.exists():
                    self._verify(destination, digest, len(payload))
                    return StoredPayload(digest, destination.as_uri(), len(payload))
                if (
                    self.max_bytes is not None
                    and self._stored_bytes() + len(payload) > self.max_bytes
                ):
                    raise RawPayloadQuotaExceededError(
                        "raw payload storage quota would be exceeded"
                    )
                destination.parent.mkdir(parents=True, exist_ok=True)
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
        except OSError as exc:
            if exc.errno in {errno.ENOSPC, getattr(errno, "EDQUOT", None)} or getattr(
                exc, "winerror", None
            ) == 112:
                raise RawPayloadStorageFullError(
                    "raw payload filesystem is out of storage space"
                ) from exc
            raise RawPayloadStoreError(
                f"raw payload write or verification failed: {exc}"
            ) from exc
        except Exception as exc:
            if isinstance(exc, RawPayloadStoreError):
                raise
            raise RawPayloadStoreError(f"raw payload write or verification failed: {exc}") from exc

    def _stored_bytes(self) -> int:
        object_root = self.root / "objects"
        if not object_root.exists():
            return 0
        return sum(
            path.stat().st_size
            for path in object_root.rglob("*")
            if path.is_file()
        )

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

    def audit_payloads(self, referenced_objects: Mapping[str, int]) -> RawPayloadAudit:
        """Report orphan files and missing/corrupt references without modifying data."""
        for digest, byte_length in referenced_objects.items():
            if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise RawPayloadStoreError("referenced payload hash is invalid")
            if (
                isinstance(byte_length, bool)
                or not isinstance(byte_length, int)
                or byte_length < 0
            ):
                raise RawPayloadStoreError("referenced payload length is invalid")

        missing: list[str] = []
        corrupt: list[str] = []
        for digest, byte_length in referenced_objects.items():
            path = self.root / "objects" / "sha256" / digest[:2] / digest
            if not path.is_file():
                missing.append(digest)
                continue
            try:
                self._verify(path, digest, byte_length)
            except (OSError, RawPayloadStoreError):
                corrupt.append(digest)

        return RawPayloadAudit(
            orphan_payloads=tuple(
                self.find_orphans(set(referenced_objects))
            ),
            missing_payload_hashes=tuple(sorted(missing)),
            corrupt_payload_hashes=tuple(sorted(corrupt)),
        )
