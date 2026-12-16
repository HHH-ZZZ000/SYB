"""SQLite persistence: request-scoped connections and atomic sample writes."""

import sqlite3
import threading
import time
from pathlib import Path

from flask import current_app, g

if __package__:
    from .observations import install as install_observations
else:
    from observations import install as install_observations

SCHEMA_VERSION = 10
PENDING_COMMAND_SECONDS = 30
DELIVERY_FIELDS = "d.observation_id, d.mode AS delivery_mode"
DELIVERY_JOIN = "LEFT JOIN sample_delivery d ON d.sample_id = sensor_data.id"
LIVE_ROW = "COALESCE(d.mode, 'live') = 'live'"

class TaskConflict(ValueError):
    """A valid request conflicts with a task's owner, state or saved result."""


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"], timeout=5)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA busy_timeout = 5000")
        g.db.execute("PRAGMA foreign_keys = ON")
        if budget := current_app.config.get("DATABASE_MAX_BYTES"):
            page_size = g.db.execute("PRAGMA page_size").fetchone()[0]
            pages = g.db.execute(f"PRAGMA max_page_count = {budget // page_size}").fetchone()[0]
            if pages * page_size > budget:
                g.db.close()
                g.pop("db", None)
                raise RuntimeError("SQLite file already exceeds the teaching database limit.")
    return g.db


def close_db(_error=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_app(app):
    app.teardown_appcontext(close_db)
    # One lock also keeps commit order and WebSocket publication order aligned.
    app.extensions["sample_lock"] = threading.RLock()
    app.extensions["sample_counts"] = {}
    Path(app.config["DATABASE"]).resolve().parent.mkdir(parents=True, exist_ok=True)
    with app.app_context():
        db = get_db()
        journal = app.config.get("DATABASE_JOURNAL", "WAL")
        if journal not in ("WAL", "DELETE"):
            raise ValueError("Unsupported SQLite journal mode.")
        db.execute(f"PRAGMA journal_mode = {journal}")
        legacy_columns = {"id", "device", "sensor", "acc_x", "acc_y", "acc_z", "timestamp", "received_at"}
        gyro_columns = {"gyro_x", "gyro_y", "gyro_z"}
        expected = legacy_columns | gyro_columns
        # Serialize schema inspection and migration with writers. Never relabel old
        # six-axis records as QMA6100P data or silently discard a nonempty legacy DB.
        # SQLite cannot alter a CHECK in place. Disable cascades on this
        # migration connection only, before BEGIN, and check all references
        # before committing the replacement of the parent table.
        upgrading = db.execute("PRAGMA user_version").fetchone()[0] < SCHEMA_VERSION
        if upgrading:
            db.execute("PRAGMA foreign_keys = OFF")
        db.execute("BEGIN IMMEDIATE")
        try:
            column_info = db.execute("PRAGMA table_info(sensor_data)").fetchall()
            columns = {row[1] for row in column_info}
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise RuntimeError("Database schema is newer than this server; migration stopped.")
            types = {"id": "INTEGER", "device": "TEXT", "sensor": "TEXT", "timestamp": "TEXT",
                     "acc_x": "REAL", "acc_y": "REAL", "acc_z": "REAL", "received_at": "REAL",
                     "gyro_x": "REAL", "gyro_y": "REAL", "gyro_z": "REAL"}
            known = (columns == legacy_columns and version == 2) or (columns == expected and 3 <= version <= SCHEMA_VERSION)
            known = known and all(
                row[2].upper() == types.get(row[1])
                and row[3] == int(row[1] not in gyro_columns | {"id"})
                and row[4] is None and row[5] == int(row[1] == "id")
                for row in column_info
            )
            if columns:
                table_sql = db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='sensor_data'").fetchone()[0]
                known = known and "check(sensor='qma6100p')" in "".join(table_sql.lower().split())
            if columns and not known:
                if db.execute("SELECT COUNT(*) FROM sensor_data").fetchone()[0]:
                    raise RuntimeError("Legacy sensor_data is not empty; migration stopped without changing data. Back up and review the legacy database first.")
                db.execute("DROP TABLE sensor_data")
                columns = set()
            if columns == legacy_columns:
                # SQLite adds nullable columns in place: existing ids and readings
                # are untouched, and unavailable gyroscope readings remain NULL.
                for axis in ("gyro_x", "gyro_y", "gyro_z"):
                    db.execute(f"ALTER TABLE sensor_data ADD COLUMN {axis} REAL")
                columns = expected
            db.execute("""
            CREATE TABLE IF NOT EXISTS sensor_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device TEXT NOT NULL,
                sensor TEXT NOT NULL CHECK(sensor = 'QMA6100P'),
                acc_x REAL NOT NULL,
                acc_y REAL NOT NULL,
                acc_z REAL NOT NULL,
                timestamp TEXT NOT NULL,
                received_at REAL NOT NULL,
                gyro_x REAL,
                gyro_y REAL,
                gyro_z REAL
            )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_sensor_device_id ON sensor_data(device, id)")
            db.execute("""CREATE TABLE IF NOT EXISTS sample_delivery (
                sample_id INTEGER PRIMARY KEY REFERENCES sensor_data(id),
                device TEXT NOT NULL, observation_id TEXT NOT NULL,
                mode TEXT NOT NULL CHECK(mode IN ('live', 'backfill')),
                UNIQUE(device, observation_id)
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_delivery_device_mode ON sample_delivery(device, mode, sample_id)")
            db.execute("""CREATE TABLE IF NOT EXISTS delivery_status (
                device TEXT PRIMARY KEY, received_at REAL NOT NULL, status_json TEXT NOT NULL
            )""")
            db.execute("""
                CREATE TABLE IF NOT EXISTS image_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL UNIQUE,
                    device TEXT NOT NULL,
                    capture_time REAL NOT NULL,
                    received_at REAL NOT NULL,
                    path TEXT UNIQUE,
                    sha256 TEXT NOT NULL,
                    byte_length INTEGER NOT NULL,
                    width INTEGER NOT NULL,
                    height INTEGER NOT NULL,
                    retain_until REAL NOT NULL,
                    purged_at REAL
                )
            """)
            # Extend the existing task table atomically. Preserve every old ID,
            # result and RUNNING deadline; sensor_data is not rebuilt or reset.
            task_columns = {row[1] for row in db.execute("PRAGMA table_info(tasks)")}
            migrating_tasks = bool(task_columns and version < 10)
            if migrating_tasks:
                fields = "id, request_id, device, action, status, created_at, sent_at, finished_at, error, result_sample_id"
                if "result_image_id" in task_columns:
                    fields += ", result_image_id, interaction_request_id"
                if task_columns != set(fields.split(", ")):
                    raise RuntimeError("Unrecognized task columns; migration stopped.")
                sequence = db.execute("SELECT seq FROM sqlite_sequence WHERE name='tasks'").fetchone()
            target = "tasks_v10" if migrating_tasks else "IF NOT EXISTS tasks"
            db.execute(f"""
            CREATE TABLE {target} (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id TEXT NOT NULL UNIQUE,
                device TEXT NOT NULL,
                action TEXT NOT NULL CHECK(action IN ('capture_once', 'image_capture')),
                status TEXT NOT NULL CHECK(status IN
                    ('PENDING', 'SENT', 'RUNNING', 'SUCCESS', 'FAILED', 'TIMEOUT', 'CANCELLED')),
                created_at REAL NOT NULL,
                sent_at REAL,
                finished_at REAL,
                error TEXT,
                result_sample_id INTEGER UNIQUE REFERENCES sensor_data(id),
                result_image_id INTEGER UNIQUE REFERENCES image_records(id),
                interaction_request_id TEXT,
                CHECK(sent_at IS NULL OR sent_at >= created_at),
                CHECK(finished_at IS NULL OR finished_at >= COALESCE(sent_at, created_at)),
                CHECK(status NOT IN ('SENT', 'RUNNING', 'SUCCESS') OR sent_at IS NOT NULL),
                CHECK(status <> 'PENDING' OR sent_at IS NULL),
                CHECK((status IN ('SUCCESS', 'FAILED', 'TIMEOUT', 'CANCELLED')) = (finished_at IS NOT NULL)),
                CHECK((status = 'SUCCESS') = (result_sample_id IS NOT NULL OR result_image_id IS NOT NULL)),
                CHECK(result_sample_id IS NULL OR action = 'capture_once'),
                CHECK(result_image_id IS NULL OR action = 'image_capture'),
                CHECK((status IN ('FAILED', 'TIMEOUT')) = (error IS NOT NULL))
            )
            """)
            if migrating_tasks:
                db.execute(f"INSERT INTO tasks_v10 ({fields}) SELECT {fields} FROM tasks")
                db.execute("DROP TABLE tasks")
                db.execute("ALTER TABLE tasks_v10 RENAME TO tasks")
                if sequence:
                    db.execute("UPDATE sqlite_sequence SET seq=MAX(seq, ?) WHERE name='tasks'", (sequence[0],))
            db.execute("CREATE INDEX IF NOT EXISTS idx_tasks_device_status_id ON tasks(device, status, id)")
            # Keep tasks and its public timestamps unchanged. RUNNING needs its
            # own durable start time so the 60-second deadline survives restarts.
            db.execute("""
            CREATE TABLE IF NOT EXISTS task_running_times (
                request_id TEXT PRIMARY KEY REFERENCES tasks(request_id) ON DELETE CASCADE,
                started_at REAL NOT NULL
            )
            """)
            if version < 5:
                # Older databases never recorded entry into RUNNING. Give those
                # in-flight tasks a full grace period from this migration.
                db.execute("""
                    INSERT OR IGNORE INTO task_running_times (request_id, started_at)
                    SELECT request_id, MAX(?, sent_at) FROM tasks WHERE status = 'RUNNING'
                """, (time.time(),))
            # Week 8 is additive: original predictions are immutable. Feedback
            # references them separately, including the task created by a retake.
            db.execute("""CREATE TABLE IF NOT EXISTS vision_inferences (
                inference_id TEXT PRIMARY KEY,
                request_id TEXT NOT NULL,
                image_record_id INTEGER NOT NULL REFERENCES image_records(id),
                image_task_id TEXT NOT NULL REFERENCES tasks(request_id),
                device TEXT NOT NULL,
                capture_time REAL NOT NULL,
                image_sha256 TEXT NOT NULL,
                image_path TEXT NOT NULL,
                model_name TEXT NOT NULL,
                model_version TEXT NOT NULL,
                inference_time REAL NOT NULL,
                label TEXT,
                score REAL,
                status TEXT NOT NULL CHECK(status IN ('accepted', 'unknown', 'failed')),
                reason TEXT NOT NULL,
                policy_json TEXT NOT NULL,
                raw_json TEXT NOT NULL,
                UNIQUE(request_id, image_record_id)
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS vision_feedback (
                feedback_id TEXT PRIMARY KEY,
                inference_id TEXT NOT NULL REFERENCES vision_inferences(inference_id),
                kind TEXT NOT NULL CHECK(kind IN ('correction', 'retake')),
                original_label TEXT,
                original_score REAL,
                corrected_label TEXT,
                feedback_time REAL NOT NULL,
                request_id TEXT,
                new_task_id TEXT UNIQUE REFERENCES tasks(request_id),
                CHECK((kind = 'correction' AND corrected_label IS NOT NULL AND new_task_id IS NULL)
                    OR (kind = 'retake' AND corrected_label IS NULL AND new_task_id IS NOT NULL))
            )""")
            install_observations(db)
            if upgrading and db.execute("PRAGMA foreign_key_check").fetchone():
                raise RuntimeError("Invalid foreign key during migration; database changes rolled back.")
            db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            if upgrading:
                db.execute("PRAGMA foreign_keys = ON")


def expire_tasks(db, now, request_id=None):
    """Run inside a writer transaction, for one command or the periodic sweep."""
    scope = "AND t.request_id = :id" if request_id is not None else ""
    rows = db.execute(f"""
        SELECT t.request_id, t.status
        FROM tasks AS t LEFT JOIN task_running_times AS r ON r.request_id = t.request_id
        WHERE ((t.status = 'PENDING' AND t.created_at <= :pending)
            OR (t.status = 'SENT' AND t.sent_at < :sent)
            OR (t.status = 'RUNNING' AND COALESCE(r.started_at, t.sent_at) < :running))
        {scope}
    """, {"id": request_id, "pending": now - PENDING_COMMAND_SECONDS,
          "sent": now - 30, "running": now - 60}).fetchall()
    for rid, status in rows:
        reason = "command_expired_before_dispatch" if status == "PENDING" else "task timeout"
        db.execute("""UPDATE tasks SET status='TIMEOUT', finished_at=?, error=?
                      WHERE request_id=? AND status=?""", (now, reason, rid, status))
    return [tuple(row) for row in rows]


def begin_task_write(db, request_id):
    """Close the gap between sweeps before accepting a receipt, cancel or result."""
    db.execute("BEGIN IMMEDIATE")
    if request_id is not None and expire_tasks(db, time.time(), request_id):
        # This is the first write. Persist only TIMEOUT even though the late
        # operation itself returns a conflict and its context manager rolls back.
        db.commit()
        raise TaskConflict("Task deadline has passed.")


def insert_sample(sample, received_at, *, return_created=False):
    db = get_db()
    # The context manager commits on success and rolls back on failure.
    with current_app.extensions["sample_lock"]:
        with db:
            request_id = sample.get("request_id")
            begin_task_write(db, request_id)
            observation_id = sample.get("observation_id")
            if observation_id:
                saved = db.execute("""SELECT sensor_data.* FROM sensor_data JOIN sample_delivery d
                    ON d.sample_id = sensor_data.id WHERE d.device = ? AND d.observation_id = ?""",
                    (sample["device"], observation_id)).fetchone()
                if saved:
                    fields = ("sensor", "acc_x", "acc_y", "acc_z", "timestamp", "gyro_x", "gyro_y", "gyro_z")
                    if any(saved[key] != sample.get(key) for key in fields):
                        raise TaskConflict("Observation identifier already received with different data.")
                    return (saved["id"], False) if return_created else saved["id"]
            task = None
            if request_id is not None:
                task = db.execute("SELECT * FROM tasks WHERE request_id = ?", (request_id,)).fetchone()
                if task is None:
                    raise LookupError("Task not found.")
                if task["device"] != sample["device"]:
                    raise TaskConflict("Task belongs to another device.")
                if task["action"] != "capture_once":
                    raise TaskConflict("An image task cannot be completed by a sensor sample.")
                if task["status"] == "SUCCESS":
                    saved = db.execute("SELECT * FROM sensor_data WHERE id = ?", (task["result_sample_id"],)).fetchone()
                    fields = ("device", "sensor", "acc_x", "acc_y", "acc_z", "timestamp", "gyro_x", "gyro_y", "gyro_z")
                    if saved is None or any(saved[key] != sample.get(key) for key in fields):
                        raise TaskConflict("Task already completed with different data.")
                    return (saved["id"], False) if return_created else saved["id"]
                if task["status"] != "RUNNING":
                    raise TaskConflict("A task upload requires RUNNING status.")
            previous = db.execute(
                "SELECT id FROM sensor_data WHERE device = ? ORDER BY id DESC LIMIT 1",
                (sample["device"],),
            ).fetchone()
            previous_id = previous[0] if previous else None
            cursor = db.execute("""
                INSERT INTO sensor_data
                    (device, sensor, acc_x, acc_y, acc_z, timestamp, received_at,
                     gyro_x, gyro_y, gyro_z)
                VALUES (:device, :sensor, :acc_x, :acc_y, :acc_z,
                        :timestamp, :received_at, :gyro_x, :gyro_y, :gyro_z)
            """, {"gyro_x": None, "gyro_y": None, "gyro_z": None, **sample, "received_at": received_at})
            if observation_id:
                db.execute("INSERT INTO sample_delivery VALUES (?, ?, ?, ?)",
                           (cursor.lastrowid, sample["device"], observation_id, sample["delivery_mode"]))
            if task is not None:
                # Commit the new reading and its task result together; failures
                # below roll back both, before counters or telemetry are updated.
                db.execute("""
                    UPDATE tasks SET status = 'SUCCESS', result_sample_id = ?, finished_at = ?, error = NULL
                    WHERE request_id = ? AND status = 'RUNNING'
                """, (cursor.lastrowid, max(received_at, task["sent_at"]), request_id))
            cached = current_app.extensions["sample_counts"].get(sample["device"])
            total = cached[1] + 1 if cached and cached[0] == previous_id else db.execute(
                "SELECT COUNT(*) FROM sensor_data WHERE device = ?", (sample["device"],)
            ).fetchone()[0]
        # Update only after a successful commit. Refresh from SQLite when another
        # writer has advanced the latest id; normal uploads never rescan history.
        current_app.extensions["sample_counts"][sample["device"]] = (cursor.lastrowid, total)
    return (cursor.lastrowid, True) if return_created else cursor.lastrowid


def get_latest(device):
    db = get_db()
    # Both reads share one snapshot, so the count matches the returned latest row.
    with current_app.extensions["sample_lock"]:
        db.execute("BEGIN")
        try:
            row = db.execute(f"""SELECT sensor_data.*, {DELIVERY_FIELDS} FROM sensor_data {DELIVERY_JOIN}
                WHERE sensor_data.device = ? AND {LIVE_ROW} ORDER BY id DESC LIMIT 1""", (device,)).fetchone()
            latest_id = db.execute("SELECT MAX(id) FROM sensor_data WHERE device = ?", (device,)).fetchone()[0]
            cached = current_app.extensions["sample_counts"].get(device)
            total = cached[1] if cached and cached[0] == latest_id else db.execute(
                "SELECT COUNT(*) FROM sensor_data WHERE device = ?", (device,)
            ).fetchone()[0]
            current_app.extensions["sample_counts"][device] = (latest_id, total)
        finally:
            db.rollback()
    return row, total


def get_history(device, limit, after_id=None, *, live_only=False):
    db = get_db()
    where = f"sensor_data.device = ?{' AND ' + LIVE_ROW if live_only else ''}"
    select = f"SELECT sensor_data.*, {DELIVERY_FIELDS} FROM sensor_data {DELIVERY_JOIN} WHERE {where}"
    if after_id is None:
        rows = db.execute(
            f"{select} ORDER BY id DESC LIMIT ?",
            (device, limit),
        ).fetchall()
        return list(reversed(rows)), False
    rows = db.execute(
        f"{select} AND id > ? ORDER BY id ASC LIMIT ?",
        (device, after_id, limit + 1),
    ).fetchall()
    return rows[:limit], len(rows) > limit
