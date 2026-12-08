# Sharing learned signatures (design, not implemented)

The starter library (`nilm/library/seed.json`) gives a new installation a first guess from published
figures. The homes that already use Cozify Energy know much more: what a given sauna heater, heat pump
or charger really looks like on a meter. This is a design for letting users give that back, **features
only**, so that the next home recognises the appliance from day one.

Nothing here is built yet. It is written down so that the privacy limits are decided before the code.

## What is shared

Per appliance, only one the user has **named and confirmed**, and only the features the matching uses:

| Field | Example | Notes |
|---|---|---|
| `kind` | `sauna` | from the fixed list of kinds (`household.KINDS`), never the user's name for it |
| `brand`, `model` | `Harvia`, `KIP90` | optional, only when the user typed them under *Household* and ticks them again in the preview |
| `phases` | 3 | the number of phases, never which ones |
| `power_w` | [3000, 3000, 3000] | median per phase, sorted, rounded to 50 W |
| `reactive_ratio` | 0.02 | median reactive / active power, rounded to 0.01; left out when the meter has none |
| `duration_min` | [20, 90] | 10th and 90th percentile, rounded to 5 minutes |
| `shape` | `elements` | the coarse shape the engine already knows (`steps`, `elements`, `pulses`) |
| `n` | 14 | how many confirmed cycles the features come from (at least 5) |
| `meter` | `phases` | `phases` or `total`: whether the features could see the phase split |
| `version` | `1.3.0` | the integration version that exported it |

**Never shared:** the names the user gave, rooms and areas, entity and device ids, any timestamp,
time of day or weekday, raw or minute readings, the house's total consumption, the list of the home's
other appliances, prices, the location or country, and anything about when the home is empty.

## Export

A button on the dashboard's *Learning* view and an action `cozify_energy.export_signatures` build the
file from the local database. Nothing is sent: the result is a JSON file to download (the same signed,
30-minute link as the problem report), shown first as a preview with one tick box per appliance.

```json
{
  "schema": 1,
  "signatures": [
    {"kind": "sauna", "brand": "Harvia", "model": "KIP90", "phases": 3, "power_w": [3000, 3000, 3000],
     "duration_min": [20, 90], "shape": "elements", "n": 14, "meter": "phases", "version": "1.3.0"}
  ]
}
```

The export refuses appliances with fewer than 5 confirmed cycles, and kinds the household said it
does not have.

## Getting it into the library

1. The user opens a pull request that adds the file as `contrib/signatures/<random id>.json`. The pull
   request template `.github/PULL_REQUEST_TEMPLATE/signatures.md` asks them to confirm that the file came
   from the export unchanged and that they read the preview.
2. A CI check (`tools/check_signatures.py`, run by the `Sanity` job) validates the file: the schema,
   no keys outside the table above, values in plausible ranges for the kind, `n` of at least 5, `brand`
   and `model` short and without anything that looks like an address, a serial or a name of a person.
3. Contributions are **not** merged into the shipped library one by one. A maintainer runs a tool that
   combines them per kind (and per model when given) into `nilm/library/community.json` with medians,
   and only for a profile backed by at least **three** independent contributions.

**Be honest about what a pull request reveals.** A pull request is public, tied to the contributor's
GitHub account, and stays visible after it is closed. Whoever contributes tells the world that they own
the appliances in the file. The aggregation protects the shipped library, not the pull request. Users
who do not want that can send the exported file to support@cozify.fi instead, and a maintainer adds it
without their name.

## Review and versioning

- `community.json` is separate from `models.json`. The model catalogue keeps its rule: manufacturer
  figures with a source, never measurements. Measured profiles live only in `community.json`, and a
  profile from `models.json` wins when both exist.
- A maintainer reviews every combined profile against the starter library and the manufacturer's data
  where there is any; a profile that disagrees with the manual is left out until it is understood.
- Every file has `schema`; a change in what is shared raises it, and the export and the check accept
  only the schemas they know. `community.json` is shipped with the integration's releases, so its
  version is the release version, and the release notes say what changed in it.
- A contributor can ask for their contribution to be removed; the combined profiles are then rebuilt
  without it in the next release. Git history keeps the old pull request; that is said in the template.

## Open questions

- Whether three contributions are enough when a model is rare (the median then still describes few homes).
- Whether `brand` and `model` should be limited to rows already in `models.json`, which would remove free
  text from the file altogether.
- How a home with one total power contributes without spoiling profiles that need the phase split
  (`meter: total` profiles are kept apart).
