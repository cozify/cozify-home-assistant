"""Base entity for Cozify HUB."""
from __future__ import annotations

from collections.abc import Awaitable

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import CozifyHubApiError, CozifyHubAuthError
from .const import CONF_HUB_ID, DOMAIN, MANUFACTURER
from .coordinator import CozifyHubCoordinator
from .han_link import hub_identifier


async def send_command(coordinator: CozifyHubCoordinator, command: Awaitable[None]) -> None:
    """Send a command to the hub and read the result back.

    A command the hub does not take is an error the user sees (the action fails), not a log line.
    """
    try:
        await command
    except CozifyHubAuthError as err:
        raise HomeAssistantError(f"The Cozify HUB refused the key: {err}") from err
    except CozifyHubApiError as err:
        raise HomeAssistantError(f"The Cozify HUB did not take the command: {err}") from err
    await coordinator.async_request_refresh()


class CozifyHubEntity(CoordinatorEntity[CozifyHubCoordinator]):
    """Base class for Cozify HUB entities."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: CozifyHubCoordinator, device_id: str) -> None:
        super().__init__(coordinator)
        self._device_id = device_id
        if han_device_id := coordinator.han_links.get(device_id):
            # a Cozify HAN entry shows this reader: join its device, which that entry owns and names, and stay
            # out of sight
            self.device_entry = dr.async_get(coordinator.hass).async_get(han_device_id)
            self._attr_entity_registry_visible_default = False

    @property
    def _device(self) -> dict:
        return self.coordinator.data["devices"].get(self._device_id, {})

    @property
    def available(self) -> bool:
        """Unavailable when the hub does not answer, when the device is gone from the hub, and when
        the hub reports the device unreachable."""
        device = self.coordinator.data["devices"].get(self._device_id)
        return super().available and device is not None and device.get("reachable", True) is not False

    async def _send(self, command: Awaitable[None]) -> None:
        await send_command(self.coordinator, command)

    @property
    def device_info(self) -> DeviceInfo | None:
        if self._device_id in self.coordinator.han_links:
            return None  # the device entry set in __init__
        info = DeviceInfo(
            identifiers={(DOMAIN, hub_identifier(self._device_id))},
            name=self._device.get("name"),
            manufacturer=self._device.get("manufacturer", MANUFACTURER),
            model=self._device.get("model"),
            suggested_area=self._device.get("room_name"),
        )
        entry = self.coordinator.config_entry
        hub_id = entry.data.get(CONF_HUB_ID) or entry.unique_id if entry else None
        if hub_id and hub_id != self._device_id:
            info["via_device"] = (DOMAIN, hub_identifier(hub_id))  # the hub's own device, made at setup
        return info
