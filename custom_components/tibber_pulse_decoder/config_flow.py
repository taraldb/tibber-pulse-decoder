"""Config flow for the Tibber Pulse HAN decoder integration."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import mqtt
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import (
    CONF_BATCHING_AUTO_DISABLE,
    CONF_DISCOVERY_PREFIX,
    CONF_OUT_PREFIX,
    CONF_PULSE_CMD_TOPIC,
    CONF_PULSE_TOPIC,
    DOMAIN,
)

SCHEMA = vol.Schema(
    {
        vol.Required(CONF_PULSE_TOPIC, default="puls/publish"): str,
        vol.Required(CONF_PULSE_CMD_TOPIC, default="puls/subscribe"): str,
        vol.Required(CONF_OUT_PREFIX, default="tibber/pulse"): str,
        vol.Required(CONF_DISCOVERY_PREFIX, default="homeassistant"): str,
        vol.Required(CONF_BATCHING_AUTO_DISABLE, default=True): bool,
    }
)


def _validate(data: dict[str, Any]) -> dict[str, str]:
    errors: dict[str, str] = {}
    for key in (CONF_PULSE_TOPIC, CONF_PULSE_CMD_TOPIC, CONF_OUT_PREFIX, CONF_DISCOVERY_PREFIX):
        try:
            mqtt.valid_publish_topic(data[key])
        except vol.Invalid:
            errors[key] = "invalid_topic"
    return errors


class TibberPulseDecoderConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ask for the MQTT topics; the defaults fit a standard Pulse setup."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None and not (errors := _validate(user_input)):
            return self.async_create_entry(title="Tibber Pulse HAN decoder", data=user_input)
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None and not (errors := _validate(user_input)):
            return self.async_update_reload_and_abort(entry, data=user_input)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(SCHEMA, user_input or entry.data),
            errors=errors,
        )
