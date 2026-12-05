# HA Waveshare UPS HAT (B) Remote

Home Assistant custom integration for a Pi running [ups-hat-b-remote](https://github.com/rbridal/ups-hat-b-remote).

This repository is a scaffold. Implementation will mirror [ha-ups-hat-e-remote](https://github.com/rbridal/ha-ups-hat-e-remote), with domain `waveshare_ups_hat_b_remote` so it can sit next to the (E) remote and local integrations.

## Related repositories

Rule of thumb: HAT on the HA box → use a local integration; HAT on a different Pi → install the remote service on that Pi and the remote integration in Home Assistant.

- [homeassistant_waveshare_ups_hat_e](https://github.com/rbridal/homeassistant_waveshare_ups_hat_e) — local (E) integration when the HAT is attached to the HA host.
- [ha-ups-hat-e-remote](https://github.com/rbridal/ha-ups-hat-e-remote) — (E) counterpart of this integration.
- [ha-ups-hat-b-remote](https://github.com/rbridal/ha-ups-hat-b-remote) — this repo.
- [ups-hat-b-remote](https://github.com/rbridal/ups-hat-b-remote) — companion service on the Pi with the HAT (B).
- [ups-hat-e-remote](https://github.com/rbridal/ups-hat-e-remote) — companion service for a remote HAT (E).

## Intended config

Needs the MQTT integration (Mosquitto). Config flow should ask for:

- device id (must match the Pi `device_id`, default `shop-box`)
- display name (default `Shop Box UPS`)
- state topic (default `ups-hat-b/{device_id}/state`)

Availability is `{prefix}/availability`. No message for 90 seconds, or `offline`, marks the device unavailable.

## Intended entities

- System state: `ok` / `recharging` / `on_battery` / `low_battery`
- Battery %
- Pack voltage
- Charge current
- Discharge current
- Power
- Charging (binary)

No (E)-only cell, AC adapter, remaining-capacity, or time-to-empty/full sensors.
