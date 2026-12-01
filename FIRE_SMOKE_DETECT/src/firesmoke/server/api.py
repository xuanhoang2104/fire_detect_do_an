"""Web app (FastAPI): kiem thu video, giam sat truc tiep, lich su.

BUOC: 9
CHAY QUA: scripts/run_app.py  ->  http://localhost:8000

KIEN TRUC (huong B - 2 tien trinh): web app KHONG tu xu ly video. No tao lan chay trong SQLite roi
khoi dong worker (scripts/run_pipeline.py --run-id N) thanh tien trinh rieng; sau do chi DOC ket qua
(SQLite, runs/detect/app/_live/latest.jpg + status.json) va GHI lenh vao hang doi control-*.json.
=> web app sap/khoi dong lai thi giam sat van chay.

⚠️ BAO MAT: mac dinh chi nghe 127.0.0.1. --lan mo cho ca wifi nha - khong bao gio mo ra internet.
Mat khau camera: app chi nhan IP, mat khau doc tu configs/camera.local.yaml; URL that chi truyen
sang worker qua bien moi truong, khong ghi vao CSDL/log.
"""

from __future__ import annotations

import ipaddress
import json
import os
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path

import asyncio
import base64
import cv2
import numpy as np

import psutil
import yaml
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from firesmoke.app import catalog
from firesmoke.app.recorder import CameraRecorder
from firesmoke.app.store import Store
from firesmoke.app.worker import BOX_COLORS, new_out_dir
from firesmoke.app.worker import write_control as worker_write_control
from firesmoke.camera import discovery
from firesmoke.camera.rtsp_client import RtspConfig, redact
from firesmoke.config import PROJECT_ROOT, load_config
from firesmoke.detection.yolo_detector import Detection, YoloDetector

STATIC_DIR = Path(__file__).parent / "static"
APP_DIR = STATIC_DIR / "app"          # ban build React (web/ui -> npm run build)
LEGACY_DIR = STATIC_DIR / "legacy"    # giao dien cu, giu de so sanh / du phong
SOURCE_ENV = "FIRESMOKE_SOURCE"
STALE_AFTER_SEC = 3.0   # heartbeat cu hon muc nay (khi dang chay) -> giao dien bao mat tin hieu
NO_CACHE = {"Cache-Control": "no-cache"}
MAX_IMAGE_BYTES = 20 * 1024 * 1024   # tab Kiem tra anh: anh tai len toi da 20 MB

# Tab Kiem tra anh: chay YOLO NGAY TRONG web app (1 anh ~ vai chuc ms, khong can worker rieng).
# Model nap 1 lan roi giu lai; khoa vi FastAPI goi endpoint tu nhieu luong ma 1 model YOLO khong an toan da luong.
_DETECTORS: dict[str, YoloDetector] = {}
_DETECT_LOCK = threading.Lock()


def default_detect_image(weights_path: Path, img: np.ndarray, conf: float) -> list[Detection]:
    with _DETECT_LOCK:
        det = _DETECTORS.get(str(weights_path))
        if det is None:
            det = _DETECTORS[str(weights_path)] = YoloDetector(weights_path)
        det.conf_threshold = conf
        return det.detect(img)


def annotate_image(img: np.ndarray, detections: list[Detection]) -> bytes:
    """Ve box + nhan "fire 86.2%" len anh (cung mau box voi video ket qua), tra ve JPEG."""
    out = img.copy()
    h, w = img.shape[:2]
    thickness = max(2, int(min(h, w) / 350))
    font_scale = max(0.45, min(h, w) / 800)
    for d in detections:
        x1, y1, x2, y2 = [int(v) for v in d.bbox_xyxy]
        color = BOX_COLORS.get(d.cls_name, (200, 200, 200))
        cv2.rectangle(out, (x1, y1), (x2, y2), color, thickness)
        label = f"{d.cls_name} {d.confidence * 100:.1f}%"
        (lw, lh), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, 1)
        tag_top = max(0, y1 - lh - 6)
        cv2.rectangle(out, (x1, tag_top), (x1 + lw + 6, tag_top + lh + 6), color, -1)
        text_color = (20, 20, 20) if d.cls_name == "smoke" else (255, 255, 255)
        cv2.putText(out, label, (x1 + 3, tag_top + lh + 2), cv2.FONT_HERSHEY_SIMPLEX, font_scale, text_color, 1,
                    cv2.LINE_AA)
    ok, buf = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return buf.tobytes() if ok else b""


class ImageTestRequest(BaseModel):
    image_b64: str              # anh JPG/PNG/WEBP dang base64 (co the kem tien to "data:image/...;base64,")
    model: str = ""             # engine "": model FireWatch | engine "v2": bo qua, dung YOLO26n cua nhom
    conf: float | None = Field(None, ge=0.01, le=0.95)   # None -> 0.25 (FireWatch) / decision.v2.default_conf (v2)
    engine: str = Field("", pattern="^(|v2)$")


class RunRequest(BaseModel):
    kind: str = Field(pattern="^(video|live)$")
    source: str | None = None   # video: duong dan file hoac link rtsp://
    ip: str | None = None       # live: IP camera
    model: str = ""
    conf: float | None = Field(None, ge=0.01, le=0.95)   # None -> 0.25 (model FireWatch) / decision.v2.default_conf (v2)
    engine: str = Field("", pattern="^(|v2)$")   # "" = he thong cua FireWatch (decision.backend) | "v2" = he thong nhom


class IpRequest(BaseModel):
    ip: str


class SeekRequest(BaseModel):
    t: float = Field(ge=0)      # giay trong video (worker gioi han trong do dai video)


class RecordRequest(BaseModel):
    ip: str
    folder: str = ""            # trong thu muc DATA/ ; "" = recorder.default_folder
    label: str = ""             # ten canh -> dau ten file
    seconds: float = Field(120, ge=0, le=3600)   # 0 = quay den khi bam Dung


# Tien trinh trung gian: khoi dong worker roi THOAT NGAY -> worker khong con la con cua web app,
# nen "End process tree" / dong terminal giet web app khong keo theo worker.
_LAUNCHER = r"""
import subprocess, sys
cmd, log_path = sys.argv[3:], sys.argv[2]
kw = {"cwd": sys.argv[1], "stdin": subprocess.DEVNULL, "stderr": subprocess.STDOUT}
with open(log_path, "ab") as log:
    if sys.platform == "win32":
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
        try:  # thoat khoi job object cua terminal neu duoc phep
            p = subprocess.Popen(cmd, stdout=log, creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB, **kw)
        except OSError:
            p = subprocess.Popen(cmd, stdout=log, creationflags=flags, **kw)
    else:
        p = subprocess.Popen(cmd, stdout=log, start_new_session=True, **kw)
print(p.pid)
"""


def spawn_worker(root: Path, run_id: int, source: str, log_path: Path) -> int:
    """Khoi dong worker thanh tien trinh doc lap (song tiep khi web app tat). Tra ve pid worker."""
    env = dict(os.environ, **{SOURCE_ENV: source, "PYTHONIOENCODING": "utf-8"})
    cmd = [sys.executable, str(root / "scripts" / "run_pipeline.py"), "--run-id", str(run_id)]
    log_path.parent.mkdir(parents=True, exist_ok=True)
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    out = subprocess.run([sys.executable, "-c", _LAUNCHER, str(root), str(log_path), *cmd],
                         env=env, capture_output=True, text=True, timeout=30, creationflags=flags)
    if out.returncode != 0 or not out.stdout.strip().isdigit():
        raise OSError(f"launcher loi: {out.stderr.strip()[-300:]}")
    return int(out.stdout.strip())


def create_app(root: Path = PROJECT_ROOT, app_cfg: dict | None = None,
               spawn: Callable[[Path, int, str, Path], int] = spawn_worker,
               discover_fn: Callable = discovery.discover,
               probe_fn: Callable[[str], bool] = discovery.probe_rtsp,
               saved_url_fn: Callable[[], str | None] = discovery.saved_rtsp_url,
               save_ip_fn: Callable = discovery.save_camera_ip,
               pid_alive: Callable[[int], bool] = psutil.pid_exists,
               kill_fn: Callable[[int], None] = lambda pid: psutil.Process(pid).kill(),
               subnet_fn: Callable[[], ipaddress.IPv4Network] = discovery.get_local_subnet,
               recorder: CameraRecorder | None = None,
               detect_image_fn: Callable[[Path, np.ndarray, float], list[Detection]] | None = None) -> FastAPI:
    app_cfg = app_cfg or load_config("app")
    acfg = app_cfg["app"]
    out_root = (root / acfg["output_dir"]).resolve()
    live_dir = out_root / "_live"
    live_dir.mkdir(parents=True, exist_ok=True)
    store = Store(out_root / "firewatch.db")
    run_lock = threading.Lock()  # kiem tra "dang co lan chay?" + tao + khoi dong = 1 thao tac
    fixed = catalog.configured_model(root, acfg.get("model_path"))  # sai duong dan -> bao loi ngay khi mo app
    recommended = catalog.model_label(fixed) if fixed else acfg["recommended_model"]
    reason = (f"Model cố định trong configs/app.yaml (model_path): {acfg['model_path']}" if fixed
              else acfg.get("recommended_reason", ""))

    rcfg = app_cfg.get("recorder", {})
    record_default = rcfg.get("default_folder", "DATA/eval/nhieu_moi")
    record_fps = float(rcfg.get("fps", 15))
    recorder = recorder or CameraRecorder()

    app = FastAPI(title="FireWatch")
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    if APP_DIR.exists():
        app.mount("/app", StaticFiles(directory=APP_DIR, html=True), name="app")

    def models() -> list[dict]:
        return catalog.list_models(root / "runs" / "detect", root / "runs" / "eval" / "summary.json",
                                   recommended, fixed=fixed)

    def active_run() -> dict | None:
        """Lan chay dang chay; worker da chet ma CSDL van ghi 'running' -> sua thanh error."""
        run = store.active_run()
        if run is None:
            return None
        dead = (not pid_alive(run["pid"])) if run.get("pid") else time.time() - run["started_at"] > 120
        if dead:  # co pid ma tien trinh mat; hoac 2 phut van chua co pid (khoi dong hong giua chung)
            store.finish_run(run["id"], status="error",
                             summary={**run["summary"], "error": "Tien trinh xu ly dung dot ngot (xem worker.log)"})
            return None
        return run

    def write_control(cmd: dict) -> None:
        if not worker_write_control(live_dir, cmd):
            raise HTTPException(503, "Khong gui duoc lenh cho tien trinh xu ly - thu lai")

    def saved_url() -> str:
        url = saved_url_fn()
        if not url:
            raise HTTPException(400, "Chua cau hinh camera: tao configs/camera.local.yaml voi URL RTSP "
                                     "(xem configs/camera.yaml)")
        return url

    def check_ip(ip: str) -> str:
        """IPv4 hop le VA nam trong mang LAN hien tai: app se mo RTSP kem mat khau toi IP nay,
        khong duoc de ai do (che do --lan) chi sang may cua ho de lay mat khau camera."""
        ip = (ip or "").strip()
        if not discovery.is_valid_ipv4(ip):
            raise HTTPException(400, f"IP khong hop le: '{ip}' (dang dung: 192.168.1.11)")
        try:
            allowed = ipaddress.IPv4Address(ip) in subnet_fn()
        except OSError:  # khong xac dinh duoc mang hien tai -> chi cho IP noi bo
            allowed = ipaddress.IPv4Address(ip).is_private
        if not allowed:
            raise HTTPException(400, f"IP {ip} khong thuoc mang LAN hien tai")
        return ip

    # ---------------- trang
    @app.get("/")
    def index():
        built = APP_DIR / "index.html"   # doc luc goi de fallback khi chua build
        # no-cache: build lai doi ten bundle -> trinh duyet phai hoi lai index.html, khong dung ban cu
        return FileResponse(built if built.exists() else LEGACY_DIR / "index.html", headers=NO_CACHE)

    @app.get("/legacy")
    def legacy():
        return FileResponse(LEGACY_DIR / "index.html", headers=NO_CACHE)

    # ---------------- danh muc
    v2_cfg = app_cfg["decision"].get("v2")
    v2_dir = (root / v2_cfg["package_dir"]).resolve() if v2_cfg and v2_cfg.get("package_dir") else None
    engines = [{"id": "", "name": f"Hệ thống FireWatch ({app_cfg['decision']['backend']})", "available": True}]
    if v2_cfg:
        engines.append({"id": "v2", "name": "Hệ thống nhóm v2 (YOLO26n + ngữ cảnh đồ vật)",
                        "available": bool(v2_dir and v2_dir.is_dir()),
                        "default_conf": float(v2_cfg.get("default_conf", 0.03))})

    @app.get("/api/models")
    def api_models():
        return {"models": models(), "recommended": recommended, "reason": reason, "engines": engines}

    detect_image = detect_image_fn or default_detect_image

    @app.get("/api/videos")
    def api_videos():
        return {"videos": catalog.list_videos(root, acfg["video_dirs"])}

    # ---------------- kiem tra anh (1 anh tinh -> chi tang YOLO; muc canh bao can chuoi khung nen khong co o day)
    def v2_weights() -> Path:
        """YOLO26n cua goi nhom: duong dan doc tu config.yaml cua goi (tier1.weights) - chi doc, khong sua goi."""
        if not any(e["id"] == "v2" and e["available"] for e in engines):
            raise HTTPException(400, "Chua cau hinh he thong nhom v2 (decision.v2 trong configs/app.yaml)")
        try:
            pkg_cfg = yaml.safe_load((v2_dir / "config.yaml").read_text(encoding="utf-8"))
            path = v2_dir / pkg_cfg["tier1"]["weights"]
        except (OSError, KeyError, TypeError, yaml.YAMLError) as exc:
            raise HTTPException(500, f"Khong doc duoc tier1.weights trong {v2_dir / 'config.yaml'}") from exc
        if not path.is_file():
            raise HTTPException(500, f"Khong tim thay trong so YOLO26n cua nhom: {path}")
        return path

    @app.post("/api/image/test")
    def api_image_test(req: ImageTestRequest):
        raw_b64 = req.image_b64.split(",", 1)[1] if "," in req.image_b64 else req.image_b64
        if len(raw_b64) * 3 // 4 > MAX_IMAGE_BYTES:
            raise HTTPException(413, f"Anh qua lon (toi da {MAX_IMAGE_BYTES // (1024 * 1024)} MB)")
        try:
            img = cv2.imdecode(np.frombuffer(base64.b64decode(raw_b64, validate=True), np.uint8), cv2.IMREAD_COLOR)
        except (ValueError, cv2.error) as exc:
            raise HTTPException(400, "Du lieu anh khong hop le") from exc
        if img is None or img.size == 0:
            raise HTTPException(400, "Khong doc duoc anh (chi nhan JPG, PNG, WEBP)")

        if req.engine == "v2":
            weights_path, model_name = v2_weights(), "nhom_v2 (T_26n)"
            conf = req.conf if req.conf is not None else float(v2_cfg.get("default_conf", 0.03))
        else:
            model_name = req.model or recommended
            if not any(m["name"] == model_name for m in models()):
                raise HTTPException(400, f"Khong co model '{model_name}'")
            weights_path = catalog.resolve_model(root, model_name, fixed)
            conf = req.conf if req.conf is not None else 0.25

        t0 = time.perf_counter()
        try:
            detections = detect_image(weights_path, img, conf)
        except Exception as exc:  # noqa: BLE001 - loi nap/chay model: bao cho giao dien thay vi 500 tran
            raise HTTPException(500, f"Loi khi chay model: {type(exc).__name__}: {exc}") from exc
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)

        h, w = img.shape[:2]
        annotated = base64.b64encode(annotate_image(img, detections)).decode("ascii")
        return {
            "model": model_name,
            "engine": req.engine,
            "conf": conf,
            "latency_ms": latency_ms,
            "width": w,
            "height": h,
            "counts": {"fire": sum(d.cls_name == "fire" for d in detections),
                       "smoke": sum(d.cls_name == "smoke" for d in detections)},
            "detections": [{"cls_name": d.cls_name, "confidence": round(d.confidence, 4),
                            "bbox_xyxy": [round(v, 1) for v in d.bbox_xyxy],
                            "area_ratio": round(d.area_ratio(h, w), 4)}
                           for d in sorted(detections, key=lambda d: -d.confidence)],
            "annotated_url": f"data:image/jpeg;base64,{annotated}",
        }

    # ---------------- camera
    @app.get("/api/camera")
    def api_camera():
        url = saved_url_fn()
        return {"configured": bool(url), "ip": discovery.ip_of(url) if url else None}

    @app.post("/api/camera/test")
    def api_camera_test(req: IpRequest):
        ip = check_ip(req.ip)
        ok = probe_fn(discovery.url_with_ip(saved_url(), ip))
        saved = bool(ok and save_ip_fn(ip))
        if not ok:
            message = "Khong mo duoc camera o IP nay - thu 'Tu do camera'"
        elif saved:
            message = "Ket noi duoc, da luu IP"
        else:
            message = "Ket noi duoc, nhung KHONG luu duoc IP vao configs/camera.local.yaml"
        return {"ok": ok, "saved": saved, "ip": ip, "message": message}

    @app.post("/api/camera/discover")
    def api_camera_discover():
        return {"cameras": discover_fn(saved_url())}

    # ---------------- lan chay
    @app.post("/api/runs")
    def api_create_run(req: RunRequest):
        with run_lock:  # 2 trinh duyet bam Chay cung luc -> chi 1 lan chay duoc tao
            return create_run_locked(req)

    def create_run_locked(req: RunRequest):
        busy = active_run()
        if busy is not None:
            raise HTTPException(409, f"Dang co lan chay #{busy['id']} ({busy['kind']}) - dung no truoc")
        if req.kind == "live" and recorder.status()["recording"]:
            raise HTTPException(409, "Dang quay video o tab Quay video - dung quay truoc khi giam sat")
        if req.engine == "v2":
            if not any(e["id"] == "v2" and e["available"] for e in engines):
                raise HTTPException(400, "Chua cau hinh he thong nhom v2 (decision.v2 trong configs/app.yaml)")
            model_name, decider = "nhom_v2 (T_26n)", "v2"
        else:
            if next((m for m in models() if m["name"] == req.model), None) is None:
                raise HTTPException(400, f"Khong co model '{req.model}'")
            model_name, decider = req.model, app_cfg["decision"]["backend"]

        if req.kind == "live":
            ip = check_ip(req.ip or "")
            source = discovery.url_with_ip(saved_url(), ip)
            name = f"camera_{ip}"
        else:
            raw = (req.source or "").strip().strip('"')
            if raw.startswith("rtsp://"):
                source, name = raw, "rtsp"
            else:
                path = Path(raw) if Path(raw).is_absolute() else root / raw
                if not raw or not path.is_file():
                    raise HTTPException(400, f"Khong tim thay file video: {raw or '(trong)'}")
                source, name = str(path), path.stem

        out_dir = new_out_dir(out_root, name)
        run_id = store.create_run(kind=req.kind, source=redact(source), model=model_name,
                                  decider=decider, conf=req.conf if req.conf is not None else (
                                      float(v2_cfg.get("default_conf", 0.03)) if req.engine == "v2" else 0.25),
                                  out_dir=str(out_dir))
        try:
            pid = spawn(root, run_id, source, out_dir / "worker.log")
        except (OSError, subprocess.SubprocessError) as exc:
            store.finish_run(run_id, status="error", summary={"error": f"Khong khoi dong duoc worker: {exc}"})
            raise HTTPException(500, "Khong khoi dong duoc tien trinh xu ly") from exc
        store.set_pid_if_missing(run_id, pid)
        return store.get_run(run_id)

    @app.post("/api/runs/{run_id}/stop")
    def api_stop(run_id: int, force: bool = False):
        """Dung gon qua hang doi control-*.json (worker ghi xong ket qua). force=true: giet tien trinh
        (khi worker treo, vd dang ket noi camera) - video ket qua co the hong."""
        run = store.get_run(run_id)
        if run is None:
            raise HTTPException(404, "Khong co lan chay nay")
        if run["status"] != "running":
            return {"ok": True, "status": run["status"]}
        if force:
            if run.get("pid") and pid_alive(run["pid"]):
                try:
                    kill_fn(run["pid"])
                except psutil.Error:
                    pass  # tien trinh vua tu thoat / khong du quyen - van danh dau da dung
            store.finish_run(run_id, status="stopped", summary={**run["summary"], "error": "Buoc dung"})
            return {"ok": True, "status": "stopped"}
        write_control({"run_id": run_id, "cmd": "stop"})
        return {"ok": True, "status": "stopping"}

    @app.post("/api/runs/{run_id}/camera")
    def api_change_camera(run_id: int, req: IpRequest):
        run = active_run()
        if run is None or run["id"] != run_id or run["kind"] != "live":
            raise HTTPException(409, "Lan chay nay khong phai giam sat truc tiep dang chay")
        write_control({"run_id": run_id, "cmd": "set_ip", "ip": check_ip(req.ip)})
        return {"ok": True}

    @app.post("/api/runs/{run_id}/ack")
    def api_ack(run_id: int):
        """Nut "Da kiem tra - an toan": bo chot Nguy hiem. Van con lua thi worker bao lai ngay."""
        run = active_run()
        if run is None or run["id"] != run_id:
            raise HTTPException(409, "Lan chay nay khong con chay")
        write_control({"run_id": run_id, "cmd": "ack"})
        return {"ok": True}

    @app.post("/api/runs/{run_id}/seek")
    def api_seek(run_id: int, req: SeekRequest):
        """Thanh tua cua tab Kiem thu video: worker nhay toi giay t va bat dau lai tu do (dat lai vet, ban do do vat, muc chot)."""
        run = active_run()
        if run is None or run["id"] != run_id or run["kind"] != "video":
            raise HTTPException(409, "Chi tua duoc video kiem thu dang chay")
        src = str(run.get("source") or "")
        if src.startswith("rtsp://") or src.strip().isdigit():
            raise HTTPException(409, "Nguon RTSP / webcam khong tua duoc")
        write_control({"run_id": run_id, "cmd": "seek", "t": float(req.t)})
        return {"ok": True}

    @app.get("/api/runs")
    def api_runs(limit: int = 50):
        active_run()  # don cac lan chay co worker da chet
        return {"runs": store.list_runs(limit)}

    @app.get("/api/events")
    def api_events(since: float | None = None, limit: int = Query(200, ge=1, le=1000)):
        since = time.time() - 86400 if since is None else since  # mac dinh 24 gio gan nhat
        out = []
        for e in store.list_recent_events(since, limit):
            out_dir = e.pop("run_out_dir")
            e["rel_dir"] = _rel(Path(out_dir), out_root) if out_dir else None
            out.append(e)
        return {"events": out}

    @app.get("/api/runs/{run_id}")
    def api_run(run_id: int):
        run = store.get_run(run_id)
        if run is None:
            raise HTTPException(404, "Khong co lan chay nay")
        out_dir = Path(run["out_dir"])
        video = out_dir / "annotated.mp4"
        return {"run": run, "events": store.list_events(run_id), "minutes": store.list_minutes(run_id),
                "video": str(video) if video.exists() else None,
                "rel_dir": _rel(out_dir, out_root)}

    @app.post("/api/runs/{run_id}/open")
    def api_open(run_id: int, request: Request):
        """Mo video ket qua bang trinh phat tren MAY CHU (trinh duyet khong phat duoc codec mp4v)."""
        if request.client is None or request.client.host not in ("127.0.0.1", "::1", "testclient"):
            raise HTTPException(403, "Chi mo duoc tu chinh may chay app")
        run = store.get_run(run_id)
        if run is None:
            raise HTTPException(404, "Khong co lan chay nay")
        out_dir = Path(run["out_dir"])
        target = out_dir / "annotated.mp4"
        target = target if target.exists() else out_dir
        if not target.exists():
            raise HTTPException(404, "Chua co ket qua")
        if hasattr(os, "startfile"):
            os.startfile(str(target))  # noqa: S606 - duong dan lay tu CSDL cua app, khong tu nguoi dung
        return {"ok": True, "path": str(target)}

    # ---------------- trang thai truc tiep
    @app.get("/api/status")
    def api_status():
        run = active_run()
        status = None
        path = live_dir / "status.json"
        if path.exists():
            try:
                status = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                status = None
        if run is not None and (status is None or status.get("run_id") != run["id"]):
            status = {"run_id": run["id"], "kind": run["kind"], "state": "starting"}
        if status is not None:
            hb = status.get("heartbeat")
            age = round(time.time() - hb, 1) if isinstance(hb, (int, float)) else None
            status["heartbeat_age"] = age
            # Dang ket noi / do camera: worker con song nhung bi chan (toi ~40 s) nen khong ghi heartbeat
            waiting = status.get("state") in ("connecting", "camera_lost", "starting")
            status["stale"] = bool(run is not None and not waiting and age is not None and age > STALE_AFTER_SEC)
        return {"active": run, "status": status}

    @app.get("/api/stream.mjpg")
    async def api_stream(request: Request, limit: int = 0):
        """Luong MJPEG (the <img> phat lien tuc) - gui khung moi moi khi worker ghi latest.jpg.

        limit > 0: dung sau `limit` khung (chi dung trong test).
        """
        path = live_dir / "latest.jpg"

        async def frames():
            last_mtime, sent = None, 0
            while not await request.is_disconnected():
                try:
                    mtime = path.stat().st_mtime_ns
                    data = path.read_bytes() if mtime != last_mtime else None
                except OSError:  # chua co khung / worker dang thay file
                    data = None
                if data:
                    last_mtime = mtime
                    yield (b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                           + str(len(data)).encode() + b"\r\n\r\n" + data + b"\r\n")
                    sent += 1
                    if limit and sent >= limit:
                        return
                await asyncio.sleep(0.02)

        return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame",
                                 headers={"Cache-Control": "no-store"})

    # ---------------- tab Quay video: chi ghi hinh goc, khong xu ly / khong luu lich su
    def record_dir(folder: str) -> Path:
        """Thu muc luu - BAT BUOC nam trong DATA/ (chan '..', duong dan tuyet doi ra ngoai)."""
        base = (root / "DATA").resolve()
        target = (root / (folder.strip().strip('"') or record_default)).resolve()
        if not target.is_relative_to(base):
            raise HTTPException(400, f"Thu muc phai nam trong DATA/: '{folder}'")
        return target

    @app.get("/api/record")
    def api_record(folder: str = ""):
        d = record_dir(folder)
        files = sorted(d.glob("*.mp4"), key=lambda f: f.stat().st_mtime, reverse=True)[:50] if d.is_dir() else []
        return {"status": recorder.status(), "folder": d.relative_to(root.resolve()).as_posix(),
                "default_folder": record_default,
                "files": [{"name": f.name, "size_mb": round(f.stat().st_size / 1e6, 1), "mtime": f.stat().st_mtime}
                          for f in files]}

    @app.post("/api/record/start")
    def api_record_start(req: RecordRequest):
        with run_lock:
            busy = active_run()
            if busy is not None and busy["kind"] == "live":
                raise HTTPException(409, f"Dang giam sat truc tiep (lan chay #{busy['id']}) - dung truoc khi quay")
            out_dir = record_dir(req.folder)
            url = discovery.url_with_ip(saved_url(), check_ip(req.ip))
            cam = load_config("camera")["camera"]
            cfg = RtspConfig.from_config({**cam, "source": url, "target_fps": record_fps})
            cfg.max_reconnect_attempts = 3       # sai IP / camera tat -> bao loi sau vai lan thu, khong treo mai
            try:
                path = recorder.start(cfg, out_dir, req.label, req.seconds or None, record_fps)
            except RuntimeError as exc:
                raise HTTPException(409, str(exc)) from exc
        return {"ok": True, "file": path.name, "status": recorder.status()}

    @app.post("/api/record/stop")
    def api_record_stop():
        recorder.stop()
        return {"ok": True, "status": recorder.status()}

    @app.get("/api/record/stream.mjpg")
    async def api_record_stream(request: Request, limit: int = 0):
        """Xem truoc khi quay (MJPEG). limit > 0: dung sau `limit` khung (chi dung trong test)."""
        async def frames():
            last, sent = None, 0
            while not await request.is_disconnected():
                data = recorder.preview()
                if data and data is not last:
                    last = data
                    yield (b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                           + str(len(data)).encode() + b"\r\n\r\n" + data + b"\r\n")
                    sent += 1
                    if limit and sent >= limit:
                        return
                await asyncio.sleep(0.05)

        return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame",
                                 headers={"Cache-Control": "no-store"})

    @app.get("/api/files/{rel_path:path}")
    def api_files(rel_path: str):
        """Anh su kien. Chi phuc vu file NAM TRONG runs/detect/app (chan '..', duong dan tuyet doi)."""
        target = (out_root / rel_path).resolve()
        if not target.is_relative_to(out_root) or not target.is_file():
            raise HTTPException(404, "Khong co file")
        if target.suffix.lower() not in (".jpg", ".jpeg", ".png", ".json"):
            raise HTTPException(404, "Khong co file")
        return FileResponse(target)

    return app


def _rel(path: Path, base: Path) -> str | None:
    try:
        return path.resolve().relative_to(base).as_posix()
    except ValueError:
        return None
