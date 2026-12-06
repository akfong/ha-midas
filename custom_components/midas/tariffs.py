"""Tariff lookup helpers for MIDAS."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from california_midasapi.types import RateInfo, ValueInfoItem

# MIDAS publishes tariffs with whole-second end times, so a block that runs
# until the next one starts at 02:00:00 is published as ending at 01:59:59.
TARIFF_END_RESOLUTION = timedelta(seconds=1)


def get_active_tariffs(rate: RateInfo, when: datetime) -> list[ValueInfoItem]:
    """
    Return the tariffs active at `when`, treating each as [start, end + 1s).

    The library's RateInfo.GetActiveTariffs uses start < t < end, which leaves
    a gap of about a second at every boundary: from hh:59:59 until just after
    hh:00:00 no tariff is active. Anything that reads the price in that
    window, such as a coordinator refresh landing at hh:59:59.5, sees no
    tariff and the sensors go unavailable. Extending each tariff to the start
    of the second after its published end closes that gap without making
    neighbouring tariffs overlap.
    """
    timestamp = when.timestamp()
    return [
        tariff
        for tariff in rate.ValueInformation
        if tariff.GetStart().timestamp()
        <= timestamp
        < (tariff.GetEnd() + TARIFF_END_RESOLUTION).timestamp()
    ]


def get_current_tariffs(rate: RateInfo) -> list[ValueInfoItem]:
    """Return the tariffs active right now."""
    return get_active_tariffs(rate, datetime.now())  # noqa: DTZ005


def get_hourly_forecast(
    rate: RateInfo, start: datetime, hours: int
) -> list[dict[str, str | float | None]]:
    """
    Return the price at the start of each hour, for `hours` hours from `start`.

    `start` is rounded down to the top of its hour, so the first entry is the
    hour in progress. Each entry is {"start": ISO 8601 time, "price": value},
    with `start` kept in the timezone `start` was given in. An hour that no
    published tariff covers has a price of None, so the list always has
    `hours` entries and lines up hour for hour with another rate id's list.
    """
    first = start.replace(minute=0, second=0, microsecond=0)
    forecast: list[dict[str, str | float | None]] = []
    for hour in range(hours):
        when = first + timedelta(hours=hour)
        tariffs = get_active_tariffs(rate, when)
        forecast.append(
            {
                "start": when.isoformat(),
                "price": tariffs[0].Value if tariffs else None,
            }
        )
    return forecast
