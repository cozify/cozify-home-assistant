<!-- ha-marketplace:exclude-start -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/cozify/brand/dark_logo@2x.png">
    <img src="custom_components/cozify/brand/logo@2x.png" alt="Cozify" width="280">
  </picture>
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/marketplace_repository/?owner=cozify&repository=cozify-home-assistant&category=integration"><img src="https://my.home-assistant.io/badges/marketplace_repository.svg" alt="Open your Home Assistant instance and open this repository in the Marketplace."></a>
</p>

<p align="center">
  <a href="https://github.com/cozify/cozify-home-assistant/releases/latest"><img src="https://img.shields.io/github/v/release/cozify/cozify-home-assistant?label=release" alt="Latest release"></a>
  <a href="https://github.com/cozify/cozify-home-assistant/releases"><img src="https://img.shields.io/github/v/release/cozify/cozify-home-assistant?include_prereleases&label=pre-release" alt="Latest pre-release"></a>
  <a href="https://github.com/cozify/cozify-home-assistant/releases"><img src="https://img.shields.io/github/downloads/cozify/cozify-home-assistant/total?label=downloads" alt="Downloads, all releases"></a>
  <a href="https://github.com/cozify/cozify-home-assistant/releases/latest"><img src="https://img.shields.io/github/downloads/cozify/cozify-home-assistant/latest/total?label=downloads%40latest" alt="Downloads, latest release"></a>
  <a href="https://github.com/cozify/cozify-home-assistant/actions/workflows/validate.yml"><img src="https://github.com/cozify/cozify-home-assistant/actions/workflows/validate.yml/badge.svg" alt="Validate"></a>
  <a href="https://github.com/cozify/cozify-home-assistant/actions/workflows/tests.yml"><img src="https://github.com/cozify/cozify-home-assistant/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <a href="https://github.com/cozify/cozify-home-assistant/blob/main/LICENSE"><img src="https://img.shields.io/github/license/cozify/cozify-home-assistant" alt="License"></a>
</p>
<!-- ha-marketplace:exclude-end -->

# Cozify for Home Assistant

Custom integration for Home Assistant for Cozify's products, in one integration:

- **Cozify HAN**: real-time energy data from the Cozify HAN (HAN/P1 meter reader) on your local network. The full Cozify HAN API is documented at <https://cozify.github.io/han-firmware/han-1.0.html>; with it you can build other integrations and solutions, also without Home Assistant. The HAN also has its own local user interface at `http://<HAN address>/ui`.
- **Cozify HUB**: the devices connected to a hub of the Cozify HUB family (ION, ZEN, DIN).
- **Appliance learning**: learns which appliances use the electricity from the readings of your house meter (the sauna, the washing machine, the car charging). It works with a Cozify HAN, a meter behind a Cozify HUB, or any meter whose power sensors are in Home Assistant. Everything happens locally, inside Home Assistant; nothing is sent anywhere.

The Cozify HAN is available at <https://www.cozify.fi/products/cozify-han>, the Cozify HUB at <https://www.cozify.fi/products/cozify-ion>.

If you find this integration useful, we would be grateful if you could add a star ⭐ at <https://github.com/cozify/cozify-home-assistant>.

> **Support.** Cozify supports this integration on a best-effort basis. It is a contribution to the ecosystem by Cozify and open to the community for further development. Problems can be reported as an issue on GitHub; pull requests are welcome. What changed in each version is in the [releases](https://github.com/cozify/cozify-home-assistant/releases).

**Languages.** English is the default. With Home Assistant set to Swedish or Finnish, the setup and option pages, the repair notices, the entity names and the dashboards are in that language (a dashboard follows the language of the user who looks at it). Entity ids are the same in every language. A Cozify HUB's devices and entities take the names they have in the Cozify app.

## Features

**Cozify HAN**

- **Real-time Power:** Total and phase-specific (L1, L2, L3) power consumption.
- **Voltage & Current:** Per-phase monitoring.
- **Reactive Power:** Support for reactive power monitoring (VAr).
- **Energy Statistics:** Total imported and exported energy for Home Assistant Energy Dashboard.
- **Live readings:** Readings arrive as a live stream (Server-Sent Events) the moment the HAN sends them, with polling as an automatic fallback.
- **Automatic discovery:** Home Assistant finds the Cozify HAN on your network and follows it if its IP address changes. The HAN is recognised by its own unique identifier (the `uuid` it reports at `http://<address>/han`), however it was found or added.
- **Electricity Price:** The price currently in use by the HAN (the spot price when spot pricing is enabled on the device), including the known price slots.
- **Price and cost:** The price you really pay (spot margin, transfer tariff, tax, monthly fees), the cost of today and this month, and a *Cheap Electricity Now* sensor. Set up under **Configure → Price and tariffs**.
- **Ready-made dashboard:** Power, price, phases and consumption in a few clicks.

**Cozify HUB**

| Platform | Devices |
|---|---|
| `light` | Dimmable lights, colour temperature, RGB/HS colour |
| `switch` | Smart plugs, relays |
| `sensor` | Temperature, humidity, pressure, lux, CO₂, VOC, power, energy, power, current and voltage per phase (L1–L3), water flow, battery, signal |
| `binary_sensor` | Motion, door/contact, smoke, moisture, CO, twilight, siren |
| `climate` | Thermostats with target temperature, HVAC modes, presets |
| `cover` | Blinds with position and tilt |
| `fan` | Ventilation units, fan speed |
| `valve` | Water and gas valves with position |
| `scene` | Scene activation |

A Cozify HAN that the hub also reads is shown once: when it is set up as a Cozify HAN too, the hub adds only its status entities to that HAN's device, hidden, and leaves the measurements to the Cozify HAN entry.

**Appliance learning**

- **Appliance recognition:** Detects power steps per phase, groups them into appliance events and names them from a built-in starter library and from the names you give. Each named appliance gets its own on/off entity.
- **Any house meter:** A Cozify HAN, a meter behind a Cozify HUB, or the power sensors of any other meter. The best results come from power per phase (L1, L2, L3); one total power works too, with weaker recognition.
- **Devices around the house help:** Plugs and relays that measure their own power (also those behind a Cozify HUB), switches, heat pumps, chargers and temperatures name the events that happen at the same time.
- **Learn from history:** Finds past events in the readings Home Assistant has already recorded, so you can name them at once.
- **Consumption per appliance:** Today's consumption split between measured devices, named appliances and the always-on power, with cost when the meter has a price.
- **Ready-made dashboard:** Recognised appliances, today's consumption and the events to name, in a few clicks.

## Requirements

- Home Assistant 2026.7 or later; the two latest releases are supported.
- For a Cozify HAN: the HAN on the same network as Home Assistant. No Cozify account is needed: the integration talks to the HAN directly.
- For a Cozify HUB: the hub (ION, ZEN or DIN) on the same network as Home Assistant, and a Cozify account.
- For appliance learning: a house meter in Home Assistant (a Cozify HAN, a meter behind a Cozify HUB, or any integration that shows the meter's power as sensors in W or kW), and the recorder (on by default) for learning from history and for the past days' consumption.

## Installation

### Step 1: Install from the Marketplace

Cozify is in the Home Assistant Marketplace (Home Assistant 2026.11 or later). On older versions, install it from HACS.

<!-- ha-marketplace:exclude-start -->
[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=cozify&repository=cozify-home-assistant&category=integration)

1. Go to **Settings → Marketplace** and search for **Cozify**.
2. Open the result and select **Install**, check the version and select **Install** again.
<!-- ha-marketplace:exclude-end -->
3. Restart Home Assistant if Settings → Repairs asks for it.

To try a release candidate before it is released, enable the **Pre-release** switch of the repository under **Settings → Devices & services → Marketplace** (the entity is disabled by default).

### Step 2: Add the integration

Go to **Settings → Devices & services**. A Cozify HAN on your network shows up under *Discovered*: click **Add** on it and confirm. Otherwise select **Add integration**, search for **Cozify** and choose what to add:

- **Cozify HAN**: a HAN, by its IP address.
- **Cozify HUB**: a hub, through your Cozify account.
- **Appliance learning**: learning from a house meter.
- **Move from the Cozify HAN or Cozify HUB integration**: shown when entries of those integrations are there (see [Moving from Cozify HAN / Cozify HUB](#moving-from-cozify-han--cozify-hub)).

Add as many as you have: each HAN, each hub and each meter's learning is an entry of its own.

**Cozify HAN** asks:

| Field | What it is |
|---|---|
| **IP address** | Only when the HAN was not discovered: the address of the HAN on your network (e.g. 192.0.2.10). Your router's list of connected devices shows it (the HAN's name starts with `cozify-han-`). |
| **Name of this place (optional)** | A name such as Home or Cottage. Empty: `Cozify HAN (<address>)`. |

The address can be changed later with **Reconfigure** (⋮ on the entry); discovery also updates it by itself.

**Cozify HUB** asks, one step at a time:

- **E-mail address**: the address you sign in to the Cozify app with. The Cozify cloud mails a sign-in
  code to it.
- **Sign-in code**: the one-time code in that e-mail. It is single-use and expires quickly; if it has
  expired, start again to get a new one.
- **HUB**: the hubs on your Cozify account that are not set up in Home Assistant yet, by name, with the
  local address where each was found. A single new hub is used without asking; the list is shown when
  there are several, or when a hub is set up already. The list also has an address field,
  **Or the HUB's IP address**: enter the new address of a hub set up already there to update it. To add
  another hub of the same account later, add it again: only the hubs not yet set up are offered.
- **The HUB's IP address (e.g. 192.0.2.75)**: asked only when the hub was not found on the local network
  (for example when it is at another location, or Home Assistant reaches the internet through a
  different connection than the hub). Find it in your router's list of connected devices or in the Cozify
  app. Give it a fixed address (a DHCP reservation in the router) so it does not change; if it does
  change, add the hub again and enter the new address: the existing hub takes it.

Before anything is saved, Home Assistant checks that the hub you chose answers at the address. The errors
say what went wrong: nothing answers at the address, something that is not a Cozify HUB answers, a
different hub answers, the hub is not on the account you signed in with, or the Cozify cloud did not list
all of the account's hubs (try again). The integration gets the hub's key through the Cozify cloud and then
talks to the hub directly on the local network.

**Appliance learning** first asks where the readings come from:

- **A Cozify HAN**: its sensors are found by themselves.
- **A meter behind a Cozify HUB**: pick the meter.
- **Another meter: pick its power sensors**.
- **Take over the appliance learning of a Cozify HAN entry**: for a HAN whose old Cozify HAN integration (1.1) learned appliances (see [Moving](#moving-from-cozify-han--cozify-hub)).

Then it asks about your home (optional):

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
| **Brand and model (optional)** | Asked only for the appliances ticked above (**Car or charger**, **Sauna heater**, **Air conditioner or air source heat pump**, **Water heater**, **Floor heating**, **Engine or cabin heater**, **Dishwasher**, **Washing machine**, **Tumble dryer**), for example "Harvia Kivi PI70". A model the integration knows gets an exact starting point. |

The sensors must be power sensors in W or kW (export and import the same), reactive power in var or kvar, and the energy counter in Wh, kWh or MWh; setup says which field is wrong. Everything except the meter can be left empty and changed later under **Configure** (see [Options](#options)). The meter's sensors and the price can be changed later with **Reconfigure** (⋮ on the entry): **Change the meter's sensors**, or **Electricity price** for a Cozify HAN or HUB meter.

## Moving from Cozify HAN / Cozify HUB

The Cozify HAN (`cozify_han`) and Cozify HUB (`cozify_hub`) integrations are now this one. An entry of either moves here with its settings, devices and entities. The **entity ids stay**, so their history, the Energy dashboard, other dashboards and automations that use entity ids keep working.

1. Install **Cozify** (above) and restart Home Assistant.
2. **Disable** the old entry: Settings → Devices & services → Cozify HAN (or Cozify HUB) → ⋮ → **Disable**. Do not delete it yet: its entities would go with it.
3. **Add integration → Cozify → Move from the Cozify HAN or Cozify HUB integration**, and pick the **Entry**. Do the same for each entry you have.
4. When everything has moved, delete the old, now empty entries and remove the old integrations from the Marketplace.

If the old entry is still in use, the move says so and waits; it finishes by itself once the entry is disabled. A HAN that a hub also reads becomes one device, whichever entry moves first.

A Cozify HAN whose integration (1.1) learned appliances: after the HAN has moved, Home Assistant offers **Appliance learning of …** under *Discovered*. Accept it, and the learned appliances, their settings, database and entities (for example `binary_sensor.cozify_han_sauna`) move into an appliance learning entry, with the same entity ids.

What changes, and needs a look in your automations and dashboards:

- **Actions** are `cozify.*` (`cozify.label_cycle`, `cozify.learn_from_history`, …) instead of `cozify_han.*`.
- **Events** are `cozify_appliance_detected` and `cozify_unknown_appliance` instead of `cozify_han_…`.
- **Devices are new**: the user's names, areas and labels come along, but an automation that picked a *device* (a device trigger, condition or action) must pick it again. Automations that use entities are not affected.
- The dashboards stay `custom:cozify-han` and `custom:cozify-energy`.

## Removing

Settings → Devices & services → **Cozify** → ⋮ on each entry → **Delete**. Then remove the integration from the Marketplace
(Settings → Marketplace → Cozify → ⋮ → **Remove**) and restart Home Assistant. Nothing is changed on
the devices or in your Cozify account. Appliance learning keeps its database in Home Assistant's configuration folder
(`.storage/cozify_appliances_*.db`); delete that file too if you do not want to keep what it learned.

## Options

**Settings → Devices & services → Cozify → Configure** (on an entry) opens a menu. Each page changes only its own settings. A Cozify HUB has no options.

### Cozify HAN

**Integration**

| Option | Default | What it does |
|---|---|---|
| **Update interval (s)** | 5 | How often the meter is read when there is no live stream, 5 to 60 seconds. |
| **Live stream (SSE) when the HAN supports it, polling as fallback (experimental)** | on | Readings pushed by the HAN over `GET /sse`. Without `/sse`, or when the stream stops, the integration polls. |
| **Entity names** | Home Assistant's language | *English* or *Home Assistant's language* for the names of the sensors and other entities. Entity ids stay the same. A HAN set up before this option existed keeps English until it is changed here. |

**Price and tariffs** (four short pages). Amounts include VAT; decimals can be written with a comma or a point; leave 0 for what does not apply.

| Option | Default | What it does |
|---|---|---|
| **Seller's margin on the spot price (c/kWh)** | 0 | Added to every spot price; not used with a fixed price. |
| **Monthly fee of the electricity contract** | 0 | Per month, in the HAN's currency. |
| **Electricity tax (c/kWh)** | 0 | Added to every kWh. |
| **Monthly fee of the transfer** | 0 | Per month, in the HAN's currency. |
| Transfer tariff | Flat | **Flat: one price all the time**, **Day and night: two prices by the hours** or **Seasonal: winter day and other time** (winter day is Monday to Saturday in the daytime hours of the winter season). The next page asks only what the choice needs. |
| **Transfer price** / **Day price** / **Winter day price (c/kWh)** | 0 | The transfer price, or the day or winter day price. |
| **Night price** / **Other time price (c/kWh)** | 0 | The price for the rest of the time (day and night, seasonal). |
| **Daytime starts (hour)** / **Daytime ends (hour)** | 7 / 22 | The daytime hours, local time (day and night, seasonal). |
| **Winter season starts (day.month)** / **Winter season ends (day.month)** | 1.11 / 31.3 | The winter season, inclusive (seasonal). |
| **Cheap hours per day** | 6 | *Cheap Electricity Now* is on during this many of the day's cheapest hours (1 to 23). |
| **Price is low below (c/kWh)** / **Price is high from (c/kWh)** | 10 / 20 | The price colours of the dashboard; low must be below high. |

**Report a problem**: **What is it about?**, **When did it happen?** and **What happened?**. The next page gives a finished mail to Cozify support and a report file; nothing is sent from Home Assistant.

### Appliance learning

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

## Ready-made dashboards

**Settings → Dashboards → Add dashboard → Cozify HAN** or **Cozify Energy** (under *Community dashboards*). Their options are in the dashboard's raw configuration:

```yaml
strategy:
  type: custom:cozify-han
  advanced: false   # true adds the Technology and Diagnostics tabs
  luxury: true      # glowing cards when button-card (Marketplace) is installed
  language: en      # en, fi or sv; leave out to follow Home Assistant
```

```yaml
strategy:
  type: custom:cozify-energy
  advanced: false   # true adds the Learning view: learning from history, the meter, statistics
  luxury: true      # glowing cards when button-card (Marketplace) is installed
  language: en      # en, fi or sv; leave out to follow Home Assistant
```

*Cozify HAN* shows the meter: power, price, phases and consumption. *Cozify Energy* shows appliance learning: recognised appliances, today's consumption and the events to name. A dashboard finds the entities itself and follows the integration's updates; choose *Take control* only if you want to edit it by hand.

## Cozify HAN

### Electricity price sensor

`sensor.cozify_han_current_electricity_price` shows the currently active price from the HAN `/prices` endpoint in minor currency units per kWh (for example c/kWh for EUR, öre/kWh for SEK). If spot pricing is enabled on the HAN this is the current spot price, otherwise it is the fixed price. The attribute `prices` holds all known price slots as `[[start_timestamp_ms, price], ...]`.

### Live readings

With firmware that supports it (1.0.1.17 and later), the HAN pushes its readings over `GET /sse` and the integration keeps that connection open. If the stream stops, it polls `/meter` as before and returns to the stream automatically. The diagnostic sensor *Data Source* shows `sse` or `polling`. The stream can be switched off under **Configure**.

### Price and tariffs

Open **Configure → Price and tariffs** for a four-step guide: your amounts (seller's margin on the spot price, electricity tax, monthly fees), the kind of transfer tariff (flat, day and night, or seasonal), the prices for that tariff and the cheap hours. Decimals can be written with a comma or a point. The integration then provides `Total Electricity Price`, `Electricity Cost Today`, `Electricity Cost This Month`, `Cheapest Period Start` and `Cheap Electricity Now`. Until the guide is filled in they show the HAN's own price.

### Electricity Price Tracking (Example)

You can use the `sensor.cozify_han_power_import_total` sensor created by the integration to calculate the electricity price in real time. We recommend using the **Riemann sum integral** sensor to convert the instantaneous price (c/h) into cumulative consumption (c), which you can track with **Utility Meter** on a daily, weekly, and monthly basis.

### Automation - Blueprints

- Download via Home Automation Settings - Automation & scenes - Blueprints - Import Blueprint - "Enter the following address"

- Blueprint base for automation that warns when any phase exceeds the specified current limit. <https://github.com/cozify/cozify-home-assistant/blob/main/blueprints/overcurrent_notification.yaml>
- Blueprint base for automation that warns when any phase exceeds the specified power limit. <https://github.com/cozify/cozify-home-assistant/blob/main/blueprints/total_power_notification.yaml>

### About the Cozify HAN

Cozify HAN is a Nordic, Finnish key-flag product that brings real-time data from the electricity meter's HAN/P1 interface to the local network, cloud and smart systems. It is designed specifically for northern conditions, easy self-installation and extensive integration (RestAPI, MQTT and Modbus) for energy optimization, load management and automation.

- Real-time measurement data: instantaneous power (W/kW), voltage (V), current (A) and cumulative consumption figures (kWh) per phase, all data coming from the HAN/P1 bus
- Supports Ethernet (RJ45) and WiFi connection; possibility to replace the original antenna with an RP-SMA external antenna for better range
- Built-in HTTP OpenAPI server (/meter), MQTT broadcast and Modbus (TCP) interfaces for B2B integrations
- Works with Android and iOS applications, OTA firmware updates ensure further development and security
- Designed to operate in Nordic conditions –40 °C … +60 °C and with the same IP rating as the electricity meter
- Connections: RJ12 (HAN/P1), RJ45 (Ethernet), WiFi , USB‑C (additional power), RP-SMA (additional WiFi antenna)
- Self-installation; placed next to the electricity meter and attached with e.g. double-sided tape. If the meter is in a metal cabinet, an Ethernet connection or an external RP-SMA antenna is recommended to ensure a reliable connection.

## Cozify HUB

- Sign-in: e-mail and one-time code → a Cozify cloud token → the hubs' own keys, from both Cozify clouds
  (one account and one sign-in serve both). The hubs are shown by the name in their key.
- Finding the hub: the Cozify cloud lists the local addresses of the hubs behind the same public internet
  address as Home Assistant (`GET /ui/0.2/hub/lan_ip`). Each address is asked who it is
  (`http://<address>:8893/hub`, no key needed), and only the hubs on your account are used. The hub id
  from that answer is the hub's identity in Home Assistant.
- The hub is a device of its own in Home Assistant (name and firmware version from the hub); the devices
  connected to it are shown as connected via the hub.
- The hub is polled over its local API, `http://<hub-ip>:8893/cc/<api version>/`, on the local network, every
  10 seconds. A change made from Home Assistant is read back right away.
- The hub's firmware version picks the API version (`1.14.12.20` → `1.14`) and the Cozify cloud the hub uses
  (`api.cozify.fi` before 1.14.15, `cloudapi.cozify.io` from 1.14.15). When the hub is updated, the integration
  notices, reads the new version and carries on.
- If the hub refuses the key, Home Assistant asks you to sign in again (Settings → Devices & services).
- If the hub stops answering, its entities become unavailable. The log says so once, and once more when
  the hub is back, not on every poll. A device the hub reports unreachable is unavailable on its own.
- A command the hub does not take fails the action with an error, so automations and scripts see it.
- A device paired with the hub later appears when the entry is reloaded; a device removed from the hub
  stays in Home Assistant until it is deleted there.

## Appliance learning

The integration reads the house meter whenever its sensors change. The changes of one reading (L1, L2, L3, export and reactive power arrive together) become one sample; a meter that reports only changes is read again every ten seconds. When a value is missing or unavailable, the sample is skipped: a gap is never read as zero power. From the samples it detects power steps per phase, groups them into appliance events and names them from a built-in starter library and from the names you give. Each named appliance gets its own on/off entity. Plugs and chargers that measure their own power, switches, heat pumps and temperatures in Home Assistant are used automatically to name events. *Learn from history* (action `cozify.learn_from_history`) finds events in the readings Home Assistant has already recorded. Everything stays local. See [docs/APPLIANCE_LEARNING.md](docs/APPLIANCE_LEARNING.md).

With power per phase an appliance is recognised by its power and by which phases it uses; a three-phase sauna and a one-phase kettle of the same power are told apart. With one total power only the power and the shape over time are left, so more events are asked about.

Learning runs for one meter at a time; with several appliance learning entries, the oldest one learns and the others say so.

| Entity | What it shows |
|---|---|
| `sensor.cozify_energy_appliance_learning_status` | The state of the learning, with the meter's state, cycles found, followed devices and the model in its attributes. |
| `sensor.cozify_energy_unknown_appliance_events` | How many events wait for a name; the list is in the attributes. |
| `sensor.cozify_energy_last_appliance_event` | The latest event. |
| `sensor.cozify_energy_active_appliances` | The appliances running now. |
| `sensor.cozify_energy_consumption_today` | Today's consumption, split per appliance in the attributes. |
| `sensor.cozify_energy_always_on_power` | The power that is always on. |
| `binary_sensor.cozify_energy_<appliance>` | On while that appliance runs. |

The select, text and button entities (*Event to name*, *Appliance name*, *Name event* and others) are used by the dashboard to name events. Entities taken over from a Cozify HAN keep their `cozify_han_…` ids.

### Events

Each event fires `cozify_appliance_detected` (recognised) or `cozify_unknown_appliance` (to be named), with `cycle_id`, `power_w`, `duration_s`, `phases`, `label`, `score` and `alternatives`. For example, a notification when the sauna is on:

```yaml
triggers:
  - trigger: event
    event_type: cozify_appliance_detected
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
| `cozify.label_cycle` | Names an appliance event: `cycle_id`, `name`, `category`. |
| `cozify.ignore_cycle` | Leaves an event out of the learning: `cycle_id`. |
| `cozify.learn_from_history` | Finds events in the readings Home Assistant has already recorded: `days`, optional `phase_entities` and `entry_id`. |
| `cozify.export_cycles` | Returns the learned events as a response, for checking or for a problem report: optional `days`, `offset`, `limit`. |

## Troubleshooting

- **The HAN is not discovered:** Home Assistant and the HAN must be on the same network, and mDNS must pass between them. Add it by its IP address instead (your router's list of connected devices shows it; its name starts with `cozify-han-`).
- **Nothing answers at the HAN's address:** check that `http://<HAN address>/han` opens in a browser on the same network as Home Assistant.
- **A HAN's readings stop or the sensors are unavailable:** the diagnostic sensor *Data Source* shows `sse` or `polling` and the last stream error. Give the HAN a fixed address (a DHCP reservation in the router); if its address changes, discovery or **Reconfigure** updates it.
- **Could not connect to the Cozify cloud** (Cozify HUB): check Home Assistant's internet connection and try again.
- **Nothing answers at the hub's address:** check that the hub answers at `http://<hub-ip>:8893/hub` in a
  browser on the same network as Home Assistant.
- **Invalid code** (Cozify HUB): one-time codes are single-use and expire quickly; request a new one.
- **Appliance learning says the meter's sensors were not found:** the meter's own entry must be set up and its sensors enabled. For a Cozify HAN, check that the HAN's power per phase sensors exist; for a Cozify HUB meter, that its power sensor is enabled.
- **Nothing is recognised:** the learning status sensor's `meter` attribute shows whether readings arrive. A meter that reports seldom (once a minute) misses short events; one total power recognises less than power per phase.
- **The move waits:** the old Cozify HAN or Cozify HUB entry is still in use. Disable it; the move finishes by itself.
- **Report a problem:** *Configure → Report a problem* (on a Cozify HAN or appliance learning entry) prepares a mail to Cozify support with what the integration knows. Read the mail and the report file before you send them; appliance names can be left out on the same page.
- Debug logging in `configuration.yaml`:
  ```yaml
  logger:
    default: warning
    logs:
      custom_components.cozify: debug
  ```

## Development, versions and releases

**Contributing.** This repository is the source. Fork `cozify/cozify-home-assistant`, make your change on
a branch of your fork and open a pull request against `main`. Keep the pull request to one topic,
include tests, and leave the version number alone: it is set when a release is made. Code is always
English; text that users see goes in the translation files (`translations/en.json`, `fi.json`,
`sv.json` and `strings.json`). Never include anything from your own home (serial numbers, hub ids,
addresses, Wi-Fi names, names of people, places, devices or appliances, screenshots). Pull requests are
merged after review and green checks. More in [CONTRIBUTING](.github/CONTRIBUTING.md) and [AGENTS.md](AGENTS.md).

**Development happens on `main`.** Changes land there through pull requests; `main` is what the next
release is made from.

**Versions** follow semantic versioning: `X.Y.Z`, where Z is a fix, Y adds features, and X means users
must do something when they update. Release candidates are `X.Y.Z-rcN`. Tags have no `v` prefix.

**Releases** are made from `main`, release candidates included. A release candidate is published as a
GitHub pre-release; only users who turn on the Pre-release switch in the Marketplace are offered it.
Fixes found in testing go to `main` and into the next candidate. When a candidate has been tested on a
real Cozify HAN and Cozify HUB and a maintainer has approved the release, `X.Y.Z` is published from `main`
as a regular GitHub release. The Marketplace offers it to everyone within about 10 hours.

**Supported Home Assistant versions:** the two latest releases are supported, and the integration
works back to the version in `hacs.json`.

---
*Note: Cozify Oy develops and tests this integration. Support is given on a best-effort basis.*
