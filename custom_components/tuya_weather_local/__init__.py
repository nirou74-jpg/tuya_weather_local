"""Tuya Weather Local — station météo via tinytuya."""
from __future__ import annotations

import logging
from datetime import timedelta

import tinytuya
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_DEVICE_ID,
    CONF_IP,
    CONF_LOCAL_KEY,
    CONF_VERSION,
    DOMAIN,
    DPS_ACTIVE_SLOTS,
    DPS_OFFSET_HUM,
    DPS_OFFSET_TEMP,
    DPS_HUM_STATION,
    DPS_SUB,
    DPS_TEMP_STATION,
    SCAN_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)

PLATFORMS = ["sensor", "number", "button"]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Setup de l'entrée."""
    coordinator = TuyaWeatherCoordinator(hass, entry)

    # Premier refresh — lève ConfigEntryNotReady si injoignable
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception as err:
        raise ConfigEntryNotReady(f"Station météo injoignable: {err}") from err

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Décharge l'entrée."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)
    return unload_ok


class TuyaWeatherCoordinator(DataUpdateCoordinator):
    """Coordinator qui lit la station météo via tinytuya."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=SCAN_INTERVAL),
        )
        self._device_id = entry.data[CONF_DEVICE_ID]
        self._ip        = entry.data[CONF_IP]
        self._key       = entry.data[CONF_LOCAL_KEY]
        self._version   = float(entry.data.get(CONF_VERSION, 3.5))
        self.entry      = entry

    def _fetch(self) -> dict:
        """Lecture synchrone des DPS via tinytuya."""
        d = tinytuya.Device(self._device_id, self._ip, self._key)
        d.set_version(self._version)
        d.set_socketTimeout(5)
        result = d.status()
        if not result or "dps" not in result:
            raise UpdateFailed(f"Réponse invalide: {result}")
        return result["dps"]

    async def _async_update_data(self) -> dict:
        """Fetch + parse des données."""
        try:
            dps = await self.hass.async_add_executor_job(self._fetch)
        except Exception as err:
            raise UpdateFailed(f"Erreur lecture station: {err}") from err

        return self._parse(dps)

    def _parse(self, dps: dict) -> dict:
        """
        Parse les DPS bruts en données exploitables.
        Retourne un dict structuré par slot (0=station, 1-9=sous-capteurs).
        Les clés DPS peuvent être int ou string selon la version tinytuya.
        """
        # Normalise toutes les clés en int pour uniformité
        dps_int = {}
        for k, v in dps.items():
            try:
                dps_int[int(k)] = v
            except (ValueError, TypeError):
                pass

        _LOGGER.debug("DPS normalisés: %s", dps_int)

        # Offsets température et humidité (string "v0,v1,...,v9")
        raw_ot = dps_int.get(DPS_OFFSET_TEMP, "0,0,0,0,0,0,0,0,0,0")
        raw_oh = dps_int.get(DPS_OFFSET_HUM,  "0,0,0,0,0,0,0,0,0,0")
        try:
            offsets_temp = [int(x) for x in str(raw_ot).split(",")]
        except Exception:
            offsets_temp = [0] * 10
        try:
            offsets_hum = [int(x) for x in str(raw_oh).split(",")]
        except Exception:
            offsets_hum = [0] * 10

        # Slots actifs (string "111000000")
        raw_active = str(dps_int.get(DPS_ACTIVE_SLOTS, "000000000"))
        active = [c == "1" for c in raw_active.ljust(9, "0")]

        result = {}

        # Station principale (slot 0)
        raw_t = dps_int.get(DPS_TEMP_STATION, -5000)
        raw_h = dps_int.get(DPS_HUM_STATION, -1)
        if raw_t != -5000:
            ot = offsets_temp[0] / 10.0 if len(offsets_temp) > 0 else 0
            oh = offsets_hum[0] if len(offsets_hum) > 0 else 0
            result[0] = {
                "active":      True,
                "temp":        round(raw_t / 10.0 + ot, 1),
                "hum":         raw_h + oh if raw_h >= 0 else None,
                "offset_temp": ot,
                "offset_hum":  oh,
            }

        # Sous-capteurs slots 1-9
        for slot, (dps_t, dps_h) in DPS_SUB.items():
            if not active[slot - 1]:
                continue
            raw_t = dps_int.get(dps_t, -5000)
            raw_h = dps_int.get(dps_h, -1)
            if raw_t == -5000:
                continue
            ot = offsets_temp[slot] / 10.0 if len(offsets_temp) > slot else 0
            oh = offsets_hum[slot] if len(offsets_hum) > slot else 0
            result[slot] = {
                "active":      True,
                "temp":        round(raw_t / 10.0 + ot, 1),
                "hum":         raw_h + oh if raw_h >= 0 else None,
                "offset_temp": ot,
                "offset_hum":  oh,
            }

        _LOGGER.debug("Station météo parsed: %s", result)
        return result

    async def async_send_calibration(
        self, slot: int, offset_temp: float, offset_hum: float
    ) -> None:
        """
        Enregistre les offsets de calibration pour un slot donné.
        Lit le status actuel, modifie la position du slot, envoie, attend 2s, relit.
        slot 0 = station, 1-9 = sous-capteurs.
        """
        import asyncio

        def _send():
            d = tinytuya.Device(self._device_id, self._ip, self._key)
            d.set_version(self._version)
            d.set_socketTimeout(5)

            # Lit le status actuel
            status = d.status()
            if not status or "dps" not in status:
                raise Exception(f"Lecture status échouée: {status}")
            dps = status["dps"]

            # Normalise les clés
            dps_int = {}
            for k, v in dps.items():
                try:
                    dps_int[int(k)] = v
                except Exception:
                    pass

            # Parse les offsets actuels
            raw_ot = str(dps_int.get(DPS_OFFSET_TEMP, "0,0,0,0,0,0,0,0,0,0"))
            raw_oh = str(dps_int.get(DPS_OFFSET_HUM,  "0,0,0,0,0,0,0,0,0,0"))
            try:
                offsets_t = [int(x) for x in raw_ot.split(",")]
            except Exception:
                offsets_t = [0] * 10
            try:
                offsets_h = [int(x) for x in raw_oh.split(",")]
            except Exception:
                offsets_h = [0] * 10

            # Met à jour le slot concerné
            # offset_temp en 1/10°C, offset_hum en %
            if len(offsets_t) > slot:
                offsets_t[slot] = int(round(offset_temp * 10))
            if len(offsets_h) > slot:
                offsets_h[slot] = int(round(offset_hum))

            new_ot = ",".join(str(x) for x in offsets_t)
            new_oh = ",".join(str(x) for x in offsets_h)

            # Envoie les deux DPS
            payload = d.generate_payload(
                tinytuya.CONTROL,
                {
                    str(DPS_OFFSET_TEMP): new_ot,
                    str(DPS_OFFSET_HUM):  new_oh,
                },
            )
            result = d.send(payload)
            _LOGGER.debug("Calibration envoyée slot %d: temp=%s hum=%s → %s",
                          slot, new_ot, new_oh, result)
            return result

        await self.hass.async_add_executor_job(_send)
        await asyncio.sleep(2)
        await self.async_request_refresh()
