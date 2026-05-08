"""Record a short test WAV and print diagnostics.

Usage:
  python tools/test_mic.py [--seconds N]

It honors environment variable `AETHER_INPUT_DEVICE` (index or substring) and
`AETHER_DEBUG_PLAYBACK` (if set to '1'/'true' will attempt playback).
"""
from __future__ import annotations

import os
import sys
import time
import argparse
import math
import numpy as np
import sounddevice as sd
from scipy.io import wavfile


DEFAULT_SR = 16000


def choose_device(env_name: str | None):
    if not env_name:
        return None
    # try integer index
    try:
        idx = int(env_name)
        return idx
    except Exception:
        pass

    # match substring in device name
    devs = sd.query_devices()
    for i, d in enumerate(devs):
        name = d.get("name", "")
        if env_name.lower() in name.lower() and d.get("max_input_channels", 0) > 0:
            return i
    return None


def diagnostics(arr: np.ndarray, sr: int):
    # arr expected as 1D int16
    samples = arr.astype(np.float64)
    duration = samples.shape[0] / float(sr)
    peak = float(np.max(np.abs(samples)))
    mean = float(np.mean(samples))
    rms = float(math.sqrt(float(np.mean(samples ** 2))))
    # zero crossing rate
    signs = np.sign(samples)
    zc = float(np.sum(np.abs(np.diff(signs)) > 0)) / max(1, samples.shape[0] - 1)
    first20 = samples[:20].astype(int).tolist()
    return {
        "duration": duration,
        "sr": sr,
        "peak": peak,
        "mean": mean,
        "rms": rms,
        "zcr": zc,
        "first20": first20,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", "-s", type=float, default=5.0, help="seconds to record")
    args = parser.parse_args()

    env_dev = os.environ.get("AETHER_INPUT_DEVICE")
    chosen = choose_device(env_dev)
    if chosen is not None:
        print(f"Using input device override: {env_dev} -> {chosen}")
        sd.default.device = chosen

    sr = DEFAULT_SR
    channels = 1
    seconds = float(args.seconds)

    os.makedirs("debug_audio", exist_ok=True)
    ts = int(time.time())
    out_path = f"debug_audio/test_mic_{ts}.wav"

    try:
        print(f"Recording {seconds:.1f}s @ {sr}Hz (mono)...")
        data = sd.rec(int(seconds * sr), samplerate=sr, channels=channels, dtype="int16")
        sd.wait()
        arr = np.squeeze(data)
        wavfile.write(out_path, sr, arr)
        print(f"Saved: {out_path}")

        diag = diagnostics(arr, sr)
        print("Diagnostics:")
        for k, v in diag.items():
            print(f"  {k}: {v}")

        dbg_play = os.environ.get("AETHER_DEBUG_PLAYBACK", "0").lower() in ("1", "true", "yes")
        if dbg_play:
            try:
                print("Playing back recorded file...")
                # play back as float in range [-1,1]
                sd.play(arr.astype("float32") / 32768.0, sr)
                sd.wait()
            except Exception as e:
                print("Playback failed:", e)

    except Exception as e:
        print("Recording failed:", e)
        return 2

    return 0


if __name__ == '__main__':
    sys.exit(main())
