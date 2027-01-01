"""The HACS integration, inside a real Home Assistant core with a mocked broker."""
import json

import pytest
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import async_fire_mqtt_message

from custom_components.tibber_pulse_decoder.const import DOMAIN
from custom_components.tibber_pulse_decoder import pulse_decoder

from .test_decoder import make_frame


@pytest.fixture(autouse=True)
def _env(enable_custom_integrations, monkeypatch):
    monkeypatch.setattr(pulse_decoder, "METER_ID_DEFAULT", "123")


async def test_setup_decode_reconfigure_unload(hass, mqtt_mock):
    flow = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    data = {
        "pulse_topic": "puls/#", "pulse_cmd_topic": "puls/subscribe", "out_prefix": "tibber/pulse",
        "discovery_prefix": "homeassistant", "batching_auto_disable": True,
    }
    bad = await hass.config_entries.flow.async_configure(flow["flow_id"], data)
    assert bad["errors"] == {"pulse_topic": "invalid_topic"}
    data["pulse_topic"] = "puls/publish"
    done = await hass.config_entries.flow.async_configure(flow["flow_id"], data)
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = done["result"]
    assert entry.state is config_entries.ConfigEntryState.LOADED

    def sent(topic):
        return [c.args[1] for c in mqtt_mock.async_publish.mock_calls if c.args[:1] == (topic,)]

    assert sent("tibber/pulse/status") == ["online"]
    assert sent("puls/subscribe") == ["batching_disable true"]

    async_fire_mqtt_message(
        hass, "tibber/pulse/123/state", json.dumps({"active_power_export_total": 50})
    )
    async_fire_mqtt_message(hass, "puls/publish", make_frame(4500, 0x7E0144))
    await hass.async_block_till_done()
    state = json.loads(sent("tibber/pulse/123/state")[-1])
    assert state["active_power_import"] == 4500
    assert state["active_power_import_total"] == 82_578_600
    assert state["active_power_export_total"] == 50

    # what we publish as discovery really creates the sensor
    topic = "homeassistant/sensor/tibber_pulse_123/energy_import/config"
    async_fire_mqtt_message(hass, topic, sent(topic)[-1])
    await hass.async_block_till_done()
    async_fire_mqtt_message(hass, "tibber/pulse/status", "online")
    async_fire_mqtt_message(hass, "tibber/pulse/123/state", json.dumps(state))
    await hass.async_block_till_done()
    sensor = hass.states.get("sensor.tibber_pulse_123_energy_import_cumulative")
    assert float(sensor.state) == 82_578_600

    flow = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
    )
    done = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {**data, "pulse_topic": "other/publish"}
    )
    assert done["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert pulse_decoder.PULSE_TOPIC == "other/publish"

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert sent("tibber/pulse/status")[-1] == "offline"
    count = len(sent("tibber/pulse/123/state"))
    async_fire_mqtt_message(hass, "other/publish", make_frame())
    await hass.async_block_till_done()
    assert len(sent("tibber/pulse/123/state")) == count
