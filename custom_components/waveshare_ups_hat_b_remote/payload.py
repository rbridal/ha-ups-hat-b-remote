"""Pure payload parsing and state derivation for UPS HAT (B).

Agent values are already SI. Nothing in this module scales by 0.001.
Home Assistant is not imported so unit tests can load this file directly.
"""

from __future__ import annotations

import json
from typing import Any

STALE_SECONDS = 90
LOW_BATTERY_PERCENTAGE = 20
RECHARGE_THRESHOLD = 95

SYSTEM_STATE_OPTIONS = ("ok", "recharging", "on_battery", "low_battery")


def parse_state_payload(raw: str | bytes) -> dict[str, Any] | None:
    """Parse a retained state message. None when it is not a JSON object."""
    if isinstance(raw, bytes):
        try:
            raw = raw.decode("utf-8")
        except UnicodeDecodeError:
            return None
    if not isinstance(raw, str):
        return None
    try:
        payload = json.loads(raw)
    except (json.JSONDecodeError, TypeError, ValueError):
        return None
    if not isinstance(payload, dict):
        return None
    return {
        "battery_voltage": _number(payload.get("battery_voltage")),
        "battery_current": _number(payload.get("battery_current")),
        "power": _number(payload.get("power")),
        "battery_percent": _number(payload.get("battery_percent")),
        "is_charging": payload.get("is_charging") is True,
        "device_id": _text(payload.get("device_id")),
        "device_name": _text(payload.get("device_name")),
        "ts": payload.get("ts"),
    }


def system_state(data: dict[str, Any]) -> str:
    """Derive ok / recharging / on_battery / low_battery.

    Discharging (negative current) and percent below 20 is low_battery.
    Discharging otherwise is on_battery. Charging and percent below 95 is
    recharging. Every other case is ok.
    """
    percent = _percent(data)
    if is_discharging(data):
        if percent < LOW_BATTERY_PERCENTAGE:
            return "low_battery"
        return "on_battery"
    if is_charging(data) and percent < RECHARGE_THRESHOLD:
        return "recharging"
    return "ok"


def is_discharging(data: dict[str, Any]) -> bool:
    """True when pack current is negative (current leaving the battery)."""
    current = _number(data.get("battery_current"))
    return current is not None and current < 0


def is_charging(data: dict[str, Any]) -> bool:
    """True when the agent flag is set or current is positive, and not discharging."""
    if is_discharging(data):
        return False
    if data.get("is_charging") is True:
        return True
    current = _number(data.get("battery_current"))
    return current is not None and current > 0


def charge_current_a(data: dict[str, Any]) -> float | None:
    """Charging current in amperes: max(current, 0). None when current is absent."""
    current = _number(data.get("battery_current"))
    if current is None:
        return None
    return max(float(current), 0.0)


def discharge_current_a(data: dict[str, Any]) -> float | None:
    """Discharge current in amperes: max(-current, 0). None when current is absent."""
    current = _number(data.get("battery_current"))
    if current is None:
        return None
    return max(-float(current), 0.0)


def battery_voltage_v(data: dict[str, Any]) -> int | float | None:
    """Pack voltage in volts, unchanged from the payload."""
    return _number(data.get("battery_voltage"))


def battery_percent(data: dict[str, Any]) -> int | float | None:
    """State of charge in percent, unchanged from the payload."""
    return _number(data.get("battery_percent"))


def power_w(data: dict[str, Any]) -> int | float | None:
    """Power in watts, unchanged from the payload."""
    return _number(data.get("power"))


def availability_topic(state_topic: str) -> str:
    """Availability topic beside a state topic: replace the last segment."""
    prefix, sep, _leaf = state_topic.rpartition("/")
    if not sep:
        return f"{state_topic}/availability"
    return f"{prefix}/availability"


def availability_is_online(payload: str | bytes) -> bool:
    """True only for an availability payload of online."""
    if isinstance(payload, bytes):
        payload = payload.decode("utf-8", errors="replace")
    return str(payload).strip().lower() == "online"


def snapshot_is_stale(age_seconds: float, stale_seconds: float = STALE_SECONDS) -> bool:
    """True when the last snapshot is older than the stale window (default 90 s)."""
    return age_seconds > stale_seconds


def default_state_topic(device_id: str) -> str:
    """State topic for a device id: ups-hat-b/<device_id>/state."""
    return f"ups-hat-b/{device_id}/state"


def _number(value: Any) -> int | float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        try:
            number = float(value.strip())
        except ValueError:
            return None
        if number.is_integer():
            return int(number)
        return number
    return None


def _text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _percent(data: dict[str, Any]) -> float:
    percent = _number(data.get("battery_percent"))
    if percent is None:
        return 100.0
    return float(percent)
