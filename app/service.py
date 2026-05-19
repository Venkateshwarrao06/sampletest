from __future__ import annotations

import asyncio
import hashlib
import logging
import shutil
from datetime import datetime, timezone
from pathlib import Path

from app.analysis import analyze_values
from app.models import load_file_readings
from app.storage import SQLiteRepository

LOGGER = logging.getLogger(__name__)


class FileWatcher:
    def __init__(
        self,
        inbox_dir: Path,
        processed_dir: Path,
        error_dir: Path,
        db: SQLiteRepository,
        duplicates_dir: Path | None = None,
        max_workers: int = 4,
        poll_interval_seconds: float = 0.5,
        moving_average_window: int = 3,
        queue_maxsize: int = 20_000,
        db_batch_size: int = 200,
        db_flush_interval_seconds: float = 1.0,
    ) -> None:
        self._inbox_dir = inbox_dir
        self._processed_dir = processed_dir
        self._error_dir = error_dir
        self._duplicates_dir = duplicates_dir or (processed_dir.parent / "duplicates")
        self._db = db
        self._max_workers = max(1, max_workers)
        self._poll_interval = poll_interval_seconds
        self._moving_average_window = moving_average_window
        self._queue_maxsize = max(1, queue_maxsize)
        self._db_batch_size = max(1, db_batch_size)
        self._db_flush_interval = max(0.1, db_flush_interval_seconds)

        self._queue: asyncio.Queue[tuple[Path, str]] = asyncio.Queue(maxsize=self._queue_maxsize)
        self._tracked_files: set[Path] = set()
        self._size_cache: dict[Path, int] = {}
        self._session_hashes: set[str] = set()

        self._inbox_dir.mkdir(parents=True, exist_ok=True)
        self._processed_dir.mkdir(parents=True, exist_ok=True)
        self._error_dir.mkdir(parents=True, exist_ok=True)
        self._duplicates_dir.mkdir(parents=True, exist_ok=True)

    async def run(self) -> None:
        LOGGER.info("Hash deduplication active (indexed DB lookup, no bulk pre-load)")

        scanner = asyncio.create_task(self._scan_loop(), name="scanner")
        workers = [
            asyncio.create_task(self._worker_loop(worker_id), name=f"worker-{worker_id}")
            for worker_id in range(self._max_workers)
        ]

        try:
            await asyncio.gather(scanner, *workers)
        except asyncio.CancelledError:
            scanner.cancel()
            for worker in workers:
                worker.cancel()
            await asyncio.gather(scanner, *workers, return_exceptions=True)
            raise

    async def _scan_loop(self) -> None:
        LOGGER.info("Watching inbox at %s", self._inbox_dir)
        while True:
            json_files = list(self._inbox_dir.glob("*.json"))
            active_files = set(json_files)

            stale_entries = [path for path in self._size_cache if path not in active_files]
            for path in stale_entries:
                self._size_cache.pop(path, None)

            for file_path in json_files:
                if file_path in self._tracked_files:
                    continue

                file_size = file_path.stat().st_size
                previous_size = self._size_cache.get(file_path)
                self._size_cache[file_path] = file_size

                # Wait for stable file size across two scans to avoid partial writes.
                if previous_size is None or previous_size != file_size:
                    continue

                content_hash = await asyncio.to_thread(self._compute_hash, file_path)
                is_duplicate = (
                    content_hash in self._session_hashes
                    or await asyncio.to_thread(self._db.hash_exists, content_hash)
                )
                if is_duplicate:
                    LOGGER.warning(
                        "Skipping duplicate file %s (hash %s already processed)",
                        file_path.name,
                        content_hash[:12],
                    )
                    self._move_file(file_path, self._duplicates_dir)
                    continue

                self._tracked_files.add(file_path)
                self._size_cache.pop(file_path, None)
                await self._queue.put((file_path, content_hash))
                LOGGER.info("Queued file %s", file_path.name)

            await asyncio.sleep(self._poll_interval)

    async def _worker_loop(self, worker_id: int) -> None:
        LOGGER.info("Worker %s started", worker_id)
        pending_summaries: list[tuple[str, float, int, datetime, str]] = []

        try:
            while True:
                try:
                    file_path, content_hash = await asyncio.wait_for(
                        self._queue.get(),
                        timeout=self._db_flush_interval,
                    )
                except asyncio.TimeoutError:
                    await self._flush_pending_summaries(worker_id, pending_summaries)
                    continue

                try:
                    summary = await asyncio.to_thread(
                        self._process_file_sync, file_path, content_hash
                    )
                    pending_summaries.append(summary)
                    if len(pending_summaries) >= self._db_batch_size:
                        await self._flush_pending_summaries(worker_id, pending_summaries)
                    LOGGER.info("Worker %s processed %s", worker_id, file_path.name)
                except Exception:
                    LOGGER.exception("Worker %s failed processing %s", worker_id, file_path.name)
                finally:
                    self._tracked_files.discard(file_path)
                    self._queue.task_done()
        except asyncio.CancelledError:
            await self._flush_pending_summaries(worker_id, pending_summaries)
            raise

    async def _flush_pending_summaries(
        self,
        worker_id: int,
        pending_summaries: list[tuple[str, float, int, datetime, str]],
    ) -> None:
        if not pending_summaries:
            return

        to_write = list(pending_summaries)
        pending_summaries.clear()
        await asyncio.to_thread(self._db.insert_summaries, to_write)
        LOGGER.info("Worker %s flushed %s summaries", worker_id, len(to_write))

    def _process_file_sync(
        self, file_path: Path, content_hash: str | None = None
    ) -> tuple[str, float, int, datetime, str | None]:
        processed_at = datetime.now(timezone.utc)
        try:
            readings = load_file_readings(file_path)
            values = [reading.value for reading in readings]
            analysis = analyze_values(values, window_size=self._moving_average_window)
            self._move_file(file_path, self._processed_dir)
            if content_hash:
                self._session_hashes.add(content_hash)
            return (
                file_path.name,
                analysis.average_value,
                len(analysis.outlier_indices),
                processed_at,
                content_hash,
            )
        except Exception:
            self._move_file(file_path, self._error_dir)
            raise

    @staticmethod
    def _compute_hash(file_path: Path) -> str:
        sha256 = hashlib.sha256()
        with file_path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                sha256.update(chunk)
        return sha256.hexdigest()

    @staticmethod
    def _move_file(file_path: Path, destination_dir: Path) -> None:
        destination = destination_dir / file_path.name
        if destination.exists():
            destination.unlink()
        shutil.move(str(file_path), str(destination))
