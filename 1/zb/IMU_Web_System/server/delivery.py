"""Week 14 queue snapshots. Device-local reports and committed receipts stay separate."""
import json
import re
import time

from flask import jsonify, request


def register(app, db_for_request, selected_device, serialize_sample, test_upload_error):
    @app.post("/api/device/delivery")
    def report_delivery():
        error = test_upload_error()
        if error:
            return error
        body = request.get_json(silent=True)
        counters = ("capacity", "pending", "overflow", "clock_skipped", "rejected", "attempt_failures")
        if not isinstance(body, dict) or set(body) != {"device", "boot_id", "retrying", *counters}:
            raise ValueError("Invalid queue snapshot.")
        device, boot = body["device"], body["boot_id"]
        if (not isinstance(device, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", device)
                or not isinstance(boot, str) or not re.fullmatch(r"[0-9a-f]{16}", boot)
                or type(body["retrying"]) is not bool
                or any(type(body[k]) is not int or not 0 <= body[k] <= 0xffffffff for k in counters)
                or not 0 < body["capacity"] <= 2048 or body["pending"] > body["capacity"]):
            raise ValueError("Invalid queue snapshot.")
        db = db_for_request()
        with db:
            db.execute("""INSERT INTO delivery_status VALUES (?, ?, ?)
                ON CONFLICT(device) DO UPDATE SET status_json=excluded.status_json, received_at=excluded.received_at""",
                (device, time.time(), json.dumps({k: v for k, v in body.items() if k != "device"})))
        return jsonify(ok=True)

    @app.get("/api/delivery")
    def delivery_status():
        device = selected_device()
        db = db_for_request()
        report = db.execute("SELECT * FROM delivery_status WHERE device=?", (device,)).fetchone()
        select_receipt = """SELECT sensor_data.*, d.observation_id, d.mode AS delivery_mode
            FROM sample_delivery d JOIN sensor_data ON sensor_data.id=d.sample_id
            WHERE d.device=? {} ORDER BY d.sample_id DESC LIMIT 1"""
        receipt = db.execute(select_receipt.format("AND d.mode='backfill'"), (device,)).fetchone()
        latest = db.execute(select_receipt.format(""), (device,)).fetchone()
        return jsonify(device=device, now_ms=round(time.time()*1000),
                       report={**json.loads(report["status_json"]), "reported_at_ms": round(report["received_at"]*1000)} if report else None,
                       last_receipt=serialize_sample(latest) if latest else None,
                       last_backfill=serialize_sample(receipt) if receipt else None)
