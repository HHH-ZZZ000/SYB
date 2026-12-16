"""Week 14 protocol tests. A simulated sender uses an isolated SQLite database."""
import csv
import io
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from app import DEFAULT_DEVICE, create_app
from database import SCHEMA_VERSION
from tasks import PENDING_COMMAND_SECONDS


BASE = 1796860800
BEIJING = timezone(timedelta(hours=8))
BOOT = "0123456789abcdef"


def observation(sequence, observed, mode="live"):
    return dict(device=DEFAULT_DEVICE, sensor="QMA6100P", acc_x=.125, acc_y=-.25, acc_z=.94,
                timestamp=datetime.fromtimestamp(observed, BEIJING).strftime("%Y-%m-%d %H:%M:%S"),
                observation_id=f"{BOOT}-{sequence:08x}", delivery_mode=mode)


def queue_report(**fields):
    return dict(device=DEFAULT_DEVICE, boot_id=BOOT, pending=0, capacity=256, overflow=0,
                clock_skipped=0, rejected=0, attempt_failures=0, retrying=False) | fields


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="imu-w14-")
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.db"
        self.config = {"TESTING": True, "DATABASE": str(self.path), "CAMERA_ENABLED": False}
        self.app = create_app(self.config)
        self.client = self.app.test_client()

    def post_sample(self, sample):
        response = self.client.post("/api/upload", json=sample)
        self.assertEqual(response.status_code, 201, response.get_json())
        return response.get_json()

    def test_t10_recovery_preserves_original_time_and_keeps_the_live_feed_empty(self):
        rows = [observation(seq, BASE + seq, "backfill") for seq in (1, 2, 3)]
        hub = self.app.extensions["telemetry"]
        subscriber = hub.subscribe(DEFAULT_DEVICE)
        self.addCleanup(hub.unsubscribe, subscriber)
        with patch("app.time.time", return_value=BASE + 4):
            self.assertEqual(self.client.get("/api/history").get_json()["samples"], [])
            self.assertEqual(self.client.get("/api/latest").get_json()["status"], "offline")
        with patch("app.time.time", return_value=BASE + 20):
            for row in rows:
                self.assertEqual(self.post_sample(row)["observation_id"], row["observation_id"])
            self.assertEqual(self.client.get("/api/latest").get_json()["status"], "offline")
            self.assertEqual(self.client.get("/api/history?live=1").get_json()["samples"], [])
            saved = self.client.get("/api/history").get_json()["samples"]
            self.assertEqual([row["timestamp"] for row in saved], [row["timestamp"] for row in rows])
            self.assertTrue(all(row["backfilled_at_ms"] == (BASE + 20) * 1000 for row in saved))
            source = self.client.get("/api/observations?context=1").get_json()["sources"]["imu"]["valid"]
            self.assertEqual(source["channel"], "imu_backfill")
            self.assertEqual(source["observed_ms"], (BASE + 3) * 1000)
            self.assertTrue(subscriber.messages.empty())
            live = self.post_sample(observation(4, BASE + 20))
            self.assertEqual(subscriber.messages.get_nowait()["sample"]["id"], live["id"])
            self.assertEqual(self.client.get("/api/latest").get_json()["status"], "online")
            self.assertEqual(self.client.get("/api/latest").get_json()["total_samples"], 4)
            export = self.client.get("/api/records/export")
            csv_rows = list(csv.reader(io.StringIO(export.data.decode("utf-8-sig"))))
            self.assertEqual(csv_rows[2][3], rows[-1]["timestamp"])
            self.assertEqual(csv_rows[2][8:], ["backfill", rows[-1]["observation_id"]])

    def test_lost_ack_retry_keeps_original_row_receipt_and_class(self):
        sample = observation(1, BASE)
        with patch("app.time.time", return_value=BASE):
            original = self.post_sample(sample)
        with patch("app.time.time", return_value=BASE + 15):
            self.assertEqual(self.post_sample(sample | {"delivery_mode": "backfill"}), original)
            self.assertEqual(self.client.post("/api/upload", json=sample | {"acc_x": .5}).status_code, 409)
            receipt = self.client.get("/api/delivery").get_json()["last_receipt"]
            self.assertEqual(receipt["delivery_mode"], "live")
            self.assertEqual(receipt["received_at_ms"], BASE * 1000)
            self.assertEqual(self.client.get("/api/latest").get_json()["status"], "offline")
            self.assertEqual(self.client.get("/api/records").get_json()["total"], 1)
            late = self.post_sample(observation(2, BASE, "live"))
            self.assertEqual(self.client.get("/api/delivery").get_json()["last_backfill"]["id"], late["id"])

    def test_snapshot_full_failed_and_recovered_are_independent_of_commit(self):
        before = self.client.get("/api/delivery").get_json()
        self.assertIsNone(before["report"])
        self.assertIsNone(before["last_receipt"])
        report = queue_report(pending=256, overflow=7, clock_skipped=3, rejected=2,
                              retrying=True, attempt_failures=5)
        with patch("app.time.time", return_value=BASE + 1):
            self.assertEqual(self.client.post("/api/device/delivery", json=report).status_code, 200)
            snap = self.client.get("/api/delivery").get_json()
            self.assertEqual(snap["report"], {k: v for k, v in report.items() if k != "device"}
                             | {"reported_at_ms": (BASE + 1) * 1000})
            self.assertIsNone(snap["last_receipt"])
            self.assertIsNone(self.client.get("/api/delivery?device=OTHER").get_json()["report"])
        with patch("app.time.time", return_value=BASE + 2):
            done = self.post_sample(observation(1, BASE, "backfill"))
            recovered = report | {"pending": 0, "retrying": False}
            self.assertEqual(self.client.post("/api/device/delivery", json=recovered).status_code, 200)
            snap = self.client.get("/api/delivery").get_json()
            self.assertEqual(snap["report"]["pending"], 0)
            self.assertEqual(snap["report"]["overflow"], 7)
            self.assertEqual(snap["last_receipt"]["id"], done["id"])
        for bad in (report | {"pending": 257}, report | {"overflow": True}, report | {"retrying": 1}):
            self.assertEqual(self.client.post("/api/device/delivery", json=bad).status_code, 400)
        self.assertEqual(self.client.post("/api/device/delivery", json=report,
                         headers={"X-IMU-Test-Run": "synthetic"}).status_code, 403)

    def test_observation_requires_valid_metadata_trusted_time_and_no_task_identity(self):
        sample = observation(1, BASE)
        with patch("app.time.time", return_value=BASE):
            for bad in (sample | {"observation_id": "bad"}, sample | {"delivery_mode": "unknown"},
                        observation(1, 0), observation(1, BASE + 3),
                        sample | {"request_id": "c0d825af-12d5-4d53-b4b2-bc4833c25a64"}):
                self.assertEqual(self.client.post("/api/upload", json=bad).status_code, 400)
            self.assertEqual(self.client.get("/api/records").get_json()["total"], 0)

    def test_reconnect_expires_old_pending_command_but_claims_fresh_command(self):
        command = "/api/device/command?device=" + DEFAULT_DEVICE
        body = {"device": DEFAULT_DEVICE, "action": "capture_once"}
        with patch("app.time.time", return_value=BASE):
            expired = self.client.post("/api/task/create", json=body).get_json()["request_id"]
        with patch("app.time.time", return_value=BASE + PENDING_COMMAND_SECONDS):
            # A retained sample can still be delivered at the control deadline.
            self.post_sample(observation(1, BASE, "backfill"))
            fresh = self.client.post("/api/task/create", json=body).get_json()["request_id"]
            self.assertEqual(self.client.get(command).get_json()["request_id"], fresh)
            self.assertEqual(self.client.get(command).get_json(), {"command": "none"})
            result = self.client.get(f"/api/task/{expired}").get_json()
            self.assertEqual((result["status"], result["error"]), ("TIMEOUT", "command_expired_before_dispatch"))
            self.assertEqual(self.client.get(f"/api/task/{fresh}").get_json()["status"], "SENT")

    def test_v8_upgrade_keeps_legacy_history_and_adds_delivery_storage(self):
        with patch("app.time.time", return_value=BASE):
            old = observation(1, BASE)
            del old["observation_id"], old["delivery_mode"]
            original = self.post_sample(old)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript("DROP TABLE sample_delivery; DROP TABLE delivery_status; PRAGMA user_version=8;")
        with patch("app.time.time", return_value=BASE + 10):
            self.client = create_app(self.config).test_client()
            self.post_sample(observation(2, BASE, "backfill"))
            samples = self.client.get("/api/history").get_json()["samples"]
            self.assertEqual([s.get("delivery_mode") for s in samples], [None, "backfill"])
            self.assertEqual(samples[0]["id"], original["id"])
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
            self.assertEqual(db.execute("PRAGMA quick_check").fetchone()[0], "ok")
