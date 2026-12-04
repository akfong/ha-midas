"""Test the MIDAS sensors."""

# ruff: noqa: S101

# TODO test update loop (sensor updates right on the next rate start)
# TODO test that when no active tariffs the coordinator gets historical data

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.midas.api import IntegrationMidasApiClient
from custom_components.midas.const import CONF_RATEIDS, DOMAIN
from custom_components.midas.coordinator import MidasDataUpdateCoordinator
from custom_components.midas.sensor import SENSOR_DESCRIPTIONS, MidasPriceSensor

from .test_coordinator import HEALTHY_RATE_ID, _rate_info

TEST_PRICE = 0.12345


def _sensor(
    hass: HomeAssistant, *, with_tariff: bool, last_update_success: bool
) -> MidasPriceSensor:
    """Build the current price sensor over a coordinator in the given state."""
    entry = MockConfigEntry(
        title="MIDAS", domain=DOMAIN, data={CONF_RATEIDS: [HEALTHY_RATE_ID]}
    )
    entry.add_to_hass(hass)
    coordinator = MidasDataUpdateCoordinator(
        hass=hass, client=IntegrationMidasApiClient(hass=hass)
    )
    coordinator.config_entry = entry
    coordinator.data = {
        HEALTHY_RATE_ID: _rate_info(HEALTHY_RATE_ID, with_tariff=with_tariff)
    }
    coordinator.last_update_success = last_update_success
    current = next(d for d in SENSOR_DESCRIPTIONS if d.key == "current")
    return MidasPriceSensor(
        coordinator=coordinator, description=current, rate_id=HEALTHY_RATE_ID
    )


async def test_sensor_stays_available_after_a_failed_refresh(
    hass: HomeAssistant,
) -> None:
    """A failed hourly refresh does not hide a price that is still known."""
    sensor = _sensor(hass, with_tariff=True, last_update_success=False)
    assert sensor.available
    assert sensor.native_value == TEST_PRICE


async def test_sensor_unavailable_without_a_current_tariff(
    hass: HomeAssistant,
) -> None:
    """With no tariff covering now the sensor is unavailable."""
    sensor = _sensor(hass, with_tariff=False, last_update_success=True)
    assert not sensor.available
    assert sensor.native_value is None
