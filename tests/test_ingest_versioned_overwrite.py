"""AUTH-ZEN-002 P0-C: LAS overwrite must preserve the previous evidence (additive, atomic).

Before: overwrite=True did target_path.write_bytes(payload) — old bytes gone, no provenance.
After: the previous file is kept as a versioned sibling, the new file lands atomically, and a
failed write leaves the current file untouched. Synthetic files only.
"""

import threading

import pytest

from geox_mcp.tools.data import _versioned_atomic_write


def test_new_file_written_no_previous(tmp_path):
    t = tmp_path / "W1.las"
    prev = _versioned_atomic_write(t, b"v1")
    assert prev is None and t.read_bytes() == b"v1"


def test_overwrite_keeps_previous_version(tmp_path):
    t = tmp_path / "W1.las"
    t.write_bytes(b"old-evidence")
    prev = _versioned_atomic_write(t, b"new-evidence")
    assert t.read_bytes() == b"new-evidence"
    assert prev is not None and prev.read_bytes() == b"old-evidence"
    assert prev.parent == t.parent and prev.name.startswith("W1.v") and prev.suffix == ".las"


def test_failed_write_leaves_current_untouched(tmp_path, monkeypatch):
    t = tmp_path / "W1.las"
    t.write_bytes(b"current")
    import geox_mcp.tools.data as data

    def boom(*a, **k):
        raise OSError("disk full (synthetic)")

    monkeypatch.setattr(data.os, "replace", boom)
    with pytest.raises(OSError):
        _versioned_atomic_write(t, b"never-lands")
    assert t.read_bytes() == b"current"
    assert not [p for p in tmp_path.iterdir() if ".tmp-" in p.name]


def test_concurrent_overwrites_lose_no_version(tmp_path):
    t = tmp_path / "W1.las"
    t.write_bytes(b"v0")
    payloads = [f"v{i}".encode() for i in range(1, 9)]
    threads = [threading.Thread(target=_versioned_atomic_write, args=(t, p)) for p in payloads]
    [th.start() for th in threads]
    [th.join() for th in threads]
    everything = {p.read_bytes() for p in tmp_path.iterdir()}
    assert {b"v0", *payloads} <= everything  # every version survives somewhere
