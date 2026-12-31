#!/usr/bin/env python3
"""Decode real Memory Pendant PCM export records into a WAV file and audit JSON."""

import argparse
import base64
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import wave

ALLOWED_ROOT = Path(r"D:\SYB\1\cww").resolve()
BEGIN_RE = re.compile(
    r"\[REC_BEGIN\] session=(\d+) bytes=(\d+) samples=(\d+) rate=(\d+) channels=(\d+) bits=(\d+) "
    r"chunks=(\d+) rms=(\d+) peak=(\d+) nonzero=(\d+) wall_us=(\d+) sha256=([0-9a-f]{64})"
)
CHUNK_RE = re.compile(r"\[REC_CHUNK\] session=(\d+) index=(\d+) data=([A-Za-z0-9+/=]+)")
END_RE = re.compile(r"\[REC_END\] session=(\d+) chunks=(\d+) bytes=(\d+) sha256=([0-9a-f]{64})")


def checked_path(path, description):
    resolved = path.resolve()
    if resolved == ALLOWED_ROOT or ALLOWED_ROOT not in resolved.parents:
        raise ValueError(f"{description} must stay inside {ALLOWED_ROOT}: {resolved}")
    return resolved


def parse_records(log_path):
    records = {}
    with log_path.open("r", encoding="utf-8", errors="replace") as handle:
        for raw in handle:
            line = raw.strip()
            if "[REC_BEGIN]" in line:
                match = BEGIN_RE.search(line)
                if match:
                    session = int(match.group(1))
                    records[session] = {
                        "begin": match,
                        "chunks": {},
                        "end": None,
                    }
            elif "[REC_CHUNK]" in line:
                match = CHUNK_RE.search(line)
                if match:
                    session = int(match.group(1))
                    if session in records:
                        records[session]["chunks"][int(match.group(2))] = match.group(3)
            elif "[REC_END]" in line:
                match = END_RE.search(line)
                if match:
                    session = int(match.group(1))
                    if session in records:
                        records[session]["end"] = match
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--wav", type=Path, required=True)
    parser.add_argument("--json", type=Path, required=True)
    args = parser.parse_args()

    log_path = checked_path(args.log, "log")
    wav_path = checked_path(args.wav, "wav")
    json_path = checked_path(args.json, "json")

    records = parse_records(log_path)
    sessions = sorted(records)
    if not sessions:
        raise SystemExit("no [REC_BEGIN] record found")
    session = sessions[-1]
    record = records[session]
    begin = record["begin"]
    end = record["end"]
    expected_bytes = int(begin.group(2))
    samples = int(begin.group(3))
    rate = int(begin.group(4))
    channels = int(begin.group(5))
    bits = int(begin.group(6))
    chunk_count = int(begin.group(7))
    sha_expected = begin.group(12)

    chunks = record["chunks"]
    missing = [i for i in range(chunk_count) if i not in chunks]
    if missing:
        raise SystemExit(f"missing chunks: {missing[:5]} (total {len(missing)})")
    raw = bytearray()
    for i in range(chunk_count):
        raw.extend(base64.b64decode(chunks[i]))
    if len(raw) != expected_bytes:
        raise SystemExit(f"byte count mismatch: got {len(raw)} expected {expected_bytes}")
    sha_actual = hashlib.sha256(raw).hexdigest()
    if sha_actual != sha_expected:
        raise SystemExit(f"sha256 mismatch: {sha_actual} != {sha_expected}")
    if end is not None:
        if int(end.group(2)) != chunk_count or int(end.group(3)) != expected_bytes:
            raise SystemExit("REC_END does not match REC_BEGIN")
        if end.group(4) != sha_expected:
            raise SystemExit("REC_END sha256 does not match")

    wav_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(wav_path), "wb") as wav:
        wav.setnchannels(channels)
        wav.setsampwidth(bits // 8)
        wav.setframerate(rate)
        wav.writeframes(bytes(raw))

    pcm = struct.unpack(f"<{samples}h", raw[: samples * 2])
    rms_calc = int(math.sqrt(sum(v * v for v in pcm) / len(pcm)))
    peak_calc = max(abs(v) for v in pcm)
    nonzero = sum(1 for v in pcm if v != 0)
    duration_s = samples / rate
    report = {
        "result": "PASS",
        "source_serial_log": str(log_path),
        "session": session,
        "sample_rate": rate,
        "channels": channels,
        "bits": bits,
        "samples": samples,
        "pcm_bytes": expected_bytes,
        "duration_s": duration_s,
        "wall_us_reported": int(begin.group(11)),
        "chunks": chunk_count,
        "sha256_expected": sha_expected,
        "sha256_actual": sha_actual,
        "rms_reported": int(begin.group(8)),
        "rms_calculated": rms_calc,
        "peak_reported": int(begin.group(9)),
        "peak_calculated": peak_calc,
        "nonzero_reported": int(begin.group(10)),
        "nonzero_calculated": nonzero,
        "wav_file": str(wav_path),
        "wav_bytes": wav_path.stat().st_size,
        "wav_sha256": hashlib.sha256(wav_path.read_bytes()).hexdigest(),
        "hardware_origin": "real I2S microphone PCM exported by firmware over USB serial; no synthetic samples",
    }
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
