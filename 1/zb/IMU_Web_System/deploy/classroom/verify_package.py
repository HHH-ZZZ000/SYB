"""Verify the extracted package with disposable credentials and synthetic HTTP traffic."""
import base64
import concurrent.futures
import http.client
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

PREFIX = "/groups/huchuning"
ORIGIN = "http://127.0.0.1:8000"
DEVICE = "ESP32_S3_EYE"


def verify(package):
    if os.access(package, os.W_OK):
        raise RuntimeError("Extract the package into a directory without write permission first.")
    group = Path("/sys/fs/cgroup" + Path("/proc/self/cgroup").read_text().split("::", 1)[1].strip())
    token = secrets.token_urlsafe(32)
    password = secrets.token_urlsafe(18)
    basic = "Basic " + base64.b64encode(("integration:" + password).encode()).decode()
    bearer = "Bearer " + token
    durations = []

    def call(path, expected, auth=None, payload=None):
        connection = http.client.HTTPConnection("127.0.0.1", 8000, timeout=4)
        headers = {"Authorization": auth} if auth else {}
        if payload is not None:
            headers.update({"Content-Type": "application/json", "Origin": ORIGIN})
        started = time.monotonic()
        try:
            connection.request("GET" if payload is None else "POST", PREFIX + path,
                               body=json.dumps(payload) if payload is not None else None, headers=headers)
            response = connection.getresponse()
            data = response.read()
            durations.append(time.monotonic() - started)
            if response.status != expected:
                raise RuntimeError(f"{path}: HTTP {response.status}, expected {expected}")
            return data
        finally:
            connection.close()

    def read_and_poll():
        for _ in range(20):
            call("/api/device/command?device=" + DEVICE, 200, bearer)
            call("/api/status", 200, basic)
            call("/api/history?live=1&limit=100", 200, basic)
            time.sleep(1)

    with tempfile.TemporaryDirectory(prefix="syb-live-data-") as data:
        env = os.environ | dict(IMU_WEB_USER="integration", IMU_WEB_PASSWORD=password,
                                IMU_DEVICE_TOKEN=token, IMU_DATA_DIR=data, IMU_PUBLIC_ORIGIN=ORIGIN,
                                IMU_DEPLOY_LOCAL_TEST="1")
        with subprocess.Popen([sys.executable, "-B", "launch.py"], cwd=package, env=env) as process:
            try:
                for attempt in range(40):
                    try:
                        call("/", 401)
                        break
                    except ConnectionRefusedError:
                        if attempt == 39 or process.poll() is not None:
                            raise
                        time.sleep(.2)
                assert (PREFIX + "/static/app.js").encode() in call("/", 200, basic)
                call("/static/app.js", 200, basic)
                call("/api/upload", 401, payload={})
                call("/api/upload", 401, basic, {})
                call("/api/status", 401, bearer)
                assert b"model_unavailable" in call("/api/vision/infer", 503, basic, {})
                assert b"preview_unavailable" in call("/api/camera/preview", 503, basic, {"enabled": True})
                started = time.monotonic()
                cpu_before = (group / "cpu.stat").read_text()
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    reader = pool.submit(read_and_poll)
                    for seq in range(1, 201):
                        time.sleep(max(0, started + (seq - 1) * .1 - time.monotonic()))
                        stamp = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S")
                        call("/api/upload", 201, bearer, dict(device=DEVICE, sensor="QMA6100P",
                             acc_x=.13, acc_y=-.12, acc_z=.98, timestamp=stamp,
                             observation_id=f"0123456789abcdef-{seq:08x}", delivery_mode="live"))
                    reader.result()
                rows = json.loads(call("/api/records?page_size=1", 200, basic))
                assert rows["total"] == 200 and rows["samples"][0]["delivery_mode"] == "live"
                assert json.loads(call("/api/latest", 200, basic))["status"] == "online"
                elapsed = time.monotonic() - started
                cpu_after = (group / "cpu.stat").read_text()
                usage = lambda stat: int(stat.split("usage_usec ", 1)[1].split()[0])
                cgroup_value = lambda name: (group / name).read_text().strip()
                print(json.dumps(dict(requests=len(durations), live_rows=rows["total"],
                    elapsed_seconds=round(elapsed, 2), p95_ms=round(sorted(durations)[int(len(durations)*.95)]*1000, 2),
                    peak_memory_bytes=int(cgroup_value("memory.peak")), cpu_limit=cgroup_value("cpu.max"),
                    memory_limit=cgroup_value("memory.max"),
                    cpu_average_cores=round((usage(cpu_after) - usage(cpu_before)) / (elapsed * 1e6), 3),
                    data_bytes=sum(p.stat().st_size for p in Path(data).rglob("*") if p.is_file()),
                    network_interfaces=[line.split(":")[0].strip()
                        for line in Path("/proc/net/dev").read_text().splitlines()[2:]])))
            finally:
                process.terminate()
                process.wait(timeout=10)


if __name__ == "__main__":
    verify(Path(sys.argv[1]).resolve())
