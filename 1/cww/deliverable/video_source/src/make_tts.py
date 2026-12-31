# -*- coding: utf-8 -*-
"""Generate Mandarin narration for every chapter segment with edge-tts.

Outputs:
  audio/seg_<chapter>_<idx>.mp3   raw TTS
  audio/seg_<chapter>_<idx>.wav   48 kHz mono PCM, silence-trimmed, normalized
  audio/timing.json               measured durations (seconds)
"""
import asyncio
import json
import subprocess
import sys
from pathlib import Path

import edge_tts
import imageio_ffmpeg
import numpy as np

from script_data import VOICE, RATE, SEGMENTS, CHAPTERS

ROOT = Path(__file__).resolve().parent.parent
AUDIO = ROOT / "audio"
AUDIO.mkdir(parents=True, exist_ok=True)
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
SR = 48000


async def tts(text: str, out: Path):
    last = None
    for attempt in range(5):
        try:
            c = edge_tts.Communicate(text, VOICE, rate=RATE)
            await c.save(str(out))
            if out.exists() and out.stat().st_size > 2000:
                return
        except Exception as e:  # noqa: BLE001
            last = e
            await asyncio.sleep(1.2 * (attempt + 1))
    raise RuntimeError(f"TTS failed for {text[:20]}: {last!r}")


def decode(path: Path) -> np.ndarray:
    p = subprocess.run(
        [FFMPEG, "-v", "error", "-i", str(path), "-f", "s16le", "-ar", str(SR), "-ac", "1", "-"],
        capture_output=True, check=True,
    )
    return np.frombuffer(p.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def trim_and_norm(a: np.ndarray) -> np.ndarray:
    if a.size == 0:
        return a
    # smooth envelope to find active speech
    win = int(0.01 * SR)
    env = np.sqrt(np.convolve(a * a, np.ones(win) / win, mode="same"))
    th = max(0.0025, float(env.max()) * 0.02)
    idx = np.where(env > th)[0]
    if idx.size:
        s = max(0, idx[0] - int(0.05 * SR))
        e = min(len(a), idx[-1] + int(0.12 * SR))
        a = a[s:e]
    peak = float(np.abs(a).max()) + 1e-9
    a = a * (0.86 / peak)
    return a


def write_wav(path: Path, a: np.ndarray):
    # 16-bit PCM mono 48k via wave
    import wave
    pcm = np.clip(a * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


async def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    timeline = {}
    existing = json.loads((AUDIO / "timing.json").read_text(encoding="utf-8")) if (AUDIO / "timing.json").exists() else {}
    for ch in CHAPTERS:
        cid = ch["id"]
        if only and cid != only:
            timeline[cid] = existing.get(cid, [])
            continue
        items = []
        segs = SEGMENTS[cid]
        for i, seg in enumerate(segs):
            mp3 = AUDIO / f"seg_{cid}_{i}.mp3"
            wav = AUDIO / f"seg_{cid}_{i}.wav"
            if not (mp3.exists() and mp3.stat().st_size > 3000):
                await tts(seg["speech"], mp3)
                print("tts", cid, i, len(seg["speech"]), flush=True)
            a = trim_and_norm(decode(mp3))
            write_wav(wav, a)
            dur = round(len(a) / SR, 3)
            items.append({"dur": dur, "speech": seg["speech"], "sub": seg["sub"], "wav": wav.name})
            print(f"  {cid}[{i}] {dur:.2f}s", flush=True)
        timeline[cid] = items
    (AUDIO / "timing.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    print("TOTAL speech seconds:", round(sum(x["dur"] for ch in timeline.values() for x in ch), 2))


if __name__ == "__main__":
    asyncio.run(main())
