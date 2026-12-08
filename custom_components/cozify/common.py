"""Helpers every kind uses: which entries are of which kind, and the device registry across versions."""
from __future__ import annotations

from homeassistant.config_entries import SOURCE_IGNORE, ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN, KIND


def kind_of(entry: ConfigEntry) -> str | None:
    return entry.data.get(KIND)


def entries(hass: HomeAssistant, kind: str, ignored: bool = False) -> list[ConfigEntry]:
    """This integration's entries of one kind (disabled ones included). With ignored, also the discoveries
    the user chose to ignore: Home Assistant makes those with empty data, so they have no kind."""
    return [e for e in hass.config_entries.async_entries(DOMAIN) if e.data.get(KIND) == kind
            or (ignored and e.source == SOURCE_IGNORE and KIND not in e.data)]


# Home Assistant 2026.12 gives a device one config entry (DeviceEntry.config_entry_id); before that a device
# could belong to several (DeviceEntry.config_entries). Both are supported from the minimum version on.

def device_entry_ids(device: dr.DeviceEntry) -> set[str]:
    """The config entries a device belongs to."""
    if hasattr(device, "config_entry_id"):
        return {device.config_entry_id} if device.config_entry_id else set()
    return set(device.config_entries)


def release_device(dev_reg: dr.DeviceRegistry, device: dr.DeviceEntry, entry_id: str) -> dr.DeviceEntry | None:
    """The device lets go of one config entry; a device left with none is removed. The device, or None."""
    if hasattr(device, "config_entry_id"):
        if device.config_entry_id != entry_id:
            return device
        dev_reg.async_remove_device(device.id)
        return None
    return dev_reg.async_update_device(device.id, remove_config_entry_id=entry_id)


def device_kwargs(info) -> dict:
    """A DeviceInfo as keyword arguments for the device registry (a dataclass from 2026.12 on)."""
    return info.as_dict() if hasattr(info, "as_dict") else dict(info)
