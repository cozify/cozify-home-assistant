"""Light platform for Cozify HUB."""
from __future__ import annotations

import math
from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_COLOR_TEMP_KELVIN,
    ATTR_HS_COLOR,
    ColorMode,
    LightEntity,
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
    entities = []
    for device_id, device in coordinator.data["devices"].items():
        if device.get("state_type") == "STATE_LIGHT":
            entities.append(CozifyHubLight(coordinator, device_id))
    async_add_entities(entities)


class CozifyHubLight(CozifyHubEntity, LightEntity):
    """Cozify HUB light."""

    def __init__(self, coordinator: CozifyHubCoordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id)
        self._attr_unique_id = f"hub_{device_id}"
        self._attr_name = None  # the device name
        low, high = self._device.get("min_color_temperature"), self._device.get("max_color_temperature")
        self._attr_min_color_temp_kelvin = int(low) if low and low > 0 else 2000
        self._attr_max_color_temp_kelvin = int(high) if high and high > 0 else 6500
        caps = self._device.get("capabilities", [])
        modes: set[ColorMode] = set()
        if "COLOR_HS" in caps:
            modes.add(ColorMode.HS)
        if "COLOR_TEMP" in caps:
            modes.add(ColorMode.COLOR_TEMP)
        if not modes and "BRIGHTNESS" in caps:
            modes.add(ColorMode.BRIGHTNESS)
        if not modes:
            modes.add(ColorMode.ONOFF)
        self._attr_supported_color_modes = modes
        if ColorMode.HS in modes:
            self._attr_color_mode = ColorMode.HS
        elif ColorMode.COLOR_TEMP in modes:
            self._attr_color_mode = ColorMode.COLOR_TEMP
        elif ColorMode.BRIGHTNESS in modes:
            self._attr_color_mode = ColorMode.BRIGHTNESS
        else:
            self._attr_color_mode = ColorMode.ONOFF

    @property
    def is_on(self) -> bool | None:
        return self._device.get("is_on")

    @property
    def color_mode(self) -> ColorMode:
        modes = self._attr_supported_color_modes
        current = {"hs": ColorMode.HS, "ct": ColorMode.COLOR_TEMP}.get(self._device.get("color_mode") or "")
        return current if current in modes else self._attr_color_mode

    @property
    def brightness(self) -> int | None:
        b = self._device.get("brightness")
        return int(b * 255) if b is not None else None

    @property
    def hs_color(self) -> tuple[float, float] | None:
        hue = self._device.get("hue")
        sat = self._device.get("saturation")
        if hue is not None and sat is not None and hue >= 0 and sat >= 0:  # -1 when not in use
            return (hue * 180.0 / math.pi, sat * 100.0)
        return None

    @property
    def color_temp_kelvin(self) -> int | None:
        if self._device.get("color_mode") == "ct":
            return self._device.get("color_temperature")
        return None

    async def async_turn_on(self, **kwargs: Any) -> None:
        api = self.coordinator.api
        if ATTR_HS_COLOR in kwargs:
            h_deg, s_pct = kwargs[ATTR_HS_COLOR]
            h_rad = h_deg * math.pi / 180.0
            sat = s_pct / 100.0
            bri = kwargs[ATTR_BRIGHTNESS] / 255.0 if ATTR_BRIGHTNESS in kwargs else None
            command = api.set_color_hs(self._device_id, h_rad, sat, bri)
        elif ATTR_COLOR_TEMP_KELVIN in kwargs:
            bri = kwargs[ATTR_BRIGHTNESS] / 255.0 if ATTR_BRIGHTNESS in kwargs else None
            command = api.set_color_temperature(self._device_id, kwargs[ATTR_COLOR_TEMP_KELVIN], bri)
        elif ATTR_BRIGHTNESS in kwargs:
            command = api.set_brightness(self._device_id, kwargs[ATTR_BRIGHTNESS] / 255.0)
        else:
            command = api.turn_on(self._device_id)
        await self._send(command)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._send(self.coordinator.api.turn_off(self._device_id))
