"""Loopback-only W14 browser evidence. All samples and queue metrics are injected."""
import argparse
import secrets
import tempfile
import time
from pathlib import Path

from app import create_app
from test_delivery import observation, queue_report


def run(port, scenario):
    with tempfile.TemporaryDirectory(prefix="imu-w14-browser-") as folder:
        token = secrets.token_hex(16)
        app = create_app({"TESTING": True, "DATABASE": str(Path(folder) / "demo.db"),
                          "CAMERA_ENABLED": False, "TEST_RUN_TOKEN": token})

        @app.after_request
        def label_fixture(response):
            if response.mimetype == "text/html" and response.status_code == 200:
                response.direct_passthrough = False
                page = response.get_data(as_text=True).replace(
                    "<body", '<body data-test-mode="week14"', 1)
                label = "恢复接收" if scenario == "recovery" else "断网与队列满"
                tag = (f'<div class="test-banner" role="note">'
                       f'第14周教学状态注入 · {label} · 非真实硬件或4G数据</div>')
                response.set_data(page.replace("<!-- test-banner -->", tag, 1))
                response.headers.pop("ETag", None)
                response.headers.pop("Last-Modified", None)
            return response

        header = {"X-IMU-Test-Run": token}
        report = queue_report(pending=256, overflow=7, clock_skipped=3, rejected=2,
                              attempt_failures=5, retrying=True)
        with app.test_client() as client:
            if scenario == "recovery":
                now = int(time.time())
                for seq in range(1, 4):
                    response = client.post("/api/upload", json=observation(seq, now - 40 + seq, "backfill"),
                                           headers=header)
                    if response.status_code != 201:
                        raise RuntimeError(response.get_json())
                report.update(pending=0, retrying=False)
            response = client.post("/api/device/delivery", json=report, headers=header)
            if response.status_code != 200:
                raise RuntimeError(response.get_json())

        app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False, threaded=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=("offline", "recovery"))
    parser.add_argument("--port", type=int, default=5074)
    args = parser.parse_args()
    run(args.port, args.scenario)
