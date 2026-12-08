"""Scene platform for Cozify HUB."""
from __future__ import annotations

from typing import Any

from homeassistant.components.scene import Scene
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import CozifyHubCoordinator
from .entity import send_command

PARALLEL_UPDATES = 1


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                             async_add_entities: AddEntitiesCallback) -> None:
    coordinator: CozifyHubCoordinator = entry.runtime_data
    entities = [
        CozifyHubScene(coordinator, scene_id, scene_data)
        for scene_id, scene_data in coordinator.data.get("scenes", {}).items()
    ]
    async_add_entities(entities)


class CozifyHubScene(CoordinatorEntity[CozifyHubCoordinator], Scene):
    """A scene on the hub. It belongs to no device, so its name is the whole name; it is unavailable
    while the hub does not answer."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: CozifyHubCoordinator,
                 scene_id: str, scene_data: dict) -> None:
        super().__init__(coordinator)
        self._scene_id = scene_id
        self._attr_unique_id = f"hub_scene_{scene_id}"
        self._attr_name = scene_data.get("name", scene_id)

    async def async_activate(self, **kwargs: Any) -> None:
        await send_command(self.coordinator, self.coordinator.api.activate_scene(self._scene_id))
