
# Laser Experiment Framework — Full Snapshot (v2)

This ZIP is a complete, authoritative snapshot of the experiment framework with the following important fixes and features:

- Centralised Ocean Insight spectrometer driver (SeaBreeze) with explicit backend selection (defaults to **pyseabreeze**).
- Robust spectrum saving utility that writes one CSV row per pixel and a sidecar JSON metadata file (no stringified arrays).
- Safe connection test scripts for the spectrometer and Thorlabs Kinesis DLL inspection.
- A simple `apply_update.py` helper for safely copying this snapshot over an existing local project (creates a backup first).

Please follow the instructions below to update your local copy or run the connection tests.

## Quick start (Windows PowerShell)

1. Unzip the package to a folder, e.g. `C:\temp\laser_framework_v2`.
2. In PowerShell open the folder and create a virtualenv then activate it:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
3. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
4. Run the spectrometer connection test (safe read-only):
   ```powershell
   python scripts\test_spectrometer_seabreeze.py --integration_ms 200
   ```
   Output CSV + metadata will be saved under your Desktop by default (see script output).

5. Run the Kinesis inspector (safe, does not move motors):
   ```powershell
   python scripts\test_kinesis_inspect.py
   ```
   Optionally attempt to load assemblies with pythonnet:
   ```powershell
   pip install pythonnet
   python scripts\test_kinesis_inspect.py --try-build
   ```

## Update protocol (how we will work going forward)

- Whenever I change the code, I will provide a full ZIP snapshot like this one containing the entire project tree.
- You should *always* keep a backup of your working folder before replacing files. You can use the included `apply_update.py` helper to apply this snapshot to your existing project folder safely (it creates a timestamped backup).

## Safe manual apply (recommended)

1. Unzip snapshot to `C:\temp\laser_framework_v2`.
2. From PowerShell, run:
   ```powershell
   python apply_update.py --target "C:\path\to\your\existing\project"
   ```
   The script will create a backup of the target folder before copying files.

## Notes

- This snapshot is intentionally conservative: **no motor movements** are performed by the test scripts.
- If anything fails, paste the console output here and I will update the snapshot and instructions accordingly.
