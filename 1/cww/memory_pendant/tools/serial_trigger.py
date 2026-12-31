#!/usr/bin/env python3
"""Capture a Memory Pendant serial session and inject test-trigger keys.

The firmware treats a single 't' on the USB serial console as the GPIO0 button
event (source=serial_test). This harness only sends that key; every stage is
executed by the real firmware on the real board.
"""

import argparse
from datetime import datetime
from pathlib import Path
import re
import sys
import time

import serial
from esptool.reset import HardReset

ALLOWED_ROOT = Path(r"D:\SYB\1\cww").resolve()
HOST_RX_BUFFER_SIZE = 1024 * 1024
HOST_READ_SIZE = 16384


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", required=True)
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=120.0)
    parser.add_argument("--reset", action="store_true")
    parser.add_argument("--reopen-after-reset", action="store_true")
    parser.add_argument("--trigger-pattern", default="p3_ready=true|p4_ready=true|p5_ready=true|p6_ready=true|mp_ready=true")
    parser.add_argument("--keys", default="t")
    parser.add_argument("--delay-ms", type=int, default=300)
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--repeat-interval-ms", type=int, default=0)
    parser.add_argument("--stop-pattern")
    parser.add_argument("--settle-ms", type=int, default=500)
    parser.add_argument("--quiet", action="store_true")
    return parser.parse_args()


def timestamp():
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def set_idle_lines(port):
    port.setDTR(False)
    port.setRTS(False)
    port.setDTR(False)


def configure_host_port(port):
    set_idle_lines(port)
    try:
        port.set_buffer_size(rx_size=HOST_RX_BUFFER_SIZE)
    except (AttributeError, NotImplementedError):
        pass


def main():
    args = parse_args()
    output = args.output.resolve()
    if output == ALLOWED_ROOT or ALLOWED_ROOT not in output.parents:
        raise ValueError(f"Output must stay inside {ALLOWED_ROOT}: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    trigger_re = re.compile(args.trigger_pattern)
    stop_re = re.compile(args.stop_pattern) if args.stop_pattern else None
    keys = args.keys.encode("ascii")

    deadline = time.monotonic() + args.seconds
    triggers_left = args.repeat
    armed = False
    next_trigger = None
    stop_deadline = None
    found_stop = False

    with output.open("w", encoding="utf-8", newline="\n") as log:
        log.write(f"# capture_start={timestamp()} port={args.port} baud={args.baud}\n")
        log.flush()
        port = serial.Serial(args.port, args.baud, timeout=0.05, write_timeout=1)
        configure_host_port(port)
        try:
            port.reset_input_buffer()
            if args.reset:
                HardReset(port, uses_usb=True).reset()
                set_idle_lines(port)
                if args.reopen_after_reset:
                    port.close()
                    port = None
                    reopen_deadline = time.monotonic() + 10.0
                    while time.monotonic() < reopen_deadline:
                        try:
                            port = serial.Serial(args.port, args.baud, timeout=0.05, write_timeout=1)
                            break
                        except (OSError, serial.SerialException):
                            time.sleep(0.1)
                    if port is None:
                        raise serial.SerialException("port did not reopen after reset")
                    configure_host_port(port)
                    line = f"{timestamp()} # serial_reopened_after_reset=true"
                    log.write(line + "\n")
                    log.flush()
                    print(line, flush=True)
            pending = bytearray()
            while time.monotonic() < deadline:
                now = time.monotonic()
                if next_trigger is not None and now >= next_trigger:
                    port.write(keys)
                    port.flush()
                    log.write(f"{timestamp()} # host_sent_trigger key={args.keys}\n")
                    log.flush()
                    print(f"# host_sent_trigger key={args.keys}", flush=True)
                    triggers_left -= 1
                    next_trigger = None
                    if triggers_left > 0:
                        next_trigger = now + args.repeat_interval_ms / 1000.0
                        if next_trigger <= now:
                            next_trigger = now + 0.05
                raw = port.read(HOST_READ_SIZE)
                if raw:
                    pending.extend(raw)
                    while True:
                        newline = pending.find(b"\n")
                        if newline < 0:
                            break
                        raw_line = bytes(pending[:newline])
                        del pending[: newline + 1]
                        text = raw_line.decode("utf-8", errors="replace").rstrip("\r")
                        line = f"{timestamp()} {text}"
                        log.write(line + "\n")
                        if not args.quiet:
                            sys.stdout.write(line + "\n")
                            sys.stdout.flush()
                        if not armed and trigger_re.search(text):
                            armed = True
                            next_trigger = time.monotonic() + args.delay_ms / 1000.0
                        if stop_re is not None and armed and stop_deadline is None and stop_re.search(text):
                            found_stop = True
                            stop_deadline = time.monotonic() + args.settle_ms / 1000.0
                    log.flush()
                if stop_deadline is not None and time.monotonic() >= stop_deadline:
                    break
            if pending:
                text = pending.decode("utf-8", errors="replace").rstrip("\r")
                log.write(f"{timestamp()} {text} # host_final_fragment=true\n")
                log.flush()
            log.write(f"# capture_end={timestamp()} found_stop={str(found_stop).lower()} triggers_sent={args.repeat - triggers_left}\n")
        finally:
            if port is not None:
                port.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
