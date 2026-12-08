"""Where the readings come from: the house meter, whatever integration shows it in Home Assistant.

The learning needs the power of the house per phase (L1, L2, L3), as often as the meter reports it.
A Cozify HAN, a meter behind a Cozify HUB, another P1 reader or a Shelly EM all show that as sensor
entities, so the readings are taken from the entities' states: the sensors of one reading change
together, and the changes that arrive together become one sample. Nothing is ever made up: a sample
with a value missing is skipped, never filled in with zeros.
"""
from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import (
    async_call_later, async_track_state_change_event, async_track_state_report_event,
    async_track_time_interval,
)

from .const import (
    ENERGY, EXPORT, HAN_DOMAIN, HUB_DOMAIN, METER_DEVICE, METER_ENTRY, POWER, PRICE, REACTIVE, SOURCE,
    SOURCE_HAN, SOURCE_HUB, TOTAL_POWER,
)

_LOGGER = logging.getLogger(__name__)

# Unique id suffixes of a Cozify HAN's sensors ({entry_id}_<key>)
HAN_KEYS = {
    POWER: ["pi_1", "pi_2", "pi_3"], EXPORT: ["pe_1", "pe_2", "pe_3"], REACTIVE: ["r_1", "r_2", "r_3"],
    TOTAL_POWER: "pi_0", ENERGY: "ic", PRICE: "price_total_main",
}
# Unique id suffixes of a Cozify HUB device's sensors ({device_id}_<key>): power per phase (a HAN reader
# or a three-phase meter behind the hub), else one total
HUB_PHASE_KEYS = ["phase_power_1", "phase_power_2", "phase_power_3"]
HUB_POWER_KEYS = ("active_power", "power")
HUB_ENERGY_KEY = "total_power"

POWER_UNITS = {"w": 1.0, "kw": 1000.0, "mw": 1_000_000.0, "var": 1.0, "kvar": 1000.0}
ENERGY_UNITS = {"wh": 0.001, "kwh": 1.0, "mwh": 1000.0}
UNUSABLE = ("unknown", "unavailable", "none", "")

WINDOW_S = 0.5          # the sensors of one reading arrive within this time
MIN_INTERVAL_S = 1.0    # a meter that reports more often is read at most this often
HEARTBEAT_S = 10.0      # a meter that only reports changes is read again after this long


def watts(state) -> float | None:
    """A power state in watts (W, kW, MW; var and kvar the same way), None when it is not a number."""
    if state is None or str(state.state).lower() in UNUSABLE:
        return None
    try:
        value = float(state.state)
    except (TypeError, ValueError):
        return None
    if value != value or value in (float("inf"), float("-inf")):
        return None
    unit = str(state.attributes.get("unit_of_measurement") or "W").lower()
    factor = POWER_UNITS.get(unit)
    return value * factor if factor is not None else None


def kwh(state) -> float | None:
    """An energy state in kWh (Wh, kWh, MWh)."""
    if state is None or str(state.state).lower() in UNUSABLE:
        return None
    try:
        value = float(state.state)
    except (TypeError, ValueError):
        return None
    factor = ENERGY_UNITS.get(str(state.attributes.get("unit_of_measurement") or "kWh").lower())
    return value * factor if factor is not None else None


@dataclass
class Meter:
    """The house meter's entities. power is L1-L3, or one total when the meter shows no phases."""

    power: list[str]
    export: list[str] = field(default_factory=list)
    reactive: list[str] = field(default_factory=list)
    total: str | None = None
    energy: str | None = None
    price: str | None = None
    devices: set[str] = field(default_factory=set)      # the meter's own devices: never followed as loads

    @property
    def phases(self) -> int:
        return len(self.power)

    @property
    def live(self) -> list[str]:
        """The entities that make one sample."""
        return [*self.power, *self.export, *self.reactive]

    @property
    def entities(self) -> set[str]:
        return {e for e in (*self.live, self.total, self.energy, self.price) if e}


def _han(hass: HomeAssistant, entry_id: str) -> Meter | None:
    reg = er.async_get(hass)

    def find(key: str) -> str | None:
        """The HAN's sensor for a key; a sensor the user disabled is not there (it has no state)."""
        eid = reg.async_get_entity_id("sensor", HAN_DOMAIN, f"{entry_id}_{key}")
        return eid if eid and not reg.entities[eid].disabled_by else None

    power = [find(k) for k in HAN_KEYS[POWER]]
    if not all(power):
        return None
    export = [find(k) for k in HAN_KEYS[EXPORT]]
    reactive = [find(k) for k in HAN_KEYS[REACTIVE]]
    meter = Meter(power=power, export=export if all(export) else [], reactive=reactive if all(reactive) else [],
                  total=find(HAN_KEYS[TOTAL_POWER]), energy=find(HAN_KEYS[ENERGY]), price=find(HAN_KEYS[PRICE]))
    meter.devices = {e.device_id for e in er.async_entries_for_config_entry(reg, entry_id) if e.device_id}
    return meter


# "_active_power" and "_total_power" also end in "_power": the longest key that fits wins
HUB_KEYS = sorted((*HUB_PHASE_KEYS, *HUB_POWER_KEYS, HUB_ENERGY_KEY), key=len, reverse=True)


def hub_key(entry: er.RegistryEntry) -> str | None:
    """The key of a Cozify HUB sensor that the meter uses, None for anything else."""
    if entry.platform != HUB_DOMAIN or entry.domain != "sensor" or not entry.unique_id:
        return None
    return next((k for k in HUB_KEYS if entry.unique_id.endswith(f"_{k}")), None)


def hub_entities(hass: HomeAssistant, device_id: str) -> dict[str, str]:
    """A Cozify HUB device's sensors by their key."""
    out: dict[str, str] = {}
    for e in er.async_entries_for_device(er.async_get(hass), device_id):
        if (key := hub_key(e)) is not None:
            out.setdefault(key, e.entity_id)
    return out


def _hub(hass: HomeAssistant, device_id: str) -> Meter | None:
    got = hub_entities(hass, device_id)
    phases = [got.get(k) for k in HUB_PHASE_KEYS]
    total = next((got[k] for k in HUB_POWER_KEYS if k in got), None)
    if all(phases):
        power = phases
    elif total:
        power = [total]
    else:
        return None
    return Meter(power=power, total=total, energy=got.get(HUB_ENERGY_KEY), devices={device_id})


def resolve(hass: HomeAssistant, data) -> Meter | None:
    """The meter of an entry, None when its entities are not (or no longer) there."""
    source = data.get(SOURCE)
    if source == SOURCE_HAN:
        meter = _han(hass, data.get(METER_ENTRY) or "")
    elif source == SOURCE_HUB:
        meter = _hub(hass, data.get(METER_DEVICE) or "")
    else:
        power = list(data.get(POWER) or [])
        if not power:
            return None
        meter = Meter(power=power, export=list(data.get(EXPORT) or []), reactive=list(data.get(REACTIVE) or []),
                      total=data.get(TOTAL_POWER) or (power[0] if len(power) == 1 else None),
                      energy=data.get(ENERGY))
        reg = er.async_get(hass)
        meter.devices = {x.device_id for eid in meter.live if (x := reg.async_get(eid)) and x.device_id}
    if meter is not None and data.get(PRICE):
        meter.price = data[PRICE]       # a price picked by the user goes before the meter's own
    return meter


def han_entries(hass: HomeAssistant) -> list:
    return list(hass.config_entries.async_entries(HAN_DOMAIN))


def hub_meters(hass: HomeAssistant) -> dict[str, str]:
    """Devices behind a Cozify HUB that measure power: device id -> name."""
    reg, devs = er.async_get(hass), dr.async_get(hass)
    out: dict[str, str] = {}
    for e in reg.entities.values():
        if not e.device_id or e.disabled_by or hub_key(e) in (None, HUB_ENERGY_KEY):
            continue
        dev = devs.async_get(e.device_id)
        out[e.device_id] = (dev.name_by_user or dev.name) if dev else e.device_id
    return dict(sorted(out.items(), key=lambda kv: kv[1].lower()))


class LiveSource:
    """Turns the meter's state changes into samples (p per phase, q per phase or None) for the learning."""

    def __init__(self, hass: HomeAssistant, meter: Meter, feed: Callable[[list[float], list[float] | None], object]):
        self.hass = hass
        self.meter = meter
        self._feed = feed
        self._seen: set[str] = set()
        self._timer: CALLBACK_TYPE | None = None
        self._unsub: list[CALLBACK_TYPE] = []
        self.last = 0.0
        self.samples = 0
        self.skipped = 0
        self.down = False       # the meter's readings are missing (logged once, and once when they are back)

    @callback
    def start(self) -> None:
        ids = self.meter.live
        self._unsub = [
            async_track_state_change_event(self.hass, ids, self._on_state),
            async_track_state_report_event(self.hass, ids, self._on_state),
            async_track_time_interval(self.hass, self._beat, timedelta(seconds=HEARTBEAT_S)),
        ]

    @callback
    def stop(self) -> None:
        for unsub in self._unsub:
            unsub()
        self._unsub = []
        self._cancel()

    @callback
    def _cancel(self) -> None:
        if self._timer is not None:
            self._timer()
            self._timer = None

    @callback
    def _on_state(self, event) -> None:
        self._seen.add(event.data["entity_id"])
        if self._seen >= set(self.meter.live):
            self.flush()        # the whole reading is in
        elif self._timer is None:
            self._timer = async_call_later(self.hass, WINDOW_S, self._timed)

    @callback
    def _timed(self, _now=None) -> None:
        self._timer = None
        self.flush()

    @callback
    def _beat(self, _now=None) -> None:
        if time.monotonic() - self.last >= HEARTBEAT_S:
            self.flush()

    @callback
    def flush(self) -> None:
        """Read the meter now and feed the sample."""
        self._cancel()
        self._seen.clear()
        wait = MIN_INTERVAL_S - (time.monotonic() - self.last)
        if self.last and wait > 0:
            self._timer = async_call_later(self.hass, wait, self._timed)
            return
        sample = self.read()
        if sample is None:
            self.skipped += 1
            if not self.down:
                self.down = True
                _LOGGER.info("The house meter's power is not known; readings are skipped until it is back")
            return
        if self.down:
            self.down = False
            _LOGGER.info("The house meter's power is known again")
        self.last = time.monotonic()
        self.samples += 1
        self.hass.async_create_task(self._feed(*sample), eager_start=False)

    def read(self) -> tuple[list[float], list[float] | None] | None:
        """(p, q) from the current states; None when the power of a phase is not known."""
        get = self.hass.states.get
        power = [watts(get(e)) for e in self.meter.power]
        export = [watts(get(e)) for e in self.meter.export]
        if any(v is None for v in (*power, *export)):
            return None
        p = [v - (export[i] if export else 0.0) for i, v in enumerate(power)]
        reactive = [watts(get(e)) for e in self.meter.reactive]
        q = reactive if reactive and all(v is not None for v in reactive) else None
        if len(p) == 1:         # one total: the learning sees one phase
            p = [p[0], 0.0, 0.0]
            q = [q[0], 0.0, 0.0] if q else None
        return p, q


# --- the price of electricity ------------------------------------------------------------------

MINOR_WORDS = ("c", "ct", "cent", "cents", "snt", "öre", "ore", "øre", "p", "gr", "h", "f", "bani", "st",
               "rp.", "rp", "aur")


def price_factor(unit: str | None) -> float:
    """What a price in this unit is multiplied by to get minor currency units per kWh (c/kWh)."""
    text = (unit or "").strip().lower().replace(" ", "")
    money, _, energy = text.partition("/")
    per = {"kwh": 1.0, "mwh": 0.001, "wh": 1000.0}.get(energy, 1.0)
    return per * (1.0 if money in MINOR_WORDS else 100.0)


def price_currency(unit: str | None, default: str | None) -> str | None:
    money = (unit or "").strip().partition("/")[0].strip()
    return money if len(money) == 3 and money.isalpha() and money.isupper() else default


class Price:
    """The total electricity price from an entity, in minor units per kWh, now and earlier today."""

    def __init__(self, hass: HomeAssistant, entity_id: str | None) -> None:
        self.hass = hass
        self.entity_id = entity_id
        self.known: list[tuple[float, float]] = []      # (time, c/kWh), oldest first
        self._unsub: CALLBACK_TYPE | None = None

    def _state(self):
        return self.hass.states.get(self.entity_id) if self.entity_id else None

    def factor(self) -> float:
        state = self._state()
        return price_factor(state.attributes.get("unit_of_measurement") if state else None)

    def currency(self) -> str | None:
        state = self._state()
        return price_currency(state.attributes.get("unit_of_measurement") if state else None,
                              self.hass.config.currency)

    def current(self) -> float | None:
        state = self._state()
        if state is None or str(state.state).lower() in UNUSABLE:
            return None
        try:
            return float(state.state) * self.factor()
        except (TypeError, ValueError):
            return None

    def remember(self, ts: float, value: float | None) -> None:
        if value is not None:
            self.known.append((ts, value))
            del self.known[:-500]

    @callback
    def start(self) -> None:
        if not self.entity_id:
            return
        self.remember(time.time(), self.current())

        @callback
        def _changed(_event) -> None:
            self.remember(time.time(), self.current())

        self._unsub = async_track_state_change_event(self.hass, [self.entity_id], _changed)

    @callback
    def stop(self) -> None:
        if self._unsub is not None:
            self._unsub()
            self._unsub = None

    def price_at(self, ts: float) -> float | None:
        """The price that was in force at a time (the latest one seen before it), else the price now."""
        before = [v for t, v in self.known if t <= ts]
        return before[-1] if before else self.current()
