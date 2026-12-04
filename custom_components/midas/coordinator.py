"""DataUpdateCoordinator for MIDAS."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

from california_midasapi.exception import (
    MidasAuthenticationException,
    MidasException,
    MidasNotFoundException,
)
from california_midasapi.types import RateInfo
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import issue_registry
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, LOGGER
from .tariffs import get_current_tariffs

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .api import (
        IntegrationMidasApiClient,
    )
    from .data import IntegrationMidasConfigEntry


# https://developers.home-assistant.io/docs/integration_fetching_data#coordinated-single-api-poll-for-data-for-all-entities
class MidasDataUpdateCoordinator(DataUpdateCoordinator[dict[str, RateInfo]]):
    """Class to manage fetching data from the API."""

    config_entry: IntegrationMidasConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        client: IntegrationMidasApiClient,
    ) -> None:
        """Initialize."""
        self._client = client

        super().__init__(
            hass=hass,
            logger=LOGGER,
            name=DOMAIN,
            # Only get new data from the server at startup and every hour
            update_interval=timedelta(hours=1),
            always_update=True,
        )

    async def _async_update_data(self) -> dict[str, RateInfo]:
        """
        Get the newest set of rates.

        Each rate id is fetched on its own. When one fails but an earlier
        refresh already downloaded its tariffs, those are kept and the other
        rate ids still refresh, so one flaky request no longer takes every
        sensor down. With nothing to fall back on (first refresh, a mistyped
        rate id) or when every rate id fails, the update still fails.
        """
        previous = self.data or {}
        rate_ids = self.config_entry.runtime_data.rate_ids
        data: dict[str, RateInfo] = {}
        failures: dict[str, MidasException] = {}

        for rid in rate_ids:
            try:
                rate, tariffs = await self._async_fetch_rate(rid)
            except MidasAuthenticationException as exception:
                raise ConfigEntryAuthFailed(exception) from exception
            except MidasException as exception:
                if rid not in previous:
                    raise UpdateFailed(exception) from exception
                failures[rid] = exception
                rate = previous[rid]
                tariffs = get_current_tariffs(rate)
            data[rid] = rate
            self._update_no_tariffs_issue(rid, tariffs)

        if failures:
            if len(failures) == len(rate_ids):
                # Nothing refreshed. Fail the update so it is visible; the
                # coordinator keeps the previous data and the sensors keep
                # showing it while it still covers the current time.
                raise UpdateFailed(next(iter(failures.values())))
            for rid, exception in failures.items():
                LOGGER.warning(
                    "Could not refresh MIDAS rate %s, keeping the tariffs "
                    "downloaded earlier: %s",
                    rid,
                    exception,
                )

        # Update sensors immediately when we get new data
        self.async_update_listeners()
        return data

    async def _async_fetch_rate(self, rid: str) -> tuple[RateInfo, list]:
        """Fetch one rate id, falling back to historical rates if needed."""
        rate = await self._client.async_get_rate_data(rid)
        tariffs = get_current_tariffs(rate)

        # If there are no tariffs, repeat the same steps on the historical rates
        # During rate switches, utilities may move active rates to the
        #  historical table before they're actually over.
        if len(tariffs) == 0:
            # Deliberately wraps only the historical call. A rate id
            # that does not exist 404s on async_get_rate_data above,
            # and that must keep failing the update: widening this to
            # cover it would turn a mistyped rate id into a repair
            # telling the user their utility stopped publishing.
            try:
                rate = await self._client.async_get_historical_rate_data(rid)
                tariffs = get_current_tariffs(rate)
            except MidasNotFoundException as exception:
                # A rate id with no data in the requested window answers
                # 404. That means "no tariffs for this rate id" rather
                # than a failed update, so fall through to the repair
                # below instead of failing every other rate id too.
                # Any other error still propagates.
                LOGGER.debug(f"Historical rates for {rid} unavailable: {exception}")

        return rate, tariffs

    def _update_no_tariffs_issue(self, rid: str, tariffs: list) -> None:
        """Create or clear the repair for a rate id with no active tariffs."""
        if len(tariffs) == 0:
            issue_registry.async_create_issue(
                self.hass,
                DOMAIN,
                f"no_tarrifs_{rid.lower()}",
                is_fixable=False,
                is_persistent=False,
                severity=issue_registry.IssueSeverity.ERROR,
                translation_key="no_tariffs",
                translation_placeholders={"rid": rid},
            )
            LOGGER.debug(f"Rate ID {rid} has no active tariffs! An issue was created.")
        else:
            issue_registry.async_delete_issue(
                self.hass,
                DOMAIN,
                f"no_tarrifs_{rid.lower()}",
            )
