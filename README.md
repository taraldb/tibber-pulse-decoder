# Tibber Pulse HAN decoder

Decodes the Tibber Pulse's **raw HAN feed** (MQTT topic `puls/publish`) locally into clean JSON on
`tibber/pulse/<meter_id>/state`, plus Home Assistant MQTT discovery: power, current/voltage per
phase, cumulative energy, and an hourly energy integrator. No Tibber cloud is involved.
It handles Aidon, Kaifa and Kamstrup meters through [`amshan`](https://pypi.org/project/amshan/).

Pick **one** way to run it. All three create the same device and entities.

| | needs |
|---|---|
| [HACS integration](#hacs) | HACS and the MQTT integration |
| [Docker image](#docker) | any Docker host that reaches your broker |
| [Home Assistant app](#home-assistant-os-app-add-on) | Home Assistant OS |

All of them need a Pulse Bridge that publishes to your own broker; see
[Before you start](tibber_pulse_decoder/DOCS.md#before-you-start).

## HACS

1. HACS → ⋮ → **Custom repositories** → add `https://github.com/taraldb/tibber-pulse-decoder`
   with type **Integration**.
2. Download **Tibber Pulse HAN decoder** and restart Home Assistant.
3. **Settings → Devices & services → Add integration → Tibber Pulse HAN decoder**.

It uses the broker that Home Assistant's MQTT integration is connected to.

## Docker

```bash
docker run -d --name tibber-pulse-decoder --restart unless-stopped \
  -e LOCAL_HOST=192.168.1.10 -e LOCAL_USERNAME=mqtt-user -e LOCAL_PASSWORD=change-me \
  ghcr.io/taraldb/tibber-pulse-decoder:latest
```

Or copy `.env.example` to `.env`, fill it in and run `docker compose up -d`.

## Home Assistant OS: app (add-on)

[![Add repository to my Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Ftaraldb%2Ftibber-pulse-decoder)

Or add the repository manually: **Settings → Apps → App store → ⋮ → Repositories** →
`https://github.com/taraldb/tibber-pulse-decoder`. Then install **Tibber Pulse HAN decoder**.

Prerequisites (the Mosquitto broker app, and a Pulse Bridge publishing to it) are covered in
[`tibber_pulse_decoder/DOCS.md`](tibber_pulse_decoder/DOCS.md).

**→ [`PULSE_DECODER.md`](PULSE_DECODER.md) covers architecture, config, MQTT output and troubleshooting.**
