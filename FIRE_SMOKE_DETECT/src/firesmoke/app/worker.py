"""Tien trinh xu ly (worker) cua 1 lan chay: video kiem thu hoac giam sat truc tiep camera.

Chay trong TIEN TRINH RIENG (scripts/run_pipeline.py) de web app loi/khoi dong lai thi giam sat
van tiep tuc. Lien lac voi web app qua file trong live_dir (runs/detect/app/_live/):
    latest.jpg   - khung hinh moi nhat da ve box (~5 lan/giay, ghi de nguyen tu)
    status.json  - trang thai, tien do, muc hien tai, fps...
    control-*.json - hang doi lenh tu web app/Telegram: {"run_id", "cmd": "stop"|"ack"|"set_ip", ...}
Ket qua: out_dir/annotated.mp4 (live: video/<gio>.mp4, cat theo gio), events/*.jpg, summary.json
+ SQLite (Store).

Mat camera khi giam sat truc tiep: thu ket noi lai cung IP -> khong duoc thi tu do lai (discovery)
-> thay camera (da xac minh bang mat khau da luu) o IP moi thi ket noi lai; khong thay thi trang thai
"camera_lost" va thu lai moi `lost_retry_sec`.
"""

from __future__ import annotations

import json
import logging
import os
import queue
import re
import threading
import time
import traceback
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from firesmoke.camera import discovery
from firesmoke.camera.rtsp_client import RtspClient, RtspConfig, redact
from firesmoke.cascade.pipeline import CascadePipeline, CascadeResult
from firesmoke.decision.base import Level

logger = logging.getLogger(__name__)

# BGR. Cung bang mau voi giao dien web (web/ui/src/alert/levels.ts)
LEVEL_COLORS = {None: (112, 101, 93), Level.SAFE: (110, 118, 15),
                Level.SUSPICIOUS: (0, 169, 242), Level.DANGER: (24, 35, 180)}
LEVEL_TEXT_COLORS = {None: (255, 255, 255), Level.SAFE: (255, 255, 255),
                     Level.SUSPICIOUS: (33, 29, 26), Level.DANGER: (255, 255, 255)}
BOX_COLORS = {"fire": (40, 40, 230), "smoke": (224, 224, 224)}


@dataclass
class Job:
    run_id: int
    kind: str                 # "video": chay 1 lan het nguon | "live": camera, tu do lai khi mat
    source: str               # duong dan file / URL RTSP that (co mat khau - KHONG ghi ra log)
    out_dir: Path
    live_dir: Path
    target_fps: float = 10.0
    width: int = 640          # thu nho ve chieu rong nay, giu ti le khung
    preview_interval_sec: float = 0.2
    status_interval_sec: float = 0.5
    lost_retry_sec: float = 60.0
    segment_sec: float = 3600.0   # live: cat video ket qua moi gio (tien trinh chet chi mat 1 doan)
    # 30/11: file video phat DUNG toc do that (khong nhanh hon dong ho); xu ly cham hon thi khong cho them.
    # False = xu ly nhanh nhat co the (chay hang loat). Khong anh huong ket qua: timestamp van lay theo video.
    realtime: bool = False


# ---------------------------------------------------------------- tien ich file

def new_out_dir(out_root: Path, source_name: str) -> Path:
    """runs/detect/app/<YYYYmmdd_HHMMSS>_<nguon> (ten nguon chi giu ky tu an toan)."""
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", source_name)[:40].strip("_") or "run"
    return out_root / f"{time.strftime('%Y%m%d_%H%M%S')}_{safe}"


def _atomic_write(path: Path, data: bytes, retries: int = 1) -> None:
    """Ghi file tam roi doi ten - ben doc khong bao gio thay file ghi do dang.

    Windows: os.replace that bai neu ben kia dang mo file -> thu lai `retries` lan roi bo qua
    (khung xem truoc: 1 lan, lan sau ghi tiep; trang thai cuoi cung: thu nhieu lan).
    """
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    for _ in range(retries):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.02)


def _control_files(live_dir: Path) -> list[Path]:
    """control.json (kieu cu) truoc, roi hang doi control-<ns>-<luong>.json theo thu tu ghi."""
    legacy = live_dir / "control.json"
    return ([legacy] if legacy.exists() else []) + sorted(live_dir.glob("control-*.json"))


_control_lock = threading.Lock()
_control_last_ns = 0


def write_control(live_dir: Path, cmd: dict) -> bool:
    """Gui lenh cho worker (web app, bot Telegram dung chung). Moi lenh 1 file -> khong de nhau.
    False neu khong ghi duoc."""
    global _control_last_ns
    with _control_lock:  # dong ho Windows nhay ~15.6 ms: ep khoa tang dan -> 2 lenh lien tiep khong trung ten
        _control_last_ns = ns = max(time.time_ns(), _control_last_ns + 1)
    name = f"control-{ns:020d}-{threading.get_ident()}.json"
    tmp = live_dir / f"ctl.{os.getpid()}.{threading.get_ident()}.tmp"   # web app va worker cung ghi
    try:
        tmp.write_text(json.dumps(cmd), encoding="utf-8")
        for attempt in range(4):   # Windows: file dang bi mo (antivirus...) -> thu lai 3 lan, moi lan 0,05 s
            try:
                os.replace(tmp, live_dir / name)
                return True
            except PermissionError:
                if attempt == 3:
                    raise
                time.sleep(0.05)
    except OSError:
        tmp.unlink(missing_ok=True)
        return False


def pending_controls(live_dir: Path) -> list[dict]:
    out = []
    for p in _control_files(live_dir):
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            pass
    return out


def read_control(live_dir: Path, run_id: int) -> dict | None:
    """Lay lenh CU NHAT danh cho run_id va xoa no; lenh cua lan chay khac (cu) bi xoa; lenh sau giu lai."""
    taken = live_dir / f"control.taken.{threading.get_ident()}.json"
    for path in _control_files(live_dir):
        try:
            os.replace(path, taken)   # doi ten truoc khi doc: khong doc file dang ghi do
        except OSError:
            return None   # dang ghi / dang mo -> lenh van nguyen cho, doc lai lan sau
        try:
            cmd = json.loads(taken.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return None   # file hong -> bo
        except OSError:
            try:
                os.replace(taken, path)   # tra lai hang doi, khong mat lenh
            except OSError:
                pass
            return None
        finally:
            try:
                taken.unlink()
            except OSError:
                pass
        if cmd.get("run_id") == run_id:
            return cmd
    return None


def fit_width(frame: np.ndarray, width: int) -> np.ndarray:
    h, w = frame.shape[:2]
    if w <= width:
        return frame
    return cv2.resize(frame, (width, round(h * width / w)), interpolation=cv2.INTER_AREA)


def draw(frame: np.ndarray, result: CascadeResult, t_rel: float, fps: float) -> np.ndarray:
    out = frame.copy()
    for d in result.detections:
        x1, y1, x2, y2 = (int(v) for v in d.bbox_xyxy)
        color = BOX_COLORS.get(d.cls_name, (200, 200, 200))
        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
        cv2.putText(out, f"{d.cls_name} {d.confidence:.2f}", (x1, max(12, y1 - 4)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA)
    level = result.level
    label = level.label.upper() if level is not None else "WARMING UP"
    d = result.decision
    if d is not None and d.latched and d.observed is not Level.DANGER:
        label += " (LATCHED)"  # dang chot: hien tai khong con thay du lua
    cv2.rectangle(out, (0, 0), (out.shape[1], 22), LEVEL_COLORS[level], -1)
    m, s = divmod(int(t_rel), 60)
    text = f"{label}  t={m:02d}:{s:02d}  {fps:4.1f} fps  {'YOLO' if result.gate_triggered else 'gate'}"
    cv2.putText(out, text, (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, LEVEL_TEXT_COLORS[level], 1, cv2.LINE_AA)
    return out


# ---------------------------------------------------------------- ghi ket qua

class _Recorder:
    """Gom moi thu ghi ra: video, anh su kien, SQLite, latest.jpg, status.json."""

    def __init__(self, job: Job, store, pipeline: CascadePipeline, duration_sec: float | None,
                 out_fps: float):
        self.job, self.store, self.pipeline = job, store, pipeline
        self.duration_sec = duration_sec
        self.out_fps = out_fps
        self.events_dir = job.out_dir / "events"
        self.events_dir.mkdir(parents=True, exist_ok=True)
        job.live_dir.mkdir(parents=True, exist_ok=True)

        self.t_first: float | None = None
        self.t_rel = 0.0
        self.wall_start = time.monotonic()
        self.frames = 0
        self.minutes: dict[int, list[int]] = {}
        self.max_level = Level.SAFE
        self.first_alert_t: float | None = None
        self.n_events = 0
        self.last_decision = None
        self.last_frame: dict | None = None  # so lieu cac tang cua khung gan nhat
        self.camera_ip = discovery.ip_of(job.source) if job.kind == "live" else None
        self.state = "running"
        self.message = ""

        self._writer: cv2.VideoWriter | None = None
        self._segment_start = 0.0
        self._last_preview = 0.0
        self._last_status = 0.0
        self._last_minutes_save = time.monotonic()
        self._dirty_minutes: set[int] = set()
        self.alerter = None                 # TelegramAlerter (chi phien truc tiep) hoac None
        self._camera_lost_notified = False
        self._frame_size: tuple[int, int] | None = None

    # ---- video ket qua
    def _video_path(self) -> Path:
        if self.job.kind != "live":
            return self.job.out_dir / "annotated.mp4"
        (self.job.out_dir / "video").mkdir(exist_ok=True)
        return self.job.out_dir / "video" / f"{time.strftime('%Y%m%d_%H%M%S')}.mp4"

    def _write_video(self, frame: np.ndarray) -> None:
        now = time.monotonic()
        size = (frame.shape[1], frame.shape[0])
        new_segment = self.job.kind == "live" and now - self._segment_start >= self.job.segment_sec
        if self._writer is not None and (new_segment or size != self._frame_size):
            # doi do phan giai (camera ket noi lai o che do khac) -> VideoWriter cu se am tham bo khung
            self._writer.release()
            self._writer = None
        if self._writer is None:
            h, w = frame.shape[:2]
            path = self._video_path()
            if path.exists():  # video (khong phai live) doi kich thuoc giua chung -> file thu 2
                path = path.with_name(f"{path.stem}_{time.strftime('%H%M%S')}{path.suffix}")
            self._writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), self.out_fps, (w, h))
            self._frame_size = size
            self._segment_start = now
        self._writer.write(frame)

    # ---- moi khung
    def on_frame(self, frame: np.ndarray, result: CascadeResult, timestamp: float) -> None:
        if self.t_first is None:
            self.t_first = timestamp
        if self.state != "running":  # khung dau tien sau khi ket noi (lai) duoc
            self.state, self.message = "running", ""
            if self._camera_lost_notified and self.alerter is not None:
                self.alerter.camera_back(self.camera_ip)
            self._camera_lost_notified = False
        self.t_rel = timestamp - self.t_first if self.job.kind == "live" else timestamp
        self.frames += 1
        self.last_frame = {"gate": bool(result.gate_triggered), "n_det": len(result.detections),
                           "tier0_ms": round(result.tier0_ms, 1), "tier1_ms": round(result.tier1_ms, 1),
                           "tier2_ms": round(result.tier2_ms, 1)}
        if result.decision is not None:
            self.last_decision = result.decision

        has_fire = any(d.cls_name == "fire" for d in result.detections)
        has_smoke = any(d.cls_name == "smoke" for d in result.detections)
        minute = int(self.t_rel // 60)
        self._dirty_minutes.add(minute)
        row = self.minutes.setdefault(minute, [0, 0, 0])
        row[0] += 1
        row[1] += has_fire
        row[2] += has_smoke

        annotated = draw(frame, result, self.t_rel, self.fps)
        self._write_video(annotated)

        if result.decision is not None and result.decision.changed:
            self._record_level_change(result, annotated)

        now = time.monotonic()
        if now - self._last_preview >= self.job.preview_interval_sec:
            ok, buf = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 80])
            if ok:
                _atomic_write(self.job.live_dir / "latest.jpg", buf.tobytes())
            self._last_preview = now
        if now - self._last_status >= self.job.status_interval_sec:
            self.write_status()
        if now - self._last_minutes_save >= 10:
            self._save_minutes()
            self._last_minutes_save = now

    def _save_minutes(self) -> None:
        """Chi ghi cac phut co thay doi (giam sat 24/7: khong ghi lai ca tuan moi 10 giay)."""
        if self._dirty_minutes:
            self.store.save_minutes(self.job.run_id, {m: self.minutes[m] for m in self._dirty_minutes})
            self._dirty_minutes.clear()
        for m in [m for m in self.minutes if m < int(self.t_rel // 60) - 1]:
            del self.minutes[m]  # phut cu da ghi xong, khong can giu trong bo nho

    def _record_level_change(self, result: CascadeResult, annotated: np.ndarray) -> None:
        d = result.decision
        name = f"{self.n_events:04d}_{int(self.t_rel):06d}s_{d.level.label}.jpg"
        cv2.imwrite(str(self.events_dir / name), annotated)
        self.store.add_event(
            self.job.run_id, level=d.level.label, t_video=round(self.t_rel, 2),
            fire_ratio=d.fire_ratio, smoke_ratio=d.smoke_ratio,
            max_conf=max((x.confidence for x in result.detections), default=None),
            snapshot_path=f"events/{name}", latency_ms=round(result.total_ms, 1), note=d.reason or None)
        self.n_events += 1
        if d.level > self.max_level:
            self.max_level = d.level
        if d.level > Level.SAFE and self.first_alert_t is None:
            self.first_alert_t = round(self.t_rel, 2)
        if self.alerter is not None and d.level is Level.SAFE:
            self.alerter.on_level("safe", None)
        elif self.alerter is not None:
            ok, buf = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 85])
            info = f"Lúc {time.strftime('%H:%M:%S')} · {d.reason}" if d.reason else f"Lúc {time.strftime('%H:%M:%S')}"
            self.alerter.on_level(d.level.label, buf.tobytes() if ok else None, info)

    def on_seek(self, t: float) -> None:
        """Da tua video toi giay t: hien vi tri moi ngay (khong doi khung dau tien); muc cu khong con gia tri."""
        self.t_rel = t
        self.last_decision = None
        self.write_status()

    def on_ack(self) -> None:
        """Bo muc da chot khoi trang thai ngay (khong doi khung tiep theo / camera ket noi lai)."""
        self.last_decision = None
        self.write_status()
        if self.alerter is not None:
            self.alerter.on_ack()

    def note_event(self, level: str, note: str) -> None:
        """Su kien khong phai muc canh bao: mat camera, camera doi IP."""
        self.store.add_event(self.job.run_id, level=level, t_video=round(self.t_rel, 2), note=note)
        self.n_events += 1
        if level == "camera_lost" and self.alerter is not None:
            self.alerter.camera_lost(self.camera_ip)
            self._camera_lost_notified = True

    # ---- trang thai
    @property
    def fps(self) -> float:
        elapsed = time.monotonic() - self.wall_start
        return self.frames / elapsed if elapsed > 0 else 0.0

    def write_status(self, _retries: int = 1, **extra) -> None:
        stats = self.pipeline.get_stats()
        d = self.last_decision
        progress = None
        if self.duration_sec:
            progress = min(1.0, self.t_rel / self.duration_sec)
        status = {
            "run_id": self.job.run_id, "kind": self.job.kind, "pid": os.getpid(),
            "state": self.state, "message": self.message, "heartbeat": time.time(),
            "t": round(self.t_rel, 1), "duration": self.duration_sec, "progress": progress,
            "frames": self.frames, "fps": round(self.fps, 1),
            "yolo_ratio": round(1 - stats["compute_saved"], 3) if self.frames else None,
            "mean_latency_ms": round(stats["mean_total_ms"], 1),
            "level": d.level.label if d else None,
            "observed": d.observed.label if d and d.observed is not None else None,
            "latched": bool(d and d.latched),
            "clear_for_sec": round(d.clear_for_sec, 1) if d and d.clear_for_sec is not None else None,
            "reason": d.reason if d else "",
            "fire_ratio": round(d.fire_ratio, 3) if d else None,
            "smoke_ratio": round(d.smoke_ratio, 3) if d else None,
            "max_level": self.max_level.label, "events": self.n_events,
            "camera_ip": self.camera_ip,
            "frame": self.last_frame,
            "telegram": None if self.alerter is None else (
                "loi: " + self.alerter.last_error if self.alerter.last_error else "on"),
        }
        status.update(extra)
        _atomic_write(self.job.live_dir / "status.json",
                      json.dumps(status, ensure_ascii=False).encode("utf-8"), retries=_retries)
        self._last_status = time.monotonic()

    def close(self, state: str, error: str | None = None) -> None:
        if self._writer is not None:
            self._writer.release()
            self._writer = None
        stats = self.pipeline.get_stats()
        summary = {
            "max_level": self.max_level.label, "first_alert_t": self.first_alert_t,
            "frames": self.frames, "yolo_frames": stats["tier1_runs"],
            "yolo_ratio": round(1 - stats["compute_saved"], 4) if self.frames else None,
            "mean_tier0_ms": round(stats["mean_tier0_ms"], 2),
            "mean_tier1_ms": round(stats["mean_tier1_ms"], 2),
            "mean_latency_ms": round(stats["mean_total_ms"], 2),
            "fps": round(self.fps, 2), "duration_sec": round(self.t_rel, 2), "events": self.n_events,
        }
        if error:
            summary["error"] = error
        self._save_minutes()
        self.store.finish_run(self.job.run_id, status=state, frames=self.frames,
                              yolo_frames=stats["tier1_runs"], fps=summary["fps"],
                              mean_latency_ms=summary["mean_latency_ms"], summary=summary)
        (self.job.out_dir / "summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        self.state = state
        self.message = error or ""
        self.write_status(progress=1.0 if state == "done" else None, _retries=50)


# ---------------------------------------------------------------- vong chay

def _probe_file(source: str, target_fps: float) -> tuple[float | None, float]:
    """(thoi luong giay, fps video ket qua) - giong cach RtspClient bo bot khung cua file."""
    cap = cv2.VideoCapture(source)
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    finally:
        cap.release()
    if not (0 < fps < 240):
        return None, target_fps
    step = max(1, round(fps / target_fps))
    return (count / fps if count > 0 else None), fps / step


def _prefetch(items, size: int):
    """Lay phan tu cua `items` o luong phu, giu toi da `size` phan tu cho san (loi o luong phu duoc nem lai o day).
    Dung de doc + thu nho khung video trong luc may chu xu ly khung truoc (27/11)."""
    q: queue.Queue = queue.Queue(maxsize=size)
    stop = threading.Event()
    done = object()

    def put(it) -> bool:
        while not stop.is_set():
            try:
                q.put(it, timeout=0.2)
                return True
            except queue.Full:
                continue
        return False

    def run() -> None:
        try:
            for it in items:
                if not put(it):
                    return
            put(done)
        except BaseException as exc:  # noqa: BLE001 - chuyen loi sang luong chinh
            put(exc)

    th = threading.Thread(target=run, name="frame-prefetch", daemon=True)
    th.start()
    try:
        while True:
            it = q.get()
            if it is done:
                return
            if isinstance(it, BaseException):
                raise it
            yield it
    finally:
        stop.set()
        th.join(timeout=2.0)


class _WriteBehind:
    """Goi `fn(*args)` o 1 luong phu theo dung thu tu nop (toi da `size` viec cho). Loi o luong phu duoc nem lai
    o lan submit / drain / close tiep theo. Dung de ghi ket qua khung trong luc may chu xu ly khung sau (27/11)."""

    def __init__(self, fn: Callable, size: int = 4):
        self._fn, self._q, self._err = fn, queue.Queue(maxsize=size), None
        self._th = threading.Thread(target=self._run, name="frame-writer", daemon=True)
        self._th.start()

    def _run(self) -> None:
        while True:
            args = self._q.get()
            try:
                if args is None:
                    return
                if self._err is None:
                    self._fn(*args)
            except BaseException as exc:  # noqa: BLE001 - giu loi, nem lai o luong chinh
                self._err = exc
            finally:
                self._q.task_done()

    def _raise(self) -> None:
        if self._err is not None:
            err, self._err = self._err, None
            raise err

    def submit(self, *args) -> None:
        self._raise()
        self._q.put(args)

    def drain(self) -> None:
        self._q.join()
        self._raise()

    def close(self) -> None:
        self._q.put(None)
        self._th.join()
        self._raise()


def _stream(job: Job, client: RtspClient, pipeline: CascadePipeline, rec: _Recorder):
    """Xu ly den khi het nguon (tra None) hoac co lenh (tra dict lenh).

    Video file (27/11): doc + thu nho khung o luong phu (doc truoc toi da 4 khung) va ghi ket qua khung o luong phu
    khac, trong luc may chu xu ly khung - cung thu tu khung, cung ket qua, nhanh hon.
    Camera truc tiep: giu tuan tu (khong xep hang khung cu lam tre canh bao; _run_live con dung `rec` o luong chinh)."""
    last_check = -1e9
    frames = ((fit_width(f, job.width), ts) for f, ts in client.stream())
    behind = None
    if job.kind == "video" and not job.source.startswith("rtsp://"):
        frames = _prefetch(frames, 4)
        behind = _WriteBehind(rec.on_frame, 4)
    pace = job.realtime and behind is not None and not job.source.strip().isdigit()
    clock0 = None   # (dong ho luc khung dau, timestamp khung dau) - dat lai moi lan vao _stream (sau khi tua)
    try:
        for frame, ts in frames:
            if pace:
                if clock0 is None:
                    clock0 = (time.monotonic(), ts)
                wait = clock0[0] + (ts - clock0[1]) - time.monotonic()
                if wait > 0:
                    time.sleep(wait)
                elif wait < -1.0:
                    clock0 = (time.monotonic(), ts)   # xu ly cham hon that > 1 s: khong "chay bu" lien tuc sau do
            now = time.monotonic()
            if now - last_check >= 0.5:
                last_check = now
                cmd = read_control(job.live_dir, job.run_id)
                if cmd is not None:
                    if behind is not None:
                        behind.drain()   # lenh ap dung sau khi cac khung truoc da ghi xong (nhu khi chay tuan tu)
                    if not _handle_ack(cmd, pipeline, rec):
                        return cmd
            result = pipeline.process_frame(frame, ts)
            if behind is None:
                rec.on_frame(frame, result, ts)
            else:
                behind.submit(frame, result, ts)
        return None
    finally:
        close = getattr(frames, "close", None)
        if close is not None:
            close()   # dung luong doc truoc TRUOC khi tua / dong nguon (khong de 2 luong cung doc 1 VideoCapture)
        if behind is not None:
            behind.close()


def _seekable(job: Job) -> bool:
    return job.kind == "video" and not job.source.startswith("rtsp://") and not job.source.strip().isdigit()


def _seek(cmd: dict, client: RtspClient, pipeline: CascadePipeline, rec: _Recorder) -> None:
    """Lenh "seek" (thanh tua cua tab Kiem thu video): nhay toi giay t va DAT LAI trang thai phat hien (Tier 0, vet, ban do
    do vat, muc chot - voi he thong nhom: POST /reset), vi trang thai cua doan cu khong con dung o doan moi."""
    try:
        t = client.seek(float(cmd.get("t", 0.0)))
    except (TypeError, ValueError):
        return
    pipeline.edge_gate.reset()
    pipeline.decider.reset()
    rec.on_seek(t)


def _handle_ack(cmd: dict, pipeline: CascadePipeline, rec: _Recorder) -> bool:
    """Lenh "ack" (nguoi xac nhan an toan) xu ly tai cho, khong ngat vong doc khung. True = da xu ly."""
    if cmd.get("cmd") != "ack":
        return False
    ack = getattr(pipeline.decider, "ack", None)
    if ack is not None:
        ack()
        rec.note_event("ack", "Người dùng xác nhận đã kiểm tra — an toàn")
        rec.on_ack()
    return True


def _wait_or_command(job: Job, rec: _Recorder, seconds: float,
                     pipeline: CascadePipeline | None = None) -> dict | None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        cmd = read_control(job.live_dir, job.run_id)
        if cmd is not None and not (pipeline is not None and _handle_ack(cmd, pipeline, rec)):
            return cmd
        rec.write_status()
        time.sleep(0.5)
    return None


def _run_live(job: Job, pipeline: CascadePipeline, rec: _Recorder,
              discover_fn: Callable, save_ip_fn: Callable) -> str:
    url = job.source
    lost_reported = False
    while True:
        rec.state, rec.message = "connecting", f"Đang kết nối camera {discovery.ip_of(url)}…"
        rec.write_status()
        cfg = RtspConfig(source=url, target_fps=job.target_fps, frame_size=None,
                         max_reconnect_attempts=2)
        client = RtspClient(cfg)
        try:
            cmd = _stream(job, client, pipeline, rec)
        except ConnectionError:
            cmd = None
        finally:
            client.close()

        if cmd is None:
            # mat camera (hoac luong ket thuc) -> do lai
            rec.state = "camera_lost"
            rec.message = "Mất kết nối camera — đang dò tìm lại trong mạng"
            rec.write_status()
            if not lost_reported:
                rec.note_event("camera_lost", f"Mất camera {discovery.ip_of(url)}")
                lost_reported = True
            try:
                found = [c for c in discover_fn(url) if c["verified"]]
            except Exception:  # loi mang / cv2 khi xac minh -> coi nhu chua thay, thu lai sau
                logger.warning("Do camera loi:\n%s", redact(traceback.format_exc()))
                found = []
            if found:
                cmd = {"cmd": "set_ip", "ip": found[0]["ip"], "auto": True}
            else:
                rec.message = f"Không tìm thấy camera — thử lại sau {int(job.lost_retry_sec)} giây"
                cmd = _wait_or_command(job, rec, job.lost_retry_sec, pipeline)
                if cmd is None:
                    continue

        if cmd.get("cmd") == "stop":
            return "stopped"
        if cmd.get("cmd") == "set_ip" and discovery.is_valid_ipv4(cmd.get("ip", "")):
            new_ip = cmd["ip"]
            if new_ip != discovery.ip_of(url):
                url = discovery.url_with_ip(url, new_ip)
                save_ip_fn(new_ip)
                rec.note_event("camera_ip", f"Camera → {new_ip}" + (" (tự dò)" if cmd.get("auto") else ""))
            rec.camera_ip = new_ip
        lost_reported = False


def run_job(job: Job, store, *, gate, detector, decider,
            discover_fn: Callable = discovery.discover,
            save_ip_fn: Callable = discovery.save_camera_ip,
            alerter=None) -> str:
    """Chay 1 lan den khi xong / bi dung / loi. Tra ve trang thai cuoi: done | stopped | error.

    alerter: TelegramAlerter (hoac None) - nhan canh bao khi muc tang, mat camera, xac nhan an toan.
    """
    job.out_dir.mkdir(parents=True, exist_ok=True)
    job.live_dir.mkdir(parents=True, exist_ok=True)
    try:  # khung cua lan chay truoc khong duoc hien nhu khung cua lan nay
        (job.live_dir / "latest.jpg").unlink(missing_ok=True)
    except OSError:
        pass
    pipeline = CascadePipeline(gate, detector, decider)

    if job.kind == "video" and not job.source.startswith("rtsp://") and not job.source.strip().isdigit():
        duration, out_fps = _probe_file(job.source, job.target_fps)
    else:
        duration, out_fps = None, job.target_fps
    rec = _Recorder(job, store, pipeline, duration, out_fps)
    rec.alerter = alerter
    if alerter is not None:
        alerter.start()
    rec.write_status()

    state, error = "done", None
    try:
        if job.kind == "live":
            state = _run_live(job, pipeline, rec, discover_fn, save_ip_fn)
        else:
            client = RtspClient(RtspConfig(source=job.source, target_fps=job.target_fps,
                                           frame_size=None, max_reconnect_attempts=2))
            try:
                while True:
                    cmd = _stream(job, client, pipeline, rec)
                    if cmd is not None and cmd.get("cmd") == "seek":   # tua: doc tiep tu vi tri moi (nguon khong tua duoc: bo qua lenh)
                        if _seekable(job):
                            _seek(cmd, client, pipeline, rec)
                        continue
                    break
            finally:
                client.close()
            state = "stopped" if cmd and cmd.get("cmd") == "stop" else "done"
    except KeyboardInterrupt:
        state = "stopped"
    except ConnectionError as exc:
        state, error = "error", redact(str(exc))
    except Exception as exc:  # loi bat ngo: van ghi ket qua da co, khong de lan chay treo "running"
        state, error = "error", redact(f"{type(exc).__name__}: {exc}")
        logger.error("Worker loi:\n%s", redact(traceback.format_exc()))
    finally:
        rec.close(state, error)
        close = getattr(decider, "close", None)   # v2: xoa camera tren may chu cua he thong nhom
        if close is not None:
            try:
                close()
            except Exception:  # noqa: BLE001 - don dep khong duoc lam hong ket qua da ghi
                logger.warning("Khong don dep duoc bo quyet dinh", exc_info=True)
        if alerter is not None:
            # nguoi nhan phai biet he thong DA NGUNG giam sat (khong im lang)
            why = {"stopped": "đã bấm Dừng", "done": "nguồn video kết thúc"}.get(state, f"lỗi: {error}")
            alerter.note(f"⏹ Đã ngừng giám sát ({why}).")
            alerter.stop()
    return state
