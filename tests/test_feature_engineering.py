from __future__ import annotations

import math
from datetime import date, datetime, time, timedelta, timezone
from statistics import stdev
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.services.feature_engineering import (
    FEATURE_VERSIONS,
    _sessions_between,
    calculate_price_features,
)
from app.services import feature_repository
from app.services.persistence import PersistenceError


def _bars(count: int = 300):
    sessions = _sessions_between(date(2023, 1, 1), date(2025, 12, 31))[-count:]
    rows = []
    for index, day in enumerate(sessions):
        at = datetime.combine(day, time.min, tzinfo=timezone.utc)
        rows.append(SimpleNamespace(
            id=index + 1, asset_id=ASSET_ID, symbol="TEST", timeframe="1Day",
            feed="alpaca_default", adjustment_type="split", revision=1,
            bar_at=at, available_at=at + timedelta(hours=22), collected_at=at + timedelta(hours=22),
            open=100.0 + index, high=101.0 + index, low=99.0 + index,
            close=100.0 + index, volume=1000 + index * 10,
        ))
    return rows


ASSET_ID = uuid4()


def _calculate(rows, cutoff=None):
    cutoff = cutoff or (rows[-1].available_at + timedelta(days=1))
    return calculate_price_features(
        rows,
        asset_id=ASSET_ID,
        data_cutoff_at=cutoff,
        feed="alpaca_default",
        adjustment_type="split",
        timeframe="1Day",
        exchange="NASDAQ",
    )


def test_all_price_feature_formulas_and_units():
    rows = _bars(300)
    results = {result.feature_key: result for result in _calculate(rows)}
    assert set(results) == set(FEATURE_VERSIONS)

    last_day = rows[-1].bar_at.date()
    from app.services.feature_engineering import _add_months

    for key, months in (("momentum_3m", 3), ("momentum_6m", 6), ("momentum_12m", 12)):
        anchor = _add_months(last_day, months=months)
        base = [row for row in rows if row.bar_at.date() <= anchor][-1]
        assert results[key].value == pytest.approx(rows[-1].close / base.close - 1)
        assert results[key].status == "CALCULATED"
        assert results[key].quality == "VALID"

    vol_rows = rows[-253:]
    returns = [math.log(right.close / left.close) for left, right in zip(vol_rows, vol_rows[1:])]
    assert results["volatility_daily_annualized"].value == pytest.approx(stdev(returns) * math.sqrt(252))
    assert results["average_volume_20d"].value == pytest.approx(sum(row.volume for row in rows[-20:]) / 20)


def test_lookback_boundaries_use_prior_session_and_holidays_are_not_missing_sessions():
    rows = _bars(300)
    # Thanksgiving is an explicit exchange holiday; the following valid session is accepted.
    assert date(2024, 11, 27) in _sessions_between(date(2024, 11, 27), date(2024, 11, 29))
    assert date(2024, 11, 28) not in _sessions_between(date(2024, 11, 27), date(2024, 11, 29))
    assert date(2024, 11, 29) in _sessions_between(date(2024, 11, 27), date(2024, 11, 29))
    # The generated session series skips holidays and weekends without treating them as gaps.
    results = _calculate(rows)
    assert all(result.status == "CALCULATED" for result in results)
    assert date(1997, 1, 20) in _sessions_between(date(1997, 1, 20), date(1997, 1, 20))
    assert date(1998, 1, 19) not in _sessions_between(date(1998, 1, 19), date(1998, 1, 19))


def test_missing_expected_trading_session_is_a_data_gap():
    rows = _bars(300)
    del rows[-10]
    results = _calculate(rows)
    assert {result.status for result in results} == {"DATA_GAP"}
    assert all(result.value is None for result in results)


@pytest.mark.parametrize("field,value", [("close", 0), ("volume", -1), ("high", float("nan"))])
def test_invalid_price_or_volume_fails_closed(field, value):
    rows = _bars(260)
    setattr(rows[-1], field, value)
    results = _calculate(rows)
    assert {result.status for result in results} == {"INVALID_DATA"}
    assert all(result.value is None for result in results)


def test_future_availability_and_mixed_adjustments_fail_closed():
    rows = _bars(260)
    cutoff = rows[-1].available_at + timedelta(days=1)
    rows[-1].available_at += timedelta(days=2)
    assert {result.status for result in _calculate(rows, cutoff)} == {"INVALID_DATA"}

    rows = _bars(260)
    rows[-1].adjustment_type = "raw"
    assert {result.status for result in _calculate(rows)} == {"INVALID_DATA"}

    rows = _bars(260)
    rows[-1].feed = "different-feed"
    assert {result.status for result in _calculate(rows)} == {"INVALID_DATA"}


def test_insufficient_lookback_is_null_not_zero():
    rows = _bars(20)
    results = {result.feature_key: result for result in _calculate(rows)}
    assert results["momentum_12m"].status == "INSUFFICIENT_DATA"
    assert results["volatility_daily_annualized"].status == "INSUFFICIENT_DATA"
    assert results["average_volume_20d"].status == "CALCULATED"
    assert results["momentum_12m"].value is None


def test_feature_run_database_failure_is_not_reported_as_success(monkeypatch):
    def unavailable():
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(feature_repository, "SessionLocal", unavailable)
    with pytest.raises(PersistenceError, match="asset lookup"):
        feature_repository.run_price_feature_calculations(
            asset_id=ASSET_ID,
            data_cutoff_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
        )
