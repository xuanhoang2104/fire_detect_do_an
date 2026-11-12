"""Luu ket qua cac lan chay vao SQLite (runs/detect/app/firewatch.db).

Worker (ghi) va web app (doc) la 2 tien trinh rieng, moi ben mo ket noi rieng.
Che do WAL cho phep doc trong khi tien trinh kia dang ghi ma khong bi khoa.

⚠️ Cot `source` chi chua URL DA CHE mat khau (redact) - khong bao gio ghi mat khau camera.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,            -- video | live
    source TEXT NOT NULL,
    model TEXT NOT NULL,
    decider TEXT NOT NULL,
    conf REAL NOT NULL,
    out_dir TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'running',  -- running | done | stopped | error
    pid INTEGER,                   -- tien trinh worker (phat hien worker chet dot ngot)
    started_at REAL NOT NULL,
    ended_at REAL,
    frames INTEGER DEFAULT 0,
    yolo_frames INTEGER DEFAULT 0,
    fps REAL,
    mean_latency_ms REAL,
    summary_json TEXT
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES runs(id),
    t_video REAL,                  -- giay trong video (video) / giay tu luc bat dau (live)
    ts REAL NOT NULL,              -- gio that (epoch)
    level TEXT NOT NULL,           -- safe | suspicious | danger | camera_lost | camera_ip
    fire_ratio REAL,
    smoke_ratio REAL,
    max_conf REAL,
    snapshot_path TEXT,            -- tuong doi so voi out_dir cua lan chay
    latency_ms REAL,
    note TEXT,
    notified INTEGER DEFAULT 0,    -- phan 4: da gui Telegram
    acked_at REAL                  -- phan 4: nguoi dung bam "Da xem"
);
CREATE TABLE IF NOT EXISTS minute_stats (
    run_id INTEGER NOT NULL REFERENCES runs(id),
    minute INTEGER NOT NULL,
    frames INTEGER NOT NULL,
    fire_frames INTEGER NOT NULL,
    smoke_frames INTEGER NOT NULL,
    PRIMARY KEY (run_id, minute)
);
CREATE INDEX IF NOT EXISTS idx_events_run ON events(run_id);
"""

_RUN_FIELDS = {"pid", "status", "ended_at", "frames", "yolo_frames", "fps", "mean_latency_ms", "summary_json"}


def _locked(method):
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    wrapper.__name__, wrapper.__doc__ = method.__name__, method.__doc__
    return wrapper


class Store:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), timeout=10, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        # Web app dung 1 ket noi cho nhieu luong (threadpool FastAPI) -> khoa de commit cua luong nay
        # khong chen vao giua thao tac ghi cua luong khac
        self._lock = threading.RLock()
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript(_SCHEMA)
        cols = {r["name"] for r in self._conn.execute("PRAGMA table_info(runs)")}
        if "pid" not in cols:  # CSDL tao truoc khi co cot pid
            self._conn.execute("ALTER TABLE runs ADD COLUMN pid INTEGER")
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    # ---- runs ----
    @_locked
    def create_run(self, *, kind: str, source: str, model: str, decider: str, conf: float,
                   out_dir: str) -> int:
        cur = self._conn.execute(
            "INSERT INTO runs (kind, source, model, decider, conf, out_dir, started_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (kind, source, model, decider, conf, out_dir, time.time()))
        self._conn.commit()
        return int(cur.lastrowid)

    @_locked
    def update_run(self, run_id: int, **fields) -> None:
        if "summary" in fields:
            fields["summary_json"] = json.dumps(fields.pop("summary"), ensure_ascii=False)
        unknown = set(fields) - _RUN_FIELDS
        if unknown:
            raise ValueError(f"Cot khong hop le: {sorted(unknown)}")
        if not fields:
            return
        cols = ", ".join(f"{k} = ?" for k in fields)
        self._conn.execute(f"UPDATE runs SET {cols} WHERE id = ?", (*fields.values(), run_id))
        self._conn.commit()

    @_locked
    def set_pid_if_missing(self, run_id: int, pid: int) -> None:
        """Server ghi pid tien trinh no khoi dong, CHI khi worker chua tu ghi pid that cua minh
        (python.exe trong .venv la launcher, pid cua no khac pid worker that)."""
        self._conn.execute("UPDATE runs SET pid = ? WHERE id = ? AND pid IS NULL", (pid, run_id))
        self._conn.commit()

    def finish_run(self, run_id: int, *, status: str, **fields) -> None:
        self.update_run(run_id, status=status, ended_at=time.time(), **fields)

    @_locked
    def get_run(self, run_id: int) -> dict | None:
        row = self._conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        return _run_dict(row) if row else None

    @_locked
    def active_run(self) -> dict | None:
        row = self._conn.execute(
            "SELECT * FROM runs WHERE status = 'running' ORDER BY id DESC LIMIT 1").fetchone()
        return _run_dict(row) if row else None

    @_locked
    def list_runs(self, limit: int = 50) -> list[dict]:
        rows = self._conn.execute(
            "SELECT r.*, (SELECT COUNT(*) FROM events e WHERE e.run_id = r.id) AS n_events "
            "FROM runs r ORDER BY r.id DESC LIMIT ?", (limit,)).fetchall()
        return [_run_dict(r) for r in rows]

    # ---- events ----
    @_locked
    def add_event(self, run_id: int, *, level: str, t_video: float | None = None,
                  fire_ratio: float | None = None, smoke_ratio: float | None = None,
                  max_conf: float | None = None, snapshot_path: str | None = None,
                  latency_ms: float | None = None, note: str | None = None) -> int:
        cur = self._conn.execute(
            "INSERT INTO events (run_id, t_video, ts, level, fire_ratio, smoke_ratio, max_conf, "
            "snapshot_path, latency_ms, note) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (run_id, t_video, time.time(), level, fire_ratio, smoke_ratio, max_conf,
             snapshot_path, latency_ms, note))
        self._conn.commit()
        return int(cur.lastrowid)

    @_locked
    def list_recent_events(self, since: float, limit: int) -> list[dict]:
        rows = self._conn.execute(
            "SELECT e.*, r.kind AS run_kind, r.source AS run_source, r.out_dir AS run_out_dir "
            "FROM events e JOIN runs r ON r.id = e.run_id WHERE e.ts >= ? ORDER BY e.ts DESC, e.id DESC LIMIT ?",
            (since, limit)).fetchall()
        return [dict(r) for r in rows]

    @_locked
    def list_events(self, run_id: int) -> list[dict]:
        rows = self._conn.execute("SELECT * FROM events WHERE run_id = ? ORDER BY id", (run_id,)).fetchall()
        return [dict(r) for r in rows]

    # ---- minute_stats ----
    @_locked
    def save_minutes(self, run_id: int, minutes: dict[int, list[int]]) -> None:
        """minutes: {phut: [so_khung, khung_co_lua, khung_co_khoi]} - ghi de neu phut da co."""
        self._conn.executemany(
            "INSERT OR REPLACE INTO minute_stats (run_id, minute, frames, fire_frames, smoke_frames) "
            "VALUES (?, ?, ?, ?, ?)",
            [(run_id, m, *v) for m, v in minutes.items()])
        self._conn.commit()

    @_locked
    def list_minutes(self, run_id: int) -> list[dict]:
        rows = self._conn.execute(
            "SELECT minute, frames, fire_frames, smoke_frames FROM minute_stats "
            "WHERE run_id = ? ORDER BY minute", (run_id,)).fetchall()
        return [dict(r) for r in rows]


def _run_dict(row: sqlite3.Row) -> dict:
    d = dict(row)
    raw = d.pop("summary_json", None)
    d["summary"] = json.loads(raw) if raw else {}
    return d
