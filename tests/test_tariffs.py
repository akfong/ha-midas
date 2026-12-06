"""Test the tariff lookup helpers."""

# ruff: noqa: S101

from datetime import UTC, datetime

import pytest
from california_midasapi.types import RateInfo, ValueInfoItem

from custom_components.midas.tariffs import get_active_tariffs, get_hourly_forecast


def _tariff(name: str, start: str, end: str) -> ValueInfoItem:
    """Build a tariff on 2026-12-04 running from `start` to `end` (UTC)."""
    return ValueInfoItem(
        ValueName=name,
        DateStart="2026-12-04",
        DateEnd="2026-12-04",
        DayStart="5",
        DayEnd="5",
        TimeStart=start,
        TimeEnd=end,
        Value=0.1,
        Unit="$/kWh",
    )


def _hourly_rate() -> RateInfo:
    """Two back to back hourly tariffs, published the way MIDAS does."""
    return RateInfo(
        RateID="USCA-TEST-TEST-0000",
        SystemTime_UTC="",
        RateName="Test Rate",
        RateType="TOU",
        Sector="Res",
        API_Url="",
        RatePlan_Url="",
        EndUse="All",
        AltRateName1="",
        AltRateName2="",
        SignalType="Electricity Rates",
        Description="",
        SignupCloseDate="",
        ValueInformation=[
            _tariff("First", "01:00:00", "01:59:59"),
            _tariff("Second", "02:00:00", "02:59:59"),
        ],
    )


@pytest.mark.parametrize(
    ("when", "expected"),
    [
        (datetime(2026, 12, 4, 1, 0, 0, tzinfo=UTC), "First"),
        (datetime(2026, 12, 4, 1, 30, 0, tzinfo=UTC), "First"),
        (datetime(2026, 12, 4, 1, 59, 59, tzinfo=UTC), "First"),
        # The refresh that blanked every sensor landed here.
        (datetime(2026, 12, 4, 1, 59, 59, 582406, tzinfo=UTC), "First"),
        (datetime(2026, 12, 4, 2, 0, 0, tzinfo=UTC), "Second"),
        (datetime(2026, 12, 4, 2, 0, 0, 1000, tzinfo=UTC), "Second"),
        (datetime(2026, 12, 4, 2, 59, 59, 999999, tzinfo=UTC), "Second"),
    ],
)
def test_no_gap_between_back_to_back_tariffs(when: datetime, expected: str) -> None:
    """Exactly one tariff is active at every moment across a boundary."""
    tariffs = get_active_tariffs(_hourly_rate(), when)
    assert [t.ValueName for t in tariffs] == [expected]


def test_library_lookup_has_the_gap() -> None:
    """
    Document the library behaviour this helper works around.

    RateInfo.GetActiveTariffs uses start < t < end, so the fraction of a
    second after a published end time matches no tariff at all.
    """
    when = datetime(2026, 12, 4, 1, 59, 59, 582406, tzinfo=UTC)
    assert _hourly_rate().GetActiveTariffs(when) == []
    assert len(get_active_tariffs(_hourly_rate(), when)) == 1


@pytest.mark.parametrize(
    "when",
    [
        datetime(2026, 12, 4, 0, 59, 59, 999999, tzinfo=UTC),
        datetime(2026, 12, 4, 3, 0, 0, tzinfo=UTC),
    ],
)
def test_outside_published_tariffs_is_empty(when: datetime) -> None:
    """Outside every published tariff there is still no active tariff."""
    assert get_active_tariffs(_hourly_rate(), when) == []


def test_hourly_forecast_lines_up_by_hour() -> None:
    """The forecast starts at the hour in progress and has one entry per hour."""
    rate = _hourly_rate()
    rate.ValueInformation[1].Value = 0.2
    start = datetime(2026, 12, 4, 0, 45, 12, tzinfo=UTC)

    forecast = get_hourly_forecast(rate, start, 4)

    assert forecast == [
        # 00:00 has no published tariff: the entry stays, with no price.
        {"start": "2026-12-04T00:00:00+00:00", "price": None},
        {"start": "2026-12-04T01:00:00+00:00", "price": 0.1},
        {"start": "2026-12-04T02:00:00+00:00", "price": 0.2},
        {"start": "2026-12-04T03:00:00+00:00", "price": None},
    ]
