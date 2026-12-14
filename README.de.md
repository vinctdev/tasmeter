<p align="center">
  <img src="tasmeter/static/logo.svg" alt="Tasmeter Logo" width="112">
</p>

<h1 align="center">Tasmeter</h1>

<p align="center">
  Schlankes, selbst gehostetes Energie-Dashboard für Stromzähler mit Tasmota-Lesekopf.<br>
  Ohne Home Assistant, ohne Grafana, ohne separaten MQTT-Broker. Zwei Container und eine <code>.env</code>-Datei.
</p>

<p align="center">
  <a href="README.md">English</a> | <b>Deutsch</b>
</p>

<p align="center">
  <a href="https://github.com/vinctdev/tasmeter/actions/workflows/ci.yml"><img src="https://github.com/vinctdev/tasmeter/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/vinctdev/tasmeter/pkgs/container/tasmeter"><img src="https://img.shields.io/badge/image-ghcr.io-blue?logo=docker" alt="Container-Image"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="MIT-Lizenz"></a>
</p>

<p align="center">
  <img src="docs/screenshot.png" alt="Tasmeter Dashboard" width="900">
</p>

## Warum Tasmeter?

Die meisten digitalen Stromzähler besitzen eine optische Schnittstelle: eine Infrarot-LED auf der Vorderseite, über die der Zähler seine Messwerte ausgibt. Ein **IR-Lesekopf** wird mit einem Magneten vor dieser LED befestigt und empfängt die Daten. Zusammen mit einem ESP8266 oder ESP32 und der Firmware [Tasmota](https://github.com/arendst/Tasmota) werden daraus MQTT-Nachrichten. Es fehlt nur noch eine einfache Stelle, die diese Nachrichten entgegennimmt und auswertet.

Bewährte Lösungen dafür sind [Home Assistant](https://www.home-assistant.io/), [volkszaehler.org](https://www.volkszaehler.org/) oder eine Kombination aus Mosquitto, InfluxDB und Grafana. Sie alle funktionieren gut, bedeuten aber viel Aufwand bei Einrichtung und Pflege, wenn es nur darum geht, den eigenen Stromverbrauch und die Kosten im Blick zu behalten.

Tasmeter ist die schlanke Alternative:

- **Eigenständig:** Der MQTT-Broker ist eingebaut, Tasmota verbindet sich direkt mit Tasmeter.
- **Klein:** SQLite statt Datenbankserver, ein Container-Image für alles.
- **Sicher voreingestellt:** MQTT-Anmeldung und Topic-ACLs, gehärtete Container, keine Skripte von Drittanbietern oder CDNs.

Wer bereits Home Assistant betreibt, ist mit dessen Energie-Dashboard vermutlich besser bedient.

## Funktionsumfang

- Aktuelle Leistung und Zählerstand mit Statusanzeige für aktuelle bzw. veraltete Daten
- Verbrauch für heute, die laufende Woche und den laufenden Monat sowie die Kosten des Tages
- Diagramme: Leistungsverlauf der letzten 24 Stunden, Verbrauch pro Tag, Woche (ISO-Kalenderwochen) und Monat
- Frei einstellbare Zähler- und Wertnamen, passend zu jedem Tasmota-Zählerskript
- Docker-Images für `amd64` und `arm64` (z. B. Raspberry Pi mit 64-Bit-Betriebssystem)

## Funktionsweise

```mermaid
flowchart LR
    device["Tasmota-Gerät"] -- "MQTT publish<br/>tele/tasmota/SENSOR" --> broker
    subgraph tasmeter["Tasmeter (Docker Compose)"]
        subgraph collector["collector"]
            broker["MQTT-Broker"] -- "leitet weiter" --> writer["writer<br/>(Abonnent)"]
        end
        writer -- "schreibt" --> db[("SQLite")]
        db -- "nur lesend" --> web["web<br/>Dashboard"]
    end
    web -- "HTTP über Reverse-<br/>Proxy oder VPN" --> browser["Browser"]
```

1. Tasmota sendet in jeder Teleperiode eine `SENSOR`-Nachricht.
2. Der **collector** stellt einen MQTT-Broker bereit, der ausschließlich das eigene Tasmota-Gerät zulässt. Der interne **writer** abonniert das Telemetrie-Topic, prüft jede Nachricht und speichert den Messwert in SQLite.
3. Der **web**-Container greift nur lesend auf die Datenbank zu und stellt das Dashboard bereit. Der Verbrauch je Zeitraum ergibt sich aus der Differenz der Zählerstände. Kurze Ausfälle führen daher nicht zu Lücken im Verbrauch, sondern verringern lediglich die Auflösung des Leistungsdiagramms.

## Voraussetzungen

- **Stromzähler mit optischer Schnittstelle.** Manche Zähler geben die aktuelle Leistung erst aus, nachdem sie mit einer PIN des Messstellenbetreibers freigeschaltet wurden.
- **IR-Lesekopf mit Tasmota.** Entweder ein Lesekopf mit integriertem ESP8266/ESP32 und vorinstalliertem Tasmota oder ein TTL-Lesekopf, der an ein beliebiges ESP8266- oder ESP32-Board angeschlossen wird. USB-Leseköpfe werden nicht unterstützt, da sie einen Computer statt Tasmota voraussetzen.
- **[Tasmota](https://github.com/arendst/Tasmota)** (Open-Source-Firmware von Theo Arends) **mit [Smart Meter Interface](https://tasmota.github.io/docs/Smart-Meter-Interface/).** Diese Funktion ist **in den offiziellen vorkompilierten Tasmota-Versionen nicht enthalten**. Sie lässt sich über eine [selbst kompilierte Firmware](https://tasmota.github.io/docs/Compile-your-build/) mit `USE_SCRIPT` und `USE_SML_M` nachrüsten. Alternativ gibt es Leseköpfe, die bereits mit passender Tasmota-Firmware ausgeliefert werden.
- **Zählerskript** in Tasmota, passend zum jeweiligen Zähler (siehe [Einrichtung von Tasmota](#einrichtung-von-tasmota)).
- **Server mit Docker und Docker Compose v2**, z. B. ein Heimserver, ein NAS oder ein Raspberry Pi.

<p align="center">
  <img src="docs/overview.jpg" alt="Beispielaufbau: Stromzähler mit TTL-IR-Lesekopf an einem NodeMCU mit Tasmota, MQTT an Tasmeter in Docker, Dashboard auf Laptop und Smartphone" width="900"><br>
  <sub>Beispielaufbau: TTL-IR-Lesekopf an einem NodeMCU (ESP8266) mit Tasmota</sub>
</p>

## Schnellstart

```bash
mkdir tasmeter && cd tasmeter
curl -fsSLO https://raw.githubusercontent.com/vinctdev/tasmeter/main/docker-compose.yaml
curl -fsSL -o .env https://raw.githubusercontent.com/vinctdev/tasmeter/main/.env.example
```

Passwort für die MQTT-Verbindung festlegen und den zugehörigen Hash erzeugen:

```bash
docker run --rm -it ghcr.io/vinctdev/tasmeter python -m tasmeter.hash_password
```

Den Hash in die `.env` eintragen, und zwar **in einfachen Anführungszeichen**, da er `$`-Zeichen enthält:

```bash
TASMETER_MQTT_PASSWORD_HASH='$argon2id$v=19$m=65536,t=3,p=4$...'
```

Weitere Werte in der `.env` bei Bedarf anpassen (siehe [Konfiguration](#konfiguration)) und Tasmeter starten:

```bash
docker compose up -d
```

Das Dashboard ist anschließend unter `http://<host>:5000` erreichbar. Sobald das Tasmota-Gerät auf `<host>:1883` eingestellt ist, erscheint nach der nächsten Teleperiode der erste Messwert.

## Einrichtung von Tasmota

Das Tasmota-Gerät ist bereit für Tasmeter, sobald es die Zählerwerte auf seiner Startseite anzeigt. Für die Anbindung sind dann drei Einstellungen nötig.

**1. MQTT** (*Configuration > Configure MQTT*):

| Feld | Wert |
|---|---|
| Host / Port | Adresse des Tasmeter-Servers / `TASMETER_MQTT_PORT` (Standard `1883`) |
| User | `TASMETER_MQTT_USER` (Standard `tasmota`) |
| Password | das Passwort im Klartext, aus dem der Hash erzeugt wurde |
| Topic | Geräte-Topic, z. B. `tasmota`; muss zu `TASMETER_MQTT_TOPIC` passen (`tele/tasmota/SENSOR`) |
| Full Topic | Standardwert `%prefix%/%topic%/` beibehalten |

**2. Teleperiode.** Tasmota sendet standardmäßig alle 300 Sekunden. Für einen feineren Leistungsverlauf lässt sich das Intervall in der Tasmota-Konsole verkürzen, z. B. auf 60 Sekunden:

```
TelePeriod 60
```

**3. Zählerskript.** Tasmeter übernimmt den Namen des Zählerobjekts und die Wertnamen aus dem Skript. Das folgende Beispiel für einen MT681 (*Consoles > Edit Script*) entspricht dem Referenzaufbau, mit dem Tasmeter getestet wurde (Tasmota 12.0.1 auf einem ESP8266):

```
>D
>B
=>sensor53 r
>M 1
+1,3,s,0,9600,MT681
1,77070100010800ff@1000,Gesamtverbrauch,kWh,Total_in,3
1,770701000f0700ff@1,Leistung,W,Power_cur,0
1,77070100000009ff@#,Service ID,,Meter_id,0|
#
```

Daraus entsteht folgende `SENSOR`-Nachricht, die auch in der Tasmota-Konsole zu sehen ist:

```json
{"Time":"2026-01-01T12:00:00","MT681":{"Total_in":12345.678,"Power_cur":432,"Meter_id":"0a01..."}}
```

Zuordnung der Namen zur Konfiguration:

| Im Skript | Einstellung | Beispiel |
|---|---|---|
| Zählername, letzter Wert der Zeile `+1,...` | `TASMETER_METER_KEY` | `MT681` |
| JSON-Name des Zählerstands (kWh) | `TASMETER_FIELD_ENERGY` | `Total_in` |
| JSON-Name der aktuellen Leistung (W) | `TASMETER_FIELD_POWER` | `Power_cur` |
| JSON-Name der Zähler-ID (darf im Skript fehlen) | `TASMETER_FIELD_METER_ID` | `Meter_id` |

Skripte für zahlreiche weitere Zähler sind in der [Dokumentation des Tasmota Smart Meter Interface](https://tasmota.github.io/docs/Smart-Meter-Interface/) gesammelt.

## Konfiguration

Alle Einstellungen erfolgen über Umgebungsvariablen in der `.env`. Erforderlich ist nur der Passwort-Hash.

| Variable | Standard | Beschreibung |
|---|---|---|
| `TASMETER_MQTT_PASSWORD_HASH` | *(erforderlich)* | Argon2-Hash des MQTT-Passworts, erzeugt mit `python -m tasmeter.hash_password` |
| `TASMETER_MQTT_USER` | `tasmota` | MQTT-Benutzer des Tasmota-Geräts |
| `TASMETER_MQTT_TOPIC` | `tele/tasmota/SENSOR` | Telemetrie-Topic im Format `tele/<Geräte-Topic>/SENSOR` |
| `TASMETER_METER_KEY` | `MT681` | Name des Zählerobjekts in der `SENSOR`-Nachricht |
| `TASMETER_FIELD_ENERGY` | `Total_in` | Feld mit dem Zählerstand in kWh |
| `TASMETER_FIELD_POWER` | `Power_cur` | Feld mit der aktuellen Leistung in W |
| `TASMETER_FIELD_METER_ID` | `Meter_id` | Feld mit der Zähler-ID (wird gespeichert, aber nicht angezeigt) |
| `TASMETER_PRICE_PER_KWH` | `0.30` | Voreingestellter Strompreis, im Dashboard änderbar |
| `TASMETER_CURRENCY` | `€` | Währungssymbol |
| `TZ` | `UTC` | Zeitzone für Zeitstempel und Tageswechsel; in der `.env.example` auf `Europe/Berlin` voreingestellt |
| `TASMETER_VERSION` | `latest` | Image-Version, z. B. `1.0.0` |
| `TASMETER_BIND_ADDRESS` | `0.0.0.0` | Host-Adresse, an die die Ports gebunden werden |
| `TASMETER_MQTT_PORT` | `1883` | Host-Port für MQTT |
| `TASMETER_WEB_PORT` | `5000` | Host-Port für das Dashboard |

## Sicherheit

- **Das Dashboard hat keine Anmeldung.** Es sollte nicht direkt aus dem Internet erreichbar sein. Empfohlen ist ein Reverse-Proxy mit Authentifizierung (z. B. Basic Auth oder Forward Auth mit Authelia oder Authentik) oder der Zugriff ausschließlich über ein VPN wie WireGuard oder Tailscale.
- **MQTT ist unverschlüsselt.** Port 1883 gehört ins lokale Netz und darf nicht ins Internet weitergeleitet werden. Über `TASMETER_BIND_ADDRESS` lassen sich die Ports auf eine einzelne Netzwerkschnittstelle beschränken.
- **Abgesicherter Broker:** Anonyme Verbindungen werden abgewiesen, der Tasmota-Benutzer darf nur auf seinen eigenen Topics senden, und der interne writer verwendet ein zufälliges Passwort, das bei jedem Start neu erzeugt wird.
- **Gehärtete Container:** eigener Benutzer statt root, schreibgeschütztes Dateisystem, sämtliche Linux-Capabilities entzogen, `no-new-privileges`. Der web-Container bindet das Daten-Volume nur lesend ein.
- **Keine externen Ressourcen:** Alle Skripte werden lokal ausgeliefert, nichts wird von einem CDN nachgeladen.

## Betrieb

**Update:**

```bash
docker compose pull && docker compose up -d
```

**Backup:** Sämtliche Daten liegen in einer SQLite-Datei im Docker-Volume `tasmeter_data`.

```bash
docker compose stop collector
docker compose cp collector:/data/tasmeter.db ./tasmeter-backup.db
docker compose start collector
```

**Logs:** `docker compose logs -f`. Nach jedem Start protokolliert der collector den ersten gespeicherten Messwert. Bleibt dieser aus, sind die MQTT-Einstellungen im Tasmota-Gerät der erste Anlaufpunkt.

## Entwicklung

Voraussetzung: Python 3.13.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest

# Dashboard mit Demo-Daten
.venv/bin/python tools/demo_data.py demo.db
TASMETER_DB_PATH=demo.db .venv/bin/flask --app tasmeter.web run

# Container-Image
docker build -t ghcr.io/vinctdev/tasmeter:dev .
```

## Hinweis

Tasmeter ist ein unabhängiges Projekt. Es steht in keiner Verbindung zum [Tasmota](https://github.com/arendst/Tasmota)-Projekt und wird von diesem weder unterstützt noch empfohlen.

## Lizenz

[MIT](LICENSE)
