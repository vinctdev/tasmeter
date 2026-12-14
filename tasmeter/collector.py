"""MQTT broker that receives Tasmota telemetry and stores meter readings in SQLite.

Runs an embedded amqtt broker and an internal client that subscribes to the
configured telemetry topic. Tasmota connects to this broker directly, so no
separate MQTT server is needed.
"""

import asyncio
import json
import logging
import math
import os
import secrets
import signal
import sys
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import quote

from amqtt.broker import Broker
from amqtt.client import MQTTClient
from amqtt.errors import ClientError, ConnectError
from amqtt.mqtt.constants import QOS_1
from pwdlib.hashers.argon2 import Argon2Hasher

from tasmeter import config, db

BROKER_PORT = 1883
PASSWORD_FILE = "/tmp/tasmeter_passwd"
WRITER_USER = "tasmeter-writer"
MAX_PAYLOAD_BYTES = 4096

log = logging.getLogger("tasmeter.collector")


@dataclass(frozen=True)
class Reading:
    device_time: str
    energy_total_kwh: float
    power_w: float
    meter_id: str


def _number(value: object) -> float | None:
    """Return value as float if it is a finite number (bool is rejected)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    value = float(value)
    return value if math.isfinite(value) else None


def parse_payload(raw: bytes, settings: config.Settings) -> Reading | None:
    """Extract a reading from a Tasmota SENSOR payload, or None if it has none."""
    if len(raw) > MAX_PAYLOAD_BYTES:
        log.warning("Payload too large (%d bytes), ignored", len(raw))
        return None
    try:
        payload = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        log.warning("Payload is not valid JSON, ignored")
        return None

    meter = payload.get(settings.meter_key) if isinstance(payload, dict) else None
    if not isinstance(meter, dict):
        log.debug("No '%s' object in payload", settings.meter_key)
        return None

    energy = _number(meter.get(settings.field_energy))
    power = _number(meter.get(settings.field_power))
    if energy is None or power is None:
        log.warning(
            "Missing or invalid '%s'/'%s' in '%s', ignored",
            settings.field_energy, settings.field_power, settings.meter_key,
        )
        return None

    return Reading(
        device_time=str(payload.get("Time", ""))[:32],
        energy_total_kwh=energy,
        power_w=power,
        meter_id=str(meter.get(settings.field_meter_id, ""))[:64],
    )


def check_credentials(settings: config.Settings) -> None:
    user, password_hash = settings.mqtt_user, settings.mqtt_password_hash
    if user == WRITER_USER or ":" in user:
        raise config.ConfigError(f"TASMETER_MQTT_USER {user!r} is not allowed")
    if not password_hash:
        raise config.ConfigError(
            "TASMETER_MQTT_PASSWORD_HASH is not set. Create it with: python -m tasmeter.hash_password"
        )
    if not password_hash.startswith("$argon2"):
        raise config.ConfigError(
            "TASMETER_MQTT_PASSWORD_HASH must be an Argon2 hash. Create it with: python -m tasmeter.hash_password"
        )


def broker_config(settings: config.Settings) -> dict:
    device = settings.device
    return {
        "listeners": {"default": {"type": "tcp", "bind": f"0.0.0.0:{BROKER_PORT}"}},
        "plugins": {
            # No anonymous plugin: clients without valid credentials are rejected.
            "amqtt.plugins.authentication.FileAuthPlugin": {"password_file": PASSWORD_FILE},
            "amqtt.plugins.topic_checking.TopicAccessControlListPlugin": {
                "acl": {  # subscribe permissions
                    settings.mqtt_user: [f"cmnd/{device}/#", f"tele/{device}/#"],
                    WRITER_USER: [settings.mqtt_topic],
                },
                "publish_acl": {
                    settings.mqtt_user: [f"tele/{device}/#", f"stat/{device}/#"],
                },
            },
        },
    }


def write_password_file(settings: config.Settings) -> str:
    """Write the broker's user file and return a fresh random password for the internal writer."""
    writer_password = secrets.token_urlsafe(32)
    lines = [
        f"{settings.mqtt_user}:{settings.mqtt_password_hash}",
        f"{WRITER_USER}:{Argon2Hasher().hash(writer_password)}",
    ]
    fd = os.open(PASSWORD_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    return writer_password


async def run_writer(settings: config.Settings, writer_password: str) -> None:
    """Subscribe to the telemetry topic and store every valid reading."""
    uri = f"mqtt://{WRITER_USER}:{quote(writer_password, safe='')}@127.0.0.1:{BROKER_PORT}/"
    first_reading = True
    with closing(db.connect(settings.db_path)) as conn:
        while True:
            client = MQTTClient(client_id="tasmeter-writer")
            try:
                await client.connect(uri)
                await client.subscribe([(settings.mqtt_topic, QOS_1)])
                log.info("Listening on topic '%s'", settings.mqtt_topic)
                while True:
                    message = await client.deliver_message()
                    if not message or not message.data:
                        continue
                    reading = parse_payload(bytes(message.data), settings)
                    if reading is None:
                        continue
                    db.insert(
                        conn, datetime.now(), reading.device_time,
                        reading.energy_total_kwh, reading.power_w, reading.meter_id,
                    )
                    log.log(
                        logging.INFO if first_reading else logging.DEBUG,
                        "Stored reading: %.3f kWh, %.0f W", reading.energy_total_kwh, reading.power_w,
                    )
                    first_reading = False
            except asyncio.CancelledError:
                # Disconnect cleanly, otherwise the client reconnects while the broker shuts down.
                await client.disconnect()
                raise
            except (ConnectError, ClientError, ConnectionError, OSError) as e:
                log.warning("Writer connection lost (%s), reconnecting in 5 s", e)
                await asyncio.sleep(5)


async def main() -> None:
    settings = config.load()
    check_credentials(settings)
    db.init(settings.db_path)
    writer_password = write_password_file(settings)

    broker = Broker(broker_config(settings))
    await broker.start()
    log.info("MQTT broker listening on port %d", BROKER_PORT)

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)

    writer = asyncio.create_task(run_writer(settings, writer_password))
    await stop.wait()

    writer.cancel()
    try:
        await writer
    except asyncio.CancelledError:
        pass
    await broker.shutdown()
    log.info("Stopped")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    # amqtt logs every connection at INFO level; keep only warnings and errors.
    logging.getLogger("amqtt").setLevel(logging.WARNING)
    logging.getLogger("transitions").setLevel(logging.WARNING)
    try:
        asyncio.run(main())
    except config.ConfigError as e:
        log.error("%s", e)
        sys.exit(1)
