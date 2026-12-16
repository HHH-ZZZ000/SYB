"""Deployment checks with disposable data and test-only credentials."""
import io
import sqlite3
import tempfile
import time
import unittest
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from app import DEFAULT_DEVICE
from classroom import PREFIX, create_classroom


class ClassroomTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="syb-classroom-")
        self.addCleanup(directory.cleanup)
        self.data = Path(directory.name)
        origin = "http://123.58.43.162"
        self.settings = dict(IMU_DATA_DIR=directory.name)
        with patch.dict("os.environ", {"IMU_CAMERA_URL": "invalid-for-this-deployment"}):
            self.app = create_classroom(self.settings)
        worker, stop = self.app.extensions["task_timeout_worker"]
        self.addCleanup(worker.join, 2)
        self.addCleanup(stop.set)
        self.client = self.app.test_client()
        self.web = {"Origin": origin}
        self.device = {}
        self.url = PREFIX + "/api"

    def sample(self):
        return dict(device=DEFAULT_DEVICE, sensor="QMA6100P", acc_x=.12, acc_y=.03, acc_z=.97,
                    timestamp=datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S"))

    def test_starts_without_application_secrets(self):
        self.assertEqual(self.client.get(self.url + "/status").status_code, 200)
        self.assertEqual(self.app.config["DATABASE"], str(self.data / "sensor.db"))

    def test_paths_for_preserved_or_stripped_proxy_and_static_auth(self):
        self.assertEqual(self.client.get(PREFIX).headers["Location"], PREFIX + "/")
        for path in (PREFIX + "/", "/"):
            response = self.client.get(path, headers=self.web)
            self.assertEqual(response.status_code, 200)
            self.assertIn(f'"{PREFIX}/static/app.js"', response.text)
            self.assertIn(f'<meta name="app-base" content="{PREFIX}">', response.text)
            self.assertIn("app-profile", response.text)
        with self.client.get(PREFIX + "/static/app.js", headers=self.web) as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(self.client.get("/groups/other/", headers=self.web).status_code, 404)
        self.assertEqual(self.client.get("/api/status", headers=self.web).status_code, 200)
        self.assertEqual(self.client.get(PREFIX + "/ws/telemetry", headers=self.web).status_code, 404)

    def test_device_id_and_web_origin_validation(self):
        self.assertEqual(self.client.get(self.url + "/time").status_code, 200)
        self.assertEqual(self.client.post(self.url + "/upload",
                                         json=self.sample() | {"device": "OTHER"}).status_code, 403)
        self.assertEqual(self.client.get(self.url + "/device/command?device=OTHER").status_code, 403)
        self.assertEqual(self.client.post(self.url + "/task/create", headers={"Origin": "https://other.example.test"},
                                         json={"device": DEFAULT_DEVICE, "action": "capture_once"}).status_code, 403)

    def test_web_cancel_requires_origin_under_group_prefix(self):
        body = {"device": DEFAULT_DEVICE}
        task = self.client.post(self.url + "/task/create", headers=self.web,
                                json=body | {"action": "capture_once"}).get_json()["request_id"]
        path = self.url + f"/task/{task}/cancel"
        self.assertEqual(self.client.post(path, json=body).status_code, 403)
        self.assertEqual(self.client.post(path, json=body, headers=self.web).get_json()["status"], "CANCELLED")

    def test_task_image_upload_receipt_and_prefixed_download(self):
        self.assertEqual(self.client.post(self.url + "/upload", headers=self.device, json=self.sample()).status_code, 201)
        created = self.client.post(self.url + "/task/create", headers=self.web,
                                   json={"device": DEFAULT_DEVICE, "action": "image_capture"})
        self.assertEqual(created.status_code, 201)
        task = created.get_json()["request_id"]
        self.assertEqual(self.client.get(self.url + "/device/command", query_string={"device": DEFAULT_DEVICE},
                                        headers=self.device).get_json()["request_id"], task)
        self.assertEqual(self.client.post(self.url + f"/device/task/{task}/status", headers=self.device,
                                         json={"device": DEFAULT_DEVICE, "status": "RUNNING"}).status_code, 200)
        out = io.BytesIO()
        Image.new("RGB", (160, 120), color=(32, 61, 128)).save(out, format="JPEG")
        image = self.client.post(self.url + f"/device/task/{task}/image", data=out.getvalue(),
                                 headers=self.device | {"X-Device-ID": DEFAULT_DEVICE,
                                                        "X-Capture-Time-Ms": str(int(time.time() * 1000))},
                                 content_type="image/jpeg")
        self.assertEqual(image.status_code, 201, image.get_json())
        self.assertEqual(len(list((self.data / "images").glob("*.jpg"))), 1)
        ref = self.client.get(self.url + f"/task/{task}", headers=self.web).get_json()["result"]
        self.assertEqual(ref["url"], self.url + f"/images/{ref['id']}")
        with self.client.get(ref["url"], headers=self.web) as result:
            self.assertEqual(result.data, out.getvalue())

    def test_teaching_limits_and_disabled_connections(self):
        with closing(sqlite3.connect(self.data / "sensor.db")) as db:
            self.assertEqual(db.execute("PRAGMA journal_mode").fetchone()[0], "delete")
        with self.app.app_context():
            from database import get_db
            db = get_db()
            self.assertEqual(db.execute("PRAGMA max_page_count").fetchone()[0]
                             * db.execute("PRAGMA page_size").fetchone()[0], 96 * 1024**2)
        response = self.client.post(self.url + "/camera/preview", headers=self.web, json={"enabled": True})
        self.assertEqual(response.get_json()["error"], "preview_unavailable")
        self.assertEqual(self.client.post(self.url + "/vision/infer", headers=self.web,
                                         json={}).get_json()["error"], "model_unavailable")
        self.app.config["RECORD_EXPORT_LIMIT"] = 1
        for _ in range(2):
            self.client.post(self.url + "/upload", headers=self.device, json=self.sample())
        response = self.client.get(self.url + "/records/export", headers=self.web)
        self.assertEqual((response.status_code, response.get_json()["max_records"]), (413, 1))
