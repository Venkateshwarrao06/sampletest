from __future__ import annotations

import asyncio
from pathlib import Path

import app.main as main_module


class FakeDB:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path


class FakeWatcher:
    last_instance: "FakeWatcher | None" = None

    def __init__(self, **kwargs) -> None:  # type: ignore[no-untyped-def]
        self.kwargs = kwargs
        FakeWatcher.last_instance = self

    async def run(self) -> None:
        return None


def test_run_wires_env_values(monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("INBOX_DIR", str(tmp_path / "inbox"))
    monkeypatch.setenv("PROCESSED_DIR", str(tmp_path / "processed"))
    monkeypatch.setenv("ERROR_DIR", str(tmp_path / "error"))
    monkeypatch.setenv("DB_PATH", str(tmp_path / "db" / "telemetry.db"))
    monkeypatch.setenv("MAX_WORKERS", "7")
    monkeypatch.setenv("POLL_INTERVAL", "0.2")
    monkeypatch.setenv("MOVING_AVERAGE_WINDOW", "5")

    monkeypatch.setattr(main_module, "SQLiteRepository", FakeDB)
    monkeypatch.setattr(main_module, "FileWatcher", FakeWatcher)

    asyncio.run(main_module.run())

    instance = FakeWatcher.last_instance
    assert instance is not None
    assert instance.kwargs["max_workers"] == 7
    assert instance.kwargs["poll_interval_seconds"] == 0.2
    assert instance.kwargs["moving_average_window"] == 5
