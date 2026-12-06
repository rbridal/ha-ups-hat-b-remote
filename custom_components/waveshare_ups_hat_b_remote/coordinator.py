"""MQTT coordinator for a remote UPS HAT (B)."""
from __future__ import annotations

import logging
import time
from datetime import timedelta
from typing import Any

from homeassistant.components import mqtt
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import CONF_STATE_TOPIC, DOMAIN
from .payload import (
    availability_is_online,
    availability_topic,
    SystemStateTracker,
    parse_state_payload,
    snapshot_is_stale,
)

_LOGGER = logging.getLogger(__name__)


class RemoteUpsCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Holds the latest retained snapshot from ups-hat-b-remote."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=30),
            config_entry=entry,
        )
        self.entry = entry
        self.state_topic = entry.data[CONF_STATE_TOPIC]
        self.avail_topic = availability_topic(self.state_topic)
        self._unsubs: list[Any] = []
        self._last = 0.0
        self._online = False
        self._tracker = SystemStateTracker()

    async def async_start(self) -> None:
        self._unsubs.append(
            await mqtt.async_subscribe(self.hass, self.state_topic, self._on_state, qos=1, encoding="utf-8")
        )
        self._unsubs.append(
            await mqtt.async_subscribe(self.hass, self.avail_topic, self._on_avail, qos=1, encoding="utf-8")
        )

    async def async_stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()

    @callback
    def _on_state(self, msg) -> None:
        payload = parse_state_payload(msg.payload)
        if payload is None:
            _LOGGER.warning("bad UPS payload on %s", self.state_topic)
            return
        self._last = time.monotonic()
        self._online = True
        # One tracker update per message, so entity reads cannot advance it.
        payload["system_state"] = self._tracker.update(payload)
        self.async_set_updated_data(payload)

    @callback
    def _on_avail(self, msg) -> None:
        self._online = availability_is_online(msg.payload)
        if not self._online:
            self._tracker.reset()
            self.async_set_update_error(UpdateFailed("agent offline"))

    async def _async_update_data(self) -> dict[str, Any]:
        if self._last == 0:
            raise UpdateFailed("waiting for agent")
        if snapshot_is_stale(time.monotonic() - self._last):
            raise UpdateFailed("snapshot stale")
        if not self._online:
            raise UpdateFailed("agent offline")
        if self.data is None:
            raise UpdateFailed("waiting for snapshot")
        return self.data
