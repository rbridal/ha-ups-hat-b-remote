"""Unit tests for UPS HAT (B) payload parsing and state derivation.

Loads payload.py by path so Home Assistant does not need to be installed.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

_COMPONENT = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "waveshare_ups_hat_b_remote"
)
_PAYLOAD_PATH = _COMPONENT / "payload.py"


def _load_payload():
    spec = importlib.util.spec_from_file_location("ups_hat_b_payload", _PAYLOAD_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


payload = _load_payload()

SAMPLE = {
    "battery_voltage": 12.45,
    "battery_current": -0.42,
    "power": 5.23,
    "battery_percent": 72,
    "is_charging": False,
    "device_id": "shop-box",
    "device_name": "Shop Box UPS",
    "ts": 1764900000,
}


def test_payload_module_does_not_import_homeassistant():
    assert "homeassistant" not in sys.modules


def test_parse_state_payload_keeps_si_units():
    parsed = payload.parse_state_payload(json.dumps(SAMPLE))
    assert parsed == SAMPLE
    assert payload.battery_voltage_v(parsed) == 12.45
    assert payload.power_w(parsed) == 5.23
    assert payload.battery_percent(parsed) == 72
    # A millivolt-style scale would turn 12.45 V into 0.012 V.
    assert payload.battery_voltage_v(parsed) > 1


def test_parse_does_not_scale_large_si_values():
    raw = json.dumps(
        {
            "battery_voltage": 12.6,
            "battery_current": 1.5,
            "power": 18.9,
            "battery_percent": 80,
            "is_charging": True,
        }
    )
    parsed = payload.parse_state_payload(raw)
    assert parsed["battery_voltage"] == 12.6
    assert parsed["battery_current"] == 1.5
    assert parsed["power"] == 18.9
    assert payload.charge_current_a(parsed) == 1.5
    assert payload.power_w(parsed) == 18.9


def test_parse_accepts_bytes_and_numeric_strings():
    raw = json.dumps(
        {
            "battery_voltage": "12.45",
            "battery_current": "-0.5",
            "power": "6",
            "battery_percent": "19",
            "is_charging": False,
            "device_id": " shop-box ",
        }
    ).encode()
    parsed = payload.parse_state_payload(raw)
    assert parsed["battery_voltage"] == 12.45
    assert parsed["battery_current"] == -0.5
    assert parsed["power"] == 6
    assert parsed["battery_percent"] == 19
    assert parsed["device_id"] == "shop-box"
    assert parsed["is_charging"] is False


def test_parse_rejects_unusable_payloads():
    assert payload.parse_state_payload("{") is None
    assert payload.parse_state_payload("[]") is None
    assert payload.parse_state_payload("null") is None
    assert payload.parse_state_payload("42") is None
    assert payload.parse_state_payload(b"\xff") is None


def test_parse_ignores_non_numeric_measurements():
    parsed = payload.parse_state_payload(
        json.dumps(
            {
                "battery_voltage": "nope",
                "battery_current": None,
                "power": True,
                "is_charging": "true",
            }
        )
    )
    assert parsed["battery_voltage"] is None
    assert parsed["battery_current"] is None
    assert parsed["power"] is None
    # Only a JSON boolean true counts. The string "true" does not.
    assert parsed["is_charging"] is False


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ({"battery_current": -0.5, "battery_percent": 19, "is_charging": False}, "low_battery"),
        ({"battery_current": -0.01, "battery_percent": 19.9, "is_charging": False}, "low_battery"),
        ({"battery_current": -1, "battery_percent": 20, "is_charging": False}, "on_battery"),
        ({"battery_current": -0.2, "battery_percent": 40, "is_charging": False}, "on_battery"),
        ({"battery_current": -0.2, "battery_percent": 100, "is_charging": True}, "on_battery"),
        ({"battery_current": 0.8, "battery_percent": 80, "is_charging": True}, "recharging"),
        ({"battery_current": 0, "battery_percent": 50, "is_charging": True}, "recharging"),
        ({"battery_current": 0.2, "battery_percent": 10, "is_charging": False}, "recharging"),
        ({"battery_current": 0.5, "battery_percent": 94.9, "is_charging": True}, "recharging"),
        ({"battery_current": 0.1, "battery_percent": 95, "is_charging": True}, "ok"),
        ({"battery_current": 0.1, "battery_percent": 100, "is_charging": True}, "ok"),
        ({"battery_current": 0, "battery_percent": 100, "is_charging": False}, "ok"),
        ({"battery_current": 0, "battery_percent": 10, "is_charging": False}, "ok"),
        ({"battery_percent": 10, "is_charging": False}, "ok"),
        ({"battery_current": -1, "is_charging": False}, "on_battery"),
    ],
)
def test_system_state(data, expected):
    assert payload.system_state(data) == expected


def test_charge_and_discharge_currents_split_signed_amperes():
    charging = {"battery_current": 1.25}
    assert payload.charge_current_a(charging) == 1.25
    assert payload.discharge_current_a(charging) == 0.0

    discharging = {"battery_current": -0.4}
    assert payload.charge_current_a(discharging) == 0.0
    assert payload.discharge_current_a(discharging) == 0.4

    idle = {"battery_current": 0}
    assert payload.charge_current_a(idle) == 0.0
    assert payload.discharge_current_a(idle) == 0.0

    assert payload.charge_current_a({}) is None
    assert payload.discharge_current_a({}) is None
    assert payload.charge_current_a({"battery_current": "bad"}) is None


def test_charging_flag_and_current_sign():
    assert payload.is_charging({"battery_current": 0.2, "is_charging": False}) is True
    assert payload.is_charging({"battery_current": 0, "is_charging": True}) is True
    assert payload.is_charging({"battery_current": 0, "is_charging": False}) is False
    assert payload.is_charging({"battery_current": -0.2, "is_charging": True}) is False
    assert payload.is_discharging({"battery_current": -0.2, "is_charging": True}) is True
    assert payload.is_discharging({"battery_current": 0.2, "is_charging": False}) is False


def test_availability_topic_and_online_payload():
    assert payload.availability_topic("ups-hat-b/shop-box/state") == "ups-hat-b/shop-box/availability"
    assert payload.availability_topic("state") == "state/availability"
    assert payload.availability_is_online("online") is True
    assert payload.availability_is_online("  Online\n") is True
    assert payload.availability_is_online(b"online") is True
    assert payload.availability_is_online("offline") is False
    assert payload.availability_is_online("") is False


def test_snapshot_stale_after_90_seconds():
    assert payload.STALE_SECONDS == 90
    assert payload.snapshot_is_stale(90) is False
    assert payload.snapshot_is_stale(90.0) is False
    assert payload.snapshot_is_stale(90.001) is True
    assert payload.snapshot_is_stale(89) is False
    assert payload.snapshot_is_stale(10, stale_seconds=5) is True


def test_default_state_topic():
    assert payload.default_state_topic("shop-box") == "ups-hat-b/shop-box/state"
    assert payload.default_state_topic("house-pi") == "ups-hat-b/house-pi/state"


def test_integration_drops_e_only_entities():
    text = "\n".join(path.read_text(encoding="utf-8") for path in _COMPONENT.glob("*.py"))
    for forbidden in (
        "cell_voltage",
        "vbus_",
        "time_to_empty",
        "time_to_full",
        "remaining_capacity",
        "power_switch",
        "ac_adapter",
    ):
        assert forbidden not in text
