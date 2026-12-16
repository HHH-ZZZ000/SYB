"""W15–18 reference run. All writes go to a disposable DB, never a real device."""
import argparse
import hashlib
import io
import json
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from PIL import Image
from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))
from app import create_app, DEFAULT_DEVICE
from database import get_db

DEVICE = {"device": DEFAULT_DEVICE}
COMMAND = "/api/device/command?device=" + DEFAULT_DEVICE


def sample(at=None, **extra):
    stamp = datetime.fromtimestamp(at if at is not None else time.time(), timezone(timedelta(hours=8)))
    return dict(**DEVICE, sensor="QMA6100P", acc_x=.12, acc_y=.34, acc_z=.56,
                timestamp=stamp.strftime("%Y-%m-%d %H:%M:%S"), **extra)


def pattern():
    image = Image.new("L", (320, 240))
    image.putdata([(x // 4 * 31 + y // 4 * 27) % 256 for y in range(240) for x in range(320)])
    data = io.BytesIO()
    image.save(data, "JPEG", quality=85)
    return data.getvalue()


def post(client, path, body, expected=200):
    response = client.post("/api/" + path, json=body)
    if response.status_code != expected:
        raise RuntimeError(f"{path}: expected {expected}, got {response.status_code} {response.json}")
    return response.json


def receipt(client, rid, expected=200):
    return post(client, f"device/task/{rid}/status", DEVICE | {"status": "RUNNING"}, expected)


def upload_image(client, rid, data):
    response = client.post(f"/api/device/task/{rid}/image", data=data, content_type="image/jpeg",
                           headers={"X-Device-ID": DEFAULT_DEVICE, "X-Capture-Time-Ms": str(round(time.time()*1000))})
    if response.status_code == 409 and client.get("/api/task/" + rid).json["status"] in ("CANCELLED", "TIMEOUT"):
        return None
    if response.status_code != 201:
        raise RuntimeError(response.json)
    return client.get("/api/task/" + rid).json["result"]


def run(app, data):
    c = app.test_client()
    base = int(time.time())
    def create(action="capture_once"):
        body = dict(**DEVICE, action=action, interaction_request_id=str(uuid4()))
        rid = post(c, "task/create", body, 201)["request_id"]
        replay = post(c, "task/create", body)
        assert replay == dict(request_id=rid, status="PENDING", replayed=True)
        return rid, body
    with patch("tasks.time.time", return_value=base):
        old, body = create()
        receipt(c, old, 409)
        assert c.get(COMMAND).json["request_id"] == old
        post(c, f"task/{old}/cancel", DEVICE)
        receipt(c, old, 409)
        post(c, "upload", sample(request_id=old), 409)
        assert post(c, "task/create", body)["status"] == "CANCELLED"
        expired, _ = create()
    with patch("tasks.time.time", return_value=base+30):
        assert c.get(COMMAND).json == {"command": "none"}
        assert c.get("/api/task/"+expired).json["error"] == "command_expired_before_dispatch"
        history = sample(base-120, observation_id="0000000000000001-00000001", delivery_mode="backfill")
        assert post(c, "upload", history, 201)["id"] == post(c, "upload", history, 201)["id"] == 1
        assert c.get("/api/latest").json["id"] is None
    rid, source = create()
    assert c.get(COMMAND).json["request_id"] == rid
    receipt(c, rid)
    receipt(c, rid)
    payload = sample(request_id=rid)
    assert post(c, "upload", payload, 201)["id"] == post(c, "upload", payload, 201)["id"] == 2
    task = c.get("/api/task/"+rid).json
    assert task["interaction_request_id"] == source["interaction_request_id"]
    assert task["result"]["id"] == task["result_sample_id"] == 2 and task["status"] == "SUCCESS"
    print("cancel", old, "late=409; expired", expired, "TIMEOUT; backfill #1")
    print("normal", task["interaction_request_id"], rid, "SUCCESS #2", task["created_at"], task["finished_at"])
    image_task, body = create("image_capture")
    assert c.get(COMMAND).json["request_id"] == image_task
    receipt(c, image_task)
    image = upload_image(c, image_task, data)
    params = dict(**DEVICE, request_id=body["interaction_request_id"], image_task_id=image_task,
                  image_record_id=image["id"], capture_time=image["capture_time"])
    with patch.dict(app.config, VISION_ENABLED=False):
        assert post(c, "vision/infer", params, 503)["error"] == "model_unavailable"
    result = post(c, "vision/infer", params, 201)
    assert result["status"] in ("unknown", "accepted") and result["score"] is not None
    assert post(c, "vision/infer", params)["inference_id"] == result["inference_id"]
    assert c.get(COMMAND).json == {"command": "none"}
    print("image", image_task, image["sha256"], "503 ->", result["inference_id"],
          result["model_version"], result["status"], result["score"], result["raw_output"]["pipeline_ms"], "ms")
    with app.app_context():
        db = get_db()
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        counts = {t: db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                  for t in ("tasks", "sensor_data", "image_records", "vision_inferences")}
        assert list(counts.values()) == [4, 2, 1, 1]
        print("integrity ok, FK clean", json.dumps(counts))


def serve(app, fail_first):
    # Synthetic reference interface for voluntary, supervised peer trials.
    from flask import request
    from vision_model import predict

    @app.after_request
    def mark_simulation(response):
        if response.status_code == 200 and request.path == "/":
            response.direct_passthrough = False
            html = response.get_data(as_text=True).replace("<title>", "<title>[模拟演练] ", 1)
            html = html.replace("<body ", '<body data-test-mode="true" ', 1)
            response.set_data(html.replace("<!-- test-banner -->",
                '<div class="test-banner" role="note">模拟设备 · 合成三轴与图像 · 真实本机画质模型</div>', 1))
            response.headers.pop("ETag", None)
            response.headers.pop("Last-Modified", None)
            response.headers["Cache-Control"] = "no-store"
        elif response.status_code == 200 and response.is_json and request.path.startswith(("/api/task/", "/api/vision/images/")):
            task = response.get_json()
            if task.get("action") == "image_capture" and task.get("result"):
                task["result"]["source"] = "隔离演练 · 合成图像"
                response.set_data(app.json.dumps(task))
        return response

    data = pattern()
    print("Synthetic pattern, BRISQUE:", predict(data)["score"], file=sys.stderr)
    c = app.test_client()
    post(c, "upload", sample(), 201)
    server = make_server("127.0.0.1", 0, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print(f"SIMULATION ONLY http://127.0.0.1:{server.server_port}/#/assistant", flush=True)
    try:
        tick = 0
        while True:
            time.sleep(.5)
            tick += 1
            if tick % 8 == 0:
                post(c, "upload", sample(), 201)
            cmd = c.get(COMMAND).json
            if cmd["command"] == "none":
                continue
            rid = cmd["request_id"]
            if c.post(f"/api/device/task/{rid}/status", json=DEVICE | {"status": "RUNNING"}).status_code != 200:
                continue
            time.sleep(1)
            if c.get("/api/task/" + rid).json["status"] != "RUNNING":
                continue
            if fail_first:
                fail_first = False
                reason = "image_upload_unconfirmed" if cmd["command"] == "image_capture" else "capture_timeout"
                c.post(f"/api/device/task/{rid}/status", json=DEVICE | {"status": "FAILED", "error": reason})
            elif cmd["command"] == "image_capture":
                upload_image(c, rid, data)
            else:
                c.post("/api/upload", json=sample(request_id=rid))
            task = c.get("/api/task/" + rid).json
            print("SIM", rid, task["status"], task["created_at"], task["finished_at"], flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--serve", action="store_true", help="loopback UI using synthetic data")
    mode.add_argument("--week9", action="store_true", help="offline replay of the verified local #8 JPEG")
    parser.add_argument("--fail-first", action="store_true", help="fail the first dispatched task in UI mode")
    args = parser.parse_args()
    if not __debug__ or (args.fail_first and not args.serve):
        parser.error("Run without -O. --fail-first requires --serve.")
    with tempfile.TemporaryDirectory(prefix="imu-course-") as directory:
        app = create_app(dict(TESTING=True, DATABASE=str(Path(directory)/"test.db"), CAMERA_ENABLED=False))
        if args.serve:
            serve(app, args.fail_first)
        else:
            data = pattern()
            if args.week9:
                data = (ROOT / "server/images/9b9c55dd-8d64-47a4-bf39-1331464f28cd.jpg").read_bytes()
                if hashlib.sha256(data).hexdigest() != "17bb030016e8efeac18e696dd2bdc06228ac4a3d2a11813c5fe9a57dc507d582":
                    raise ValueError("Week 9 image hash mismatch")
            print("SIMULATED device, real host model, input:", "week9 replay" if args.week9 else "synthetic")
            run(app, data)
