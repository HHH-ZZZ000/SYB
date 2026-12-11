"""Week 10: read independent observations without changing the legacy upload contract."""
import json
import math
import time
from datetime import datetime
from pathlib import Path

from flask import current_app, jsonify, request

# Firmware already refuses an unsynchronised clock below this Unix timestamp.
CLOCK_FLOOR = 1700000000
DEFAULT_TTL = {"imu": 10, "network": 10, "gnss": 60, "camera": 60}
# Legacy IMU timestamps have a documented Beijing wall-clock format.
IMU_EPOCH = "CAST(strftime('%s',replace(timestamp,' ','T') || '+08:00') AS INTEGER)"
IMU_TRUSTED = f"CASE WHEN {IMU_EPOCH} BETWEEN {CLOCK_FLOOR} AND received_at THEN {IMU_EPOCH} END"


def install(db):
    # Expression indexes avoid scanning the full IMU archive on every refresh.
    for name, key in (("valid", IMU_TRUSTED), ("attempt", f"coalesce({IMU_TRUSTED},received_at)")):
        db.execute(f"CREATE INDEX IF NOT EXISTS idx_imu_{name} ON sensor_data(device,{key},id)")
    db.execute("""CREATE TABLE IF NOT EXISTS source_events (
        id INTEGER PRIMARY KEY, device TEXT NOT NULL, source TEXT NOT NULL, result TEXT NOT NULL,
        raw_time TEXT, observed_ms INTEGER, received_ms INTEGER NOT NULL, channel TEXT NOT NULL,
        value_json TEXT, reason TEXT)""")
    db.execute("""CREATE INDEX IF NOT EXISTS idx_source_attempt ON source_events
        (device,source,coalesce(observed_ms,received_ms),id)""")
    db.execute("""CREATE INDEX IF NOT EXISTS idx_source_valid ON source_events
        (device,source,result,observed_ms,id)""")
    db.execute("CREATE INDEX IF NOT EXISTS idx_source_arrival ON source_events(device,source,id)")


def observed_ms(raw, received):
    """New events require explicit offsets. Never use receipt as a missing sensor time."""
    if not isinstance(raw, str):
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.utcoffset() is None:
            return None
        ms = round(dt.timestamp() * 1000)
        return ms if CLOCK_FLOOR * 1000 <= ms <= received else None
    except (ValueError, OSError, OverflowError):
        return None


def event(result, raw, observed, received, value, channel, reason=None, ref=None):
    return dict(result=result, raw_time=raw, observed_ms=observed, received_ms=received,
                value=value, channel=channel, reason=reason, ref=ref)


def append_event(db, device, source, item):
    # Internal adapters own the transport label and receipt clock. No public arbitrary writer.
    db.execute("""INSERT INTO source_events
        (device,source,result,raw_time,observed_ms,received_ms,value_json,channel,reason)
        VALUES (?,?,?,?,?,?,?,?,?)""",
               (device, source, item["result"], item["raw_time"], item["observed_ms"],
                item["received_ms"], json.dumps(item["value"], allow_nan=False), item["channel"], item["reason"]))


def record_poll(db, device):
    now = round(time.time() * 1000)
    append_event(db, device, "network", event("success", str(now), now, now,
                 {"path": "/api/device/command"}, "server_http"))


def summary(items, available, ttl):
    def order(item):
        # A clockless attempt can invalidate currentness. Its receipt is an ordering
        # barrier only, never an observation time or a basis for sensor age.
        stamp = item["observed_ms"]
        return (item["received_ms"] if stamp is None else stamp, item["received_ms"])
    last = max(items, key=order, default=None)
    successes = [item for item in items if item["result"] == "success"]
    valid = max(successes, key=lambda i: (i["observed_ms"] is not None, *order(i)), default=None)
    return dict(available=bool(items) or available, attempt=last, valid=valid,
                last_receipt=max(items, key=lambda i: i["received_ms"], default=None), ttl_ms=ttl*1000)


def journal_candidates(db, device, source):
    items = []
    for condition, order in (("", "coalesce(observed_ms,received_ms)"),
                             ("AND result='success'", "observed_ms"), ("", "id")):
        row = db.execute(f"""SELECT * FROM source_events WHERE device=? AND source=? {condition}
                         ORDER BY {order} DESC,id DESC LIMIT 1""", (device, source)).fetchone()
        if row:
            items.append(event(row["result"], row["raw_time"], row["observed_ms"], row["received_ms"],
                               json.loads(row["value_json"]), row["channel"], row["reason"], row["id"]))
    return items


def live_sources(db, device, known_board, ttl):
    sources = {s: journal_candidates(db, device, s) for s in ttl}
    for key in (f"coalesce({IMU_TRUSTED},received_at)", IMU_TRUSTED, "id"):
        row = db.execute(f"""SELECT *, {IMU_TRUSTED} AS measured,
                         (SELECT mode FROM sample_delivery WHERE sample_id=sensor_data.id) AS delivery_mode
                         FROM sensor_data WHERE device=?
                         ORDER BY {key} DESC,id DESC LIMIT 1""", (device,)).fetchone()
        if row:
            sources["imu"].append(event("success", row["timestamp"],
                row["measured"] * 1000 if row["measured"] is not None else None,
                round(row["received_at"]*1000), {a: row["acc_"+a] for a in "xyz"},
                "imu_backfill" if row["delivery_mode"] == "backfill" else "imu_http", ref=row["id"]))
    row = db.execute("SELECT id,received_at FROM sensor_data WHERE device=? ORDER BY id DESC LIMIT 1",
                     (device,)).fetchone()
    if row:
        ms = round(row["received_at"]*1000)
        sources["network"].append(event("success", str(ms), ms, ms, {"path": "/api/upload"},
                                        "server_http", ref=row["id"]))
    # The image protocol tolerates small clock skew. Preserve a skewed attempt
    # without letting it displace a previously trusted image.
    photo_time = f"CASE WHEN capture_time BETWEEN {CLOCK_FLOOR} AND received_at THEN capture_time END"
    for key in (f"coalesce({photo_time},received_at)", photo_time, "received_at"):
        photo = db.execute(f"""SELECT * FROM image_records WHERE device=?
                          ORDER BY {key} DESC,id DESC LIMIT 1""", (device,)).fetchone()
        if not photo:
            break
        ms, receipt = round(photo["capture_time"]*1000), round(photo["received_at"]*1000)
        sources["camera"].append(event("success", str(ms), ms if CLOCK_FLOOR*1000 <= ms <= receipt else None,
            receipt, {"image_record_id": photo["id"], "width": photo["width"], "height": photo["height"]},
            "image_task", ref=photo["task_id"]))
    for source, action in (("camera", "image_capture"), ("imu", "capture_once")):
        failure = db.execute("""SELECT request_id,finished_at,error FROM tasks WHERE device=? AND action=?
                              AND status IN ('FAILED','TIMEOUT') ORDER BY finished_at DESC,id DESC LIMIT 1""",
                             (device, action)).fetchone()
        if failure:
            ms = round(failure["finished_at"]*1000)
            sources[source].append(event("failed", str(ms), ms, ms, None, "task_status",
                                         failure["error"], failure["request_id"]))
    return {s: summary(items, known_board and s != "gnss", ttl[s]) for s, items in sources.items()}


def context_evidence(db, device, sources, now, origin):
    # Keep bounded history so a conflict can cite an earlier independent report.
    rows = db.execute("""SELECT * FROM source_events WHERE device=? AND source='gnss'
        AND observed_ms <= ? ORDER BY observed_ms DESC,id DESC LIMIT 16""",
        (device, now)).fetchall()
    positions = [event(r["result"], r["raw_time"], r["observed_ms"], r["received_ms"],
                       json.loads(r["value_json"]), r["channel"], r["reason"], r["id"]) for r in rows]
    camera = sources["camera"]["valid"]
    model = None
    correction = None
    if camera and (camera["value"] or {}).get("image_record_id") is not None:
        row = db.execute("""SELECT inference_id,model_name,model_version,status,label,score,inference_time,image_record_id
            FROM vision_inferences WHERE device=? AND image_record_id=?
            ORDER BY inference_time DESC,inference_id DESC LIMIT 1""",
            (device, camera["value"]["image_record_id"])).fetchone()
        if row:
            model = dict(row)
            item = db.execute("""SELECT feedback_id,corrected_label,feedback_time,inference_id FROM vision_feedback
                WHERE inference_id=? AND kind='correction' ORDER BY feedback_time DESC,feedback_id DESC LIMIT 1""",
                (row["inference_id"],)).fetchone()
            correction = dict(item) if item else None
    return dict(positions=positions, model=model, correction=correction, origin=origin)


def register(app, selected_device, default_device):
    if __package__:
        from .database import get_db
    else:
        from database import get_db
    replay = json.loads(Path(__file__).with_name("week10_replay.json").read_text(encoding="utf-8"))
    context_replay = json.loads(Path(__file__).with_name("week11_replay.json").read_text(encoding="utf-8"))
    ttl = {**DEFAULT_TTL, **app.config.get("SOURCE_TTL_SECONDS", {})}
    if set(ttl) != set(DEFAULT_TTL) or any(type(n) not in (float, int) or not math.isfinite(n) or n <= 0 for n in ttl.values()):
        raise ValueError("Invalid source freshness thresholds.")

    @app.get("/api/observations")
    def observations():
        include_context = request.args.get("context") == "1"
        if request.args.get("view", "device") == "replay":
            if include_context:
                return jsonify(replay_context(context_replay, request.args.get("step", "0"), ttl))
            step = request.args.get("step", "0")
            if step not in {str(i) for i in range(len(replay))}:
                raise ValueError("Invalid replay step.")
            frame = replay[int(step)]
            rows = {s: [] for s in ttl}
            for f in replay[:int(step)+1]:
                for e in f["events"]:
                    rows[e["source"]].append(event(e["result"], e["time"], observed_ms(e["time"], f["at"]),
                        f["at"], e["value"], "replay", e.get("reason")))
            return jsonify(device="W10-DEMO", origin="replay", now_ms=frame["at"],
                           steps=[f["title"] for f in replay],
                           sources={s: summary(rows[s], s in ("gnss","network"), ttl[s]) for s in rows})
        if request.args.get("view", "device") != "device":
            raise ValueError("Invalid observation view.")
        device = selected_device()
        db = get_db()
        origin = "simulation" if app.config["TEST_RUN_TOKEN"] else "device"
        db.execute("BEGIN")
        try:
            sources = live_sources(db, device, device == default_device, ttl)
            now = round(time.time()*1000)
            evidence = context_evidence(db, device, sources, now, origin) if include_context else None
        finally:
            db.rollback()
        return jsonify(device=device, origin=origin, now_ms=now, sources=sources,
                       **({"evidence": evidence} if include_context else {}))


def replay_context(frames, step, ttl):
    if step not in {str(i) for i in range(len(frames))}:
        raise ValueError("Invalid replay step.")
    frame = frames[int(step)]
    rows = {source: [] for source in ttl}
    for i, item in enumerate(frame["events"], 1):
        receipt = frame["at"] + item.get("receipt_offset_ms", 0)
        rows[item["source"]].append(event(item["result"], item.get("time"), observed_ms(item.get("time"), receipt),
            receipt, item.get("value"), "replay", item.get("reason"), f"{step}:{i}"))
    return dict(device="W11-DEMO", origin="replay", now_ms=frame["at"], steps=[f["title"] for f in frames],
                sources={s: summary(items, False, ttl[s]) for s, items in rows.items()},
                evidence=dict(origin="replay", positions=rows["gnss"], model=frame.get("model"),
                              correction=frame.get("correction")))
