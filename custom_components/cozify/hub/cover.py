"""Cover platform for Cozify HUB: shutters and blinds (SHUTTER, STATE_SHUTTER)."""
from __future__ import annotations

from typing import Any

from homeassistant.components.cover import (
    ATTR_POSITION, ATTR_TILT_POSITION, CoverDeviceClass, CoverEntity, CoverEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import CozifyHubCoordinator
from .entity import CozifyHubEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    coordinator: CozifyHubCoordinator = entry.runtime_data
    async_add_entities(
        CozifyHubCover(coordinator, device_id)
        for device_id, device in coordinator.data["devices"].items()
        if device.get("state_type") == "STATE_SHUTTER"
    )


class CozifyHubCover(CozifyHubEntity, CoverEntity):
    """A shutter. The hub's liftPct is 0 when open and 100 when closed; Home Assistant's position is
    the other way round."""

    _attr_device_class = CoverDeviceClass.SHUTTER

    def __init__(self, coordinator: CozifyHubCoordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id)
        self._attr_unique_id = f"hub_{device_id}"
        self._attr_name = None  # the device name
        caps = self._device.get("capabilities", [])
        self._has_lift = "LIFT" in caps
        features = CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE
        if self._has_lift:
            features |= CoverEntityFeature.SET_POSITION
        if "TILT" in caps:
            features |= CoverEntityFeature.SET_TILT_POSITION
        self._attr_supported_features = features

    @property
    def current_cover_position(self) -> int | None:
        lift = self._device.get("lift_pct")
        return None if lift is None else 100 - int(lift)

    @property
    def current_cover_tilt_position(self) -> int | None:
        tilt = self._device.get("tilt_pct")
        return None if tilt is None else int(tilt)

    @property
    def is_closed(self) -> bool | None:
        if (pos := self.current_cover_position) is not None:
            return pos == 0
        is_on = self._device.get("is_on")
        return None if is_on is None else not is_on

    async def _open(self, is_open: bool) -> None:
        api = self.coordinator.api
        if self._has_lift:
            await self._send(api.set_shutter_lift(self._device_id, 0 if is_open else 100))
        else:
            await self._send(api.set_shutter_open(self._device_id, is_open))

    async def async_open_cover(self, **kwargs: Any) -> None:
        await self._open(True)

    async def async_close_cover(self, **kwargs: Any) -> None:
        await self._open(False)

    async def async_set_cover_position(self, **kwargs: Any) -> None:
        lift = 100 - int(kwargs[ATTR_POSITION])
        await self._send(self.coordinator.api.set_shutter_lift(self._device_id, lift))

    async def async_set_cover_tilt_position(self, **kwargs: Any) -> None:
        tilt = int(kwargs[ATTR_TILT_POSITION])
        await self._send(self.coordinator.api.set_shutter_tilt(self._device_id, tilt))
