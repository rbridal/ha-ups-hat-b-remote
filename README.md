# HA Waveshare UPS HAT (B) Remote

Home Assistant custom integration for a Pi running [ups-hat-b-remote](https://github.com/rbridal/ups-hat-b-remote).

The agent publishes a retained JSON snapshot. This integration subscribes over MQTT and exposes pack voltage, current, power, battery percent, a charging binary sensor, and a derived system state.

Domain is `waveshare_ups_hat_b_remote` and the device model is `UPS HAT (B)`, so it can be installed next to the UPS HAT (E) remote integration (`waveshare_ups_hat_remote`).

## Related repositories

Rule of thumb: HAT on the HA box → use a local integration; HAT on a different Pi → install the remote service on that Pi and the remote integration in Home Assistant.

- [homeassistant_waveshare_ups_hat_e](https://github.com/rbridal/homeassistant_waveshare_ups_hat_e) — local (E) integration when the HAT is attached to the HA host.
- [ha-ups-hat-e-remote](https://github.com/rbridal/ha-ups-hat-e-remote) — (E) counterpart of this integration.
- [ha-ups-hat-b-remote](https://github.com/rbridal/ha-ups-hat-b-remote) — this repo.
- [ups-hat-b-remote](https://github.com/rbridal/ups-hat-b-remote) — companion service on the Pi with the HAT (B).
- [ups-hat-e-remote](https://github.com/rbridal/ups-hat-e-remote) — companion service for a remote HAT (E).

## Install with HACS

Home Assistant needs the [MQTT integration](https://www.home-assistant.io/integrations/mqtt/) configured first (Mosquitto or another broker). This integration does not ask for broker host, username, or password. It uses the broker HA is already connected to.

1. In Home Assistant, open **HACS → Integrations**.
2. Open the top-right menu → **Custom repositories**.
3. Add `https://github.com/rbridal/ha-ups-hat-b-remote` with category **Integration**.
4. In the HACS integration list, search for **Waveshare UPS HAT (B) Remote** and download it.
5. Restart Home Assistant.
6. Go to **Settings → Devices & services → Add integration** and choose **Waveshare UPS HAT (B) Remote**.

To install without HACS, copy `custom_components/waveshare_ups_hat_b_remote` into the Home Assistant `config/custom_components` directory and restart, then add the integration the same way.

## MQTT topics

The Pi agent retains two topics per device:

| Topic | Payload |
| --- | --- |
| `ups-hat-b/<device_id>/state` | JSON snapshot (QoS 1, retained) |
| `ups-hat-b/<device_id>/availability` | `online` or `offline` (QoS 1, retained) |

The default device id is `shop-box`, so the default state topic is `ups-hat-b/shop-box/state` and availability is `ups-hat-b/shop-box/availability`.

The integration subscribes to the configured state topic and derives availability by replacing the last path segment with `availability`. A custom state topic `ups-hat-b/house-pi/state` listens for availability on `ups-hat-b/house-pi/availability`.

The device is unavailable when any of these is true:

- no state message has arrived yet
- the availability payload is not `online` (`offline` and anything else count as offline)
- the last state message is older than **90 seconds**

A state message marks the device online until an availability message says otherwise, or the snapshot goes stale. The coordinator re-checks staleness every 30 seconds.

### State payload

Measurements are already SI. The integration does not multiply by `0.001`.

```json
{
  "battery_voltage": 12.45,
  "battery_current": -0.42,
  "power": 5.23,
  "battery_percent": 72,
  "is_charging": false,
  "device_id": "shop-box",
  "device_name": "Shop Box UPS",
  "ts": 1764900000
}
```

| Field | Meaning |
| --- | --- |
| `battery_voltage` | Pack voltage, volts |
| `battery_current` | Pack current, amperes, signed. Positive means charging, negative means discharging |
| `power` | Power, watts |
| `battery_percent` | State of charge, percent |
| `is_charging` | JSON boolean |
| `device_id` | Must match the device id entered in the config flow |
| `device_name` | Agent display name |
| `ts` | Agent timestamp |

## Configuration

The config flow asks for:

| Field | Default | Notes |
| --- | --- | --- |
| Display name | `Shop Box UPS` | Name of the device in Home Assistant |
| Device id | `shop-box` | Must match the Pi agent's `device_id`. Empty values and ids containing `/` are rejected. Used as the unique id, so the same agent cannot be added twice. |
| State topic | `ups-hat-b/shop-box/state` | Full MQTT state topic. Leave the field blank to use `ups-hat-b/{device_id}/state` for whatever device id you entered. |

Example for a second Pi: device id `house-pi`, state topic `ups-hat-b/house-pi/state`.

## Entities

| Entity | Unit | Source |
| --- | --- | --- |
| System state | `ok`, `recharging`, `on_battery`, `low_battery` | Derived, see below |
| Battery | % | `battery_percent` |
| Pack voltage | V | `battery_voltage` |
| Charge current | A | `max(battery_current, 0)` |
| Discharge current | A | `max(-battery_current, 0)` |
| Power | W | `power` |
| Charging | on / off | Charging when `is_charging` is true or current is positive, and current is not negative |

There are no cell, AC adapter, remaining-capacity, runtime, time-to-full, or power-switch entities. Those belong to the HAT (E) integrations.

### System state

The HAT (B) has no AC adapter sensor, so mains loss is inferred from pack current alone. A full pack on mains idles within about 0.02 A of zero with the sign flipping, and under CPU load the HAT shares the load with the pack (0.10 to 0.14 A seen on mains). `on_battery` is therefore debounced:

| State | When |
| --- | --- |
| `low_battery` | On battery (below) and battery percent is below 20 |
| `on_battery` | Entered after 3 consecutive snapshots discharging at 0.20 A or more (about 45 s at the default 15 s publish). Left after 2 consecutive snapshots discharging below 0.10 A. Between the two thresholds it holds its state |
| `recharging` | Not on battery, charging (`is_charging` or positive current), and battery percent is below 95 |
| `ok` | Anything else, including a battery at 95% or above that is still accepting current, and a resting pack (zero current, not charging) |

The thresholds are `DISCHARGE_ENTER_A`, `DISCHARGE_ENTER_SAMPLES`, `DISCHARGE_EXIT_A` and `DISCHARGE_EXIT_SAMPLES` in `payload.py`. The tracker resets when the agent goes offline. A snapshot with no current neither confirms nor clears a discharge.

A missing `battery_percent` is treated as 100 for this derivation, so a discharge with no percent reports `on_battery` rather than `low_battery`.

## Development

Unit tests cover payload parsing and state derivation. They load `payload.py` directly and do not install Home Assistant.

```bash
pip install pytest
pytest
```

GitHub Actions runs pytest, [HACS validation](https://github.com/hacs/action), and [hassfest](https://github.com/home-assistant/actions) on push and pull request.
