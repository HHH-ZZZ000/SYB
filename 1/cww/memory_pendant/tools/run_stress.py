#!/usr/bin/env python3
"""Run N consecutive real memory flows and summarize pass/fail evidence.

Each flow is triggered with the firmware's serial test key ('t', source=test),
so every stage (capture, 10 s record, inference, SD save) runs on real hardware.
"""

import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import sys
import time

import serial
from esptool.reset import HardReset

ALLOWED_ROOT = Path(r"D:\SYB\1\cww").resolve()
HOST_RX_BUFFER_SIZE = 1024 * 1024
HOST_READ_SIZE = 16384

BOOT_RE = re.compile(r"\[BOOT\] p6_ready=1")
FLOW_END_RE = re.compile(r"\[STATE\] from=FEEDBACK to=IDLE")
CAPTURE_RE = re.compile(r"\[CAMERA\] capture=(\S+) session=(\d+) capture_id=(\d+).*elapsed_us=(\d+)")
REC_RE = re.compile(r"\[REC\] result=(\S+) session=(\d+) samples=(\d+) bytes=(\d+) wall_us=(\d+) .*read_errors=(\d+)")
INFER_RE = re.compile(r"\[INFER\] result=(\S+) label=(\S+) confidence=([0-9.]+).*elapsed_us=(\d+)")
SAVE_RE = re.compile(r"\[SAVE\] result=(\S+) session=(\d+) index=(\d+).*elapsed_us=(\d+)")
PERF_RE = re.compile(r"\[PERF\] stage=(\S+) session=(\d+) elapsed_us=(\d+) result=(\S+)")
MEM_RE = re.compile(
    r"\[MEM\] stage=IDLE session=0 internal_free=(\d+) internal_largest=(\d+) internal_min_free=(\d+) "
    r"psram_free=(\d+) psram_largest=(\d+) psram_min_free=(\d+)"
)
ERROR_RE = re.compile(r"\[ERROR\]|Guru Meditation|panic'ed|task_wdt")


def timestamp():
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def checked_path(path, description):
    resolved = path.resolve()
    if resolved == ALLOWED_ROOT or ALLOWED_ROOT not in resolved.parents:
        raise ValueError(f"{description} must stay inside {ALLOWED_ROOT}: {resolved}")
    return resolved


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", required=True)
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--flows", type=int, default=10)
    parser.add_argument("--flow-timeout", type=float, default=45.0)
    parser.add_argument("--boot-timeout", type=float, default=25.0)
    parser.add_argument("--gap-seconds", type=float, default=2.0)
    return parser.parse_args()


class LineReader:
    def __init__(self, port, log):
        self.port = port
        self.log = log
        self.pending = bytearray()

    def read_lines(self, deadline):
        while time.monotonic() < deadline:
            raw = self.port.read(HOST_READ_SIZE)
            if not raw:
                continue
            self.pending.extend(raw)
            while True:
                newline = self.pending.find(b"\n")
                if newline < 0:
                    break
                line = bytes(self.pending[:newline]).decode("utf-8", errors="replace").rstrip("\r")
                del self.pending[: newline + 1]
                self.log.write(f"{timestamp()} {line}\n")
                yield line
            self.log.flush()


def main():
    args = parse_args()
    log_path = checked_path(args.log, "log")
    summary_path = checked_path(args.summary, "summary")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)

    flows = []
    head_memory = None
    with log_path.open("w", encoding="utf-8", newline="\n") as log:
        log.write(f"# stress_start={timestamp()} port={args.port} flows={args.flows}\n")
        log.flush()
        port = serial.Serial(args.port, args.baud, timeout=0.05, write_timeout=1)
        try:
            port.setDTR(False)
            port.setRTS(False)
            port.setDTR(False)
            try:
                port.set_buffer_size(rx_size=HOST_RX_BUFFER_SIZE)
            except (AttributeError, NotImplementedError):
                pass
            port.reset_input_buffer()
            HardReset(port, uses_usb=True).reset()
            port.setDTR(False)
            port.setRTS(False)
            port.setDTR(False)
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
            port.setDTR(False)
            port.setRTS(False)
            port.setDTR(False)
            try:
                port.set_buffer_size(rx_size=HOST_RX_BUFFER_SIZE)
            except (AttributeError, NotImplementedError):
                pass

            reader = LineReader(port, log)
            boot_deadline = time.monotonic() + args.boot_timeout
            booted = False
            for line in reader.read_lines(boot_deadline):
                match = MEM_RE.search(line)
                if match and head_memory is None:
                    head_memory = [int(v) for v in match.groups()]
                if BOOT_RE.search(line):
                    booted = True
                    break
            if not booted:
                raise SystemExit("device did not reach p6_ready=1")

            for index in range(1, args.flows + 1):
                flow = {
                    "flow": index,
                    "started": timestamp(),
                    "capture": None,
                    "record": None,
                    "infer": None,
                    "save": None,
                    "stages": {},
                    "errors": [],
                    "completed": False,
                    "result": "FAIL",
                }
                log.write(f"# flow_begin index={index}\n")
                log.flush()
                port.write(b"t")
                port.flush()
                log.write(f"# flow_trigger_sent index={index}\n")
                log.flush()
                deadline = time.monotonic() + args.flow_timeout
                tail_memory = None
                for line in reader.read_lines(deadline):
                    if CAPTURE_RE.search(line):
                        m = CAPTURE_RE.search(line)
                        flow["capture"] = {
                            "result": m.group(1),
                            "session": int(m.group(2)),
                            "capture_id": int(m.group(3)),
                            "elapsed_us": int(m.group(4)),
                        }
                    if REC_RE.search(line):
                        m = REC_RE.search(line)
                        flow["record"] = {
                            "result": m.group(1),
                            "session": int(m.group(2)),
                            "samples": int(m.group(3)),
                            "bytes": int(m.group(4)),
                            "wall_us": int(m.group(5)),
                            "read_errors": int(m.group(6)),
                        }
                    if INFER_RE.search(line):
                        m = INFER_RE.search(line)
                        flow["infer"] = {
                            "result": m.group(1),
                            "label": m.group(2),
                            "confidence": float(m.group(3)),
                            "elapsed_us": int(m.group(4)),
                        }
                    if SAVE_RE.search(line):
                        m = SAVE_RE.search(line)
                        flow["save"] = {
                            "result": m.group(1),
                            "session": int(m.group(2)),
                            "record_index": int(m.group(3)),
                            "elapsed_us": int(m.group(4)),
                        }
                    if PERF_RE.search(line):
                        m = PERF_RE.search(line)
                        flow["stages"][m.group(1)] = {
                            "elapsed_us": int(m.group(3)),
                            "result": m.group(4),
                        }
                    if ERROR_RE.search(line):
                        flow["errors"].append(line.strip()[:160])
                    match = MEM_RE.search(line)
                    if match:
                        tail_memory = [int(v) for v in match.groups()]
                    if FLOW_END_RE.search(line):
                        flow["completed"] = True
                        break
                flow["finished"] = timestamp()
                flow["tail_memory"] = tail_memory
                ok = (
                    flow["completed"]
                    and flow["capture"] is not None
                    and flow["capture"]["result"] == "ESP_OK"
                    and flow["record"] is not None
                    and flow["record"]["result"] == "ESP_OK"
                    and flow["record"]["samples"] == 160000
                    and flow["record"]["read_errors"] == 0
                    and flow["infer"] is not None
                    and flow["infer"]["result"] == "ESP_OK"
                    and flow["save"] is not None
                    and flow["save"]["result"] == "ESP_OK"
                    and not flow["errors"]
                )
                flow["result"] = "PASS" if ok else "FAIL"
                flows.append(flow)
                log.write(f"# flow_end index={index} result={flow['result']} completed={flow['completed']}\n")
                log.flush()
                print(f"flow {index}/{args.flows}: {flow['result']} "
                      f"label={flow['infer']['label'] if flow['infer'] else '-'} "
                      f"conf={flow['infer']['confidence'] if flow['infer'] else '-'} "
                      f"record_index={flow['save']['record_index'] if flow['save'] else '-'}",
                      flush=True)
                time.sleep(args.gap_seconds)
            log.write(f"# stress_end={timestamp()}\n")
            log.flush()
        finally:
            if port is not None:
                port.close()

    passed = sum(1 for f in flows if f["result"] == "PASS")
    summary = {
        "result": "PASS" if passed == len(flows) and len(flows) == args.flows else "FAIL",
        "trigger": "serial test key 't' (source=test); all stages executed on real hardware",
        "flows_requested": args.flows,
        "flows_completed": sum(1 for f in flows if f["completed"]),
        "flows_passed": passed,
        "flows_failed": len(flows) - passed,
        "head_memory_idle": head_memory,
        "tail_memory_idle": flows[-1]["tail_memory"] if flows else None,
        "log": str(log_path),
        "flows": flows,
    }
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "flows"}, indent=2))
    return 0 if summary["result"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
