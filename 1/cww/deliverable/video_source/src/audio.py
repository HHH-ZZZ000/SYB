# -*- coding: utf-8 -*-
"""Build the film soundtrack: narration + procedural ambient score + SFX.

Writes audio/mix.wav (48 kHz stereo 16-bit) and prints loudness stats.
All music and SFX are synthesized locally with NumPy (no third-party audio).
"""
import math
import wave
from pathlib import Path

import numpy as np

from timeline import CHAPTERS_TL, TOTAL, AUDIO

SR = 48000
DUR = TOTAL
N = int(round(DUR * SR))


def db(x):
    return 10 ** (x / 20.0)


def smoothstep(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def lowpass(x, cutoff):
    """Simple 1-pole lowpass via FFT (zero-phase) for static filters."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    H = 1.0 / np.sqrt(1.0 + (f / cutoff) ** 2)
    return np.fft.irfft(X * H, len(x))


def add(buf, sig, t0, gain=1.0, pan=0.0):
    i0 = int(round(t0 * SR))
    if i0 >= len(buf):
        return
    skip = 0
    if i0 < 0:
        skip = -i0
        i0 = 0
    n = min(len(sig) - skip, len(buf) - i0)
    if n <= 0:
        return
    l = math.cos((pan + 1) * math.pi / 4)
    r = math.sin((pan + 1) * math.pi / 4)
    buf[i0:i0 + n, 0] += sig[skip:skip + n] * gain * l
    buf[i0:i0 + n, 1] += sig[skip:skip + n] * gain * r


def note(freq, dur, detune=0.003, harmonics=4, attack=1.2, release=1.8, bright=1.0, lfo=0.12, seed=0.0):
    t = np.arange(int(dur * SR)) / SR
    rng = np.random.default_rng(int(seed * 1000) + 7)
    sig = np.zeros_like(t)
    for d in (-detune, detune):
        f = freq * (1 + d)
        ph = rng.uniform(0, 2 * np.pi)
        for h in range(1, harmonics + 1):
            amp = (1.0 / h ** (1.15 / bright))
            sig += amp * np.sin(2 * np.pi * f * h * t + ph * h + 0.3 * np.sin(2 * np.pi * 0.07 * h * t))
    sig /= (harmonics * 2)
    env = smoothstep(t / attack) * smoothstep((dur - t) / release)
    trem = 1.0 + lfo * np.sin(2 * np.pi * 0.11 * t + seed)
    return sig * env * trem


def pad_chord(freqs, dur, gain=1.0):
    out = np.zeros(int(dur * SR))
    for i, f in enumerate(freqs):
        # lower notes get fewer harmonics to keep synthesis fast
        out += note(f, dur, seed=i + 1, bright=0.8, attack=2.2, release=2.6, harmonics=3) * (1.0 if i == 0 else 0.72) * gain
    return out


def make_music():
    """Slow cinematic pad bed with sparse piano-like plucks."""
    buf = np.zeros((N, 2), dtype=np.float64)
    # chord progression (A minor-ish, warm): Am9 / Fmaj7 / Cmaj9 / G6
    chords = [
        [110.00, 164.81, 246.94, 261.63, 329.63, 493.88],
        [87.31, 130.81, 164.81, 220.00, 261.63, 329.63],
        [130.81, 196.00, 246.94, 293.66, 329.63, 392.00],
        [98.00, 146.83, 196.00, 246.94, 293.66, 329.63],
    ]
    seg_dur = 10.0
    nseg = int(math.ceil(DUR / seg_dur)) + 1
    for i in range(nseg):
        ch = chords[i % len(chords)]
        t0 = i * seg_dur - 1.5
        sig = pad_chord(ch, seg_dur + 3.0, gain=1.0)
        # stereo spread: pan the same chord differently on L/R
        add(buf, sig, t0, gain=0.075, pan=-0.55 if i % 2 == 0 else 0.55)
        add(buf, np.roll(sig, 221), t0 + 0.03, gain=0.045, pan=0.6 if i % 2 == 0 else -0.6)
    # sub bass pulse
    t = np.arange(N) / SR
    bass_freq = np.interp(t, np.linspace(0, DUR, len(chords) * 5 + 1), np.resize([f[0] for f in chords], len(chords) * 5 + 1))
    bass = 0.5 * np.sin(2 * np.pi * np.cumsum(bass_freq) / SR)
    bass *= 0.5 + 0.5 * np.sin(2 * np.pi * 0.09375 * t)
    buf[:, 0] += bass * 0.11
    buf[:, 1] += bass * 0.11

    # sparse high pluck motif (piano-like sine + harmonics, short decay)
    rng = np.random.default_rng(42)
    scale = [440.0, 493.88, 523.25, 659.25, 783.99, 880.0, 987.77, 1174.66]
    t0 = 2.0
    while t0 < DUR - 2:
        f = scale[rng.integers(0, len(scale))]
        d = 3.2
        tt = np.arange(int(d * SR)) / SR
        sig = (np.sin(2 * np.pi * f * tt) + 0.4 * np.sin(2 * np.pi * 2 * f * tt) + 0.15 * np.sin(2 * np.pi * 3 * f * tt))
        sig *= np.exp(-tt * 2.6) * smoothstep(tt / 0.01)
        add(buf, sig, t0, gain=0.05 * rng.uniform(0.6, 1.0), pan=rng.uniform(-0.45, 0.45))
        # echo
        add(buf, sig, t0 + 0.42, gain=0.018, pan=-0.35)
        add(buf, sig, t0 + 0.84, gain=0.008, pan=0.35)
        t0 += rng.choice([2.0, 2.5, 3.0, 4.0])

    # slowly evolving airy shimmer noise
    noise = rng.normal(0, 1, N)
    noise = lowpass(noise, 2200) - lowpass(noise, 300)
    noise *= 0.5 + 0.5 * np.sin(2 * np.pi * 0.045 * t + 1.2)
    buf[:, 0] += noise * 0.018
    buf[:, 1] += np.roll(noise, 3000) * 0.018
    return buf


def whoosh(dur=1.1, f0=180, f1=2400, seed=1):
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    noise = rng.normal(0, 1, n)
    # band-sweep approximated by two filtered layers crossfaded
    a = lowpass(noise, f0) * (1 - smoothstep(t / dur))
    b = lowpass(noise, f1) - lowpass(noise, f1 * 0.35)
    b = b * smoothstep(t / dur)
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.6
    return (a * 0.9 + b * 0.35) * env


def tick(freq=1320, dur=0.12, seed=0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    sig = np.sin(2 * np.pi * freq * t) * np.exp(-t * 38) + 0.4 * np.sin(2 * np.pi * freq * 2 * t) * np.exp(-t * 60)
    sig *= smoothstep(t / 0.004)
    return sig


def bloom(freqs=(523.25, 659.25, 783.99, 1046.5), dur=1.6):
    n = int(dur * SR)
    t = np.arange(n) / SR
    sig = np.zeros(n)
    for i, f in enumerate(freqs):
        sig += np.sin(2 * np.pi * f * t) * np.exp(-t * (2.2 + i * 0.5)) * (1.0 / (i + 1) ** 0.5)
    sig *= smoothstep(t / 0.02)
    return sig / len(freqs)


def make_sfx():
    buf = np.zeros((N, 2), dtype=np.float64)
    for i, ch in enumerate(CHAPTERS_TL):
        if i == 0:
            add(buf, bloom((261.63, 392.0, 523.25, 783.99), 2.4), 0.25, gain=0.10)
        else:
            add(buf, whoosh(1.0, 200, 2600, i), ch["start"] - 0.35, gain=0.055, pan=-0.2 if i % 2 else 0.2)
            add(buf, tick(880 + i * 40, 0.16, i), ch["start"] + 0.02, gain=0.035)
        # accent at each narration segment start
        for s in ch["segs"]:
            if s["start"] > 0.8:
                add(buf, tick(1180, 0.09, int(s["start"])), s["start"] - 0.06, gain=0.016, pan=0.25)
    # final bloom
    add(buf, bloom((523.25, 659.25, 783.99, 1046.5, 1318.5), 3.0), TOTAL - 5.0, gain=0.09)
    return buf


def make_narration():
    buf = np.zeros((N, 2), dtype=np.float64)
    speech_env = np.zeros(N)
    import json
    timing = json.loads((AUDIO / "timing.json").read_text(encoding="utf-8"))
    for ch in CHAPTERS_TL:
        for s in ch["segs"]:
            p = AUDIO / s["wav"]
            with wave.open(str(p), "rb") as w:
                assert w.getframerate() == SR and w.getnchannels() == 1
                a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768.0
            t0 = ch["start"] + s["start"]
            # gentle 15 ms fades
            f = int(0.015 * SR)
            a[:f] *= np.linspace(0, 1, f)
            a[-f:] *= np.linspace(1, 0, f)
            add(buf, a, t0, gain=0.86)
            i0 = int(t0 * SR)
            n = min(len(a), N - i0)
            env = np.abs(a[:n])
            speech_env[i0:i0 + n] = np.maximum(speech_env[i0:i0 + n], env)
    return buf, speech_env


def main():
    print("synthesizing music...", flush=True)
    music = make_music()
    print("synthesizing sfx...", flush=True)
    sfx = make_sfx()
    print("loading narration...", flush=True)
    narr, env = make_narration()

    # envelope follower (fast moving average via cumsum)
    def moving_avg(x, win):
        c = np.cumsum(np.concatenate(([0.0], x)))
        out = np.empty_like(x)
        h = win // 2
        idx = np.arange(len(x))
        lo = np.clip(idx - h, 0, len(x))
        hi = np.clip(idx + h, 0, len(x))
        out[:] = (c[hi] - c[lo]) / np.maximum(1, hi - lo)
        return out

    env_s = moving_avg(env, int(0.14 * SR))
    env_s = np.clip(env_s / (np.percentile(env_s, 95) + 1e-9), 0, 1)
    duck = 1.0 - 0.62 * env_s  # -8.4 dB while speaking
    duck = moving_avg(duck, int(0.25 * SR))

    # normalise music bed to about -27 dBFS RMS
    m_rms = np.sqrt(np.mean(music ** 2)) + 1e-12
    music *= db(-27.0) / m_rms
    music *= duck[:, None]
    sfx_rms = np.sqrt(np.mean(sfx ** 2)) + 1e-12
    sfx *= db(-30.0) / sfx_rms * duck[:, None]

    # global fades
    t = np.arange(N) / SR
    fade = smoothstep(t / 1.6) * smoothstep((DUR - t) / 2.2)
    mix = (narr + music + sfx) * fade[:, None]

    # soft limiter
    peak = np.abs(mix).max()
    if peak > 0.94:
        mix *= 0.94 / peak
    # gentle tanh warmth
    mix = np.tanh(mix * 1.08) / 1.08
    # final peak guard
    mix *= 0.95 / max(1e-9, np.abs(mix).max())

    out = AUDIO / "mix.wav"
    pcm = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(out), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    rms = np.sqrt(np.mean(mix ** 2))
    print(f"mix.wav written: {DUR:.2f}s, peak={np.abs(mix).max():.3f}, rms={20*math.log10(rms):.1f} dBFS, bytes={out.stat().st_size}")


if __name__ == "__main__":
    main()
