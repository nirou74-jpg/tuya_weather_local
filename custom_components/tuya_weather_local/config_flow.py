"""Config flow pour tuya_weather_local."""
from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries

from .const import (
    CONF_DEVICE_ID,
    CONF_IP,
    CONF_LOCAL_KEY,
    CONF_VERSION,
    DOMAIN,
    PROTOCOL_VERSIONS,
)


class TuyaWeatherLocalConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow pour tuya_weather_local."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}

        if user_input is not None:
            if not user_input[CONF_DEVICE_ID].strip():
                errors[CONF_DEVICE_ID] = "device_id_required"
            elif not user_input[CONF_IP].strip():
                errors[CONF_IP] = "ip_required"
            elif not user_input[CONF_LOCAL_KEY].strip():
                errors[CONF_LOCAL_KEY] = "local_key_required"
            else:
                await self.async_set_unique_id(user_input[CONF_DEVICE_ID])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title="Station météo",
                    data=user_input,
                )

        schema = vol.Schema({
            vol.Required(CONF_DEVICE_ID, default=""): str,
            vol.Required(CONF_IP,        default=""): str,
            vol.Required(CONF_LOCAL_KEY, default=""): str,
            vol.Required(CONF_VERSION,   default="3.5"):
                vol.In(PROTOCOL_VERSIONS),
        })

        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )
