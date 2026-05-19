from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path

from app.service import FileWatcher
from app.storage import SQLiteRepository


def _env_path(name: str, default: str) -> Path:
    return Path(os.getenv(name, default)).resolve()


async def run() -> None:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    inbox = _env_path("INBOX_DIR", "./inbox")
    processed = _env_path("PROCESSED_DIR", "./processed")
    error = _env_path("ERROR_DIR", "./error")
    duplicates = _env_path("DUPLICATES_DIR", "./duplicates")
    db_path = _env_path("DB_PATH", "./db_data/telemetry.db")

    try:
        max_workers = max(1, int(os.getenv("MAX_WORKERS", "4")))
        poll_interval = float(os.getenv("POLL_INTERVAL", "0.5"))
        moving_window = max(1, int(os.getenv("MOVING_AVERAGE_WINDOW", "3")))
    except ValueError as e:
        logging.getLogger(__name__).error(f"Invalid environment configuration: {e}")
        raise

    db = SQLiteRepository(db_path)
    watcher = FileWatcher(
        inbox_dir=inbox,
        processed_dir=processed,
        error_dir=error,
        duplicates_dir=duplicates,
        db=db,
        max_workers=max_workers,
        poll_interval_seconds=poll_interval,
        moving_average_window=moving_window,
    )

    await watcher.run()


def main() -> None:
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        logging.getLogger(__name__).info("Service interrupted, shutting down")


if __name__ == "__main__":
    main()
