# Changelog

## 1.1.0
- Fixed: cumulative energy and meter clock stopped updating, for an hour or for weeks, when
  the hourly meter frame contained the byte `0x7E` (for example an import register between
  82,575.36 and 83,230.72 kWh). After the update, the Energy dashboard may book the missed
  energy in a single hour.
- Fixed: cumulative sensors went to `unknown` after a restart until the next full hour.
- New: HACS integration, and a public Docker image at `ghcr.io/taraldb/tibber-pulse-decoder`.

## 1.0.0
- First release as a Home Assistant app.
