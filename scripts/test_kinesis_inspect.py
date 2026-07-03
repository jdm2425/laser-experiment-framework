#!/usr/bin/env python3
"""Safe Kinesis DLL inspector. Does not move motors. Optionally attempts to load a Kinesis assembly using pythonnet (if available).
"""
from __future__ import annotations
import argparse
from pathlib import Path
import sys, glob, os

KINESIS_PATHS = [
    Path(r"C:\Program Files\Thorlabs\Kinesis"),
    Path(r"C:\Program Files (x86)\Thorlabs\Kinesis"),
]

def find_dlls(paths):
    found = []
    for p in paths:
        if p.exists():
            found += sorted([str(x) for x in p.glob('**/*.dll')])
    return found

def try_pythonnet_load(dll_path):
    try:
        import clr  # pythonnet's clr
    except Exception as e:
        print("pythonnet (clr) not available. Install with: pip install pythonnet")
        return False, str(e)
    try:
        # Add a reference and inspect types in the assembly
        clr.AddReferenceToFileAndPath(dll_path)
        import System
        asm = System.Reflection.Assembly.LoadFile(dll_path)
        types = list(asm.GetTypes())
        print(f"Loaded assembly '{dll_path}' with {len(types)} types. Showing up to 30 types:")
        for t in types[:30]:
            print("  ", t.FullName)
        return True, None
    except Exception as e:
        return False, str(e)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--try-build', action='store_true', help='Attempt to load a discovered DLL using pythonnet (safe).')
    args = p.parse_args()

    print("Scanning typical Kinesis install locations for DLLs...")
    dlls = find_dlls(KINESIS_PATHS)
    if not dlls:
        print("No Kinesis DLLs found in standard locations. Check your Kinesis install path (e.g. 'C:\\Program Files\\Thorlabs\\Kinesis').")
    else:
        print(f"Found {len(dlls)} DLL(s). Examples:")
        for d in dlls[:20]:
            print("  ", d)
    if args.try_build and dlls:
        # Try load the most relevant DLL (prefer DeviceManager or MotionControl assemblies if present)
        preferred = None
        for name in dlls:
            lname = name.lower()
            if 'devicemanager' in lname or 'device manager' in lname:
                preferred = name; break
        if preferred is None:
            preferred = dlls[0]
        print(f"Attempting to load assembly: {preferred}")
        ok, err = try_pythonnet_load(preferred)
        if not ok:
            print("Failed to load assembly via pythonnet:", err)
        else:
            print("Assembly loaded successfully (no hardware movement performed).")


if __name__ == '__main__':
    main()
