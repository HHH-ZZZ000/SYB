"""Loopback-only Flask demo with the real BRISQUE model and a temporary SQLite database."""
import argparse
import ipaddress
import json
import socket
import sys
import tempfile
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from flask import request
from PIL import Image
import numpy as np

from app import create_app
from test_images import ImageTests


def deny_nonloopback(event, args):
    if event in ("socket.connect", "socket.bind"):
        address = args[1]
        host = address[0] if isinstance(address, tuple) else None
    elif event in ("socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr"):
        host = args[0]
    else:
        return
    if host == "localhost":
        return
    try:
        if ipaddress.ip_address(host).is_loopback:
            return
    except ValueError:
        pass
    raise PermissionError("This test process only permits loopback network access.")


def image_bytes(path):
    if path:
        with Image.open(path) as original:
            image = original.convert("RGB")
            image.thumbnail((640, 480))
    else:
        rng = np.random.default_rng(13)
        x, y = np.meshgrid(np.arange(320), np.arange(240))
        channels = [((x + y) % 256), (2 * y % 256), (2 * x % 256)]
        texture = np.stack(channels, axis=2) + rng.normal(0, 4, (240, 320, 3))
        image = Image.fromarray(texture.clip(0, 255).astype(np.uint8))
    stream = BytesIO()
    image.save(stream, format="JPEG", quality=83)
    return stream.getvalue()


def run(folder, image_path, serve):
    sys.addaudithook(deny_nonloopback)
    try:
        socket.create_connection(("192.0.2.1", 443), timeout=1)
    except PermissionError:
        print("Non-loopback connection blocked", flush=True)
    else:
        raise AssertionError("Network isolation did not run")
    app = create_app({"TESTING": True, "DATABASE": str(Path(folder) / "w13.db")})

    @app.after_request
    def mark_demo(response):
        if request.path == "/" and response.status_code == 200:
            response.direct_passthrough = False
            html = response.get_data(as_text=True).replace("<body ", '<body data-test-mode="true" ', 1)
            response.set_data(html.replace("<!-- test-banner -->",
                '<div class="test-banner" role="note">第 13 周隔离验收 · 夹具输入，主机执行真实画质推理</div>'))
        return response

    fixture = ImageTests()
    fixture.app, fixture.client = app, app.test_client()
    fixture.online()
    task = fixture.create()
    assert fixture.upload(task, image_bytes(image_path)).status_code == 201
    record = fixture.task(task)["result"]
    if serve:
        print("Use image record", record["id"], flush=True)
        app.run(host="127.0.0.1", port=5073, threaded=True, use_reloader=False)
        return
    for i in range(5):
        response = fixture.client.post("/api/vision/infer", json={
            "request_id": str(uuid4()), "image_record_id": record["id"], "image_task_id": task,
            "device": record["device"], "capture_time": record["capture_time"],
        })
        assert response.status_code == 201, response.get_json()
        model = response.get_json()
        raw = model["raw_output"]
        assert isinstance(model["score"], (int, float)) and raw["execution_site"] == "flask_host_cpu", model
        saved = fixture.client.get("/api/vision/inferences/" + model["inference_id"]).get_json()
        assert saved["raw_output"] == raw
        print(json.dumps({"run": i + 1, "inference_id": model["inference_id"], "image_record_id": record["id"],
            "score": model["score"], "label": model["label"], "status": model["status"],
            "model": model["model_version"], **raw}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", type=Path)
    parser.add_argument("--serve", action="store_true")
    options = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="syb-w13-") as directory:
        run(directory, options.image, options.serve)
