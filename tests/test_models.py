from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.models import load_file_readings


def test_load_file_readings_parses_valid_payload(tmp_path: Path) -> None:
    data = [
        {"id": 1, "value": 25.4, "timestamp": "2026-03-17T10:00:00Z"},
        {"id": 2, "value": 26.1, "timestamp": "2026-03-17T10:01:00Z"},
    ]
    file_path = tmp_path / "sensor.json"
    file_path.write_text(json.dumps(data), encoding="utf-8")

    readings = load_file_readings(file_path)

    assert len(readings) == 2
    assert readings[0].id == 1
    assert readings[1].value == 26.1


def test_load_file_readings_raises_on_invalid_payload(tmp_path: Path) -> None:
    data = [{"id": 1, "value": "bad", "timestamp": "2026-03-17T10:00:00Z"}]
    file_path = tmp_path / "invalid.json"
    file_path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(ValidationError):
        load_file_readings(file_path)
