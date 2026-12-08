"""Every text in English, Swedish and Finnish; entity ids in English whatever the language; the note about support."""
import json
import re
from pathlib import Path

from homeassistant.helpers import entity_registry as er

from custom_components.cozify_energy.const import DOMAIN

from .test_appliance_learning import _setup

BASE = Path(__file__).parent.parent / "custom_components" / "cozify_energy"
SUPPORT = {"en": "Cozify supports this integration on a best-effort basis", "sv": "Cozify stöder den här integrationen i mån av möjlighet",
           "fi": "Cozify tukee tätä integraatiota mahdollisuuksien mukaan"}


def _flat(d, prefix=""):
    out = {}
    for k, v in d.items():
        out.update(_flat(v, f"{prefix}{k}.") if isinstance(v, dict) else {f"{prefix}{k}": v})
    return out


def test_every_text_exists_in_all_three_languages():
    base = _flat(json.loads((BASE / "strings.json").read_text(encoding="utf-8")))
    for lang in ("en", "sv", "fi"):
        got = _flat(json.loads((BASE / "translations" / f"{lang}.json").read_text(encoding="utf-8")))
        assert set(got) == set(base), lang
        assert not [k for k, v in got.items() if not str(v).strip()], lang
    js = (BASE / "frontend" / "cozify-energy-strategy.js").read_text(encoding="utf-8")
    keys = {}
    for lang in ("en", "sv", "fi"):
        start = js.index(f"\n  {lang}: {{")
        keys[lang] = set(re.findall(r"(?:^|[\s,{])([a-z_0-9]+): [\"`]", js[start:js.index("\n  },", start)]))
    assert keys["en"] == keys["sv"] == keys["fi"] and len(keys["en"]) > 60


def test_the_note_about_support_is_shown_where_people_look():
    for lang, words in SUPPORT.items():
        d = json.loads((BASE / "translations" / f"{lang}.json").read_text(encoding="utf-8"))
        for text in (d["config"]["step"]["user"]["description"], d["options"]["step"]["init"]["description"],
                     d["options"]["step"]["report"]["description"]):
            assert words in text and "'" not in text, lang
    js = (BASE / "frontend" / "cozify-energy-strategy.js").read_text(encoding="utf-8")
    assert all(words in js for words in SUPPORT.values()) and 'T(l, "disclaimer")' in js
    readme = (BASE.parent.parent / "README.md").read_text(encoding="utf-8")
    assert SUPPORT["en"] in readme and "open to the community" in readme


async def test_entity_names_follow_the_language_and_the_ids_do_not(hass, mock_meter, tmp_path):
    hass.config.language = "fi"
    mock_meter()
    await _setup(hass, {}, tmp_path)
    reg = er.async_get(hass)
    ids = {e.unique_id.removeprefix("nilm_entry_"): e.entity_id for e in reg.entities.values()
           if e.platform == DOMAIN}
    assert ids["nilm_unknown"] == "sensor.cozify_energy_unknown_appliance_events"        # from the English name
    assert ids["nilm_pick"] == "select.cozify_energy_event_to_name"
    state = hass.states.get("sensor.cozify_energy_unknown_appliance_events")
    assert state.attributes["friendly_name"] == "Cozify Energy Tuntemattomat laitetapahtumat"
