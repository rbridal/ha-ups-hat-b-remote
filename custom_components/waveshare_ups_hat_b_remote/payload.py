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

# on_battery debounce. The HAT (B) has no AC-adapter sensor, so mains loss is
# inferred from pack current only. On a full pack the current idles within
# +-0.02 A, and under CPU load the HAT briefly shares the load with the pack
# (0.10 to 0.14 A seen on AC). A real outage moves the whole Pi load through
# the pack, which is several times larger.
DISCHARGE_ENTER_A = 0.20      # discharge at or above this counts toward on_battery
DISCHARGE_ENTER_SAMPLES = 3   # consecutive samples needed (3 x 15 s publish)
DISCHARGE_EXIT_A = 0.10       # discharge below this counts toward leaving on_battery
DISCHARGE_EXIT_SAMPLES = 2    # consecutive samples needed to leave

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


class SystemStateTracker:
    """Debounced system state for a stream of snapshots (one update per message).

    system_state() classifies one snapshot and flips on any negative current,
    which is noise on a full pack. This keeps a latch with a deadband and
    hysteresis: it enters on_battery after DISCHARGE_ENTER_SAMPLES consecutive
    samples discharging at DISCHARGE_ENTER_A or more, and leaves after
    DISCHARGE_EXIT_SAMPLES consecutive samples discharging below
    DISCHARGE_EXIT_A. Percent picks on_battery or low_battery while latched.
    Otherwise it is recharging or ok, same rules as system_state().
    """

    def __init__(
        self,
        enter_a: float = DISCHARGE_ENTER_A,
        enter_samples: int = DISCHARGE_ENTER_SAMPLES,
        exit_a: float = DISCHARGE_EXIT_A,
        exit_samples: int = DISCHARGE_EXIT_SAMPLES,
    ) -> None:
        self.enter_a = enter_a
        self.enter_samples = max(1, enter_samples)
        self.exit_a = exit_a
        self.exit_samples = max(1, exit_samples)
        self.reset()

    def reset(self) -> None:
        self._on_battery = False
        self._enter_run = 0
        self._exit_run = 0

    def update(self, data: dict[str, Any]) -> str:
        discharge = discharge_current_a(data)
        if discharge is None:
            # No current in this snapshot: neither confirms nor clears a discharge.
            self._enter_run = 0
            self._exit_run = 0
        else:
            self._enter_run = self._enter_run + 1 if discharge >= self.enter_a else 0
            self._exit_run = self._exit_run + 1 if discharge < self.exit_a else 0
            if not self._on_battery and self._enter_run >= self.enter_samples:
                self._on_battery = True
                self._exit_run = 0
            elif self._on_battery and self._exit_run >= self.exit_samples:
                self._on_battery = False
                self._enter_run = 0
        percent = _percent(data)
        if self._on_battery:
            return "low_battery" if percent < LOW_BATTERY_PERCENTAGE else "on_battery"
        current = _number(data.get("battery_current"))
        charging = data.get("is_charging") is True or (current is not None and current > 0)
        if charging and percent < RECHARGE_THRESHOLD:
            return "recharging"
        return "ok"


def reported_system_state(data: dict[str, Any]) -> str:
    """System state entity value: the tracker's debounced state when the
    coordinator stored one, else the instantaneous derivation."""
    state = data.get("system_state")
    if state in SYSTEM_STATE_OPTIONS:
        return state
    return system_state(data)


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
