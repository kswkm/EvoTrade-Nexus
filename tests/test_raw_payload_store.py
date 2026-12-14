import hashlib

import pytest

from app.services.raw_payload_store import LocalRawPayloadStore, RawPayloadStoreError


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
