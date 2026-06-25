"""Sensors pour tuya_weather_local."""
from __future__ import annotations

import logging

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import TuyaWeatherCoordinator
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

SLOT_NAMES = {
    0: "Station météo",
    1: "Capteur 1",
    2: "Capteur 2",
    3: "Capteur 3",
    4: "Capteur 4",
    5: "Capteur 5",
    6: "Capteur 6",
    7: "Capteur 7",
    8: "Capteur 8",
    9: "Capteur 9",
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: TuyaWeatherCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities = []

    for slot, data in coordinator.data.items():
        slot_name = SLOT_NAMES.get(slot, f"Capteur {slot}")

        # Température
        entities.append(WeatherTempSensor(coordinator, entry, slot, slot_name))
        # Humidité
        if data.get("hum") is not None:
            entities.append(WeatherHumSensor(coordinator, entry, slot, slot_name))
        # Offset température (diagnostic)
        entities.append(WeatherOffsetTempSensor(coordinator, entry, slot, slot_name))
        # Offset humidité (diagnostic)
        entities.append(WeatherOffsetHumSensor(coordinator, entry, slot, slot_name))

    async_add_entities(entities)


def _device_info(entry: ConfigEntry, slot: int, slot_name: str) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, f"{entry.entry_id}_{slot}")},
        name=slot_name,
        manufacturer="Tuya",
        model="Station météo WS06-T1-3S" if slot == 0 else "Capteur déporté",
        via_device=(DOMAIN, entry.entry_id) if slot > 0 else None,
    )


class WeatherBaseSensor(CoordinatorEntity, SensorEntity):
    """Classe de base pour les capteurs météo."""

    def __init__(
        self,
        coordinator: TuyaWeatherCoordinator,
        entry: ConfigEntry,
        slot: int,
        slot_name: str,
    ) -> None:
        super().__init__(coordinator)
        self._slot      = slot
        self._slot_name = slot_name
        self._entry     = entry

    @property
    def _slot_data(self) -> dict:
        return (self.coordinator.data or {}).get(self._slot, {})


class WeatherTempSensor(WeatherBaseSensor):
    """Capteur de température."""

    _attr_device_class  = SensorDeviceClass.TEMPERATURE
    _attr_state_class   = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, coordinator, entry, slot, slot_name):
        super().__init__(coordinator, entry, slot, slot_name)
        self._attr_unique_id  = f"{DOMAIN}_{entry.entry_id}_{slot}_temp"
        self._attr_name       = f"Température"
        self._attr_device_info = _device_info(entry, slot, slot_name)

    @property
    def native_value(self):
        return self._slot_data.get("temp")


class WeatherHumSensor(WeatherBaseSensor):
    """Capteur d'humidité."""

    _attr_device_class  = SensorDeviceClass.HUMIDITY
    _attr_state_class   = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE

    def __init__(self, coordinator, entry, slot, slot_name):
        super().__init__(coordinator, entry, slot, slot_name)
        self._attr_unique_id  = f"{DOMAIN}_{entry.entry_id}_{slot}_hum"
        self._attr_name       = f"Humidité"
        self._attr_device_info = _device_info(entry, slot, slot_name)

    @property
    def native_value(self):
        return self._slot_data.get("hum")


class WeatherOffsetTempSensor(WeatherBaseSensor):
    """Offset température appliqué (diagnostic)."""

    _attr_device_class  = SensorDeviceClass.TEMPERATURE
    _attr_state_class   = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_entity_registry_enabled_default = False  # masqué par défaut
    _attr_entity_category = "diagnostic"

    def __init__(self, coordinator, entry, slot, slot_name):
        super().__init__(coordinator, entry, slot, slot_name)
        self._attr_unique_id  = f"{DOMAIN}_{entry.entry_id}_{slot}_offset_temp"
        self._attr_name       = f"Offset température"
        self._attr_device_info = _device_info(entry, slot, slot_name)

    @property
    def native_value(self):
        return self._slot_data.get("offset_temp")


class WeatherOffsetHumSensor(WeatherBaseSensor):
    """Offset humidité appliqué (diagnostic)."""

    _attr_device_class  = SensorDeviceClass.HUMIDITY
    _attr_state_class   = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_entity_registry_enabled_default = False  # masqué par défaut
    _attr_entity_category = "diagnostic"

    def __init__(self, coordinator, entry, slot, slot_name):
        super().__init__(coordinator, entry, slot, slot_name)
        self._attr_unique_id  = f"{DOMAIN}_{entry.entry_id}_{slot}_offset_hum"
        self._attr_name       = f"Offset humidité"
        self._attr_device_info = _device_info(entry, slot, slot_name)

    @property
    def native_value(self):
        return self._slot_data.get("offset_hum")
