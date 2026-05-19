from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from app.storage import SQLiteRepository


def test_insert_summary_writes_one_row(tmp_path: Path) -> None:
    db_path = tmp_path / "telemetry.db"
    repository = SQLiteRepository(db_path)

    repository.insert_summary("a.json", 12.5, 1)

    with sqlite3.connect(db_path) as connection:
        row = connection.execute(
            "SELECT filename, average_value, outlier_count FROM telemetry_summary"
        ).fetchone()

    assert row == ("a.json", 12.5, 1)


def test_insert_summaries_writes_multiple_rows(tmp_path: Path) -> None:
    db_path = tmp_path / "telemetry.db"
    repository = SQLiteRepository(db_path)
    now = datetime.now(timezone.utc)

    repository.insert_summaries(
        [
            ("a.json", 10.0, 0, now),
            ("b.json", 20.0, 2, now),
        ]
    )

    with sqlite3.connect(db_path) as connection:
        count = connection.execute("SELECT COUNT(*) FROM telemetry_summary").fetchone()[0]

    assert count == 2
