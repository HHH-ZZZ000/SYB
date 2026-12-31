# -*- coding: utf-8 -*-
"""Render the Memory Pendant film: Skia frames -> ffmpeg (libx264) + audio.

Usage:
  python src/render.py                 # full render to ../video.mp4
  python src/render.py --preview 12,48 # preview stills at given absolute seconds
  python src/render.py --workers 12    # parallel frame rendering
  python src/render.py --crf 17        # quality
"""
import argparse
import concurrent.futures as cf
import json
import math
import os
import subprocess
import sys
import time
import wave
from pathlib import Path

import imageio_ffmpeg
import numpy as np
import skia

from script_data import CHAPTERS, STUDENT
from theme import *  # noqa: F401,F403
import theme
import scenes_a
import scenes_b
import scenes_c
from timeline import CHAPTERS_TL, TOTAL, TOTAL_FRAMES, AUDIO

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = Path(r"D:\SYB\1\cww\evidence")
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

SCENE_FUNCS = {
    "intro": scenes_a.scene_intro,
    "hardware": scenes_a.scene_hardware,
    "boot": scenes_a.scene_boot,
    "voice": scenes_b.scene_voice,
    "vision": scenes_b.scene_vision,
    "storage": scenes_c.scene_storage,
    "models": scenes_c.scene_models,
    "stability": scenes_c.scene_stability,
    "outro": scenes_c.scene_outro,
}


def load_assets():
    a = {}
    a["cat"] = skia.Image.open(str(EVIDENCE / "P6/frames/cap1/capture_000001.png"))
    a["dog"] = skia.Image.open(str(EVIDENCE / "P6/frames/dog/capture_000001.png"))
    a["capture_p2"] = skia.Image.open(str(EVIDENCE / "P2/capture_000001.png"))
    # real WAV peaks for waveform
    with wave.open(str(EVIDENCE / "P4/record_run2.wav"), "rb") as w:
        n = w.getnframes()
        sr = w.getframerate()
        raw = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32)
    raw = raw[: n - (n % 2)]
    frames = raw.reshape(-1, 2) if False else raw.reshape(-1)
    # take 200 buckets of 10 ms windows (160 samples)
    win = 160
    nb = len(raw) // win
    vals = np.abs(raw[: nb * win]).reshape(nb, win).max(axis=1)
    # downsample to 200 bars
    edges = np.linspace(0, nb, 201).astype(int)
    peaks = []
    mx = float(vals.max()) + 1e-9
    for i in range(200):
        seg_vals = vals[edges[i]:max(edges[i] + 1, edges[i + 1])]
        peaks.append(float(seg_vals.max()) / mx)
    a["wav_peaks"] = peaks
    return a


class Renderer:
    """Per-process renderer (surface, cached background, assets)."""

    def __init__(self):
        self.surf = skia.Surface.MakeRasterN32Premul(W, H)
        self.c = self.surf.getCanvas()
        self.bg = theme.make_background()
        self.assets = load_assets()
        # precompute per-chapter chapter index map
        self.chapters = CHAPTERS_TL
        self.by_id = {c["id"]: c for c in CHAPTERS_TL}

    def draw_frame(self, t):
        c = self.c
        c.drawImage(self.bg, 0, 0)
        # locate chapter
        ch = self.chapters[-1]
        idx = len(self.chapters) - 1
        for i, cc in enumerate(self.chapters):
            if cc["start"] <= t < cc["start"] + cc["dur"]:
                ch = cc
                idx = i
                break
        tl = t - ch["start"]
        # global fade in/out per chapter via scene functions themselves; draw scene
        self.draw_scene(c, ch, tl, t, idx)
        # persistent header & progress (drawn over scene only when past chapter slate)
        hdr_a = 1.0
        # hide header during the first 1.9 s of each chapter slate (except intro/outro)
        if ch["id"] not in ("intro", "outro") and tl < 1.95:
            hdr_a = clamp01((tl - 1.7) / 0.35) * clamp01((tl - 0.0) / 0.25)
        elif ch["id"] == "intro":
            hdr_a = clamp01((tl - 0.2) / 0.6)
        elif ch["id"] == "outro":
            hdr_a = 0.0
        # fade header out at the very end
        if t > TOTAL - 1.6:
            hdr_a *= clamp01((TOTAL - 0.2 - t) / 1.2)
        if hdr_a > 0.004:
            draw_top_marks(c, ch, t, hdr_a)
            self.draw_progress(c, t, hdr_a)

        # subtitles (global, above everything except fade); outro carries its own credit block
        if ch["id"] != "outro":
            self.draw_subtitles(c, ch, tl, t, hdr_a)

        # final fade to black over the last 1.0 s
        if t > TOTAL - 1.05:
            k = ease_io(seg(t, TOTAL - 1.05, TOTAL - 0.08))
            c.drawRect(skia.Rect.MakeWH(W, H), paint("#02050C", k))
        # opening fade from black
        if t < 0.55:
            k = 1 - ease_io(seg(t, 0.0, 0.55))
            c.drawRect(skia.Rect.MakeWH(W, H), paint("#02050C", k))

    def draw_scene(self, c, ch, tl, t, idx):
        fn = SCENE_FUNCS[ch["id"]]
        fn(c, tl, ch, None, self.assets)

    def draw_progress(self, c, t, alpha):
        # thin bottom progress line (above schematic badge baseline, under subtitles is fine - keep subtle)
        x0, x1, y = 64, 1856, 1060
        line(c, x0, y, x1, y, "#FFFFFF", 0.08 * alpha, 2)
        k = t / TOTAL
        line(c, x0, y, x0 + (x1 - x0) * k, y, "cyan", 0.55 * alpha, 2)
        c.drawCircle(x0 + (x1 - x0) * k, y, 3.2, paint("cyan", 0.9 * alpha))

    def draw_subtitles(self, c, ch, tl, t, ui_alpha):
        # pick active segment
        segs = ch["segs"]
        active = None
        for s in segs:
            st = s["start"] - 0.18
            en = s["start"] + s["dur"] + 0.16
            if st <= tl <= en:
                k_in = clamp01((tl - st) / 0.18)
                k_out = 1 - clamp01((tl - (en - 0.16)) / 0.16)
                active = (s, min(k_in, k_out))
                break
        if not active:
            return
        s, a = active
        txt = s["sub"]
        if not txt:
            return
        # layout: auto font size to fit width 1500, max 2 lines
        maxw = 1520
        size = 34
        f = font(size, "cjk_r")
        if f.measureText(txt) > maxw:
            size = 30
            f = font(size, "cjk_r")
        if f.measureText(txt) > maxw:
            # split into two lines near midpoint at " · " or space
            mid = len(txt) // 2
            cut = txt.rfind(" · ", 0, mid + 12)
            if cut < 8:
                cut = txt.rfind(" ", 0, mid + 8)
            if cut < 8:
                cut = mid
            lines = [txt[:cut].strip(), txt[cut:].strip()]
        else:
            lines = [txt]
        lh = int(size * 1.42)
        widths = [f.measureText(l) for l in lines]
        box_w = max(widths) + 76
        box_h = lh * len(lines) + 30
        bx = (W - box_w) / 2
        by = 924 if len(lines) == 1 else 896
        # backdrop
        c.drawRRect(rrect(bx, by, box_w, box_h, 16), paint("#030812", 0.78 * a))
        c.drawRRect(rrect(bx, by, box_w, box_h, 16), paint("#7FD8FF", 0.18 * a, stroke=1.0))
        # small gold accent bar left
        c.drawRRect(rrect(bx + 14, by + 16, 4, box_h - 32, 2), paint("gold", 0.85 * a))
        m = f.getMetrics()
        yy = by + 15 + (lh - (m.fDescent - m.fAscent)) / 2 - m.fAscent
        for i, l in enumerate(lines):
            text(c, l, W / 2 + 8, yy + i * lh, size, "#F4F8FF", a, "cjk_r", "center", shadow=(0, 2))

    def frame_bytes(self, t):
        self.draw_frame(t)
        img = self.surf.makeImageSnapshot()
        return img.tobytes()  # BGRA


# ---------------------------------------------------------------------------
# worker for parallel rendering: writes raw BGRA frames into chunk files
# ---------------------------------------------------------------------------
def _chunk_worker(args):
    idx, f0, f1, tmpdir = args
    r = Renderer()
    out = Path(tmpdir) / f"chunk_{idx:04d}.bgra"
    with open(out, "wb") as fh:
        for fi in range(f0, f1):
            t = fi / FPS
            fh.write(r.frame_bytes(t))
    return str(out), f1 - f0


def preview(times, outdir):
    r = Renderer()
    outdir.mkdir(parents=True, exist_ok=True)
    for t in times:
        r.draw_frame(t)
        img = r.surf.makeImageSnapshot()
        p = outdir / f"preview_{t:07.2f}.png"
        img.save(str(p), skia.kPNG)
        print("saved", p)


def render_full(out_path, workers=8, crf=17, preset="medium", start=0, end=None, keep=False, tmp_root=None):
    end = TOTAL_FRAMES if end is None else end
    tmpdir = Path(tmp_root) if tmp_root else (ROOT / "render_tmp")
    tmpdir.mkdir(parents=True, exist_ok=True)
    # chunk frames
    total = end - start
    chunk_len = 180  # 3 seconds at 60fps
    ranges = []
    f = start
    i = 0
    while f < end:
        f1 = min(end, f + chunk_len)
        ranges.append((i, f, f1, str(tmpdir)))
        f = f1
        i += 1
    print(f"rendering {total} frames in {len(ranges)} chunks with {workers} workers...", flush=True)
    t0 = time.time()
    done = 0
    chunks = [None] * len(ranges)
    with cf.ProcessPoolExecutor(max_workers=workers) as ex:
        for path, n in ex.map(_chunk_worker, ranges):
            idx = int(Path(path).stem.split("_")[1])
            chunks[idx] = path
            done += n
            el = time.time() - t0
            print(f"  chunk {idx + 1}/{len(ranges)} done  {done}/{total} frames  elapsed {el:.0f}s  eta {el / max(1, done) * (total - done):.0f}s", flush=True)

    print("encoding with ffmpeg...", flush=True)
    out_path = Path(out_path)
    audio_path = AUDIO / "mix.wav"
    has_audio = audio_path.exists()
    cmd = [
        FFMPEG, "-y", "-v", "error", "-stats",
        "-f", "rawvideo", "-pix_fmt", "bgra", "-video_size", f"{W}x{H}", "-framerate", str(FPS),
        "-i", "pipe:0",
    ]
    if has_audio:
        cmd += ["-i", str(audio_path)]
    cmd += [
        "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
        "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.2",
        "-g", "120", "-bf", "2", "-movflags", "+faststart",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-r", str(FPS),
    ]
    if has_audio:
        cmd += ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest"]
    cmd += ["-metadata", f"title=Memory Pendant - Project Demonstration", "-metadata", f"artist={STUDENT['name']} ({STUDENT['student_id']})", str(out_path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    total_bytes = total * W * H * 4
    written = 0
    for p in chunks:
        with open(p, "rb") as fh:
            while True:
                b = fh.read(16 * 1024 * 1024)
                if not b:
                    break
                proc.stdin.write(b)
                written += len(b)
        if not keep:
            try:
                os.remove(p)
            except OSError:
                pass
        el = time.time() - t0
        print(f"  fed {written / (1024**3):.2f}/{total_bytes / (1024**3):.2f} GiB  elapsed {el:.0f}s", flush=True)
    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise SystemExit(f"ffmpeg failed rc={rc}")
    print(f"done: {out_path} ({out_path.stat().st_size / 1e6:.1f} MB) in {time.time() - t0:.0f}s", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", default=None)
    ap.add_argument("--out", default=str(ROOT.parent / "video.mp4"))
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--crf", type=int, default=17)
    ap.add_argument("--preset", default="medium")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=None)
    ap.add_argument("--keep-tmp", action="store_true")
    ap.add_argument("--tmp", default=None)
    args = ap.parse_args()
    if args.preview:
        times = [float(x) for x in args.preview.split(",")]
        preview(times, ROOT / "preview")
        return
    render_full(args.out, workers=args.workers, crf=args.crf, preset=args.preset, start=args.start, end=args.end, keep=args.keep_tmp, tmp_root=args.tmp)


if __name__ == "__main__":
    main()
