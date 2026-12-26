"""A HAN that a Cozify HUB reads and that is also set up as a Cozify HAN entry is one device, not two.

The hub lists a Cozify HAN (type HAN_READER) that it reads over the LAN. When the same HAN is also a Cozify
HAN entry of this integration, the hub makes no device of its own for it: its status entities (the signal
strength) join the HAN entry's device, hidden by default, and its measurements are left to the HAN entry,
which reads the meter itself.

Use only an explicit UUID reported by the hub to link a reader.
"""
from __future__ import annotations

import re

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from ..common import entries
from ..han.identity import reader_uuid
from .const import DOMAIN, KIND_HAN

HAN_READER = "HAN_READER"
_SERIAL = re.compile(r"\b(SN-[A-Z0-9]+-[A-Z0-9]+)\b", re.IGNORECASE)


def hub_identifier(device_id: str) -> str:
    """A hub's or a hub device's identifier in this integration (a HAN's is its uuid: never the same)."""
    return f"hub_{device_id}"


def han_serial(device: dict) -> str | None:
    """The HAN's serial number as the hub reports it, in its model ("HAN <serial>") or name."""
    for text in (device.get("model"), device.get("name")):
        if isinstance(text, str) and (match := _SERIAL.search(text)):
            return match.group(1).upper()
    return None


def has_han_entry(hass: HomeAssistant, device: dict) -> bool:
    """A HAN the hub reads that is set up as a Cozify HAN entry (by the uuid the hub reports), whether or not the
    entry has made its device yet: while it sets up, the hub must not take the reader's learning back."""
    uuid = reader_uuid(device.get("uuid"))
    return device.get("type") == HAN_READER and uuid is not None and any(
        reader_uuid(e.unique_id) == uuid for e in entries(hass, KIND_HAN) if not e.disabled_by)


def find_han_device(hass: HomeAssistant, device: dict) -> dr.DeviceEntry | None:
    """The device of the Cozify HAN entry for this hub device, if it is a HAN that is set up as one.

    Every HAN entry that is not disabled counts, loaded or not: at startup the hub may be set up first, and
    the HAN is the same device either way."""
    if device.get("type") != HAN_READER:
        return None
    uuid = reader_uuid(device.get("uuid"))
    if uuid is None:
        return None
    dev_reg = dr.async_get(hass)
    for entry in entries(hass, KIND_HAN):
        if entry.disabled_by or reader_uuid(entry.unique_id) != uuid:
            continue
        for candidate in dr.async_entries_for_config_entry(dev_reg, entry.entry_id):
            if (DOMAIN, uuid) in candidate.identifiers:
                return candidate
    return None


def hub_device(hass: HomeAssistant, entry_id: str, device_id: str) -> dr.DeviceEntry | None:
    """The hub's own device for a hub device id (identifiers are unique per config entry since 2026.12)."""
    reg = dr.async_get(hass)
    identifier = (DOMAIN, hub_identifier(device_id))
    if hasattr(reg, "async_get_device_by_identifier"):
        return reg.async_get_device_by_identifier(identifier, entry_id)
    return reg.async_get_device(identifiers={identifier})
