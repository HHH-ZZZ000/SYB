"""Test the context extension with the actual Flask API on a scratch database."""
import tempfile
import unittest
from pathlib import Path

from app import DEFAULT_DEVICE, create_app
from database import get_db


class ContextEndpointTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        app = create_app({"TESTING": True, "DATABASE": str(Path(directory.name) / "test.db")})
        self.client = app.test_client()
        self.app = app

    def test_separate_replay_and_legacy_route(self):
        def read(query):
            return self.client.get("/api/observations?" + query).get_json()
        legacy = read("view=replay&step=2")
        self.assertEqual(legacy["device"], "W10-DEMO")
        self.assertNotIn("evidence", legacy)
        demo = read("view=replay&context=1&step=1")
        self.assertEqual((demo["device"], demo["origin"]), ("W11-DEMO", "replay"))
        self.assertEqual(len(demo["evidence"]["positions"]), 2)
        self.assertTrue(all(r["channel"] == "replay" for r in demo["evidence"]["positions"]))
        real = read("context=1&device=" + DEFAULT_DEVICE)
        self.assertEqual(real["device"], DEFAULT_DEVICE)
        self.assertEqual(real["evidence"]["positions"], [])
        self.assertFalse(real["sources"]["gnss"]["available"])
        self.assertIsNone(real["evidence"]["model"])
        with self.app.app_context():
            self.assertEqual(get_db().execute("SELECT COUNT(*) FROM source_events").fetchone()[0], 0)
            self.assertEqual(get_db().execute("SELECT COUNT(*) FROM tasks").fetchone()[0], 0)

    def test_intent_uses_selected_device_and_disambiguates_legacy_intents(self):
        def ask(text, device=DEFAULT_DEVICE):
            return self.client.post("/api/assistant/interpret",
                json={"message": text, "context": {"device": device}}).get_json()
        self.assertEqual(ask("查看多源上下文")["intent"], "query_context")
        self.assertEqual(ask("网络在线就代表定位成功吗？")["parameters"]["topic"], "position")
        self.assertEqual(ask("摄像头遮挡有危险吗？")["parameters"]["topic"], "vision")
        self.assertEqual(ask("查看运动依据", None)["status"], "clarify")
        self.assertEqual(ask("查看上次数据")["intent"], "query_existing")
        self.assertEqual(ask("重新采集一次")["intent"], "collect_new")
