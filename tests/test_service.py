from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.service import FileWatcher


class FakeDB:
    def __init__(self) -> None:
        self.calls: list[list[tuple[str, float, int, datetime]]] = []

    def insert_summaries(self, summaries: list[tuple[str, float, int, datetime]]) -> None:
        self.calls.append(summaries)


def _write_sensor_file(path: Path) -> None:
    path.write_text(
        json.dumps(
            [
                {"id": 1, "value": 10.0, "timestamp": "2026-03-17T10:00:00Z"},
                {"id": 2, "value": 11.0, "timestamp": "2026-03-17T10:01:00Z"},
                {"id": 3, "value": 9.0, "timestamp": "2026-03-17T10:02:00Z"},
            ]
        ),
        encoding="utf-8",
    )


def test_process_file_sync_moves_valid_file_to_processed(tmp_path: Path) -> None:
    inbox = tmp_path / "inbox"
    processed = tmp_path / "processed"
    error = tmp_path / "error"
    db = FakeDB()
    watcher = FileWatcher(inbox, processed, error, db)

    file_path = inbox / "ok.json"
    _write_sensor_file(file_path)

    summary = watcher._process_file_sync(file_path)

    assert summary[0] == "ok.json"
    assert summary[2] == 0
    assert not file_path.exists()
    assert (processed / "ok.json").exists()


def test_process_file_sync_moves_invalid_file_to_error(tmp_path: Path) -> None:
    inbox = tmp_path / "inbox"
    processed = tmp_path / "processed"
    error = tmp_path / "error"
    db = FakeDB()
    watcher = FileWatcher(inbox, processed, error, db)

    file_path = inbox / "bad.json"
    file_path.write_text("not-json", encoding="utf-8")

    with pytest.raises(Exception):
        watcher._process_file_sync(file_path)

    assert not file_path.exists()
    assert (error / "bad.json").exists()
    assert not (processed / "bad.json").exists()


def test_flush_pending_summaries_calls_db(tmp_path: Path) -> None:
    inbox = tmp_path / "inbox"
    processed = tmp_path / "processed"
    error = tmp_path / "error"
    db = FakeDB()
    watcher = FileWatcher(inbox, processed, error, db)

    pending = [("file.json", 10.5, 1, datetime.now(timezone.utc))]

    asyncio.run(watcher._flush_pending_summaries(worker_id=1, pending_summaries=pending))

    assert len(db.calls) == 1
    assert db.calls[0][0][0] == "file.json"
    assert pending == []
