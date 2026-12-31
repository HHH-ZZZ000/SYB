# -*- coding: utf-8 -*-
"""Shared timeline derived from measured narration durations."""
import json
from pathlib import Path

from script_data import CHAPTERS

ROOT = Path(__file__).resolve().parent.parent
AUDIO = ROOT / "audio"

W, H, FPS = 1920, 1080, 60
LEAD, GAP, TAIL = 1.15, 0.38, 0.65


def build_timeline():
    timing = json.loads((AUDIO / "timing.json").read_text(encoding="utf-8"))
    chapters = []
    t = 0.0
    for ch in CHAPTERS:
        segs = timing[ch["id"]]
        cur = LEAD
        placed = []
        for s in segs:
            placed.append({
                "start": round(cur, 3),
                "dur": s["dur"],
                "sub": s["sub"],
                "speech": s["speech"],
                "wav": s["wav"],
            })
            cur += s["dur"] + GAP
        dur = round(cur - GAP + TAIL, 3)
        chapters.append({
            "id": ch["id"], "no": ch["no"], "title": ch["title"], "en": ch["en"],
            "start": round(t, 3), "dur": dur, "segs": placed,
        })
        t += dur
    return chapters, round(t, 3)


CHAPTERS_TL, TOTAL = build_timeline()
TOTAL_FRAMES = int(round(TOTAL * FPS))

if __name__ == "__main__":
    for ch in CHAPTERS_TL:
        print(f"{ch['no']} {ch['id']:<10} start={ch['start']:7.2f} dur={ch['dur']:6.2f} end={ch['start']+ch['dur']:7.2f} segs={[s['start'] for s in ch['segs']]}")
    print("TOTAL", TOTAL, "frames", TOTAL_FRAMES)
