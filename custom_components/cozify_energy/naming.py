"""Naming appliance events from a dashboard, without scripts or developer tools.

Four entities work together:
  select  "Event to name"  - the latest unknown events, newest first
  text    "Appliance name" - filled in with the suggestion, if there is one
  select  "Category"       - decides the icon of the appliance
  button  "Name event" / "Ignore event"
"""
from __future__ import annotations

from homeassistant.util import dt as dt_util

from .entity import EnergyEntity

NONE = "–"   # nothing picked; shown instead of "unknown"
CATEGORIES = ["other", "heating", "sauna", "kitchen", "laundry", "cooling", "water", "ev"]


def event_option(ev: dict) -> str:
    """One unknown event as a short, language-neutral line: '#42 5.12. 08:12, 2.1 kW'."""
    start = dt_util.as_local(dt_util.utc_from_timestamp(ev["start"]))
    return f"#{ev['id']} {start.day}.{start.month}. {start:%H:%M}, {ev['power_w'] / 1000:.1f} kW"


def runtime_of(entry):
    """The learning runtime of the entry, or None when it runs for another entry."""
    return getattr(getattr(entry, "runtime_data", None), "nilm", None)


class NamingEntity(EnergyEntity):
    """Common base: refreshed with the background statistics and when naming changes."""

    is_status = True
    is_naming = True

    def __init__(self, entry, runtime, key: str, icon: str) -> None:
        super().__init__(entry, runtime, key)
        self._attr_icon = icon
