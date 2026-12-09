"""W10 fixed-clock tests, always on an isolated SQLite database."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import DEFAULT_DEVICE, create_app
from database import get_db
from observations import observed_ms

BASE = 1788228000  # 2026-09-01 10:00:00 Beijing


class ObservationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.app = create_app({"TESTING": True, "DATABASE": str(Path(folder.name)/"test.db")})
        self.client = self.app.test_client()

    def snap(self, query=""):
        res = self.client.get("/api/observations" + query)
        self.assertEqual(res.status_code, 200)
        return res.get_json()

    def upload(self, stamp, receipt, x=.25):
        with patch("app.time.time", return_value=receipt):
            res = self.client.post("/api/upload", json=dict(device=DEFAULT_DEVICE, sensor="QMA6100P",
                      acc_x=x, acc_y=0, acc_z=-1, timestamp=stamp))
        self.assertEqual(res.status_code, 201)
        return res.get_json()["id"]

    def test_t01_position(self):
        data = self.snap("?view=replay")
        event = data["sources"]["gnss"]["valid"]
        self.assertEqual(event["value"]["latitude"], 30)
        self.assertEqual(data["now_ms"] - event["observed_ms"], 0)

    def test_t02_t11_no_fix_is_an_attempt_not_a_hardware_fault(self):
        data = self.snap("?view=replay&step=2")
        pos = data["sources"]["gnss"]
        self.assertEqual(pos["attempt"]["result"], "no_fix")
        self.assertIsNone(pos["attempt"]["value"])
        self.assertEqual(data["now_ms"] - pos["valid"]["observed_ms"], 601000)

    def test_t03_command_poll_without_an_imu_sample(self):
        self.assertEqual(self.client.get("/api/device/command?device="+DEFAULT_DEVICE).get_json(), {"command":"none"})
        s = self.snap()["sources"]
        self.assertEqual(s["network"]["valid"]["value"]["path"], "/api/device/command")
        self.assertIsNone(s["gnss"]["valid"])
        self.assertIsNone(s["imu"]["attempt"])

    def test_t04_delayed_receipt_is_not_sensor_time(self):
        self.upload("2026-09-01 10:00:00", BASE+300)
        with patch("app.time.time", return_value=BASE+305):
            data = self.snap()
        self.assertEqual(data["now_ms"]-data["sources"]["imu"]["valid"]["observed_ms"], 305000)
        self.assertEqual(data["now_ms"]-data["sources"]["network"]["valid"]["observed_ms"], 5000)

    def test_t05_older_upload_does_not_replace_new_observation(self):
        newer = self.upload("2026-09-01 10:00:08", BASE+8)
        older = self.upload("2026-09-01 10:00:01", BASE+10, 0.5)
        s = self.snap()["sources"]["imu"]
        self.assertEqual([s[k]["ref"] for k in ("attempt","valid","last_receipt")], [newer,newer,older])
        rows = self.client.get("/api/history").get_json()["samples"]
        self.assertEqual({r["timestamp"] for r in rows}, {"2026-09-01 10:00:01","2026-09-01 10:00:08"})
        demo = self.snap("?view=replay&step=3")["sources"]["gnss"]
        self.assertEqual(demo["attempt"]["result"], "no_fix")
        self.assertEqual(demo["valid"]["value"]["latitude"], 30)

    def test_t06_missing_vs_unattempted(self):
        s = self.snap()["sources"]
        self.assertTrue(s["imu"]["available"])
        self.assertFalse(s["gnss"]["available"])
        self.assertTrue(all(source["attempt"] is None for source in s.values()))

    def test_t07_failed_source_independent(self):
        s = self.snap("?view=replay&step=4")["sources"]
        self.assertEqual(s["imu"]["attempt"]["reason"], "教学样例：读取错误")
        self.assertEqual(s["network"]["attempt"]["result"], "success")
        # A real protocol failure is distinct from 'no new samples'.
        task = self.client.post("/api/task/create",json={"device":DEFAULT_DEVICE,"action":"capture_once"}).get_json()
        self.client.get("/api/device/command?device="+DEFAULT_DEVICE)
        res = self.client.post("/api/device/task/"+task["request_id"]+"/status",
                               json={"device":DEFAULT_DEVICE,"status":"FAILED","error":"sensor_or_clock_error"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.snap()["sources"]["imu"]["attempt"]["reason"], "sensor_or_clock_error")

    def test_t09_invalid_time_units_zone_and_untrusted_order(self):
        for raw in (None,"broken","1970-01-01T08:00:00+08:00","2026-09-01T10:00:00",
                    "2026-09-01T10:01:00+08:00", BASE, BASE*1000):
            self.assertIsNone(observed_ms(raw,BASE*1000),raw)
        self.assertEqual(observed_ms("2026-09-01T10:00:00+08:00",BASE*1000),BASE*1000)
        self.assertEqual(observed_ms("2026-09-01T02:00:00Z",BASE*1000),BASE*1000)
        future = self.upload("2099-01-01 00:00:00",BASE+20)
        older = self.upload("2026-09-01 10:00:00",BASE+21)
        s = self.snap()["sources"]["imu"]
        self.assertEqual(s["attempt"]["ref"], future)
        self.assertIsNone(s["attempt"]["observed_ms"])
        self.assertEqual(s["valid"]["ref"], older)

    def test_t10_replay_isolation_and_device_filter(self):
        self.upload("2026-09-01 10:00:00",BASE)
        live, replay = self.snap(), self.snap("?view=replay&step=1")
        self.assertEqual(live["origin"], "device")  # simulated HTTP input on this isolated database
        self.assertEqual(replay["origin"], "replay")
        self.assertNotEqual(live["device"],replay["device"])
        self.assertIsNone(self.snap()["sources"]["gnss"]["valid"])
        self.assertIsNone(self.snap("?device=other")["sources"]["imu"]["valid"])
        self.assertEqual(self.client.get("/api/observations?view=replay&step=100").status_code,400)
        with self.app.app_context():
            self.assertEqual(get_db().execute("SELECT COUNT(*) FROM source_events").fetchone()[0],0)
        self.app.config["TEST_RUN_TOKEN"] = "isolated-fixture"
        self.assertEqual(self.snap()["origin"], "simulation")

    def test_camera_future_clock_keeps_previous_valid_photo(self):
        with self.app.app_context():
            db = get_db()
            with db:
                for task, measured, received in (("first",BASE,BASE+1), ("skew",BASE+4,BASE+3)):
                    db.execute("""INSERT INTO image_records
                        (device,task_id,capture_time,received_at,sha256,byte_length,width,height,retain_until)
                        VALUES(?,?,?,?,?,1000,320,240,?)""",
                        (DEFAULT_DEVICE,task,measured,received,"test-fixture",received+60))
        camera = self.snap()["sources"]["camera"]
        self.assertEqual(camera["attempt"]["ref"], "skew")
        self.assertIsNone(camera["attempt"]["observed_ms"])
        self.assertEqual(camera["valid"]["ref"], "first")
