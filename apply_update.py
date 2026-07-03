#!/usr/bin/env python3
"""apply_update.py -- safely copy this snapshot over an existing project directory.
It creates a timestamped backup of the target before copying files.
Usage:
    python apply_update.py --target "C:\path\to\your\project"
"""
from __future__ import annotations
import argparse
from pathlib import Path
import shutil, datetime, sys

def copy_snapshot_to_target(snapshot_root: Path, target_root: Path):
    snapshot_root = snapshot_root.resolve()
    target_root = target_root.resolve()
    if not snapshot_root.exists():
        raise FileNotFoundError(snapshot_root)
    if not target_root.exists():
        raise FileNotFoundError(target_root)
    # create backup
    ts = datetime.datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')
    backup = target_root.parent / f"{target_root.name}_backup_{ts}"
    print(f"Creating backup of target at: {backup}")
    shutil.copytree(target_root, backup)
    # copy files (overwrite)
    for src in snapshot_root.rglob('*'):
        rel = src.relative_to(snapshot_root)
        dest = target_root.joinpath(rel)
        if src.is_dir():
            dest.mkdir(parents=True, exist_ok=True)
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
    print("Update applied successfully. Backup created.")

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--target', type=str, required=True, help='Path to your existing project folder to update')
    args = p.parse_args()
    snapshot_root = Path(__file__).parent.resolve()
    target_root = Path(args.target).resolve()
    print(f"Snapshot root: {snapshot_root}")
    print(f"Target root: {target_root}")
    confirm = input(f"This will BACKUP and then OVERWRITE files in {target_root}. Continue? [y/N] ").strip().lower()
    if confirm != 'y':
        print("Aborted.")
        sys.exit(0)
    copy_snapshot_to_target(snapshot_root, target_root)

if __name__ == '__main__':
    main()
