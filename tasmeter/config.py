"""Configuration, read from environment variables with the prefix TASMETER_."""

import os
from dataclasses import dataclass


class ConfigError(ValueError):
    """A configuration value is missing or invalid."""


def _get(name: str, default: str = "") -> str:
    value = os.environ.get(f"TASMETER_{name}", "").strip()
    return value or default


@dataclass(frozen=True)
class Settings:
    db_path: str
    mqtt_topic: str
    mqtt_user: str
    mqtt_password_hash: str
    meter_key: str
    field_energy: str
    field_power: str
    field_meter_id: str
    price_per_kwh: float
    currency: str

    @property
    def device(self) -> str:
        """Tasmota device topic, e.g. 'tasmota' in 'tele/tasmota/SENSOR'."""
        return self.mqtt_topic.split("/")[1]


def load() -> Settings:
    topic = _get("MQTT_TOPIC", "tele/tasmota/SENSOR")
    parts = topic.split("/")
    if len(parts) != 3 or not all(parts) or "+" in topic or "#" in topic:
        raise ConfigError(f"TASMETER_MQTT_TOPIC must look like 'tele/<device>/SENSOR', got {topic!r}")

    try:
        price = float(_get("PRICE_PER_KWH", "0.30"))
    except ValueError as e:
        raise ConfigError("TASMETER_PRICE_PER_KWH must be a number, e.g. 0.30") from e

    return Settings(
        db_path=_get("DB_PATH", "/data/tasmeter.db"),
        mqtt_topic=topic,
        mqtt_user=_get("MQTT_USER", "tasmota"),
        mqtt_password_hash=_get("MQTT_PASSWORD_HASH"),
        meter_key=_get("METER_KEY", "MT681"),
        field_energy=_get("FIELD_ENERGY", "Total_in"),
        field_power=_get("FIELD_POWER", "Power_cur"),
        field_meter_id=_get("FIELD_METER_ID", "Meter_id"),
        price_per_kwh=price,
        currency=_get("CURRENCY", "€"),
    )
