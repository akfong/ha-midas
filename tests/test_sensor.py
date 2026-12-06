"""Test the MIDAS sensors."""

# ruff: noqa: S101

# TODO test update loop (sensor updates right on the next rate start)
# TODO test that when no active tariffs the coordinator gets historical data

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.midas.api import IntegrationMidasApiClient
from custom_components.midas.const import CONF_RATEIDS, DOMAIN
from custom_components.midas.coordinator import MidasDataUpdateCoordinator
from custom_components.midas.sensor import (
    DATA_FORECAST,
    FORECAST_HOURS,
    SENSOR_DESCRIPTIONS,
    MidasPriceSensor,
)

from .test_coordinator import HEALTHY_RATE_ID, _rate_info

TEST_PRICE = 0.12345


def _sensor(
    hass: HomeAssistant,
    *,
    with_tariff: bool,
    last_update_success: bool,
    key: str = "current",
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
    description = next(d for d in SENSOR_DESCRIPTIONS if d.key == key)
    return MidasPriceSensor(
        coordinator=coordinator, description=description, rate_id=HEALTHY_RATE_ID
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


async def test_current_price_sensor_publishes_24_hour_forecast(
    hass: HomeAssistant,
) -> None:
    """The current price sensor lists a price for each of the next 24 hours."""
    sensor = _sensor(hass, with_tariff=True, last_update_success=True)
    forecast = sensor.extra_state_attributes[DATA_FORECAST]
    assert len(forecast) == FORECAST_HOURS
    assert all(entry["price"] == TEST_PRICE for entry in forecast)


async def test_forecast_is_not_recorded(hass: HomeAssistant) -> None:
    """The forecast is left out of the recorder."""
    sensor = _sensor(hass, with_tariff=True, last_update_success=True)
    assert DATA_FORECAST in sensor._unrecorded_attributes  # noqa: SLF001


async def test_other_sensors_have_no_forecast(hass: HomeAssistant) -> None:
    """Only the current price sensor carries the forecast."""
    sensor = _sensor(hass, with_tariff=True, last_update_success=True, key="1hour")
    assert DATA_FORECAST not in sensor.extra_state_attributes
