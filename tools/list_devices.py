"""List audio input devices and default selection.

Run this to inspect available microphones and their indexes.
"""
from __future__ import annotations

import sounddevice as sd
import json
import sys


def main() -> int:
    try:
        devs = sd.query_devices()
    except Exception as e:
        print("Failed to query devices:", e)
        return 1

    default = sd.default.device
    print("Default device:", default)
    print()
    for i, d in enumerate(devs):
        # show only input-capable devices
        try:
            if d.get("max_input_channels", 0) > 0:
                print(f"{i}: {d.get('name')} | in_ch={d.get('max_input_channels')} | default_sr={d.get('default_samplerate')}")
        except Exception:
            print(i, d)

    return 0


if __name__ == '__main__':
    sys.exit(main())
