from __future__ import annotations

import asyncio
import json
import sqlite3
from pathlib import Path

from app.service import FileWatcher
from app.storage import SQLiteRepository


async def _run_watcher_until_file_moves(
    watcher: FileWatcher,
    destination_file: Path,
    timeout_seconds: float = 3.0,
) -> None:
    task = asyncio.create_task(watcher.run())
    try:
        deadline = asyncio.get_running_loop().time() + timeout_seconds
        while asyncio.get_running_loop().time() < deadline:
            if destination_file.exists():
                return
            await asyncio.sleep(0.05)
        raise AssertionError(f"Timed out waiting for file move: {destination_file}")
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


def test_watcher_end_to_end_persists_and_moves_file(tmp_path: Path) -> None:
    inbox = tmp_path / "inbox"
    processed = tmp_path / "processed"
    error = tmp_path / "error"
    db_path = tmp_path / "db" / "telemetry.db"

    db = SQLiteRepository(db_path)
    watcher = FileWatcher(
        inbox_dir=inbox,
        processed_dir=processed,
        error_dir=error,
        db=db,
        max_workers=2,
        poll_interval_seconds=0.1,
        moving_average_window=3,
        db_batch_size=1,
        db_flush_interval_seconds=0.1,
    )

    file_path = inbox / "sensor.json"
    file_path.write_text(
        json.dumps(
            [
                {"id": 1, "value": 25.4, "timestamp": "2026-03-17T10:00:00Z"},
                {"id": 2, "value": 26.1, "timestamp": "2026-03-17T10:01:00Z"},
                {"id": 3, "value": 24.8, "timestamp": "2026-03-17T10:02:00Z"},
                {"id": 4, "value": 85.0, "timestamp": "2026-03-17T10:03:00Z"},
            ]
        ),
        encoding="utf-8",
    )

    asyncio.run(_run_watcher_until_file_moves(watcher, processed / "sensor.json"))

    assert (processed / "sensor.json").exists()
    assert not (error / "sensor.json").exists()

    with sqlite3.connect(db_path) as connection:
        row = connection.execute(
            "SELECT filename, average_value, outlier_count FROM telemetry_summary"
        ).fetchone()

    assert row is not None
    assert row[0] == "sensor.json"
    assert isinstance(row[1], float)
    assert isinstance(row[2], int)
