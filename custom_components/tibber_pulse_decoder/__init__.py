"""Run the Tibber Pulse HAN decoder inside Home Assistant.

A thin adapter: the decoder (``pulse_decoder.py``, shared with the Docker image and the
HA app) talks to Home Assistant's own MQTT connection instead of opening its own. The
entities are still created through MQTT discovery, with the same unique ids.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.components import mqtt
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady

from . import pulse_decoder


class _HassMqttClient:
    """The few paho client methods the decoder uses, on top of HA's MQTT integration."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self._hass = hass
        self._entry = entry
        self._unsubs: dict[str, Callable[[], None]] = {}
        self._pending: set[str] = set()

    def publish(self, topic: str, payload: str, qos: int = 0, retain: bool = False) -> None:
        self._hass.async_create_task(
            mqtt.async_publish(self._hass, topic, payload, qos, retain),
            f"tibber_pulse_decoder publish {topic}",
        )

    def subscribe(self, topic: str, qos: int = 0) -> None:
        self._pending.add(topic)
        self._entry.async_create_task(self._hass, self._async_subscribe(topic, qos))

    async def _async_subscribe(self, topic: str, qos: int) -> None:
        unsub = await mqtt.async_subscribe(
            self._hass, topic, self._on_message, qos, encoding=None
        )
        if topic in self._pending:
            self._pending.discard(topic)
            self._unsubs[topic] = unsub
        else:  # unsubscribed while we were still subscribing
            unsub()

    def unsubscribe(self, topic: str) -> None:
        self._pending.discard(topic)
        if unsub := self._unsubs.pop(topic, None):
            unsub()

    def unsubscribe_all(self) -> None:
        self._pending.clear()
        for topic in list(self._unsubs):
            self.unsubscribe(topic)

    @callback
    def _on_message(self, msg: Any) -> None:
        pulse_decoder.on_message(self, None, msg)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Start decoding."""
    if not await mqtt.async_wait_for_mqtt_client(hass):
        raise ConfigEntryNotReady("The MQTT integration is not available")

    # loads the time zone from disk -> not in the event loop
    await hass.async_add_executor_job(
        lambda: pulse_decoder.configure(**entry.data, energy_tz=hass.config.time_zone)
    )
    client = _HassMqttClient(hass, entry)
    entry.runtime_data = client
    pulse_decoder.on_connect(client, None, None, 0)

    @callback
    def _on_stop(_event: Event) -> None:
        pulse_decoder.publish_final_state(client)

    entry.async_on_unload(hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, _on_stop))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Stop decoding and mark the sensors unavailable."""
    client: _HassMqttClient = entry.runtime_data
    client.unsubscribe_all()
    pulse_decoder.publish_final_state(client)
    return True
