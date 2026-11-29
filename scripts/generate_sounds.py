"""Generate subtle, professional SOC WAV audio cues for Howler.js."""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parents[1] / "frontend" / "public" / "sounds"


def write_tone_wav(filename: str, notes: list[tuple[float, float, float]]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sample_rate = 22050
    frames = bytearray()
    for freq, dur_sec, amp in notes:
        n_samples = int(sample_rate * dur_sec)
        for i in range(n_samples):
            t = i / sample_rate
            # Smooth fade in/out envelope to avoid clicks
            env = min(1.0, i / (sample_rate * 0.015)) * min(1.0, (n_samples - i) / (sample_rate * 0.04))
            sample = amp * env * math.sin(2.0 * math.pi * freq * t)
            frames.extend(struct.pack("<h", int(max(-1.0, min(1.0, sample)) * 32767)))
    with wave.open(str(OUT_DIR / filename), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))


def main() -> None:
    write_tone_wav("init.wav", [(440.0, 0.09, 0.16), (660.0, 0.14, 0.18)])
    write_tone_wav("notification.wav", [(784.0, 0.09, 0.14)])
    write_tone_wav("suspicious.wav", [(523.25, 0.10, 0.16), (587.33, 0.12, 0.16)])
    write_tone_wav("high.wav", [(659.25, 0.11, 0.20), (493.88, 0.15, 0.20)])
    write_tone_wav("critical.wav", [(880.0, 0.09, 0.22), (698.46, 0.09, 0.22), (880.0, 0.14, 0.22)])
    write_tone_wav("success.wav", [(523.25, 0.08, 0.16), (659.25, 0.08, 0.16), (783.99, 0.14, 0.18)])
    print(f"Generated 6 SOC WAV cues in {OUT_DIR}")


if __name__ == "__main__":
    main()
