from __future__ import annotations

from dataclasses import dataclass
from math import sqrt


@dataclass(slots=True)
class AnalysisResult:
    average_value: float
    moving_average: list[float]
    outlier_indices: list[int]


def moving_average(values: list[float], window_size: int = 3) -> list[float]:
    if window_size <= 0:
        raise ValueError("window_size must be greater than zero")
    if not values:
        return []

    result: list[float] = []
    running_sum = 0.0

    for index, value in enumerate(values):
        running_sum += value
        if index >= window_size:
            running_sum -= values[index - window_size]
        divisor = min(index + 1, window_size)
        result.append(running_sum / divisor)

    return result


def detect_outliers(values: list[float], std_factor: float = 2.0) -> list[int]:
    if not values:
        return []
    if std_factor <= 0:
        raise ValueError("std_factor must be greater than zero")

    mean_value = sum(values) / len(values)
    variance = sum((value - mean_value) ** 2 for value in values) / len(values)
    std_dev = sqrt(variance)

    if std_dev == 0:
        return []

    threshold = std_factor * std_dev
    return [
        index
        for index, value in enumerate(values)
        if abs(value - mean_value) > threshold
    ]


def analyze_values(values: list[float], window_size: int = 3) -> AnalysisResult:
    if not values:
        raise ValueError("values must not be empty")

    avg = sum(values) / len(values)
    return AnalysisResult(
        average_value=avg,
        moving_average=moving_average(values, window_size=window_size),
        outlier_indices=detect_outliers(values),
    )
