"""Number platform for Cozify HUB: writable values of devices (setpoints, read/write values, volumes)."""
from __future__ import annotations

from typing import Any

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .controls import ControlDef, control_defs, device_command
from homeassistant.helpers.restore_state import ExtraStoredData, RestoredExtraData, RestoreEntity

from .coordinator import CozifyHubCoordinator
from .entity import CozifyHubEntity, setup_device_platform

PARALLEL_UPDATES = 1


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    def build(coordinator: CozifyHubCoordinator, device_id: str) -> list[CozifyHubNumber]:
        return [CozifyHubNumber(coordinator, device_id, d)
                for d in control_defs(set(coordinator.capabilities(device_id)), "number")]

    setup_device_platform(entry, async_add_entities, build)


WATER_MAXIMUM = 80      # °C: a boiler's or a water circuit's setpoint, not a room's


class CozifyHubNumber(CozifyHubEntity, NumberEntity, RestoreEntity):
    """A writable value of a device, from ``controls.CONTROL_DEFS``."""

    _water = False

    def __init__(self, coordinator: CozifyHubCoordinator, device_id: str, definition: ControlDef) -> None:
        super().__init__(coordinator, device_id)
        self._def = definition
        self._attr_unique_id = f"hub_{device_id}_set_{definition.key}"
        self._attr_translation_key = definition.translation_key
        self._attr_native_unit_of_measurement = definition.unit
        self._attr_native_step = definition.step
        self._attr_mode = NumberMode.BOX if definition.box else NumberMode.AUTO
        if definition.temperature:
            self._attr_device_class = NumberDeviceClass.TEMPERATURE

    @property
    def extra_restore_state_data(self) -> ExtraStoredData:
        return RestoredExtraData({"water": self._water})

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_extra_data()) and last.as_dict().get("water") is True:
            self._water = True

    @property
    def native_min_value(self) -> float:
        # the range never excludes the value the device has
        value = self.native_value
        return min(self._def.minimum, value) if self._def.temperature and value is not None else self._def.minimum

    @property
    def native_max_value(self) -> float:
        value = self.native_value
        if not self._def.temperature:
            return self._def.maximum
        # A temperature setpoint is not always a room's (a boiler is at 55 °C). One that has been above a room's range
        # keeps the wider range, also over a restart, so that a lowered setpoint can be raised again.
        if value is not None and value > self._def.maximum:
            self._water = True
        limit = WATER_MAXIMUM if self._water else self._def.maximum
        return limit if value is None else max(limit, value)

    @property
    def native_value(self) -> float | None:
        value = self._state.get(self._def.key)
        try:
            return None if value is None else float(value)
        except (TypeError, ValueError):
            return None

    async def async_set_native_value(self, value: float) -> None:
        out: float | int = int(value) if self._def.step >= 1 else float(value)
        await self._send(self.coordinator.api.device_command(
            [device_command(self._device_id, self._state, self._def.cap, **{self._def.key: out})]))
