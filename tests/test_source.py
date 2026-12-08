"""The meter as the learning sees it: units, the three kinds of meter, and samples from state changes."""
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

import logging

import pytest
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.cozify_energy import source
from custom_components.cozify_energy.source import (
    HEARTBEAT_S, LiveSource, Meter, Price, hub_entities, hub_meters, kwh, price_currency, price_factor, resolve,
    watts,
)

from .common import MockConfigEntry, async_fire_time_changed
from .conftest import ENERGY, EXPORT, METER_DATA, POWER, PRICE, REACTIVE, TOTAL, W

HAN_ID = "han_entry_0001"


def _state(value, unit="W"):
    return SimpleNamespace(state=value, attributes={"unit_of_measurement": unit} if unit else {})


def test_power_and_energy_are_read_in_watts_and_kwh_whatever_the_unit():
    assert watts(_state("1.5", "kW")) == 1500.0
    assert watts(_state("250", None)) == 250.0                     # no unit: watts
    assert watts(_state("40", "kvar")) == 40000.0
    for bad in (None, _state("unavailable"), _state("unknown"), _state("x"), _state("nan"), _state("inf"),
                _state("5", "A")):
        assert watts(bad) is None
    assert kwh(_state("1500", "Wh")) == 1.5 and kwh(_state("2", None)) == 2.0
    assert kwh(_state("2", "MWh")) == 2000.0
    for bad in (None, _state("unavailable"), _state("x"), _state("2", "J")):
        assert kwh(bad) is None


def test_prices_are_turned_into_minor_units_per_kwh():
    assert price_factor("EUR/kWh") == 100.0
    assert price_factor("c/kWh") == 1.0 and price_factor("öre/kWh") == 1.0
    assert price_factor("EUR/MWh") == pytest.approx(0.1)
    assert price_factor(None) == 100.0
    assert price_currency("SEK/kWh", "EUR") == "SEK"
    assert price_currency("c/kWh", "EUR") == "EUR"


async def test_the_price_in_force_at_a_time_is_remembered(hass):
    assert Price(hass, None).current() is None
    Price(hass, None).start()                                        # nothing to follow
    hass.states.async_set(PRICE, "0.10", {"unit_of_measurement": "EUR/kWh"})
    price = Price(hass, PRICE)
    with patch.object(source.time, "time", return_value=1000.0):
        price.start()
    assert price.currency() == "EUR" and price.current() == pytest.approx(10.0)
    with patch.object(source.time, "time", return_value=2000.0):
        hass.states.async_set(PRICE, "0.20", {"unit_of_measurement": "EUR/kWh"})
        await hass.async_block_till_done()
    assert price.price_at(1500.0) == pytest.approx(10.0)
    assert price.price_at(2500.0) == pytest.approx(20.0)
    assert price.price_at(500.0) == pytest.approx(20.0)             # before anything was seen: the price now
    price.stop()
    price.stop()
    hass.states.async_set(PRICE, "unavailable")
    assert price.current() is None
    hass.states.async_set(PRICE, "x", {"unit_of_measurement": "EUR/kWh"})
    assert price.current() is None


# --- a Cozify HAN as the meter ---------------------------------------------------------------------

def _han(hass, keys=("pi_1", "pi_2", "pi_3", "pe_1", "pe_2", "pe_3", "r_1", "r_2", "r_3", "pi_0", "ic",
                     "price_total_main")):
    han = MockConfigEntry(domain="cozify_han", entry_id=HAN_ID, title="Cozify HAN")
    han.add_to_hass(hass)
    dev = dr.async_get(hass).async_get_or_create(config_entry_id=HAN_ID, identifiers={("cozify_han", "SN-TEST")},
                                                 name="Cozify HAN")
    reg = er.async_get(hass)
    return han, dev, {k: reg.async_get_or_create("sensor", "cozify_han", f"{HAN_ID}_{k}", config_entry=han,
                                                 device_id=dev.id).entity_id for k in keys}


async def test_a_cozify_han_is_found_from_its_unique_ids(hass):
    _han_entry, dev, ids = _han(hass)
    meter = resolve(hass, {"source": "cozify_han", "meter_entry": HAN_ID})
    assert meter.power == [ids["pi_1"], ids["pi_2"], ids["pi_3"]]
    assert meter.export == [ids["pe_1"], ids["pe_2"], ids["pe_3"]] and len(meter.reactive) == 3
    assert (meter.total, meter.energy, meter.price) == (ids["pi_0"], ids["ic"], ids["price_total_main"])
    assert meter.devices == {dev.id} and meter.phases == 3
    # a price picked by the user goes before the meter's own
    assert resolve(hass, {"source": "cozify_han", "meter_entry": HAN_ID, "price": PRICE}).price == PRICE
    assert resolve(hass, {"source": "cozify_han", "meter_entry": "other"}) is None


async def test_disabled_han_sensors_count_as_missing(hass):
    _han_entry, _dev, ids = _han(hass)
    reg = er.async_get(hass)
    for key in ("pe_2", "r_1"):
        reg.async_update_entity(ids[key], disabled_by=er.RegistryEntryDisabler.USER)
    meter = resolve(hass, {"source": "cozify_han", "meter_entry": HAN_ID})
    assert meter.export == [] and meter.reactive == [] and len(meter.power) == 3   # never read: no state
    reg.async_update_entity(ids["pi_3"], disabled_by=er.RegistryEntryDisabler.USER)
    assert resolve(hass, {"source": "cozify_han", "meter_entry": HAN_ID}) is None


async def test_a_cozify_han_without_export_or_reactive_power_still_works(hass):
    _han(hass, keys=("pi_1", "pi_2", "pi_3", "pe_1"))
    meter = resolve(hass, {"source": "cozify_han", "meter_entry": HAN_ID})
    assert meter.export == [] and meter.reactive == [] and meter.total is None


# --- a meter behind a Cozify HUB ------------------------------------------------------------------

def _hub_device(hass, name, keys, hub=None, disabled=()):
    if hub is None:
        hub = MockConfigEntry(domain="cozify_hub", title="Cozify HUB")
        hub.add_to_hass(hass)
    dev = dr.async_get(hass).async_get_or_create(config_entry_id=hub.entry_id,
                                                 identifiers={("cozify_hub", name)}, name=name)
    reg = er.async_get(hass)
    ids = {}
    for key in keys:
        dc = "energy" if key == "total_power" else "power"
        ids[key] = reg.async_get_or_create(
            "sensor", "cozify_hub", f"{dev.id}_{key}", config_entry=hub, device_id=dev.id, original_device_class=dc,
            disabled_by=er.RegistryEntryDisabler.USER if key in disabled else None).entity_id
    return hub, dev, ids


async def test_a_hub_meter_gives_its_phases_or_else_its_total(hass):
    hub, three, ids = _hub_device(hass, "Main meter", ("phase_power_1", "phase_power_2", "phase_power_3",
                                                       "active_power", "total_power"))
    meter = resolve(hass, {"source": "cozify_hub", "meter_device": three.id})
    assert meter.power == [ids["phase_power_1"], ids["phase_power_2"], ids["phase_power_3"]]
    assert meter.total == ids["active_power"] and meter.energy == ids["total_power"] and meter.devices == {three.id}

    _hub, one, ids = _hub_device(hass, "Cottage meter", ("power", "total_power"), hub=hub)
    meter = resolve(hass, {"source": "cozify_hub", "meter_device": one.id})
    assert meter.power == [ids["power"]] and meter.phases == 1 and meter.total == ids["power"]
    assert hub_entities(hass, one.id) == {"power": ids["power"], "total_power": ids["total_power"]}

    _hub, none, _ids = _hub_device(hass, "Door", ("total_power",), hub=hub)
    assert resolve(hass, {"source": "cozify_hub", "meter_device": none.id}) is None
    _hub, off, _ids = _hub_device(hass, "Unused", ("active_power",), hub=hub, disabled=("active_power",))
    er.async_get(hass).async_get_or_create("sensor", "other", "x", device_id=three.id)   # not the hub's
    assert list(hub_meters(hass).values()) == ["Cottage meter", "Main meter"]


async def test_any_meter_takes_the_entities_as_given(hass):
    other = MockConfigEntry(domain="p1_reader")
    other.add_to_hass(hass)
    dev = dr.async_get(hass).async_get_or_create(config_entry_id=other.entry_id, identifiers={("p1", "x")})
    er.async_get(hass).async_get_or_create("sensor", "p1_reader", "l1", config_entry=other, device_id=dev.id,
                                           suggested_object_id="meter_power_l1")
    meter = resolve(hass, METER_DATA)
    assert meter.power == POWER and meter.export == EXPORT and meter.reactive == REACTIVE
    assert (meter.total, meter.energy, meter.price) == (TOTAL, ENERGY, PRICE) and meter.devices == {dev.id}
    assert meter.entities == {*POWER, *EXPORT, *REACTIVE, TOTAL, ENERGY, PRICE}
    single = resolve(hass, {"source": "entities", "power": [TOTAL]})
    assert single.total == TOTAL and single.phases == 1
    assert resolve(hass, {"source": "entities", "power": []}) is None


# --- samples from state changes -------------------------------------------------------------------

class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    c = Clock()
    with patch.object(source.time, "monotonic", c):
        yield c


def _live(hass, meter):
    got = []

    async def feed(p, q):
        got.append((p, q))

    live = LiveSource(hass, meter, feed)
    live.start()
    return live, got


def _set(hass, values, unit="W"):
    for eid, v in values.items():
        hass.states.async_set(eid, str(v), {**W, "unit_of_measurement": unit})


async def test_the_sensors_of_one_reading_become_one_sample(hass, clock):
    meter = Meter(power=list(POWER), export=list(EXPORT), reactive=list(REACTIVE))
    live, got = _live(hass, meter)
    _set(hass, dict(zip(POWER, (500, 300, 200))))
    _set(hass, dict(zip(EXPORT, (100, 0, 0))))
    assert got == []                                                # the reading is not complete yet
    _set(hass, dict(zip(REACTIVE, (10, 20, 30))), unit="var")
    await hass.async_block_till_done()
    assert got == [([400.0, 300.0, 200.0], [10.0, 20.0, 30.0])]     # export subtracted from import
    assert live.samples == 1
    live.stop()


async def test_a_reading_with_a_value_missing_is_skipped_not_fed_as_zero(hass, clock, caplog):
    caplog.set_level(logging.INFO)
    meter = Meter(power=list(POWER), reactive=list(REACTIVE))
    live, got = _live(hass, meter)
    _set(hass, dict(zip(REACTIVE, (1, 2, 3))), unit="var")
    _set(hass, {POWER[0]: 100, POWER[1]: 100})
    hass.states.async_set(POWER[2], "unavailable")
    await hass.async_block_till_done()
    assert got == [] and live.skipped == 1 and live.down is True
    live.flush()
    assert live.skipped == 2
    assert [r.getMessage() for r in caplog.records if "house meter" in r.getMessage()] == [
        "The house meter's power is not known; readings are skipped until it is back"]       # once
    clock.now += 2
    _set(hass, {POWER[2]: 100})
    hass.states.async_set(REACTIVE[0], "unknown")
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
    await hass.async_block_till_done()
    assert got == [([100.0, 100.0, 100.0], None)]                   # without reactive power: q unknown
    assert live.down is False and "The house meter's power is known again" in caplog.text
    live.stop()


async def test_a_partial_reading_is_read_after_the_window_and_not_more_often_than_the_interval(hass, clock):
    meter = Meter(power=list(POWER))
    _set(hass, dict(zip(POWER, (100, 100, 100))))
    live, got = _live(hass, meter)
    _set(hass, {POWER[0]: 900})                                     # only L1 changed
    await hass.async_block_till_done()
    assert got == []
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
    await hass.async_block_till_done()
    assert got == [([900.0, 100.0, 100.0], None)]
    clock.now += 0.2
    _set(hass, dict(zip(POWER, (800, 100, 100))))                   # a whole reading, but too soon
    await hass.async_block_till_done()
    assert len(got) == 1
    clock.now += 1
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=3))
    await hass.async_block_till_done()
    assert got[-1] == ([800.0, 100.0, 100.0], None)
    live.stop()
    live.stop()


async def test_an_unchanged_meter_is_read_again(hass, clock):
    meter = Meter(power=list(POWER))
    _set(hass, dict(zip(POWER, (100, 100, 100))))
    live, got = _live(hass, meter)
    for eid in POWER:                                               # reported again with the same value
        hass.states.async_set(eid, "100", {**W})
    await hass.async_block_till_done()
    assert len(got) == 1
    clock.now += HEARTBEAT_S - 1
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=HEARTBEAT_S))
    await hass.async_block_till_done()
    assert len(got) == 1                                            # read less than a heartbeat ago
    clock.now += HEARTBEAT_S
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=2 * HEARTBEAT_S))
    await hass.async_block_till_done()
    assert len(got) == 2
    live.stop()


async def test_a_single_total_is_one_phase_for_the_learning(hass, clock):
    meter = Meter(power=[TOTAL], reactive=["sensor.meter_reactive"])
    live, got = _live(hass, meter)
    hass.states.async_set("sensor.meter_reactive", "0.2", {"unit_of_measurement": "kvar"})
    _set(hass, {TOTAL: 2.5}, unit="kW")
    await hass.async_block_till_done()
    assert got == [([2500.0, 0.0, 0.0], [200.0, 0.0, 0.0])]
    live.stop()
