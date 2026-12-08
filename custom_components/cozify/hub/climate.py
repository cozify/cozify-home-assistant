"""Climate platform for Cozify HUB: thermostats (CONTROL_TEMPERATURE, STATE_THERMOSTAT)."""
from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    ClimateEntity, ClimateEntityFeature, HVACAction, HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import CozifyHubCoordinator
from .entity import CozifyHubEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    coordinator: CozifyHubCoordinator = entry.runtime_data
    async_add_entities(
        CozifyHubClimate(coordinator, device_id)
        for device_id, device in coordinator.data["devices"].items()
        if device.get("state_type") == "STATE_THERMOSTAT"
    )


class CozifyHubClimate(CozifyHubEntity, ClimateEntity):
    """A thermostat. The hub has no modes or presets for thermostats: only the setpoint, and on/off
    when the thermostat has ON_OFF."""

    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_target_temperature_step = 0.5

    def __init__(self, coordinator: CozifyHubCoordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id)
        self._attr_unique_id = f"hub_{device_id}"
        self._attr_name = None  # the device name
        self._switchable = "ON_OFF" in self._device.get("capabilities", [])
        features = ClimateEntityFeature.TARGET_TEMPERATURE
        if self._switchable:
            features |= ClimateEntityFeature.TURN_ON | ClimateEntityFeature.TURN_OFF
            self._attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT]
        else:
            self._attr_hvac_modes = [HVACMode.HEAT]
        self._attr_supported_features = features

    @property
    def min_temp(self) -> float:
        return self._device.get("min_heat_limit") or 5.0

    @property
    def max_temp(self) -> float:
        return self._device.get("max_heat_limit") or 30.0

    @property
    def native_current_temperature(self) -> float | None:
        return self._device.get("temperature")

    @property
    def native_target_temperature(self) -> float | None:
        return self._device.get("target_temperature")

    @property
    def hvac_mode(self) -> HVACMode:
        if self._switchable and self._device.get("is_on") is False:
            return HVACMode.OFF
        return HVACMode.HEAT

    @property
    def hvac_action(self) -> HVACAction | None:
        if self.hvac_mode == HVACMode.OFF:
            return HVACAction.OFF
        demand = self._device.get("heating_demand")
        if demand is None:
            return None
        return HVACAction.HEATING if demand > 0 else HVACAction.IDLE

    async def async_set_temperature(self, **kwargs: Any) -> None:
        if (temp := kwargs.get(ATTR_TEMPERATURE)) is not None:
            await self._send(self.coordinator.api.set_target_temperature(self._device_id, temp))

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if not self._switchable:
            return
        api = self.coordinator.api
        await self._send(api.turn_off(self._device_id) if hvac_mode == HVACMode.OFF else api.turn_on(self._device_id))


# Home Assistant 2026.12 renamed the temperature members to native_*; the old names stop working in 2027.11.
# The older releases this integration supports know only the old names.
if not hasattr(ClimateEntity, "native_target_temperature"):
    CozifyHubClimate._attr_temperature_unit = UnitOfTemperature.CELSIUS
    CozifyHubClimate.current_temperature = CozifyHubClimate.native_current_temperature
    CozifyHubClimate.target_temperature = CozifyHubClimate.native_target_temperature
