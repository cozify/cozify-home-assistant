"""Valve platform for Cozify HUB (VALVE, STATE_VALVE)."""
from __future__ import annotations

from homeassistant.components.valve import ValveDeviceClass, ValveEntity, ValveEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import ExtraStoredData, RestoredExtraData, RestoreEntity

from .coordinator import CozifyHubCoordinator
from .entity import CozifyHubEntity, setup_device_platform

PARALLEL_UPDATES = 1


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    setup_device_platform(entry, async_add_entities, lambda c, device_id: (
        [CozifyHubValve(c, device_id)] if c.data["devices"][device_id].get("state_type") == "STATE_VALVE" else []))


def valve_position(raw: object, percent_scale: bool = False) -> int | None:
    """Home Assistant's position (0-100) from the hub's openPct: a fraction 0-1, or 0-100 for a valve that
    reports more than 1 (or when ``percent_scale`` says so)."""
    try:
        value = float(raw)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return max(0, min(100, round(value if percent_scale or value > 1 else value * 100)))


class PercentScaleEntity(CozifyHubEntity, RestoreEntity):
    """An entity that shows a valve's openPct and remembers, also over a restart, that the valve counts 0-100."""

    _percent_scale = False

    @property
    def extra_restore_state_data(self) -> ExtraStoredData:
        return RestoredExtraData({"percent_scale": self._percent_scale})

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # a valve that counted 0-100 still does after a restart, when it reports 1 (1 %, not fully open)
        if (last := await self.async_get_last_extra_data()) and last.as_dict().get("percent_scale") is True:
            self._percent_scale = True

    def _position(self, raw: object) -> int | None:
        if isinstance(raw, (int, float)) and raw > 1:
            self._percent_scale = True  # remembered: 1 on a valve that counts 0-100 is 1 %, not full
        return valve_position(raw, self._percent_scale)


class CozifyHubValve(PercentScaleEntity, ValveEntity):
    """A valve. The hub's openPct is documented as a fraction 0–1. A valve that reports more than 1 uses
    0–100 and is commanded in that scale. Open and close are positions 100 and 0, which Home Assistant sends
    through async_set_valve_position."""

    _attr_device_class = ValveDeviceClass.WATER
    _attr_reports_position = True
    _attr_supported_features = (
        ValveEntityFeature.OPEN | ValveEntityFeature.CLOSE | ValveEntityFeature.SET_POSITION
    )

    def __init__(self, coordinator: CozifyHubCoordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id)
        self._attr_unique_id = f"hub_{device_id}"
        self._attr_name = None  # the device name

    @property
    def current_valve_position(self) -> int | None:
        return self._position(self._device.get("open_fraction"))

    async def async_set_valve_position(self, position: int) -> None:
        await self._send(self.coordinator.api.set_valve_position(
            self._device_id, float(position) if self._percent_scale else position / 100))
