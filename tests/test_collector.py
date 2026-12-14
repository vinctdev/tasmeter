import dataclasses
import json

import pytest

from tasmeter import collector, config


def payload(**meter) -> bytes:
    return json.dumps({"Time": "2026-01-01T12:00:00", "MT681": meter}).encode()


def test_parse_valid(settings):
    reading = collector.parse_payload(payload(Total_in=1234.567, Power_cur=321, Meter_id="0a01"), settings)
    assert reading == collector.Reading("2026-01-01T12:00:00", 1234.567, 321.0, "0a01")


@pytest.mark.parametrize("raw", [
    b"not json",
    b"[]",
    json.dumps({"Time": "x", "OTHER": {"Total_in": 1, "Power_cur": 1}}).encode(),
    payload(Total_in="1", Power_cur=1),
    payload(Total_in=1, Power_cur=True),
    payload(Total_in=1),
    b'{"MT681": {"Total_in": NaN, "Power_cur": 1}}',
    b"x" * (collector.MAX_PAYLOAD_BYTES + 1),
])
def test_parse_rejects(settings, raw):
    assert collector.parse_payload(raw, settings) is None


def test_parse_custom_names(settings):
    custom = dataclasses.replace(settings, meter_key="SML", field_energy="E_in", field_power="P")
    raw = json.dumps({"SML": {"E_in": 1.5, "P": 200}}).encode()
    assert collector.parse_payload(raw, custom).energy_total_kwh == 1.5


def test_meter_id_is_truncated(settings):
    reading = collector.parse_payload(payload(Total_in=1, Power_cur=1, Meter_id="x" * 500), settings)
    assert len(reading.meter_id) == 64


def test_credentials_required(settings):
    with pytest.raises(config.ConfigError):
        collector.check_credentials(settings)
    with pytest.raises(config.ConfigError, match="Argon2"):
        collector.check_credentials(dataclasses.replace(settings, mqtt_password_hash="$6$salt$hash"))
    with pytest.raises(config.ConfigError):
        collector.check_credentials(
            dataclasses.replace(settings, mqtt_user=collector.WRITER_USER, mqtt_password_hash="$argon2id$x")
        )
    collector.check_credentials(dataclasses.replace(settings, mqtt_password_hash="$argon2id$x"))


def test_broker_acl(settings):
    plugins = collector.broker_config(settings)["plugins"]
    assert "amqtt.plugins.authentication.AnonymousAuthPlugin" not in plugins
    acl = plugins["amqtt.plugins.topic_checking.TopicAccessControlListPlugin"]
    assert acl["acl"][collector.WRITER_USER] == ["tele/tasmota/SENSOR"]
    assert acl["publish_acl"]["tasmota"] == ["tele/tasmota/#", "stat/tasmota/#"]
    assert collector.WRITER_USER not in acl["publish_acl"]
