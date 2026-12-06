"""Sensors for Waveshare UPS HAT (B) Remote."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfPower,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MODEL
from .coordinator import RemoteUpsCoordinator
from .payload import (
    SYSTEM_STATE_OPTIONS,
    battery_percent,
    battery_voltage_v,
    charge_current_a,
    discharge_current_a,
    power_w,
    reported_system_state,
)


@dataclass(frozen=True, kw_only=True)
class WaveshareSensorEntityDescription(SensorEntityDescription):
    value_fn: Callable[[dict[str, Any]], Any]


SENSORS: tuple[WaveshareSensorEntityDescription, ...] = (
    WaveshareSensorEntityDescription(
        key="system_state",
        name="System state",
        translation_key="system_state",
        device_class=SensorDeviceClass.ENUM,
        options=list(SYSTEM_STATE_OPTIONS),
        value_fn=reported_system_state,
    ),
    WaveshareSensorEntityDescription(
        key="battery_percent",
        name="Battery",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=battery_percent,
    ),
    WaveshareSensorEntityDescription(
        key="pack_voltage",
        name="Pack voltage",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=3,
        value_fn=battery_voltage_v,
    ),
    WaveshareSensorEntityDescription(
        key="charge_current",
        name="Charge current",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=3,
        value_fn=charge_current_a,
    ),
    WaveshareSensorEntityDescription(
        key="discharge_current",
        name="Discharge current",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=3,
        value_fn=discharge_current_a,
    ),
    WaveshareSensorEntityDescription(
        key="power",
        name="Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=3,
        value_fn=power_w,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: RemoteUpsCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        RemoteUpsSensor(coordinator, entry, description) for description in SENSORS
    )


class RemoteUpsSensor(CoordinatorEntity[RemoteUpsCoordinator], SensorEntity):
    entity_description: WaveshareSensorEntityDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: RemoteUpsCoordinator,
        entry: ConfigEntry,
        description: WaveshareSensorEntityDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.unique_id}_{description.key}"
        self._attr_suggested_object_id = description.key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Waveshare",
            model=MODEL,
        )

    @property
    def native_value(self) -> Any:
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)
