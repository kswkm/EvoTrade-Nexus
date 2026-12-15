import errno
import hashlib
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from app.core.config import Settings
from app.services.raw_payload_store import (
    LocalRawPayloadStore,
    RawPayloadQuotaExceededError,
    RawPayloadStorageFullError,
    RawPayloadStoreError,
)


def test_content_addressed_store_deduplicates_and_verifies(tmp_path):
    store = LocalRawPayloadStore(tmp_path)
    payload = b"synthetic test fixture only"
    first = store.put(payload)
    second = store.put(payload)
    assert first == second
    assert first.sha256 == hashlib.sha256(payload).hexdigest()
    assert first.byte_length == len(payload)
    assert len(list((tmp_path / "objects" / "sha256").glob("*/*"))) == 1


def test_corrupt_existing_object_fails_closed_without_overwrite(tmp_path):
    store = LocalRawPayloadStore(tmp_path)
    stored = store.put(b"original")
    from urllib.parse import unquote, urlparse
    from pathlib import Path

    path = Path(unquote(urlparse(stored.uri).path.lstrip("/")))
    path.write_bytes(b"corrupt")
    with pytest.raises(RawPayloadStoreError):
        store.put(b"original")
    assert path.read_bytes() == b"corrupt"


def test_orphan_discovery_is_read_only(tmp_path):
    store = LocalRawPayloadStore(tmp_path)
    payload = store.put(b"orphan fixture")
    before = store.find_orphans(set())
    assert len(before) == 1
    assert store.find_orphans({payload.sha256}) == []
    assert before[0].exists()


def test_payload_audit_reports_orphan_missing_and_corrupt_without_mutating(
    tmp_path,
):
    store = LocalRawPayloadStore(tmp_path)
    referenced = store.put(b"referenced fixture")
    orphan = store.put(b"orphan fixture")

    orphan_audit = store.audit_payloads(
        {referenced.sha256: referenced.byte_length}
    )
    assert orphan_audit.orphan_payloads[0].name == orphan.sha256
    assert orphan_audit.missing_payload_hashes == ()
    assert orphan_audit.corrupt_payload_hashes == ()

    referenced_path = (
        tmp_path
        / "objects"
        / "sha256"
        / referenced.sha256[:2]
        / referenced.sha256
    )
    referenced_path.write_bytes(b"damaged")
    corrupt_audit = store.audit_payloads(
        {referenced.sha256: referenced.byte_length}
    )
    assert corrupt_audit.corrupt_payload_hashes == (referenced.sha256,)
    assert referenced_path.read_bytes() == b"damaged"

    referenced_path.unlink()
    missing_audit = store.audit_payloads(
        {referenced.sha256: referenced.byte_length}
    )
    assert missing_audit.missing_payload_hashes == (referenced.sha256,)
    assert missing_audit.corrupt_payload_hashes == ()


def test_payload_audit_rejects_malformed_reference_metadata(tmp_path):
    store = LocalRawPayloadStore(tmp_path)
    with pytest.raises(RawPayloadStoreError, match="hash is invalid"):
        store.audit_payloads({"not-a-hash": 10})
    with pytest.raises(RawPayloadStoreError, match="length is invalid"):
        store.audit_payloads({"a" * 64: -1})


def test_storage_quota_rejects_new_payload_but_reuses_existing_object(tmp_path):
    store = LocalRawPayloadStore(tmp_path, max_bytes=8)
    original = store.put(b"12345678")

    assert store.put(b"12345678") == original
    with pytest.raises(RawPayloadQuotaExceededError, match="quota"):
        store.put(b"new")

    object_path = (
        tmp_path
        / "objects"
        / "sha256"
        / original.sha256[:2]
        / original.sha256
    )
    assert object_path.read_bytes() == b"12345678"
    assert len(list((tmp_path / "objects" / "sha256").glob("*/*"))) == 1


def test_storage_quota_is_atomic_across_store_instances(tmp_path):
    stores = [
        LocalRawPayloadStore(tmp_path, max_bytes=4),
        LocalRawPayloadStore(tmp_path, max_bytes=4),
    ]
    barrier = Barrier(2)

    def attempt_put(args):
        store, payload = args
        barrier.wait()
        try:
            store.put(payload)
            return "stored"
        except RawPayloadQuotaExceededError:
            return "rejected"

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(attempt_put, zip(stores, (b"one!", b"two!"))))

    assert sorted(results) == ["rejected", "stored"]
    assert sum(
        path.stat().st_size
        for path in (tmp_path / "objects").rglob("*")
        if path.is_file()
    ) == 4


def test_filesystem_out_of_space_is_reported_without_removing_existing_objects(
    tmp_path, monkeypatch
):
    store = LocalRawPayloadStore(tmp_path, max_bytes=64)
    original = store.put(b"existing")

    def fail_fsync(_fd):
        raise OSError(errno.ENOSPC, "disk full")

    monkeypatch.setattr("app.services.raw_payload_store.os.fsync", fail_fsync)
    with pytest.raises(RawPayloadStorageFullError, match="out of storage space"):
        store.put(b"new object")

    original_path = (
        tmp_path
        / "objects"
        / "sha256"
        / original.sha256[:2]
        / original.sha256
    )
    assert original_path.read_bytes() == b"existing"
    assert len(list((tmp_path / "objects" / "sha256").glob("*/*"))) == 1


def test_configured_production_payload_root_must_be_persistent_and_explicit(
    tmp_path,
):
    with pytest.raises(RawPayloadStoreError, match="not configured"):
        LocalRawPayloadStore.from_settings(
            Settings(_env_file=None, app_env="production")
        )

    with pytest.raises(RawPayloadStoreError, match="temporary and pytest"):
        LocalRawPayloadStore.from_settings(
            Settings(
                _env_file=None,
                app_env="production",
                sec_raw_payload_root=str(tmp_path / "pytest-payloads"),
            )
        )


def test_development_settings_allow_isolated_temporary_payload_root(tmp_path):
    settings = Settings(
        _env_file=None,
        app_env="testing",
        sec_raw_payload_root=str(tmp_path),
        sec_raw_payload_max_bytes=32,
    )
    store = LocalRawPayloadStore.from_settings(settings)
    assert store.root == tmp_path.resolve()
    assert store.max_bytes == 32
