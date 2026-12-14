<p align="center">
  <img src="tasmeter/static/logo.svg" alt="Tasmeter logo" width="112">
</p>

<h1 align="center">Tasmeter</h1>

<p align="center">
  A minimal, self-hosted energy dashboard for Tasmota smart meter readers.<br>
  No Home Assistant, no Grafana, no separate MQTT broker. Two containers and one <code>.env</code> file.
</p>

<p align="center">
  <b>English</b> | <a href="README.de.md">Deutsch</a>
</p>

<p align="center">
  <a href="https://github.com/vinctdev/tasmeter/actions/workflows/ci.yml"><img src="https://github.com/vinctdev/tasmeter/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/vinctdev/tasmeter/pkgs/container/tasmeter"><img src="https://img.shields.io/badge/image-ghcr.io-blue?logo=docker" alt="Container image"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="MIT License"></a>
</p>

<p align="center">
  <img src="docs/screenshot.png" alt="Tasmeter dashboard" width="900">
</p>

## Why Tasmeter?

Most digital electricity meters have an optical interface: an infrared LED on the front that sends the meter readings. An **IR reading head** is a small optical sensor that is held in front of this LED by a magnet. Connected to an ESP8266 or ESP32 microcontroller running [Tasmota](https://github.com/arendst/Tasmota), it turns the readings into MQTT messages. What is missing is a simple place to send them to.

The usual answers are [Home Assistant](https://www.home-assistant.io/), [volkszaehler.org](https://www.volkszaehler.org/), or a stack of Mosquitto, InfluxDB and Grafana. They all work well, but they are a lot to set up and maintain if all you want is to see your power consumption and what it costs.

Tasmeter is the small alternative:

- **Self-contained:** the MQTT broker is built in. Tasmota connects directly to Tasmeter.
- **Small:** SQLite instead of a database server, one container image for everything.
- **Secure by default:** MQTT login and topic ACLs, hardened containers, no third-party scripts or CDNs.

If you already run Home Assistant, its energy dashboard is probably the better fit.

## Features

- Current power and meter reading, with a live/stale indicator
- Consumption today, this week and this month, plus the cost of today
- Charts: power over the last 24 hours, consumption per day, week (ISO weeks) and month
- Configurable meter and value names, so it works with any Tasmota meter script
- Docker images for `amd64` and `arm64` (e.g. Raspberry Pi with a 64-bit OS)

## How it works

```mermaid
flowchart LR
    device["Tasmota device"] -- "MQTT publish<br/>tele/tasmota/SENSOR" --> broker
    subgraph tasmeter["Tasmeter (Docker Compose)"]
        subgraph collector["collector"]
            broker["MQTT broker"] -- "forwards" --> writer["writer<br/>(subscriber)"]
        end
        writer -- "write" --> db[("SQLite")]
        db -- "read-only" --> web["web<br/>dashboard"]
    end
    web -- "HTTP via reverse<br/>proxy or VPN" --> browser["Browser"]
```

1. Tasmota publishes a `SENSOR` message on every teleperiod.
2. The **collector** runs an MQTT broker that only accepts your Tasmota device. Its internal **writer** subscribes to the telemetry topic, validates each message and stores the reading in SQLite.
3. The **web** container reads the database (read-only) and renders the dashboard. Consumption per period is calculated from the meter reading, so short outages do not lose any energy, they only lower the resolution of the power chart.

## What you need

- **An electricity meter with an optical interface.** Some meters only send the current power after you unlock them with a PIN from your metering point operator.
- **An IR reading head with Tasmota.** Either a reading head with a built-in ESP8266/ESP32 and Tasmota, or a TTL reading head wired to any ESP8266 or ESP32 board. USB reading heads are not supported, they need a computer instead of Tasmota.
- **[Tasmota](https://github.com/arendst/Tasmota)** (the open source firmware by Theo Arends) **with the [Smart Meter Interface](https://tasmota.github.io/docs/Smart-Meter-Interface/).** This feature is **not included in the official precompiled Tasmota binaries**. Either [compile your own build](https://tasmota.github.io/docs/Compile-your-build/) with `USE_SCRIPT` and `USE_SML_M`, or use a reading head that comes with a suitable Tasmota firmware preinstalled.
- **A meter script** in Tasmota that matches your meter, see [Tasmota setup](#tasmota-setup).
- **A host with Docker and Docker Compose v2**, e.g. a home server, a NAS or a Raspberry Pi.

<p align="center">
  <img src="docs/overview.jpg" alt="Example setup: electricity meter with a TTL IR reading head wired to a NodeMCU running Tasmota, sending MQTT to Tasmeter in Docker, dashboard on laptop and phone" width="900"><br>
  <sub>Example setup: a TTL IR reading head wired to a NodeMCU (ESP8266) running Tasmota</sub>
</p>

## Quick start

```bash
mkdir tasmeter && cd tasmeter
curl -fsSLO https://raw.githubusercontent.com/vinctdev/tasmeter/main/docker-compose.yaml
curl -fsSL -o .env https://raw.githubusercontent.com/vinctdev/tasmeter/main/.env.example
```

Choose a password for the MQTT connection and create its hash:

```bash
docker run --rm -it ghcr.io/vinctdev/tasmeter python -m tasmeter.hash_password
```

Put the hash into `.env`, **in single quotes**, because it contains `$` characters:

```bash
TASMETER_MQTT_PASSWORD_HASH='$argon2id$v=19$m=65536,t=3,p=4$...'
```

Adjust the other values in `.env` if needed (see [Configuration](#configuration)), then start Tasmeter:

```bash
docker compose up -d
```

The dashboard is now available at `http://<host>:5000`. Point your Tasmota device to `<host>:1883` and the first reading appears after the next teleperiod.

## Tasmota setup

Your Tasmota device is ready for Tasmeter when it shows the meter values on its main web page. Then three settings connect it to Tasmeter.

**1. MQTT** (*Configuration > Configure MQTT*):

| Field | Value |
|---|---|
| Host / Port | address of the Tasmeter host / `TASMETER_MQTT_PORT` (default `1883`) |
| User | `TASMETER_MQTT_USER` (default `tasmota`) |
| Password | the plain password you hashed above |
| Topic | the device topic, e.g. `tasmota`; it must match `TASMETER_MQTT_TOPIC` (`tele/tasmota/SENSOR`) |
| Full Topic | keep the default `%prefix%/%topic%/` |

**2. Teleperiod.** Tasmota sends readings every 300 seconds by default. For a more detailed power chart, lower it in the Tasmota console, e.g. to 60 seconds:

```
TelePeriod 60
```

**3. Meter script.** Tasmeter reads the meter object and value names from your script. This example for an MT681 meter (*Consoles > Edit Script*) is the reference setup Tasmeter was tested with (Tasmota 12.0.1 on an ESP8266):

```
>D
>B
=>sensor53 r
>M 1
+1,3,s,0,9600,MT681
1,77070100010800ff@1000,Total consumption,kWh,Total_in,3
1,770701000f0700ff@1,Power,W,Power_cur,0
1,77070100000009ff@#,Service ID,,Meter_id,0|
#
```

It produces this `SENSOR` message, which you can see in the Tasmota console:

```json
{"Time":"2026-01-01T12:00:00","MT681":{"Total_in":12345.678,"Power_cur":432,"Meter_id":"0a01..."}}
```

The names map to the configuration like this:

| In the script | Setting | Example |
|---|---|---|
| meter name, last value of the `+1,...` line | `TASMETER_METER_KEY` | `MT681` |
| JSON name of the total energy (kWh) | `TASMETER_FIELD_ENERGY` | `Total_in` |
| JSON name of the current power (W) | `TASMETER_FIELD_POWER` | `Power_cur` |
| JSON name of the meter ID (can be left out of the script) | `TASMETER_FIELD_METER_ID` | `Meter_id` |

Scripts for many other meters are collected in the [Tasmota Smart Meter Interface documentation](https://tasmota.github.io/docs/Smart-Meter-Interface/).

## Configuration

All settings are environment variables in `.env`. Only the password hash is required.

| Variable | Default | Description |
|---|---|---|
| `TASMETER_MQTT_PASSWORD_HASH` | *(required)* | Argon2 hash of the MQTT password, created with `python -m tasmeter.hash_password` |
| `TASMETER_MQTT_USER` | `tasmota` | MQTT user of the Tasmota device |
| `TASMETER_MQTT_TOPIC` | `tele/tasmota/SENSOR` | Telemetry topic, format `tele/<device topic>/SENSOR` |
| `TASMETER_METER_KEY` | `MT681` | Name of the meter object in the `SENSOR` message |
| `TASMETER_FIELD_ENERGY` | `Total_in` | Field with the total energy in kWh |
| `TASMETER_FIELD_POWER` | `Power_cur` | Field with the current power in W |
| `TASMETER_FIELD_METER_ID` | `Meter_id` | Field with the meter ID (stored, not displayed) |
| `TASMETER_PRICE_PER_KWH` | `0.30` | Default electricity price; can be changed in the dashboard |
| `TASMETER_CURRENCY` | `€` | Currency symbol |
| `TZ` | `UTC` | Time zone for timestamps and day boundaries; preset to `Europe/Berlin` in `.env.example` |
| `TASMETER_VERSION` | `latest` | Image version, e.g. `1.0.0` |
| `TASMETER_BIND_ADDRESS` | `0.0.0.0` | Host address the ports are published on |
| `TASMETER_MQTT_PORT` | `1883` | Host port for MQTT |
| `TASMETER_WEB_PORT` | `5000` | Host port for the dashboard |

## Security

- **The dashboard has no login.** Do not expose it to the internet directly. Put it behind a reverse proxy with authentication (e.g. Basic Auth or Forward Auth with Authelia or Authentik), or only make it reachable through a VPN such as WireGuard or Tailscale.
- **MQTT is not encrypted.** Keep port 1883 inside your local network and never forward it to the internet. Use `TASMETER_BIND_ADDRESS` to publish the ports on a single interface only.
- **The broker is locked down:** anonymous clients are rejected, the Tasmota user may only publish to its own topics, and the internal writer uses a random password that is created on every start.
- **The containers are hardened:** non-root user, read-only file system, all Linux capabilities dropped, `no-new-privileges`. The web container mounts the data volume read-only.
- **No external resources:** all scripts are served locally, nothing is loaded from a CDN.

## Operation

**Update:**

```bash
docker compose pull && docker compose up -d
```

**Backup:** all data is in one SQLite file in the Docker volume `tasmeter_data`.

```bash
docker compose stop collector
docker compose cp collector:/data/tasmeter.db ./tasmeter-backup.db
docker compose start collector
```

**Logs:** `docker compose logs -f`. The collector logs the first stored reading after each start; if nothing appears, check the MQTT settings of your Tasmota device.

## Development

Requirements: Python 3.13.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest

# Dashboard with demo data
.venv/bin/python tools/demo_data.py demo.db
TASMETER_DB_PATH=demo.db .venv/bin/flask --app tasmeter.web run

# Container image
docker build -t ghcr.io/vinctdev/tasmeter:dev .
```

## Disclaimer

Tasmeter is an independent project and is not affiliated with, endorsed by, or supported by the [Tasmota](https://github.com/arendst/Tasmota) project.

## License

[MIT](LICENSE)
