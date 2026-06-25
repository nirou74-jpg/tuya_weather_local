"""Entités Number pour la calibration tuya_weather_local."""
from __future__ import annotations

import logging

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature, PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo, EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import TuyaWeatherCoordinator
from .const import DOMAIN
from .sensor import SLOT_NAMES, _device_info

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: TuyaWeatherCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities = []

    for slot in coordinator.data.keys():
        slot_name = SLOT_NAMES.get(slot, f"Capteur {slot}")
        entities.append(OffsetTempNumber(coordinator, entry, slot, slot_name))
        entities.append(OffsetHumNumber(coordinator, entry, slot, slot_name))

    async_add_entities(entities)


class OffsetTempNumber(CoordinatorEntity, NumberEntity, RestoreEntity):
    """Réglage de l'offset de température."""

    _attr_native_min_value = -10.0
    _attr_native_max_value = 10.0
    _attr_native_step      = 0.1
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_mode             = NumberMode.BOX
    _attr_entity_category  = EntityCategory.CONFIG
    _attr_icon             = "mdi:thermometer-plus"

    def __init__(self, coordinator, entry, slot, slot_name):
        super().__init__(coordinator)
        self._slot      = slot
        self._entry     = entry
        self._value     = 0.0
        self._attr_unique_id   = f"{DOMAIN}_{entry.entry_id}_{slot}_set_offset_temp"
        self._attr_name        = "Réglage offset température"
        self._attr_device_info = _device_info(entry, slot, slot_name)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last and last.state not in (None, "unavailable", "unknown"):
            try:
                self._value = float(last.state)
            except ValueError:
                pass

    @property
    def native_value(self) -> float:
        # Affiche l'offset actuellement appliqué (lu depuis le coordinator)
        slot_data = (self.coordinator.data or {}).get(self._slot, {})
        return slot_data.get("offset_temp", self._value)

    async def async_set_native_value(self, value: float) -> None:
        self._value = value
        self.async_write_ha_state()


class OffsetHumNumber(CoordinatorEntity, NumberEntity, RestoreEntity):
    """Réglage de l'offset d'humidité."""

    _attr_native_min_value = -20.0
    _attr_native_max_value = 20.0
    _attr_native_step      = 1.0
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_mode             = NumberMode.BOX
    _attr_entity_category  = EntityCategory.CONFIG
    _attr_icon             = "mdi:water-plus"

    def __init__(self, coordinator, entry, slot, slot_name):
        super().__init__(coordinator)
        self._slot      = slot
        self._entry     = entry
        self._value     = 0.0
        self._attr_unique_id   = f"{DOMAIN}_{entry.entry_id}_{slot}_set_offset_hum"
        self._attr_name        = "Réglage offset humidité"
        self._attr_device_info = _device_info(entry, slot, slot_name)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last and last.state not in (None, "unavailable", "unknown"):
            try:
                self._value = float(last.state)
            except ValueError:
                pass

    @property
    def native_value(self) -> float:
        slot_data = (self.coordinator.data or {}).get(self._slot, {})
        return slot_data.get("offset_hum", self._value)

    async def async_set_native_value(self, value: float) -> None:
        self._value = value
        self.async_write_ha_state()
