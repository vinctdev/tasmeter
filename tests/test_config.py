import pytest

from tasmeter import config


def test_defaults(settings):
    assert settings.mqtt_topic == "tele/tasmota/SENSOR"
    assert settings.device == "tasmota"
    assert settings.meter_key == "MT681"
    assert settings.price_per_kwh == 0.30


def test_env_override(settings, monkeypatch):
    monkeypatch.setenv("TASMETER_MQTT_TOPIC", "tele/meter_1/SENSOR")
    monkeypatch.setenv("TASMETER_PRICE_PER_KWH", "0.42")
    loaded = config.load()
    assert loaded.device == "meter_1"
    assert loaded.price_per_kwh == 0.42


@pytest.mark.parametrize("topic", ["tele/SENSOR", "tele/+/SENSOR", "tele/#", "a/b/c/d", "tele//SENSOR"])
def test_invalid_topic(settings, monkeypatch, topic):
    monkeypatch.setenv("TASMETER_MQTT_TOPIC", topic)
    with pytest.raises(config.ConfigError):
        config.load()


def test_invalid_price(settings, monkeypatch):
    monkeypatch.setenv("TASMETER_PRICE_PER_KWH", "30ct")
    with pytest.raises(config.ConfigError):
        config.load()
