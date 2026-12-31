#!/usr/bin/env python3
"""Decode and verify a real Memory Pendant RGB565 Base64 serial capture."""

import argparse
import base64
import binascii
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import zlib

ALLOWED_ROOT = Path(r"D:\SYB\1\cww").resolve()
WIDTH = 240
HEIGHT = 240
BYTE_COUNT = WIDTH * HEIGHT * 2
CHUNK_INPUT_BYTES = 288
CHUNK_COUNT = BYTE_COUNT // CHUNK_INPUT_BYTES

BEGIN_RE = re.compile(
    r"\[FRAME_BEGIN\] session=(\d+) capture=(\d+) width=(\d+) height=(\d+) "
    r"format=RGB565 byte_order=rgb565be bytes=(\d+) chunks=(\d+) sha256=([0-9a-f]{64})"
)
CHUNK_RE = re.compile(r"\[FRAME_CHUNK\] capture=(\d+) index=(\d+) data=([A-Za-z0-9+/=]+)")
END_RE = re.compile(
    r"\[FRAME_END\] capture=(\d+) chunks=(\d+) bytes=(\d+) sha256=([0-9a-f]{64})"
)


def checked_path(path, description):
    resolved = path.resolve()
    if resolved == ALLOWED_ROOT or ALLOWED_ROOT not in resolved.parents:
        raise ValueError(f"{description} must stay inside {ALLOWED_ROOT}: {resolved}")
    return resolved


def parse_log(path):
    captures = {}
    capture_order = []
    with path.open("r", encoding="utf-8", errors="replace") as source:
        for line_number, line in enumerate(source, 1):
            match = BEGIN_RE.search(line)
            if match:
                session, capture, width, height, size, chunks = map(int, match.groups()[:6])
                sha256 = match.group(7)
                if capture in captures:
                    raise ValueError(f"Duplicate FRAME_BEGIN capture={capture} at line {line_number}")
                captures[capture] = {
                    "session": session,
                    "width": width,
                    "height": height,
                    "bytes": size,
                    "chunks": chunks,
                    "sha256": sha256,
                    "data": {},
                    "end": None,
                }
                capture_order.append(capture)
                continue
            match = CHUNK_RE.search(line)
            if match:
                capture, index = int(match.group(1)), int(match.group(2))
                if capture not in captures:
                    raise ValueError(f"Chunk before FRAME_BEGIN at line {line_number}")
                if index in captures[capture]["data"]:
                    raise ValueError(f"Duplicate chunk capture={capture} index={index}")
                captures[capture]["data"][index] = match.group(3)
                continue
            match = END_RE.search(line)
            if match:
                capture, chunks, size = int(match.group(1)), int(match.group(2)), int(match.group(3))
                if capture not in captures:
                    raise ValueError(f"FRAME_END before FRAME_BEGIN at line {line_number}")
                if captures[capture]["end"] is not None:
                    raise ValueError(f"Duplicate FRAME_END capture={capture}")
                captures[capture]["end"] = {
                    "chunks": chunks,
                    "bytes": size,
                    "sha256": match.group(4),
                }
    return captures, capture_order


def decode_capture(record):
    if record["width"] != WIDTH or record["height"] != HEIGHT:
        raise ValueError(f"Unexpected dimensions {record['width']}x{record['height']}")
    if record["bytes"] != BYTE_COUNT or record["chunks"] != CHUNK_COUNT:
        raise ValueError(f"Unexpected bytes/chunks {record['bytes']}/{record['chunks']}")
    if record["end"] is None:
        raise ValueError("Missing FRAME_END")
    if record["end"] != {"chunks": CHUNK_COUNT, "bytes": BYTE_COUNT, "sha256": record["sha256"]}:
        raise ValueError(f"FRAME_END metadata mismatch: {record['end']}")
    if set(record["data"]) != set(range(CHUNK_COUNT)):
        missing = sorted(set(range(CHUNK_COUNT)) - set(record["data"]))
        raise ValueError(f"Missing or extra chunks; first missing indices: {missing[:10]}")

    decoded = bytearray()
    for index in range(CHUNK_COUNT):
        try:
            block = base64.b64decode(record["data"][index], validate=True)
        except binascii.Error as error:
            raise ValueError(f"Invalid Base64 at chunk {index}: {error}") from error
        if len(block) != CHUNK_INPUT_BYTES:
            raise ValueError(f"Chunk {index} decoded to {len(block)}, expected {CHUNK_INPUT_BYTES}")
        decoded.extend(block)
    if len(decoded) != BYTE_COUNT:
        raise ValueError(f"Decoded {len(decoded)} bytes, expected {BYTE_COUNT}")
    actual_sha256 = hashlib.sha256(decoded).hexdigest()
    if actual_sha256 != record["sha256"]:
        raise ValueError(f"SHA-256 mismatch: expected {record['sha256']}, actual {actual_sha256}")
    return bytes(decoded), actual_sha256


def png_chunk(kind, payload):
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)


def rgb565be_to_png_bytes(data):
    rows = bytearray()
    for y in range(HEIGHT):
        rows.append(0)  # PNG filter: None
        row_start = y * WIDTH * 2
        for x in range(WIDTH):
            offset = row_start + x * 2
            pixel = (data[offset] << 8) | data[offset + 1]
            red = (pixel >> 11) & 0x1F
            green = (pixel >> 5) & 0x3F
            blue = pixel & 0x1F
            rows.extend(((red << 3) | (red >> 2), (green << 2) | (green >> 4),
                         (blue << 3) | (blue >> 2)))
    signature = b"\x89PNG\r\n\x1a\n"
    header = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
    return signature + png_chunk(b"IHDR", header) + png_chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + png_chunk(b"IEND", b"")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True, help="Timestamped serial log")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--capture", type=int, help="Capture ID; defaults to the last complete capture")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    source = checked_path(args.input, "Input")
    output_dir = checked_path(args.output_dir, "Output directory")
    captures, capture_order = parse_log(source)
    if args.capture is not None:
        if args.capture not in captures:
            raise ValueError(f"Capture {args.capture} not found; available: {capture_order}")
        capture_id = args.capture
    else:
        complete = [capture for capture in capture_order if captures[capture]["end"] is not None]
        if not complete:
            raise ValueError("No complete capture found")
        capture_id = complete[-1]
    record = captures[capture_id]
    raw, actual_sha256 = decode_capture(record)
    png = rgb565be_to_png_bytes(raw)

    output_dir.mkdir(parents=True, exist_ok=True)
    raw_path = output_dir / f"capture_{capture_id:06d}.rgb565"
    png_path = output_dir / f"capture_{capture_id:06d}.png"
    result_path = output_dir / f"capture_{capture_id:06d}-result.json"
    for path in (raw_path, png_path, result_path):
        if path.exists() and not args.overwrite:
            raise FileExistsError(f"Refusing to overwrite evidence without --overwrite: {path}")
    raw_path.write_bytes(raw)
    png_path.write_bytes(png)
    result = {
        "result": "PASS",
        "source_serial_log": str(source),
        "session": record["session"],
        "capture_id": capture_id,
        "width": WIDTH,
        "height": HEIGHT,
        "format": "RGB565",
        "source_byte_order": "rgb565be",
        "rgb565_bytes": len(raw),
        "base64_chunks": CHUNK_COUNT,
        "sha256_expected": record["sha256"],
        "sha256_actual": actual_sha256,
        "raw_file": str(raw_path),
        "png_file": str(png_path),
        "png_bytes": len(png),
        "png_sha256": hashlib.sha256(png).hexdigest(),
        "hardware_origin": "decoded from ESP32-S3-EYE serial FRAME_CHUNK records; no synthetic pixels",
    }
    result_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"DECODE_RESULT=PASS capture={capture_id} session={record['session']} "
        f"size={WIDTH}x{HEIGHT} bytes={len(raw)} chunks={CHUNK_COUNT} sha256={actual_sha256}"
    )
    print(f"RAW={raw_path}")
    print(f"PNG={png_path}")
    print(f"RESULT={result_path}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        print(f"DECODE_RESULT=FAIL error={error}", file=sys.stderr)
        raise SystemExit(1)
