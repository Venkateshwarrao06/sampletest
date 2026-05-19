from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, RootModel


class SensorReading(BaseModel):
    id: int
    value: float
    timestamp: datetime


class SensorPayload(RootModel[list[SensorReading]]):
    pass


def load_file_readings(file_path: Path) -> list[SensorReading]:
    with file_path.open("r", encoding="utf-8") as file_handle:
        raw = json.load(file_handle)

    payload = SensorPayload.model_validate(raw)
    return payload.root
