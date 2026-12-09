"""Read one actual ESP-IDF ACC line from stdin; serve ONLY an isolated loopback database."""
import math
import re
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
from app import DEFAULT_DEVICE, create_app
from database import get_db
from observations import append_event, event


def main():
    line = sys.stdin.readline().strip()
    number = r"([+-]?\d+\.\d+)"
    match = re.fullmatch(r"I \((\d+)\) IMU: ACC seq=(\d+) X=" + number + " g Y=" + number
                         + " g Z=" + number + " g MAG=" + number + " g", line)
    if not match:
        raise SystemExit("No complete serial IMU observation.")
    uptime, seq, *axes = match.groups()
    x, y, z, mag = map(float, axes)
    if not all(math.isfinite(v) and abs(v) <= 2 for v in (x,y,z)) or not math.isfinite(mag):
        raise SystemExit("Invalid accelerometer output.")
    with tempfile.TemporaryDirectory(prefix="was-w10-usb-") as folder:
        app = create_app({"TESTING": True, "DATABASE": str(Path(folder)/"usb.db")})
        with app.app_context():
            db = get_db()
            ms = round(time.time()*1000)
            value = dict(x=x, y=y, z=z, magnitude=mag, sequence=int(seq), uptime_ms=int(uptime), raw=line)
            with db:
                append_event(db, DEFAULT_DEVICE, "imu", event("success", None, None, ms,
                             value, "serial", "串口仅提供开机计时，缺少可核验的观测日历时间。"))
            print(line, "\nSQLite:", db.execute("SELECT id,received_ms FROM source_events").fetchone()[:],
                  "\nhttp://127.0.0.1:5070/#/sources", flush=True)
        app.run(host="127.0.0.1", port=5070, use_reloader=False)


if __name__ == "__main__":
    main()
