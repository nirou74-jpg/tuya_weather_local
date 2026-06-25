"""Bouton de sauvegarde de la calibration pour tuya_weather_local."""
from __future__ import annotations

import logging

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import TuyaWeatherCoordinator
from .const import DOMAIN
from .sensor import SLOT_NAMES, _device_info

_LOGGER = logging.getLogger(__name__)

# Entity IDs des number pour récupérer les valeurs
def _offset_temp_entity_id(entry_id: str, slot: int) -> str:
    return f"number.{DOMAIN}_{entry_id}_{slot}_set_offset_temp"

def _offset_hum_entity_id(entry_id: str, slot: int) -> str:
    return f"number.{DOMAIN}_{entry_id}_{slot}_set_offset_hum"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: TuyaWeatherCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities = []

    for slot in coordinator.data.keys():
        slot_name = SLOT_NAMES.get(slot, f"Capteur {slot}")
        entities.append(SaveCalibrationButton(coordinator, entry, slot, slot_name))

    async_add_entities(entities)


class SaveCalibrationButton(CoordinatorEntity, ButtonEntity):
    """Bouton pour enregistrer la calibration d'un slot."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon            = "mdi:content-save-check"

    def __init__(self, coordinator, entry, slot, slot_name):
        super().__init__(coordinator)
        self._slot      = slot
        self._entry     = entry
        self._attr_unique_id   = f"{DOMAIN}_{entry.entry_id}_{slot}_save_calibration"
        self._attr_name        = "Enregistrer la calibration"
        self._attr_device_info = _device_info(entry, slot, slot_name)

    async def async_press(self) -> None:
        """Lit les offsets depuis les number, envoie au device."""
        hass = self.hass

        # Récupère les valeurs des number de ce slot
        # On cherche les entités par unique_id dans le registre
        offset_temp = self._get_number_value("set_offset_temp")
        offset_hum  = self._get_number_value("set_offset_hum")

        _LOGGER.debug(
            "Calibration slot %d: offset_temp=%.1f offset_hum=%.1f",
            self._slot, offset_temp, offset_hum,
        )

        try:
            await self.coordinator.async_send_calibration(
                self._slot, offset_temp, offset_hum
            )
            _LOGGER.info("Calibration slot %d enregistrée", self._slot)
        except Exception as err:
            _LOGGER.error("Erreur calibration slot %d: %s", self._slot, err)

    def _get_number_value(self, suffix: str) -> float:
        """Lit la valeur d'une entité number depuis le state machine HA."""
        from homeassistant.helpers import entity_registry as er
        registry = er.async_get(self.hass)
        unique_id = f"{DOMAIN}_{self._entry.entry_id}_{self._slot}_{suffix}"
        entry = registry.async_get_entity_id("number", DOMAIN, unique_id)
        if entry:
            state = self.hass.states.get(entry)
            if state and state.state not in (None, "unavailable", "unknown"):
                try:
                    return float(state.state)
                except ValueError:
                    pass
        return 0.0
