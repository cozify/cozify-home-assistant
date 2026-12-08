# AGENTS.md

How to work on this repository: the Cozify Energy integration for Home Assistant (domain
`cozify_energy`), published through the Home Assistant Marketplace. It recognises appliances from the
readings of the house meter: a Cozify HAN, a meter behind a Cozify HUB, or any meter whose power
sensors are in Home Assistant. Read this before changing code or making a release. Contributors'
guidelines are in `.github/CONTRIBUTING.md`.

## Rules

- **Code is always English**: identifiers, comments, docstrings, file names, view paths, option and
  state values. User-facing text lives in `translations/` (en, fi, sv) and `strings.json`; word lists
  that match what users type in their own language are data.
- **This repository is public.** Never commit anything from a real home: serial numbers (`SN-A01-`),
  MAC or IP addresses, Wi-Fi names, people's or place names, appliance lists, dated measurements or
  screenshots of a real installation. Tests use placeholders (`SN-A01-0000`, `192.0.2.x`,
  `example.com`).
- **Commits, pull requests and release notes** describe the change. They do not name tools or
  assistants used to write it, and carry no `Co-Authored-By` or session lines of one.
- Every change comes through a pull request to `main` (squash merge, one approval, checks green).
  Maintainers' branches are `feature/*`; they cannot be force-pushed.

## How it is built

- **The meter is other integrations' entities** (`source.py`). `resolve()` turns an entry's data into
  a `Meter`: L1-L3 power (or one total), export, reactive, total, energy counter and price.
  - *Cozify HAN*: found by the HAN's unique ids, `{han entry id}_pi_1..3`, `pe_1..3`, `r_1..3`, `pi_0`,
    `ic`, `price_total_main`.
  - *Cozify HUB*: the device's sensors `{device id}_phase_power_1..3` when present, else
    `active_power` or `power`; `total_power` is its energy counter. The hub shows no export or
    reactive power.
  - *Any meter*: the entities the user picked; units are converted (W, kW; var, kvar; Wh, kWh, MWh).
- **Live samples come from state changes** (`LiveSource`): the changes that arrive within
  `WINDOW_S` (or as soon as every sensor of the reading has reported) become one sample, at most one
  per `MIN_INTERVAL_S`, and a meter that only reports changes is read again every `HEARTBEAT_S`. A
  reading with a power value missing or unavailable is **skipped, never fed as zero**; that would
  look like every appliance switching off.
- **One total power** works too: the library then matches without the phase split (`Library.blind`),
  and recognition is weaker. Say so in the UI, never hide it.
- **One entry learns at a time** (`learning_owner`: the oldest enabled entry). Each entry has its own
  database, `.storage/cozify_energy_appliances_<entry id>.db`.
- **Taking over from Cozify HAN** (`takeover.py`): Cozify HAN 1.1 ran the learning itself. The flow
  step `takeover` copies the learning options; the first setup moves the database and moves every
  learning entity with `async_update_entity_platform`, keeping its entity id (and so its history).
  The unique ids become `{energy entry id}_<same suffix>`. While Cozify HAN still has one of them
  loaded, setup raises `ConfigEntryNotReady` rather than create a second entity. Every step can run
  again. This is a contract with the HAN side: change it only together with `cozify/han-home-assistant`.
- Entity ids come from the English names in every language (`entity.py`).

## Development flow

- **This repository is the source.** Contributors fork it, work on a branch of their fork and open a
  pull request against `main`. A copy developed elsewhere is never exported over this repository:
  that would overwrite fixes made here.
- **`main` is where development happens, and every release is made from it**, release candidates
  included, whenever the maintainers decide. There are no release or hotfix branches: a fix, also one
  to a released version, goes to `main` through a pull request and the next release carries it.
  Maintainers' own branches in this repository are `feature/*`. This is enforced: the ruleset
  "Protect branches" lets only `feature/*` and `dependabot/*` be created, `Sanity` fails a pull request
  that does not target `main`, the "Release" workflow refuses a tag that is not on `main`, and releases
  are immutable.
- **Contributors do not change the version** in `manifest.json`; the release sets it. A development
  copy must never carry a version above the next release.
- **Versions:** semantic versioning, `X.Y.Z` (Z fixes, Y features, X needs action from users),
  release candidates `X.Y.Z-rcN`, tags without `v`. The first version is 1.2.0, the version of
  Cozify HAN in which the learning moved here.

## Quality scale

The target is the [Home Assistant integration quality scale](https://contributors.home-assistant.io/core/quality-scale/),
one tier at a time: **Bronze and Silver reached, Gold next**. Custom integrations get no tier and the
Marketplace shows none; the scale is our own bar. Every rule and its state is in
`custom_components/cozify_energy/quality_scale.yaml` (`done`, `todo`, or `exempt` with a reason).
hassfest does not read the file for custom integrations, so `tests/test_quality_scale.py` checks that
every rule is listed and that Bronze and Silver have no `todo`. A change that breaks a `done` rule is a
bug; a change that completes a rule updates the file in the same pull request.

What keeps Silver:

- `parallel-updates`: every platform module sets `PARALLEL_UPDATES` (`0` for sensor and binary_sensor,
  which only show what the learning found; `1` for select, button and text, which change the shared
  learning state). A new platform sets it too; the quality-scale test checks the list.
- `log-when-unavailable`: `LiveSource` logs once when the meter's power goes missing and once when it
  is back. Never log a skipped sample above debug.
- `action-exceptions`: actions raise `ServiceValidationError` for wrong input and `HomeAssistantError`
  when they cannot run, with translation keys.
- `config-entry-unloading`: the platforms unload first; the live readings and the learning stop after.
- `docs-installation-parameters` and `docs-configuration-parameters`: README lists every setup field and
  every option under the labels of `translations/en.json`; a test fails when a label is missing.
- `test-coverage`: above 95 % in every module, not only in total (`pytest
  --cov=custom_components.cozify_energy --cov-report=term-missing`, on both test packages). A change
  brings its tests.

**Then Gold**: `diagnostics` (redacted), `icon-translations`, `entity-category`,
`entity-device-class`, `entity-disabled-by-default`, and README `docs-known-limitations`. Platinum adds
`strict-typing`.

## Supported Home Assistant versions

The two latest monthly Home Assistant releases are **supported**: their checks block the merge, and a
break there is fixed. The four releases before them **work**: they are tested, and one that breaks
raises the minimum instead of being fixed. `hacs.json` `homeassistant` is the oldest of the six.

`.github/workflows/tests.yml` runs the full tests on all six releases: up to 2026.10 on
`pytest-homeassistant-custom-component` (it ended at 2026.10.4), from 2026.11 on Home Assistant's own
`pytest-homeassistant`. Never install both in one environment; `tests/common.py` imports the helpers
from whichever is present. `.github/workflows/ha-release-watch.yml` opens an issue when a new Home
Assistant release moves the window or the test package catches up. Moving the window means: the matrix
in `tests.yml`, `hacs.json`, the pin in `requirements_test.txt`, the supported versions in `README.md`,
the required checks on `main` (below), and a release.

## Checks

- `validate.yml`: `hacs/action` and `hassfest`.
- `tests.yml`: pytest per Home Assistant release and **Dashboard templates**
  (`node tests/js/run-templates.mjs`): it generates the dashboard in every language and runs every
  button-card `[[[ … ]]]` template. A template that throws renders nothing, and no Python test sees it.

**Required on `main`** (ruleset "Protect default branch"): `Hassfest`, `HACS`, `Dashboard templates`,
`Sanity` and the checks of the two supported Home Assistant releases. When the window moves, change
these names in the ruleset once the new checks have passed on that pull request and before merging it.

## Marketplace requirements

- `hacs.json` in the root, `name` and `homeassistant` (the minimum version) set.
- **The Marketplace installs a ZIP attached to the release** (`hacs.json`: `zip_release`, `filename`
  `cozify_energy.zip`), not the repository's files, so a release without the ZIP cannot be installed.
  Releases are published by the workflow "Release" when their tag is pushed: it builds the ZIP from
  `custom_components/cozify_energy/`, checks that the manifest version is the tag, attaches it to the
  draft and publishes it.
- `manifest.json`: `domain`, `documentation`, `issue_tracker`, `codeowners`, `name`, `version`.
  `version` must equal the release tag. Versions sort in AwesomeVersion order:
  `1.2.0-rc1 < 1.2.0`.
- Brand images in `custom_components/cozify_energy/brand/`.
- **Users get the latest published GitHub release.** A tag alone is not shown. The release body is
  what Home Assistant shows as the update notes.

## Making a release

1. **Releases are made from `main` only.** Set the version in `manifest.json` through a pull request
   to `main` and merge it.
2. **Release candidate:** version `X.Y.Z-rcN`. Create a GitHub **pre-release** as a **draft** with the
   release notes as its body, then push the tag `X.Y.Z-rcN` to that `main` commit. The "Release"
   workflow attaches the ZIP and publishes the draft. Never publish a release by hand. Test on a real
   installation: each kind of meter, and a take-over from Cozify HAN 1.1 (entity ids and history kept,
   learned appliances still there).
3. **Final, only after the release candidate has been tested and a maintainer has said to release:**
   version `X.Y.Z` merged to `main`, then a regular release drafted with its notes and the tag pushed.
4. Version tags cannot be changed or deleted except by organisation admins. Do not reuse a version.

Before tagging, check the diff for private details and non-English code (see Rules).

### Release notes

**The GitHub release is the only changelog.** There is no `CHANGELOG.md` or other notes file. Write the
body in English, in this shape:

```markdown
One or two sentences: what changes for the user.

**Do I need to do anything?** No. Update and restart Home Assistant. (Or exactly what to do.)

<details>
<summary>Technical details</summary>

- One line per technical change.

</details>
```

A final release's notes cover everything since the previous final release.

## Pull request checks

The workflow "Pull request checks" (job `Sanity`, `tools/pr_check.py`, also run by the tests on the
tree) refuses:

- a `CHANGELOG`, `CHANGES`, `HISTORY`, `NEWS` or `RELEASE_NOTES` file;
- build output, local state and secrets (`*.pyc`, `.coverage`, `tests/testing_config/.storage/`,
  virtual environments, `.env`, keys);
- files over 1 MiB;
- translations whose keys differ from `strings.json`;
- commit messages that name a tool or an assistant (`Co-Authored-By` of one, session links);
- a manifest version older than the base branch's;
- a pull request that does not target `main`.

Private details from a real home cannot be detected reliably: check the diff for them yourself.
