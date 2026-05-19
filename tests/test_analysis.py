from app.analysis import analyze_values, detect_outliers, moving_average


def test_moving_average_uses_window_size_three() -> None:
    values = [1.0, 2.0, 3.0, 4.0, 5.0]
    assert moving_average(values, window_size=3) == [1.0, 1.5, 2.0, 3.0, 4.0]


def test_detect_outliers_returns_index_of_extreme_value() -> None:
    values = [0.0, 0.0, 0.0, 0.0, 0.0, 10.0]
    assert detect_outliers(values) == [5]


def test_analyze_values_returns_expected_summary() -> None:
    values = [10.0, 10.0, 10.0, 10.0, 100.0, 10.0]
    result = analyze_values(values, window_size=2)

    assert round(result.average_value, 2) == 25.0
    assert result.moving_average == [10.0, 10.0, 10.0, 10.0, 55.0, 55.0]
    assert result.outlier_indices == [4]
