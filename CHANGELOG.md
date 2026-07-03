Changelog for v2 snapshot
Date: 2026-07-03T14:55:44.868274Z

- Centralised SeaBreeze backend selection (pyseabreeze) inside driver (lazy import).
- Robust CSV writer (one row per pixel) and JSON sidecar metadata.
- Updated spectrometer test to save correctly formatted CSVs.
- Kinesis inspector script added for safe DLL discovery and optional pythonnet assembly inspection.
- apply_update.py helper for safe local updates/backups.
