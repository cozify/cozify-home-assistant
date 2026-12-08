"""What the meter sensors show when a reading is missing, malformed, or a new day starts."""
from datetime import timedelta
from unittest.mock import patch

from homeassistant.const import CONF_HOST
from homeassistant.util import dt as dt_util

from custom_components.cozify.han import sensor as sensor_mod

from .conftest import HOST


class Coordinator:
    def __init__(self, data=None):
        self.data = data
        self.last_update_success = True

    def async_add_listener(self, *_a, **_k):
        return lambda: None


class Entry:
    entry_id = "values_entry"

    def __init__(self):
        self.options = {}
        self.data = {CONF_HOST: HOST}


def _make(cls, data, *args):
    return cls(Coordinator(data), Entry(), *args, {})


def test_counters_and_phases_without_a_reading():
    energy = _make(sensor_mod.CozifyEnergySensor, None, "ic", "Total Power Imported")
    assert energy.native_value is None
    energy.coordinator.data = {"realtime": {"ic": "not a number"}}
    assert energy.native_value is None
    phase = _make(sensor_mod.CozifyArraySensor, None, "pi", 1, "Power Import L1", "W")
    assert phase.native_value is None
    phase.coordinator.data = {"realtime": {"pi": [100, "garbage"]}}
    assert phase.native_value == 0.0
    phase.coordinator.data = {"realtime": {"pi": [100]}}           # a phase the meter does not report
    assert phase.native_value == 0.0


def test_daily_maximums_keep_the_top_and_start_again_each_day():
    today = dt_util.now()
    sensors = [
        (_make(sensor_mod.CozifyMaxCurrentSensor, None, "Current Max L1", 0), "i", [9.5]),
        (_make(sensor_mod.CozifyPeakPowerSensor, None), "p", [4200]),
        (_make(sensor_mod.CozifyPeakImportPowerSensor, None), "pi", [4200]),
        (_make(sensor_mod.CozifyPeakExportPowerSensor, None), "pe", [4200]),
    ]
    for ent, key, top in sensors:
        assert ent.native_value == 0.0                              # nothing read yet
        ent.coordinator.data = {"realtime": {key: top}}
        assert ent.native_value == top[0]
        ent.coordinator.data = {"realtime": {key: ["broken"]}}      # a bad reading keeps the maximum
        assert ent.native_value == top[0], key
        ent.coordinator.data = {"realtime": {key: [1]}}
        with patch.object(sensor_mod.dt_util, "now", return_value=today + timedelta(days=1)):
            assert ent.native_value == 1.0, key                     # a new day starts from the reading


def test_configuration_timestamp_and_identity_without_data():
    conf = _make(sensor_mod.CozifyHANConfigSensor, None, "fuse", "Main Fuse Size", "A", "mdi:fuse", None)
    assert conf.native_value is None
    ts = _make(sensor_mod.CozifyTimestampSensor, {"realtime": {"ts": "yesterday"}})
    assert ts.native_value is None
    ts.coordinator.data = {"realtime": {"ts": 1735682400000}}       # the stream reports milliseconds
    assert ts.native_value == dt_util.utc_from_timestamp(1735682400)
    ident = sensor_mod.CozifyDiagnosticSensor(Coordinator({}), Entry(), "IP Address", None, {})
    assert ident.native_value is None
    serial = sensor_mod.CozifyDiagnosticSensor(Coordinator({"status": {"serial": "SN-A01-0000"}}), Entry(),
                                               "Serial Number", None, {}, "serial")
    assert serial.native_value == "SN-A01-0000"                     # read later from the status
