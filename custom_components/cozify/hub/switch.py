"""Switch platform for Cozify HUB."""
from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import CozifyHubCoordinator
from .entity import CozifyHubEntity

PARALLEL_UPDATES = 1
OWN_PLATFORM = {"STATE_LIGHT", "STATE_SHUTTER", "STATE_THERMOSTAT", "STATE_VENTILATION", "STATE_VALVE", "STATE_HEATING"}


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                             async_add_entities: AddEntitiesCallback) -> None:
    coordinator: CozifyHubCoordinator = entry.runtime_data
    entities = []
    for device_id, device in coordinator.data["devices"].items():
        # sockets and relays; lights, shutters, thermostats and ventilation units have their own platforms
        if device.get("state_type") in OWN_PLATFORM or device_id in coordinator.han_links:
            continue
        if device.get("state_type") == "STATE_SOCKET" or "ON_OFF" in device.get("capabilities", []):
            entities.append(CozifyHubSwitch(coordinator, device_id))
    async_add_entities(entities)


class CozifyHubSwitch(CozifyHubEntity, SwitchEntity):
    """Cozify HUB switch."""

    def __init__(self, coordinator: CozifyHubCoordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id)
        self._attr_unique_id = f"hub_{device_id}"
        self._attr_name = None  # the device name

    @property
    def is_on(self) -> bool | None:
        return self._device.get("is_on")

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._send(self.coordinator.api.turn_on(self._device_id))

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._send(self.coordinator.api.turn_off(self._device_id))
