"""Run the W12 browser demo on loopback with a disposable database and fake inputs."""
import tempfile
import time
from pathlib import Path

from flask import jsonify, request

import vision_model
from app import create_app
from database import get_db
from test_images import ImageTests, jpeg


def run(folder):
    app = create_app({"TESTING": True, "DATABASE": str(Path(folder) / "demo.db"), "IMAGE_RETAIN_COUNT": 20})

    @app.before_request
    def simulated_activity():
        if request.path == "/api/status":
            db = get_db()
            with db:
                db.execute("UPDATE sensor_data SET received_at=?", (time.time(),))

    @app.after_request
    def mark_demo(response):
        if request.path == "/" and response.status_code == 200:
            response.direct_passthrough = False
            html = response.get_data(as_text=True).replace("<body ", '<body data-test-mode="true" ', 1)
            response.set_data(html.replace("<!-- test-banner -->",
                '<div class="test-banner" role="note">第 12 周隔离测试 · 合成图片与模拟画质分数</div>'))
        return response

    @app.get("/__w12_fixture__")
    def fixture_state():
        db = get_db()
        return jsonify(tasks=db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0],
                       corrections=db.execute("SELECT COUNT(*) FROM vision_feedback WHERE kind='correction'").fetchone()[0])

    fixture = ImageTests()
    fixture.app, fixture.client = app, app.test_client()
    fixture.online()
    for color in ("blue", "red", "green", "orange"):
        assert fixture.upload(fixture.create(), jpeg(color)).status_code == 201
    vision_model.predict = lambda data, directory: {"score": 45, "runtime": "simulated-browser-test", "reason": None}
    app.run(host="127.0.0.1", port=5072, threaded=True, use_reloader=False)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="syb-w12-") as directory:
        run(directory)
