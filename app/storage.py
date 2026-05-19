from __future__ import annotations

import sqlite3
import threading
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path


class SQLiteRepository:
    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._lock = threading.Lock()
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _initialize(self) -> None:
        with sqlite3.connect(self._db_path) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS telemetry_summary (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    filename TEXT NOT NULL,
                    average_value REAL NOT NULL,
                    outlier_count INTEGER NOT NULL,
                    processed_at TEXT NOT NULL,
                    content_hash TEXT
                )
                """
            )
            # Migrate existing tables that pre-date the content_hash column.
            try:
                connection.execute(
                    "ALTER TABLE telemetry_summary ADD COLUMN content_hash TEXT"
                )
            except sqlite3.OperationalError:
                pass  # column already exists
            # Index makes hash lookups O(1) regardless of table size.
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_content_hash"
                " ON telemetry_summary(content_hash)"
            )
            connection.commit()

    def insert_summary(
        self,
        filename: str,
        average_value: float,
        outlier_count: int,
        processed_at: datetime | None = None,
        content_hash: str | None = None,
    ) -> None:
        timestamp = processed_at or datetime.now(timezone.utc)
        self.insert_summaries(
            [(filename, average_value, outlier_count, timestamp, content_hash)],
        )

    def hash_exists(self, content_hash: str) -> bool:
        """Single indexed lookup — O(1) cost regardless of table size."""
        with sqlite3.connect(self._db_path) as connection:
            row = connection.execute(
                "SELECT 1 FROM telemetry_summary WHERE content_hash = ? LIMIT 1",
                (content_hash,),
            ).fetchone()
        return row is not None

    def insert_summaries(
        self,
        summaries: Sequence[tuple[str, float, int, datetime] | tuple[str, float, int, datetime, str | None]],
    ) -> None:
        if not summaries:
            return

        normalized_rows: list[tuple[str, float, int, datetime, str | None]] = []
        for summary in summaries:
            if len(summary) == 4:
                filename, average_value, outlier_count, processed_at = summary
                normalized_rows.append((filename, average_value, outlier_count, processed_at, None))
            elif len(summary) == 5:
                filename, average_value, outlier_count, processed_at, content_hash = summary
                normalized_rows.append((filename, average_value, outlier_count, processed_at, content_hash))
            else:
                raise ValueError("Each summary must contain 4 or 5 values")

        with self._lock:
            with sqlite3.connect(self._db_path) as connection:
                connection.executemany(
                    """
                    INSERT INTO telemetry_summary (
                        filename,
                        average_value,
                        outlier_count,
                        processed_at,
                        content_hash
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            filename,
                            average_value,
                            outlier_count,
                            processed_at.isoformat(),
                            content_hash,
                        )
                        for filename, average_value, outlier_count, processed_at, content_hash in normalized_rows
                    ],
                )
                connection.commit()
