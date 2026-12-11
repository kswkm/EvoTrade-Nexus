"""Pure, point-in-time price feature calculations over validated DB bar rows."""

from __future__ import annotations

import calendar
import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from statistics import mean, stdev
from typing import Sequence

from app.db.models import MarketBarRecord


FEATURE_VERSIONS = {
    "momentum_3m": 1,
    "momentum_6m": 1,
    "momentum_12m": 1,
    "volatility_daily_annualized": 1,
    "average_volume_20d": 1,
}
CODE_VERSION = "price-features-v1"
TRADING_CALENDAR_VERSION = "us-equity-holidays-v1"
ANNUALIZATION_SESSIONS = 252


@dataclass(frozen=True)
class FeatureValue:
    feature_key: str
    version: int
    value: float | None
    status: str
    quality: str
    source: str
    observation_start_at: datetime | None
    observation_end_at: datetime | None
    reason: str | None = None


class PriceFeatureInputError(ValueError):
    """The PIT market data set is invalid or mixes incompatible inputs."""


class PriceFeatureDataGap(PriceFeatureInputError):
    """A required exchange session is absent from an otherwise valid series."""


def _aware_utc(value: datetime, field: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise PriceFeatureInputError(f"{field} must be timezone-aware")
    return value.astimezone(timezone.utc)


def _add_months(value: date, months: int) -> date:
    month_index = value.year * 12 + value.month - 1 - months
    year, month_zero_based = divmod(month_index, 12)
    month = month_zero_based + 1
    return date(year, month, min(value.day, calendar.monthrange(year, month)[1]))


def _observed_holiday(day: date) -> date:
    if day.weekday() == 5:
        return day - timedelta(days=1)
    if day.weekday() == 6:
        return day + timedelta(days=1)
    return day


def _nth_weekday(year: int, month: int, weekday: int, occurrence: int) -> date:
    first = date(year, month, 1)
    offset = (weekday - first.weekday()) % 7
    return first + timedelta(days=offset + 7 * (occurrence - 1))


def _last_weekday(year: int, month: int, weekday: int) -> date:
    last = date(year, month, calendar.monthrange(year, month)[1])
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def _easter_sunday(year: int) -> date:
    # Gregorian computus; NYSE is closed on Good Friday.
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def _us_equity_holidays(year: int) -> set[date]:
    holidays = {
        _nth_weekday(year, 2, 0, 3),  # Washington's Birthday
        _easter_sunday(year) - timedelta(days=2),  # Good Friday
        _last_weekday(year, 5, 0),  # Memorial Day
        _observed_holiday(date(year, 7, 4)),
        _nth_weekday(year, 9, 0, 1),  # Labor Day
        _nth_weekday(year, 11, 3, 4),  # Thanksgiving
        _observed_holiday(date(year, 12, 25)),
    }
    new_year = date(year, 1, 1)
    if new_year.weekday() == 6:
        holidays.add(new_year + timedelta(days=1))
    elif new_year.weekday() < 5:
        holidays.add(new_year)
    if year >= 1998:
        holidays.add(_nth_weekday(year, 1, 0, 3))  # Martin Luther King Jr. Day
    if year >= 2022:
        holidays.add(_observed_holiday(date(year, 6, 19)))
    return holidays


def _sessions_between(start: date, end: date) -> list[date]:
    holidays = {day for year in range(start.year, end.year + 1) for day in _us_equity_holidays(year)}
    sessions: list[date] = []
    current = start
    while current <= end:
        if current.weekday() < 5 and current not in holidays:
            sessions.append(current)
        current += timedelta(days=1)
    return sessions


def _validate_bars(
    bars: Sequence[MarketBarRecord],
    *,
    asset_id,
    cutoff: datetime,
    feed: str,
    adjustment_type: str,
    timeframe: str,
    exchange: str,
) -> list[MarketBarRecord]:
    if exchange.upper() not in {"NASDAQ", "NYSE", "NYSEARCA", "ARCA"}:
        raise PriceFeatureInputError(f"unsupported or unknown US equity calendar: {exchange!r}")
    if timeframe != "1Day":
        raise PriceFeatureInputError("price features require daily (1Day) market bars")
    rows = list(bars)
    if not rows:
        return rows
    if any(bar.bar_at is None or bar.available_at is None or bar.revision is None for bar in rows):
        raise PriceFeatureInputError("market bar is missing PIT revision metadata")
    if any((bar.feed, bar.adjustment_type, bar.timeframe, bar.asset_id) != (feed, adjustment_type, timeframe, asset_id) for bar in rows):
        raise PriceFeatureInputError("market bars mix asset, feed, adjustment type, or timeframe")
    rows.sort(key=lambda bar: (_aware_utc(bar.bar_at, "bar_at"), _aware_utc(bar.available_at, "available_at"), bar.revision, bar.id))
    session_dates: list[date] = []
    for bar in rows:
        bar_at = _aware_utc(bar.bar_at, "bar_at")
        available_at = _aware_utc(bar.available_at, "available_at")
        if bar_at > cutoff or available_at > cutoff:
            raise PriceFeatureInputError("market bar is newer than the requested data cutoff")
        values = (bar.open, bar.high, bar.low, bar.close)
        if any(value is None or not math.isfinite(float(value)) or float(value) <= 0 for value in values):
            raise PriceFeatureInputError("market bar contains a missing, non-finite, or non-positive price")
        if float(bar.high) < max(float(bar.open), float(bar.close)) or float(bar.low) > min(float(bar.open), float(bar.close)) or float(bar.high) < float(bar.low):
            raise PriceFeatureInputError("market bar OHLC values are inconsistent")
        if bar.volume is None or isinstance(bar.volume, bool) or int(bar.volume) != bar.volume or bar.volume < 0:
            raise PriceFeatureInputError("market bar contains an invalid volume")
        # Alpaca daily bar timestamps retain the provider's session date in their UTC date component.
        session_day = bar_at.date()
        if session_day.weekday() >= 5 or session_day in _us_equity_holidays(session_day.year):
            raise PriceFeatureInputError(f"daily bar is dated on a US equity market holiday/weekend: {session_day}")
        if session_dates and session_day <= session_dates[-1]:
            raise PriceFeatureInputError("market bars contain duplicate or unordered trading sessions")
        session_dates.append(session_day)

    expected = _sessions_between(session_dates[0], session_dates[-1])
    if session_dates != expected:
        missing = sorted(set(expected) - set(session_dates))
        sample = ", ".join(day.isoformat() for day in missing[:5])
        raise PriceFeatureDataGap(f"market bars are missing expected trading sessions: {sample}")
    return rows


def _result(key: str, value: float | None, status: str, quality: str, source: str, start: datetime | None, end: datetime | None, reason: str | None = None) -> FeatureValue:
    return FeatureValue(key, FEATURE_VERSIONS[key], value, status, quality, source, start, end, reason)


def calculate_price_features(
    bars: Sequence[MarketBarRecord],
    *,
    asset_id,
    data_cutoff_at: datetime,
    feed: str,
    adjustment_type: str,
    timeframe: str,
    exchange: str,
) -> list[FeatureValue]:
    cutoff = _aware_utc(data_cutoff_at, "data_cutoff_at")
    keys = tuple(FEATURE_VERSIONS)
    try:
        rows = _validate_bars(
            bars,
            asset_id=asset_id,
            cutoff=cutoff,
            feed=feed,
            adjustment_type=adjustment_type,
            timeframe=timeframe,
            exchange=exchange,
        )
    except PriceFeatureDataGap as exc:
        return [_result(key, None, "DATA_GAP", "INVALID", "market_bars", None, None, str(exc)) for key in keys]
    except PriceFeatureInputError as exc:
        return [_result(key, None, "INVALID_DATA", "INVALID", "market_bars", None, None, str(exc)) for key in keys]

    if not rows:
        return [_result(key, None, "INSUFFICIENT_DATA", "UNAVAILABLE", "market_bars", None, None, "no PIT market bars are available") for key in keys]

    source = f"market_bars:{feed}:{adjustment_type}"
    last = rows[-1]
    end_day = last.bar_at.date()
    results: list[FeatureValue] = []

    for key, months in (("momentum_3m", 3), ("momentum_6m", 6), ("momentum_12m", 12)):
        anchor = _add_months(end_day, months=months)
        eligible = [bar for bar in rows if bar.bar_at.date() <= anchor]
        if not eligible:
            results.append(_result(key, None, "INSUFFICIENT_DATA", "UNAVAILABLE", source, rows[0].bar_at, last.bar_at, f"no trading session exists on or before the {months}-month anchor"))
            continue
        base = eligible[-1]
        value = float(last.close) / float(base.close) - 1.0
        results.append(_result(key, value, "CALCULATED", "VALID", source, base.bar_at, last.bar_at))

    if len(rows) < ANNUALIZATION_SESSIONS + 1:
        results.append(_result("volatility_daily_annualized", None, "INSUFFICIENT_DATA", "UNAVAILABLE", source, rows[0].bar_at, last.bar_at, "252 daily returns require 253 trading-session closes"))
    else:
        sample = rows[-(ANNUALIZATION_SESSIONS + 1):]
        log_returns = [math.log(float(right.close) / float(left.close)) for left, right in zip(sample, sample[1:])]
        volatility = stdev(log_returns) * math.sqrt(ANNUALIZATION_SESSIONS)
        results.append(_result("volatility_daily_annualized", volatility, "CALCULATED", "VALID", source, sample[0].bar_at, sample[-1].bar_at))

    if len(rows) < 20:
        results.append(_result("average_volume_20d", None, "INSUFFICIENT_DATA", "UNAVAILABLE", source, rows[0].bar_at, last.bar_at, "20 trading sessions are required"))
    else:
        sample = rows[-20:]
        results.append(_result("average_volume_20d", mean(float(bar.volume) for bar in sample), "CALCULATED", "VALID", source, sample[0].bar_at, sample[-1].bar_at))

    return results
