"""Transcribe a WAV file using faster-whisper (if available).

Usage:
  python tools/test_whisper.py path/to/file.wav

This script is minimal: it loads faster-whisper if installed and runs
model.transcribe on the provided file, printing segments.
"""
from __future__ import annotations

import sys
import os

try:
    from faster_whisper import WhisperModel
except Exception:
    WhisperModel = None


def main():
    if len(sys.argv) < 2:
        print("Usage: python tools/test_whisper.py file.wav")
        return 2

    path = sys.argv[1]
    if not os.path.exists(path):
        print("File not found:", path)
        return 2

    if WhisperModel is None:
        print("faster-whisper not installed. Install with: pip install faster-whisper")
        return 3

    print("Loading tiny model (cpu) — this may take a few seconds...")
    model = WhisperModel("tiny", device="cpu", compute_type="float32")
    print("Transcribing... (may take a moment)")
    segments, info = model.transcribe(path, beam_size=5)
    print("Detected language:", info.language)
    for seg in segments:
        print(f"[{seg.start:.2f}-{seg.end:.2f}] {seg.text}")

    return 0


if __name__ == '__main__':
    sys.exit(main())
