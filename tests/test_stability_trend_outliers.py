from datetime import datetime, timezone
from unittest.mock import patch

import pytest

from analysis.stability import analyze_by_time


def _analyze(daily_prices):
    history = [
        [f"Dec {day:02d} 2026 {hour:02d}: +0", price, "50"]
        for day, prices in enumerate(daily_prices, start=1)
        for hour, price in enumerate(prices)
    ]
    with patch("analysis.stability.datetime") as clock:
        clock.now.return_value = datetime(2026, 12, 15, tzinfo=timezone.utc)
        return analyze_by_time(history, currency="CNY", current_price=2.0)


CLEAN_WEEK = [[2.00], [2.01], [1.99], [2.02], [2.00], [2.01], [2.02]]
SPIKE_WEEK = CLEAN_WEEK[:2] + [[1.99, 22.00]] + CLEAN_WEEK[3:]


@pytest.mark.parametrize("outlier", [22.00, 0.10])
def test_hourly_outlier_preserves_clean_trend(outlier):
    clean = _analyze(CLEAN_WEEK)
    filtered = _analyze(CLEAN_WEEK[:2] + [[1.99, outlier]] + CLEAN_WEEK[3:])

    assert clean["status"] == "STABLE"
    assert clean["is_stable"]
    assert filtered["slope"] == clean["slope"]
    assert filtered["r_squared"] == clean["r_squared"]
    assert filtered["status"] == clean["status"]
    assert filtered["is_stable"]


def test_ema_and_bollinger_bands_keep_the_raw_daily_means():
    report = _analyze(SPIKE_WEEK)

    # The third day's raw mean is (1.99 + 22.00) / 2.
    assert report["ma7"] == 2.80
    assert report["ma30"] == 2.50
    assert report["bb_lower"] == -5.05
    assert report["bb_upper"] == 10.05


def test_consistent_decline_still_fails_stability():
    report = _analyze([[2.14], [2.12], [2.10], [2.08], [2.06], [2.04], [2.02]])

    assert report["slope"] == -0.02
    assert report["r_squared"] == 1.0
    assert report["status"] == "FALLING"
    assert not report["is_stable"]


def test_filtered_day_keeps_its_position_in_the_trend_window():
    report = _analyze([[2.14], [2.12], [20.0], [2.08], [2.06], [2.04], [2.02]])

    # The gap before 2.08 spans two daily steps of -0.02.
    assert report["slope"] == -0.02
    assert report["r_squared"] == 1.0
    assert report["status"] == "FALLING"


def test_trend_does_not_backfill_days_when_recent_dates_only_have_outliers():
    report = _analyze([[2.0, 2.0, 2.0]] * 7 + [[20.0], [20.0], [20.0]])

    assert report["status"] == "UNKNOWN"
    assert not report["is_stable"]
    assert "均价点仅4个" in report["msg"]
