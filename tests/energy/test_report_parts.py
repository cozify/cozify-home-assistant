"""The parts of a problem report on their own: settings, the summary and the plain-text details."""
import logging

import pytest

from custom_components.cozify.energy import report
from custom_components.cozify.energy.const import DOMAIN

from ..common import MockConfigEntry
from .conftest import METER_DATA

on = pytest.mark.skipif(not report.PROBLEM_REPORT, reason="problem report is turned off in this build")


def test_settings_are_shortened_and_private_ones_only_counted():
    out = report._options({
        "update_interval": 5, "prefer_sse": True, "transfer_type": "x" * 60, "house_name": "Home",
        "appliance_areas": ["a", "b"], "appliance_mask_entities": ["switch.a"], "cheap_hours": None,
        "transfer_winter": ("1.11", "31.3"), "odd": object(), "household_heating": "district",
    })
    assert out["update_interval"] == 5 and out["prefer_sse"] is True and out["cheap_hours"] is None
    assert out["transfer_type"] == "x" * 40                     # long text is cut
    assert out["house_name"] == 4 and out["appliance_areas"] == 2 and out["appliance_mask_entities"] == 1
    assert out["transfer_winter"] == 2 and out["odd"] == "object"
    assert "household_heating" not in out                       # the household has its own section


def test_the_summary_without_learning_says_so_and_shows_the_latest_warnings():
    text = report.summary({"data": {"meter": {"conf_v": "1.0.1.17", "data_source": "polling"},
                                    "log": ["one", "two", "three"]}})
    assert "Appliance learning: off" in text
    assert "Warnings and errors since start (3), the latest:" in text
    assert "  two" in text and "  three" in text and "  one" not in text


def test_details_list_the_devices_and_skip_what_cannot_be_read():
    cols = ["start", "end", "dp1", "dp2", "dp3", "label", "label_src", "status"]
    data = {"options": {"update_interval": 5},
            "learning": {
                "measured": [{"name": "device 1", "role": "charger", "watts": 7000, "scale": 2, "twins": True},
                             {"name": "device 2", "role": None, "watts": 40, "scale": 1}],
                "hints": [{"name": "device 3", "phases": 1, "power_w": 2000, "count": 4}],
                "described": [{"name": "appliance 1", "text": "evenings"}],
                "events": [[1735682400, 1735682700, 2000, 0, 0, None, None, "new"],
                           ["not a time", None, 0, 0, 0, "x", "user", "labelled"]],
                "event_columns": cols, "events_total": 2}}
    text = report.details({"ha": {"time_zone": "Not/AZone"}, "data": data}, events=5, extra=True)
    assert "Settings: update_interval=5" in text
    assert "device 1 charger 7000 W x2 same load as another" in text and "device 2 plug 40 W" in text
    assert "device 3 with 1-phase 2000 W 4 times" in text
    assert 'Described by the user: [{"name": "appliance 1"' in text
    assert "Latest events (2 of 2" in text
    assert "5.0 min L1 2000 W unknown (-, new)" in text          # an unknown zone falls back to UTC
    assert "labelled" not in text                               # the unreadable row is left out
    assert report.details({"data": {}}, events=0, extra=False) == ""


@on
async def test_the_meter_part_names_nothing(hass, mock_meter):
    mock_meter(p=(100, 200, 300), export=(0, 50, 0))
    entry = MockConfigEntry(domain=DOMAIN, data=METER_DATA, options={}, entry_id="parts_entry")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    out = report._sensors(hass, entry)
    assert out["source"] == "entities" and out["power_w"] == [100, 200, 300] and out["export_w"] == [0, 50, 0]
    assert out["phases"] == 3 and out["energy_counter"] and out["price"]
    assert "sensor." not in str(out)                                            # no entity ids
    bare = MockConfigEntry(domain=DOMAIN, data={"source": "entities"}, entry_id="bare")
    assert report._sensors(hass, bare) == {"source": "entities"}


@on
async def test_only_the_latest_five_report_files_are_kept(hass, mock_meter):
    mock_meter()
    entry = MockConfigEntry(domain=DOMAIN, data=METER_DATA, options={"prefer_sse": False},
                            entry_id="parts_entry")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    for i in range(7):
        await report.async_build(hass, entry, "other", "today", f"report {i}", True)
    kept = hass.data[DOMAIN]["reports"]
    assert len(kept) == 5
    assert "report 6" in list(kept.values())[-1][1] and not any("report 1\n" in t for _f, t in kept.values())


def test_a_log_line_that_cannot_be_formatted_is_dropped():
    handler = report._Log()
    record = logging.LogRecord("custom_components.cozify.energy.x", logging.WARNING, __file__, 1, "%s %s", ("one",), None)
    handler.emit(record)                                        # too few arguments: must not raise
    assert list(handler.lines) == []
