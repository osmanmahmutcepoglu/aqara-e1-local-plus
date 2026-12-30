"""Config flow: one entry for all cameras. They announce themselves over MQTT."""
from __future__ import annotations

from pathlib import Path

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow

from .const import CONF_ADMIN_ONLY, CONF_DAYS, CONF_FOLDER, DOMAIN, MEDIA
from .disk import prepare


class HistoryConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ask where cameras without an SD card are recorded."""

    VERSION = 2

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        errors = {}
        if user_input is not None:
            folder = Path(user_input[CONF_FOLDER])
            try:
                if ".." in folder.parts or not str(folder).startswith(f"{MEDIA}/"):
                    raise OSError
                await self.hass.async_add_executor_job(prepare, folder / DOMAIN)
            except OSError:
                errors["base"] = "cannot_write"
            else:
                return self.async_create_entry(title="Aqara E1 History", data=user_input)
        schema = vol.Schema(
            {
                vol.Required(CONF_FOLDER): str,
                vol.Required(CONF_DAYS, default=7): vol.All(vol.Coerce(int), vol.Range(1, 90)),
                vol.Required(CONF_ADMIN_ONLY, default=True): bool,
            }
        )
        return self.async_show_form(
            step_id="user", data_schema=self.add_suggested_values_to_schema(schema, user_input), errors=errors
        )
