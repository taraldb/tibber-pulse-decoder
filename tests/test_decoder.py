"""Decoder tests on synthetic Aidon frames."""
import json
import struct
from types import SimpleNamespace

import pytest

from custom_components.tibber_pulse_decoder import pulse_decoder as p


def _crc(data: bytes) -> bytes:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0x8408 if crc & 1 else crc >> 1
    return struct.pack("<H", crc ^ 0xFFFF)


def _element(obis_c: int, obis_d: int, value: int, scale: int, unit: int) -> bytes:
    return (
        bytes([2, 3, 9, 6, 1, 0, obis_c, obis_d, 0, 255, 6])
        + struct.pack(">I", value)
        + bytes([2, 2, 0x0F, scale, 0x16, unit])
    )


def make_frame(power: int = 4500, register: int | None = None) -> bytes:
    """One HDLC frame. ``register`` is the import total in the meter's 10 Wh units."""
    elements = [_element(1, 7, power, 0, 27)]
    if register is not None:
        elements.append(_element(1, 8, register, 1, 30))
    body = bytes([0xE6, 0xE7, 0, 0x0F, 0x40, 0, 0, 0, 0, 1, len(elements)]) + b"".join(elements)
    address = b"\x41\x08\x83\x13"
    header = struct.pack(">H", 0xA000 | (2 + len(address) + 2 + len(body) + 2)) + address
    content = header + _crc(header) + body
    return b"\x7e" + content + _crc(content) + b"\x7e"


def make_envelope(*frames: bytes) -> bytes:
    out = b"\x08\x01"
    for i, frame in enumerate(frames):
        rec = b"\x09" + struct.pack("<Q", 1000 + 2500 * i) + b"\x12\x03HAN\x1a"
        rec += bytes([len(frame)]) + frame
        out += b"\x12" + bytes([len(rec)]) + rec
    return out


class FakeClient:
    def __init__(self) -> None:
        self.published: list[tuple[str, str]] = []

    def publish(self, topic, payload, qos=0, retain=False):
        self.published.append((topic, payload))

    def subscribe(self, topic, qos=0):
        pass

    def unsubscribe(self, topic):
        pass


@pytest.fixture(autouse=True)
def _configure(monkeypatch):
    monkeypatch.setattr(p, "METER_ID_DEFAULT", "123")
    p.configure(
        pulse_topic="puls/publish", pulse_cmd_topic="puls/subscribe", out_prefix="tibber/pulse",
        discovery_prefix="homeassistant", batching_auto_disable=True, energy_tz="Europe/Oslo",
    )


# 0x7E, the HDLC flag, in each register byte, plus the values around the long 0x7Exxxx run
REGISTERS = [0x7DFF78, 0x7DFFFF, 0x7E0000, 0x7E0144, 0x7E7E7E, 0x7EFFFF, 0x7F0000, 0x017E00, 0x01007E]


@pytest.mark.parametrize("register", REGISTERS)
@pytest.mark.parametrize("wrap", [bytes, make_envelope], ids=["bare", "envelope"])
def test_register_containing_flag_byte(register, wrap):
    decoded = p.decode_message(wrap(make_frame(register=register)))
    assert decoded["active_power_import_total"] == register * 10


def test_bare_frames_back_to_back_shared_flag_and_garbage():
    a, b = make_frame(100), make_frame(200, 0x7E0144)
    assert p.extract_hdlc_frames(a + b) == [a, b]
    assert p.extract_hdlc_frames(a + b[1:]) == [a, b]
    assert p.extract_hdlc_frames(b"HAN\x7e\x01" + a + b"HAN" + b) == [a, b]


def test_truncated_or_corrupt_frame_does_not_hide_the_next():
    good, bad = make_frame(200, 0x7E0144), bytearray(make_frame(100))
    bad[20] ^= 1
    assert p.extract_hdlc_frames(make_frame(100)[:-9] + good) == [good]
    assert p.extract_hdlc_frames(bytes(bad) + good) == [good]
    assert p.extract_hdlc_frames(b"\x7e") == p.extract_hdlc_frames(b"") == []


def test_flag_byte_in_data_is_not_mistaken_for_batching():
    client = FakeClient()
    p._maybe_send_batching_disable(client, batched=False, force=True)
    client.published.clear()
    p._batching_cmd_sent_at -= p.BATCHING_RESEND_SEC + 1
    msg = SimpleNamespace(topic="puls/publish", payload=make_frame(register=0x7E7E7E))
    p.on_message(client, None, msg)
    assert "puls/subscribe" not in [t for t, _ in client.published]
    msg.payload = make_envelope(make_frame(1), make_frame(2))
    p.on_message(client, None, msg)
    assert "puls/subscribe" in [t for t, _ in client.published]


def _state(client):
    return json.loads([v for t, v in client.published if t == "tibber/pulse/123/state"][-1])


def test_cumulative_registers_survive_restart():
    client = FakeClient()
    p.on_connect(client, None, None, 0)
    retained = json.dumps({"active_power_import_total": 825740, "meter_datetime": "x", "voltage_l1": 1})
    p.on_message(client, None, SimpleNamespace(topic="tibber/pulse/123/state", payload=retained))
    p.on_message(client, None, SimpleNamespace(topic="puls/publish", payload=make_frame()))
    state = _state(client)
    assert state["active_power_import_total"] == 825740
    assert state["meter_datetime"] == "x"
    assert "voltage_l1" not in state
    p.on_message(client, None, SimpleNamespace(topic="puls/publish", payload=make_frame(register=82580)))
    assert _state(client)["active_power_import_total"] == 825800
