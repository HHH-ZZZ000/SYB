#!/usr/bin/env python3
"""Capture timestamped serial logs, optionally resetting an Espressif target."""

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
    parser.add_argument("--seconds", type=float, default=30.0)
    parser.add_argument("--reset", action="store_true")
    parser.add_argument("--usb-jtag", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--reopen-after-reset", action="store_true")
    parser.add_argument("--reopen-timeout", type=float, default=10.0)
    parser.add_argument("--stop-pattern")
    parser.add_argument("--require-stop", action="store_true")
    parser.add_argument("--settle-ms", type=int, default=500)
    parser.add_argument("--quiet", action="store_true", help="Log serial data without echoing every line")
    return parser.parse_args()


def timestamp():
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def set_idle_lines(port):
    # Windows opens this native USB port with DTR/RTS asserted. Release both
    # IO0 and EN; the final DTR write also flushes RTS through usbser.sys.
    port.setDTR(False)
    port.setRTS(False)
    port.setDTR(False)


def configure_host_port(port):
    set_idle_lines(port)
    try:
        # Avoid usbser.sys overruns during the 400-chunk RGB565 export.
        port.set_buffer_size(rx_size=HOST_RX_BUFFER_SIZE)
    except (AttributeError, NotImplementedError):
        # Non-Windows pyserial backends do not expose a driver buffer setter.
        pass


def main():
    args = parse_args()
    output = args.output.resolve()
    if output == ALLOWED_ROOT or ALLOWED_ROOT not in output.parents:
        raise ValueError(f"Output must stay inside {ALLOWED_ROOT}: {output}")
    if args.seconds <= 0:
        raise ValueError("--seconds must be positive")
    output.parent.mkdir(parents=True, exist_ok=True)
    stop_re = re.compile(args.stop_pattern) if args.stop_pattern else None

    if args.reopen_timeout <= 0:
        raise ValueError("--reopen-timeout must be positive")

    found_stop = False
    deadline = time.monotonic() + args.seconds
    settle_deadline = None
    port = None
    with output.open("w", encoding="utf-8", newline="\n") as log:
        log.write(f"# capture_start={timestamp()} port={args.port} baud={args.baud}\n")
        log.flush()
        try:
            port = serial.Serial(args.port, args.baud, timeout=0.1, write_timeout=1)
            configure_host_port(port)
            port.reset_input_buffer()
            if args.reset:
                HardReset(port, uses_usb=args.usb_jtag).reset()
                set_idle_lines(port)
                if args.reopen_after_reset:
                    port.close()
                    port = None
                    reopen_deadline = time.monotonic() + args.reopen_timeout
                    while time.monotonic() < reopen_deadline:
                        try:
                            port = serial.Serial(
                                args.port, args.baud, timeout=0.1, write_timeout=1
                            )
                            break
                        except (OSError, serial.SerialException):
                            time.sleep(0.1)
                    if port is None:
                        raise serial.SerialException(
                            f"Port {args.port} did not reopen within {args.reopen_timeout}s"
                        )
                    configure_host_port(port)
                    line = f"{timestamp()} # serial_reopened_after_reset=true"
                    log.write(line + "\n")
                    log.flush()
                    print(line, flush=True)
            pending = bytearray()
            while time.monotonic() < deadline:
                # pyserial readline() may issue one read syscall per byte. Read
                # available blocks instead so the Windows driver cannot outrun us.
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
                        if stop_re is not None and settle_deadline is None and stop_re.search(text):
                            found_stop = True
                            settle_deadline = time.monotonic() + args.settle_ms / 1000.0
                    log.flush()
                if settle_deadline is not None and time.monotonic() >= settle_deadline:
                    break
            if pending:
                text = pending.decode("utf-8", errors="replace").rstrip("\r")
                log.write(f"{timestamp()} {text} # host_final_fragment=true\n")
                log.flush()
            log.write(f"# capture_end={timestamp()} found_stop={str(found_stop).lower()}\n")
        finally:
            if port is not None:
                port.close()
    if args.require_stop and not found_stop:
        print(f"Required stop pattern not seen: {args.stop_pattern}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
