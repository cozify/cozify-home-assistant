<!-- ha-marketplace:exclude-start -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/cozify_energy/brand/dark_logo@2x.png">
    <img src="custom_components/cozify_energy/brand/logo@2x.png" alt="Cozify" width="280">
  </picture>
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/marketplace_repository/?owner=cozify&repository=energy-home-assistant&category=integration"><img src="https://my.home-assistant.io/badges/marketplace_repository.svg" alt="Open your Home Assistant instance and open this repository in the Marketplace."></a>
</p>

<p align="center">
  <a href="https://github.com/cozify/energy-home-assistant/releases/latest"><img src="https://img.shields.io/github/v/release/cozify/energy-home-assistant?label=release" alt="Latest release"></a>
  <a href="https://github.com/cozify/energy-home-assistant/releases"><img src="https://img.shields.io/github/v/release/cozify/energy-home-assistant?include_prereleases&label=pre-release" alt="Latest pre-release"></a>
  <a href="https://github.com/cozify/energy-home-assistant/releases"><img src="https://img.shields.io/github/downloads/cozify/energy-home-assistant/total?label=downloads" alt="Downloads, all releases"></a>
  <a href="https://github.com/cozify/energy-home-assistant/releases/latest"><img src="https://img.shields.io/github/downloads/cozify/energy-home-assistant/latest/total?label=downloads%40latest" alt="Downloads, latest release"></a>
  <a href="https://github.com/cozify/energy-home-assistant/actions/workflows/validate.yml"><img src="https://github.com/cozify/energy-home-assistant/actions/workflows/validate.yml/badge.svg" alt="Validate"></a>
  <a href="https://github.com/cozify/energy-home-assistant/actions/workflows/tests.yml"><img src="https://github.com/cozify/energy-home-assistant/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <a href="https://github.com/cozify/energy-home-assistant/blob/main/LICENSE"><img src="https://img.shields.io/github/license/cozify/energy-home-assistant" alt="License"></a>
</p>
<!-- ha-marketplace:exclude-end -->

# Cozify Energy for Home Assistant

Custom integration for Home Assistant that learns which appliances use the electricity from the readings of your house meter: the sauna, the washing machine, the car charging. Everything happens locally, inside Home Assistant; nothing is sent anywhere.

It works with the Cozify HAN, available at <https://www.cozify.fi/products/cozify-han>, and with other power meters: a meter behind a Cozify HUB, or any meter whose power sensors are in Home Assistant (a P1 reader, a Shelly EM, a clamp meter).

If you find this integration useful, we would be grateful if you could add a star ⭐ at <https://github.com/cozify/energy-home-assistant>.

> **Support.** Cozify supports this integration on a best-effort basis. It is a contribution to the ecosystem by Cozify and open to the community for further development. Problems can be reported as an issue on GitHub; pull requests are welcome. What changed in each version is in the [releases](https://github.com/cozify/energy-home-assistant/releases).

**Languages.** English is the default. With Home Assistant set to Swedish or Finnish, the setup and option pages, the repair notices, the entity names and the dashboard are in that language (the dashboard follows the language of the user who looks at it). Entity ids are the same in every language.

## Features

- **Appliance recognition:** Detects power steps per phase, groups them into appliance events and names them from a built-in starter library and from the names you give. Each named appliance gets its own on/off entity.
- **Any house meter:** A Cozify HAN, a meter behind a Cozify HUB, or the power sensors of any other meter. The best results come from power per phase (L1, L2, L3); one total power works too, with weaker recognition.
- **Devices around the house help:** Plugs and relays that measure their own power (also those behind a Cozify HUB), switches, heat pumps, chargers and temperatures name the events that happen at the same time.
- **Learn from history:** Finds past events in the readings Home Assistant has already recorded, so you can name them at once.
- **Consumption per appliance:** Today's consumption split between measured devices, named appliances and the always-on power, with cost when the meter has a price.
- **Ready-made dashboard:** Recognised appliances, today's consumption and the events to name, in a few clicks.
- **Takes over from Cozify HAN:** A Cozify HAN that had appliance learning on hands it over with its learned appliances, settings and history.

## Requirements

- Home Assistant 2026.7 or later; the two latest releases are supported.
- A house meter in Home Assistant: the Cozify HAN integration, the Cozify HUB integration, or any integration that shows the meter's power as sensors (W or kW).
- The recorder (on by default) for learning from history and for the past days' consumption.

## Installation

### Step 1: Install from the Marketplace

Cozify Energy is in the Home Assistant Marketplace (Home Assistant 2026.11 or later). On older versions, install it from HACS.

<!-- ha-marketplace:exclude-start -->
[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=cozify&repository=energy-home-assistant&category=integration)

1. Go to **Settings → Marketplace** and search for **Cozify Energy**.
2. Open the result and select **Install**, check the version and select **Install** again.
<!-- ha-marketplace:exclude-end -->
3. Restart Home Assistant if Settings → Repairs asks for it.

To try a release candidate before it is released, enable the **Pre-release** switch of the repository under **Settings → Devices & services → Marketplace** (the entity is disabled by default).

### Step 2: Add the integration

1. Go to **Settings → Devices & services → Add integration** and search for **Cozify Energy**.
2. Choose where the readings come from:
   - **Take over the appliance learning of a Cozify HAN**: shown when a Cozify HAN had appliance learning on (see [Moving from Cozify HAN](#moving-from-cozify-han)).
   - **A Cozify HAN**: its sensors are found by themselves.
   - **A meter behind a Cozify HUB**: pick the meter.
   - **Another meter: pick its power sensors**.
3. Answer the questions about your home (optional) and select **Submit**.

What setup asks:

| Field | What it is |
|---|---|
| **Cozify HAN** | The Cozify HAN entry whose readings are used. Its power per phase, export, reactive power, energy counter and total price are found by themselves. |
| **Meter** | The meter behind a Cozify HUB. The power of each phase is used when the hub shows it; otherwise the total power. |
| **Power L1** / **Power L2** / **Power L3** | Another meter's power sensors for the whole house, one per phase. Only one total power? Put it in the L1 field and leave L2 and L3 empty. |
| **Export L1** / **Export L2** / **Export L3** | Optional: the power fed to the grid, per phase (or the total export in the L1 field), when you have solar panels. It is subtracted from the import. |
| **Reactive power L1** / **Reactive power L2** / **Reactive power L3** | Optional: reactive power in var or kvar, as many as power sensors. It helps to tell motors from heaters. |
| **Total power of the house (optional)** | The meter's own total, for the dashboard. Without it the phases are added up. |
| **Energy counter, imported (optional)** | The meter's kWh counter. It gives exact daily totals; without it they are worked out from the power. |
| **Electricity price per kWh (optional)** | A sensor with the total price per kWh (EUR/kWh, c/kWh, SEK/kWh, …) for the cost of each appliance. A Cozify HAN's price is used by itself. |
| **How the home is heated** | District heating, direct electric heating, heat pump, or other (wood, oil, gas). Optional; it keeps the learning from suggesting what the home cannot have. |
| **What the home has** | The big appliances: electric car, sauna, air source heat pump, water heater, floor heating, engine heater, dishwasher, washing machine, tumble dryer. Optional. |
| **Brand and model (optional)** | Asked only for the appliances ticked above, for example "Harvia Kivi PI70". A model the integration knows gets an exact starting point. |

The sensors must be power sensors in W or kW (export and import the same), reactive power in var or kvar, and the energy counter in Wh, kWh or MWh; setup says which field is wrong. Everything except the meter can be left empty and changed later under **Configure** (see [Options](#options)). The meter's sensors and the price can be changed later with **Reconfigure** (⋮ on the entry): **Change the meter's sensors**, or **Electricity price** for a Cozify HAN or HUB meter.

## Moving from Cozify HAN

Up to version 1.1, the Cozify HAN integration learned the appliances itself. From Cozify HAN 1.2.0 on, the learning is here, in Cozify Energy, so that it works with other meters too. Nothing learned is lost:

1. Update **Cozify HAN** to 1.2.0 or later and restart Home Assistant. Cozify HAN keeps reading the meter as before; Settings → Repairs points you here.
2. Install **Cozify Energy** (above) and add it. Choose **Take over the appliance learning of a Cozify HAN** and pick the HAN.
3. That is all. The learning settings come along (devices that help, rooms, the household answers); the learned appliances and events move with their database; and the entities, such as `binary_sensor.cozify_han_sauna` or `sensor.cozify_han_appliance_learning_status`, move with the **same entity ids**, so their history, dashboards and automations keep working.

If the HAN still runs the learning (Cozify HAN older than 1.2.0, or not restarted yet), setup says so and waits until it no longer does. New entities created by Cozify Energy are named `cozify_energy_…`. The events are now `cozify_energy_unknown_appliance` and `cozify_energy_appliance_detected`, the actions `cozify_energy.*` and the dashboard `custom:cozify-energy`: change those in your automations and dashboards.

## Removing

Settings → Devices & services → **Cozify Energy** → ⋮ → **Delete**. Then remove it from the Marketplace
(Settings → Marketplace → Cozify Energy → ⋮ → **Remove**) and restart Home Assistant. Nothing is changed on
the meter. Appliance learning keeps its database in Home Assistant's configuration folder
(`.storage/cozify_energy_appliances_*.db`); delete that file too if you do not want to keep what it learned.

## Options

**Settings → Devices & services → Cozify Energy → Configure** opens a menu. Each page changes only its own settings.

**Devices that help**

| Option | Default | What it does |
|---|---|---|
| **Known loads to mask (e.g. EV charger status)** | none | Entities that tell when a known load, such as an EV charger, is running (a charging state); power steps while it runs are left out of the learning. |
| **Devices that give hints (switches, plugs, sensors)** | none | Entities whose changes help to name the events that happen at the same time. |
| **Use devices around the house automatically (switches, plugs, chargers, heat pumps, temperatures)** | on | Power sensors are subtracted from the readings and name events directly; switches, heat pumps and temperatures become hints. The meter's own sensors are never used. |
| **Devices to leave out** | none | Entities the automatic hints must not use, for example a second whole-house meter. |

**House and rooms**

| Option | What it does |
|---|---|
| **Name of this place** | The name of this entry (Home, Cottage). |
| **Rooms measured by this meter** | The Home Assistant areas whose devices this meter measures. Empty: all rooms. Matters with several meters; a room belongs to one meter. |
| **Test device: do not show as a house** | For a meter on a test bench. |

**Household**: **How the home is heated**, **What the home has** and **Brand and model**, the same questions as at setup.

**Tell about an appliance**: **Name**, **Brand and model** and **Description** in your own words. The learning uses what it understands to name the appliance. Writing the same name again changes the description; only the name removes it.

**Report a problem**: **What is it about?**, **When did it happen?**, **What happened?** and **Include the names of my appliances**. The next page gives a finished mail to Cozify support and a report file; nothing is sent from Home Assistant.

## Ready-made dashboard

**Settings → Dashboards → Add dashboard → Cozify Energy** (under *Community dashboards*). Its options are in the dashboard's raw configuration:

```yaml
strategy:
  type: custom:cozify-energy
  advanced: false   # true adds the Learning view: learning from history, the meter, statistics
  luxury: true      # glowing cards when button-card (Marketplace) is installed
  language: en      # en, fi or sv; leave out to follow Home Assistant
```

The dashboard finds the entities itself and follows the integration's updates; choose *Take control* only if you want to edit it by hand.

## Appliance learning

The integration reads the house meter whenever its sensors change. The changes of one reading (L1, L2, L3, export and reactive power arrive together) become one sample; a meter that reports only changes is read again every ten seconds. When a value is missing or unavailable, the sample is skipped: a gap is never read as zero power. From the samples it detects power steps per phase, groups them into appliance events and names them from a built-in starter library and from the names you give. Each named appliance gets its own on/off entity. Plugs and chargers that measure their own power, switches, heat pumps and temperatures in Home Assistant are used automatically to name events. *Learn from history* (action `cozify_energy.learn_from_history`) finds events in the readings Home Assistant has already recorded. Everything stays local. See [docs/APPLIANCE_LEARNING.md](docs/APPLIANCE_LEARNING.md).

With power per phase an appliance is recognised by its power and by which phases it uses; a three-phase sauna and a one-phase kettle of the same power are told apart. With one total power only the power and the shape over time are left, so more events are asked about.

Learning runs for one meter at a time; with several entries, the oldest one learns and the others say so.

| Entity | What it shows |
|---|---|
| `sensor.cozify_energy_appliance_learning_status` | The state of the learning, with the meter's state, cycles found, followed devices and the model in its attributes. |
| `sensor.cozify_energy_unknown_appliance_events` | How many events wait for a name; the list is in the attributes. |
| `sensor.cozify_energy_last_appliance_event` | The latest event. |
| `sensor.cozify_energy_active_appliances` | The appliances running now. |
| `sensor.cozify_energy_consumption_today` | Today's consumption, split per appliance in the attributes. |
| `sensor.cozify_energy_always_on_power` | The power that is always on. |
| `binary_sensor.cozify_energy_<appliance>` | On while that appliance runs. |

The select, text and button entities (*Event to name*, *Appliance name*, *Name event* and others) are used by the dashboard to name events.

### Events

Each event fires `cozify_energy_appliance_detected` (recognised) or `cozify_energy_unknown_appliance` (to be named), with `cycle_id`, `power_w`, `duration_s`, `phases`, `label`, `score` and `alternatives`. For example, a notification when the sauna is on:

```yaml
triggers:
  - trigger: event
    event_type: cozify_energy_appliance_detected
    event_data:
      label: Sauna
actions:
  - action: notify.notify
    data:
      message: "The sauna is on ({{ trigger.event.data.power_w }} W)"
```

### Actions

These work while appliance learning runs; otherwise they say so.

| Action | What it does |
|---|---|
| `cozify_energy.label_cycle` | Names an appliance event: `cycle_id`, `name`, `category`. |
| `cozify_energy.ignore_cycle` | Leaves an event out of the learning: `cycle_id`. |
| `cozify_energy.learn_from_history` | Finds events in the readings Home Assistant has already recorded: `days`, optional `phase_entities` and `entry_id`. |
| `cozify_energy.export_cycles` | Returns the learned events as a response, for checking or for a problem report: optional `days`, `offset`, `limit`. |

## Troubleshooting

- **Setup says the meter's sensors were not found:** the meter's own integration must be set up and its sensors enabled. For a Cozify HAN, check that the HAN's power per phase sensors exist; for a Cozify HUB meter, that its power sensor is enabled.
- **Nothing is recognised:** the status sensor's `meter` attribute shows whether readings arrive. A meter that reports seldom (once a minute) misses short events; one total power recognises less than power per phase.
- **The take-over waits:** Cozify HAN older than 1.2.0, or not restarted after the update, still runs the learning. Update and restart it; Cozify Energy finishes the take-over by itself.
- **Report a problem:** *Configure → Report a problem* prepares a mail to Cozify support with what the integration knows. Read the mail and the report file before you send them; appliance names can be left out on the same page.
- Debug logging in `configuration.yaml`:
  ```yaml
  logger:
    default: warning
    logs:
      custom_components.cozify_energy: debug
  ```

## Development, versions and releases

**Contributing.** This repository is the source. Fork `cozify/energy-home-assistant`, make your change on
a branch of your fork and open a pull request against `main`. Keep the pull request to one topic,
include tests, and leave the version number alone: it is set when a release is made. Code is always
English; text that users see goes in the translation files (`translations/en.json`, `fi.json`,
`sv.json` and `strings.json`). Never include anything from your own home (serial numbers, addresses,
Wi-Fi names, names of people, places or appliances, screenshots). Pull requests are merged after
review and green checks. More in [CONTRIBUTING](.github/CONTRIBUTING.md) and [AGENTS.md](AGENTS.md).

**Development happens on `main`.** Changes land there through pull requests; `main` is what the next
release is made from.

**Versions** follow semantic versioning: `X.Y.Z`, where Z is a fix, Y adds features, and X means users
must do something when they update. Release candidates are `X.Y.Z-rcN`. Tags have no `v` prefix.

**Releases** are made from `main`, release candidates included. A release candidate is published as a
GitHub pre-release; only users who turn on the Pre-release switch in the Marketplace are offered it.
Fixes found in testing go to `main` and into the next candidate. When a candidate has been tested on a
real installation and a maintainer has approved the release, `X.Y.Z` is published from `main` as a regular
GitHub release. The Marketplace offers it to everyone within about 10 hours.

**Supported Home Assistant versions:** the two latest releases are supported, and the integration
works back to the version in `hacs.json`.

---
*Note: Cozify Oy develops and tests this integration. Support is given on a best-effort basis.*
