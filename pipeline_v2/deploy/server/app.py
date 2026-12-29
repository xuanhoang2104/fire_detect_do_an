"""May chu HTTP cho he thong bao chay (FastAPI). Chay tu THU MUC GOC cua goi:

    uvicorn server.app:app --host 0.0.0.0 --port 8000          # tai lieu API tu dong: http://<may>:8000/docs

3 cach dua hinh vao:
  1. Tai VIDEO len  : POST /v1/videos (file)  -> job_id; GET /v1/jobs/{id} (tien do, ket qua JSON); GET /v1/jobs/{id}/video
  2. Day tung KHUNG : POST /v1/cameras/{id}/frame (anh JPEG/PNG, ~15 khung/giay, dung thu tu) -> ket qua khung do
  3. Camera LUONG   : POST /v1/cameras {"camera_id", "source": "rtsp://..."} -> may chu tu doc, tu ket noi lai
Canh bao (len Nghi ngo / Nguy hiem): tra trong ket qua ("canh_bao"), luu o GET /v1/events, va POST toi webhook_url (config.yaml).
"""
from __future__ import annotations

import json
import queue
import shutil
import threading
import time
import urllib.request
import uuid
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse
from pydantic import BaseModel, Field

from firesmoke.pipeline import ROOT, Camera, Engine, load_settings, process_video
from firesmoke.tier2.hybrid import LEVEL_NAME, LEVEL_VI

S = load_settings()
SV = S["server"]
DATA = Path(SV["data_dir"]) if Path(SV["data_dir"]).is_absolute() else ROOT / SV["data_dir"]


class State:
    engine: Engine | None = None
    cameras: dict[str, "CamEntry"] = {}
    jobs: dict[str, dict[str, Any]] = {}
    job_q: "queue.Queue[str]" = queue.Queue()
    events: deque = deque(maxlen=int(SV.get("events_keep", 1000)))
    lock = threading.RLock()


ST = State()


def _send_webhook(alert: dict[str, Any]):
    url = SV.get("webhook_url")
    if not url:
        return

    def post():
        try:
            req = urllib.request.Request(url, data=json.dumps(alert, ensure_ascii=False).encode("utf-8"),
                                         headers={"Content-Type": "application/json"}, method="POST")
            urllib.request.urlopen(req, timeout=5).close()
        except Exception as ex:  # webhook loi khong duoc lam dung xu ly
            print(f"[webhook] loi: {ex}", flush=True)

    threading.Thread(target=post, daemon=True).start()


def _on_result(res: dict[str, Any]):
    if res.get("canh_bao"):
        ST.events.append(res["canh_bao"])
        _send_webhook(res["canh_bao"])


class CamEntry:
    """Camera + (tuy chon) luong doc nguon RTSP/HTTP/file. Doc lien tuc giu KHUNG MOI NHAT; luong xu ly lay khung moi nhat
    o ~target_fps -> may cham thi bo khung, khong tre dan."""

    def __init__(self, cam: Camera, source: str | None = None):
        self.cam, self.source = cam, source
        self.t0: float | None = None
        self.status = "cho_khung" if source is None else "dang_ket_noi"
        self.error: str | None = None
        self._stop = threading.Event()
        self._latest: tuple[float, np.ndarray] | None = None
        self._new = threading.Event()
        if source:
            threading.Thread(target=self._reader, daemon=True).start()
            threading.Thread(target=self._worker, daemon=True).start()

    def stop(self):
        self._stop.set()
        self._new.set()

    def _reader(self):
        try:
            is_file = "://" not in self.source and Path(self.source).is_file()
        except OSError:
            is_file = False
        while not self._stop.is_set():
            cap = cv2.VideoCapture(self.source)
            if not cap.isOpened():
                self.status, self.error = "loi_ket_noi", f"khong mo duoc {self.source}"
                self._stop.wait(5)
                continue
            self.status, self.error = "dang_chay", None
            fps = cap.get(cv2.CAP_PROP_FPS) or 15.0
            while not self._stop.is_set():
                ok, frame = cap.read()
                if not ok:
                    break
                now = time.monotonic()
                if self.t0 is None:
                    self.t0 = now
                self._latest = (now - self.t0, frame)
                self._new.set()
                if is_file:  # file thu: phat theo dung toc do that, giong camera
                    time.sleep(1.0 / fps)
            cap.release()
            if is_file:
                self.status = "het_file"
                return
            self.status, self.error = "mat_ket_noi", "dang thu ket noi lai sau 3 s"
            self._stop.wait(3)

    def _worker(self):
        period = 1.0 / self.cam.fps
        last = -1e9
        while not self._stop.is_set():
            if not self._new.wait(1.0):
                continue
            self._new.clear()
            if self._latest is None:
                continue
            t, frame = self._latest
            if t - last < period * 0.9:
                continue
            last = t
            try:
                _on_result(self.cam.process(frame, t))
            except Exception as ex:
                self.status, self.error = "loi_xu_ly", repr(ex)

    def push(self, frame: np.ndarray, t: float | None) -> dict[str, Any]:
        now = time.monotonic()
        if self.t0 is None:
            self.t0 = now
        self.status = "dang_chay"
        res = self.cam.process(frame, (now - self.t0) if t is None else float(t))
        _on_result(res)
        return res

    def summary(self) -> dict[str, Any]:
        r = self.cam.last_result
        return {"camera_id": self.cam.id, "ten": self.cam.name, "nguon": self.source, "fps_xu_ly": self.cam.fps,
                "trang_thai": self.status, "loi": self.error, "muc_chot": r["muc_chot"] if r else 0,
                "nhan_muc": r["nhan_muc"] if r else LEVEL_VI[0], "t": r["t"] if r else None, "so_khung": self.cam.n}


def _job_worker():
    while True:
        jid = ST.job_q.get()
        job = ST.jobs[jid]
        job["trang_thai"] = "dang_chay"
        try:
            d = DATA / "jobs" / jid
            res = process_video(ST.engine, job["file"], d / "video_chu_thich.mp4" if job["ve_video"] else None,
                                camera_id=job["camera_id"], name=job["ten"],
                                progress=lambda p: job.__setitem__("tien_do", round(p, 3)))
            (d / "ket_qua.json").write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
            for a in res["canh_bao"]:
                ST.events.append({**a, "job_id": jid})
            job.update(trang_thai="xong", tien_do=1.0, ket_qua=str(d / "ket_qua.json"), video_ra=res["video_ra"])
        except Exception as ex:
            job.update(trang_thai="loi", loi=repr(ex))
        finally:
            if not SV.get("keep_uploads", False):
                Path(job["file"]).unlink(missing_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    DATA.mkdir(parents=True, exist_ok=True)
    ST.engine = Engine(S)
    threading.Thread(target=_job_worker, daemon=True).start()
    print(f"[firesmoke] san sang: {ST.engine.info()}", flush=True)
    yield
    for c in ST.cameras.values():
        c.stop()


app = FastAPI(title="FireSmoke — he thong bao chay", version="1.0", lifespan=lifespan,
              description="Tier 0 MOG2 -> Tier 1 YOLO26n -> Tier 2 vet + logic mo -> Tier 3 ngu canh (YOLOE-26l + CLIP). "
                          "Muc: 0 An toan, 1 Theo doi, 2 Nghi ngo, 3 Nguy hiem.")
if SV.get("cors_origins"):
    app.add_middleware(CORSMiddleware, allow_origins=SV["cors_origins"], allow_methods=["*"], allow_headers=["*"])


def auth(x_api_key: str | None = Header(default=None)):
    if SV.get("api_key") and x_api_key != SV["api_key"]:
        raise HTTPException(401, "Sai hoac thieu header X-API-Key")


def _cam(cid: str) -> CamEntry:
    c = ST.cameras.get(cid)
    if c is None:
        raise HTTPException(404, f"Khong co camera '{cid}'")
    return c


# ---------------------------------------------------------------- chung
@app.get("/health")
def health():
    return {"ok": ST.engine is not None, **(ST.engine.info() if ST.engine else {}), "so_camera": len(ST.cameras),
            "job_cho": ST.job_q.qsize()}


@app.get("/v1/levels")
def levels():
    return [{"muc": k, "ten": LEVEL_NAME[k], "nhan": LEVEL_VI[k]} for k in range(4)]


@app.get("/v1/events", dependencies=[Depends(auth)])
def events(limit: int = Query(100, le=1000), camera_id: str | None = None):
    ev = [e for e in ST.events if camera_id is None or e.get("camera_id") == camera_id]
    return ev[-limit:][::-1]


# ---------------------------------------------------------------- video tai len
@app.post("/v1/videos", dependencies=[Depends(auth)])
def upload_video(file: UploadFile = File(...), ve_video: bool = True, ten: str | None = None, camera_id: str | None = None):
    jid = uuid.uuid4().hex[:12]
    d = DATA / "jobs" / jid
    d.mkdir(parents=True, exist_ok=True)
    dst = d / ("input" + (Path(file.filename or "").suffix or ".mp4"))
    limit, n = int(SV.get("max_upload_mb", 500)) * 2**20, 0
    with dst.open("wb") as fo:
        while chunk := file.file.read(2**20):
            n += len(chunk)
            if n > limit:
                fo.close()
                shutil.rmtree(d, ignore_errors=True)
                raise HTTPException(413, f"Video lon hon {SV.get('max_upload_mb', 500)} MB")
            fo.write(chunk)
    ST.jobs[jid] = {"job_id": jid, "trang_thai": "cho", "tien_do": 0.0, "file": str(dst), "ve_video": ve_video,
                    "ten": ten or Path(file.filename or jid).stem, "camera_id": camera_id or (ten or jid)}
    ST.job_q.put(jid)
    return {"job_id": jid, "trang_thai": "cho", "vi_tri_hang_doi": ST.job_q.qsize()}


@app.get("/v1/jobs/{jid}", dependencies=[Depends(auth)])
def job(jid: str, day_du: bool = False):
    j = ST.jobs.get(jid)
    if j is None:
        raise HTTPException(404, "Khong co job")
    out = {k: v for k, v in j.items() if k not in ("file", "ket_qua")}
    if j["trang_thai"] == "xong":
        res = json.loads(Path(j["ket_qua"]).read_text(encoding="utf-8"))
        if not day_du:
            res.pop("dong_thoi_gian", None)
        out["ket_qua"] = res
    return out


@app.get("/v1/jobs/{jid}/video", dependencies=[Depends(auth)])
def job_video(jid: str):
    j = ST.jobs.get(jid)
    if j is None or not j.get("video_ra") or not Path(j["video_ra"]).exists():
        raise HTTPException(404, "Chua co video chu thich (job chua xong hoac ve_video=false)")
    return FileResponse(j["video_ra"], media_type="video/mp4", filename=f"{j['ten']}_chu_thich.mp4")


# ---------------------------------------------------------------- camera
class CameraIn(BaseModel):
    camera_id: str = Field(..., pattern=r"^[A-Za-z0-9_\-]{1,64}$")
    ten: str | None = None
    source: str | None = Field(None, description="rtsp://..., http://... hoac duong dan file; bo trong = camera DAY KHUNG")
    fps: float | None = Field(None, gt=0, le=30, description="so khung xu ly/giay (mac dinh target_fps trong config)")


@app.post("/v1/cameras", dependencies=[Depends(auth)])
def add_camera(c: CameraIn):
    with ST.lock:
        if c.camera_id in ST.cameras:
            ST.cameras.pop(c.camera_id).stop()
        ST.cameras[c.camera_id] = CamEntry(ST.engine.camera(c.camera_id, c.fps, c.ten), c.source)
    return ST.cameras[c.camera_id].summary()


@app.get("/v1/cameras", dependencies=[Depends(auth)])
def list_cameras():
    return [c.summary() for c in ST.cameras.values()]


@app.get("/v1/cameras/{cid}", dependencies=[Depends(auth)])
def get_camera(cid: str, vet: bool = True):
    c = _cam(cid)
    r = dict(c.cam.last_result or {})
    if not vet:
        r.pop("vet", None)
    return {**c.summary(), "ket_qua_cuoi": r or None, "thong_ke": c.cam.stats()}


@app.delete("/v1/cameras/{cid}", dependencies=[Depends(auth)])
def del_camera(cid: str):
    with ST.lock:
        _cam(cid).stop()
        ST.cameras.pop(cid, None)
    return {"da_xoa": cid}


@app.post("/v1/cameras/{cid}/frame", dependencies=[Depends(auth)])
def push_frame(cid: str, file: UploadFile = File(...), t: float | None = None, fps: float | None = None):
    """Day 1 khung (JPEG/PNG). Camera chua co thi tu tao. `t` = giay ke tu dau (bo trong: dung dong ho may chu)."""
    frame = cv2.imdecode(np.frombuffer(file.file.read(), np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        raise HTTPException(400, "Khong doc duoc anh")
    with ST.lock:
        if cid not in ST.cameras:
            ST.cameras[cid] = CamEntry(ST.engine.camera(cid, fps))
        c = ST.cameras[cid]
    if c.source:
        raise HTTPException(409, "Camera nay doc tu nguon luong, khong nhan day khung")
    return c.push(frame, t)


@app.post("/v1/cameras/{cid}/xac_nhan", dependencies=[Depends(auth)])
def acknowledge(cid: str, tam_im_s: float = Query(0.0, ge=0, le=3600)):
    """Nguoi dung xac nhan da xu ly: bo muc chot. `tam_im_s` > 0: khong phat canh bao moi trong ngan ay giay."""
    _cam(cid).cam.acknowledge(tam_im_s)
    return {"da_xac_nhan": cid, "tam_im_s": tam_im_s}


@app.post("/v1/cameras/{cid}/reset", dependencies=[Depends(auth)])
def reset_camera(cid: str):
    """Xoa trang thai (vet, ban do do vat, muc chot) — vd sau khi xoay / dat lai camera."""
    _cam(cid).cam.reset()
    return {"da_reset": cid}


@app.get("/v1/cameras/{cid}/snapshot.jpg", dependencies=[Depends(auth)])
def snapshot(cid: str, w: int = Query(1280, ge=320, le=1920)):
    img = _cam(cid).cam.render(out_w=w)
    if img is None:
        raise HTTPException(404, "Camera chua co khung nao")
    return Response(cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes(), media_type="image/jpeg")


@app.get("/v1/cameras/{cid}/mjpeg", dependencies=[Depends(auth)])
def mjpeg(cid: str, fps: float = Query(5, gt=0, le=15), w: int = Query(960, ge=320, le=1920)):
    """Xem truc tiep (the <img src=...>): khung co chu thich, ~fps anh/giay."""
    c = _cam(cid)

    def gen():
        while cid in ST.cameras:
            img = c.cam.render(out_w=w)
            if img is not None:
                jpg = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 75])[1].tobytes()
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n"
            time.sleep(1.0 / fps)

    return StreamingResponse(gen(), media_type="multipart/x-mixed-replace; boundary=frame")


class DoVat(BaseModel):
    vi: str = Field(..., description="ten do vat tieng Viet, vd 'đèn trang trí', 'bàn thờ', 'bếp gas'")
    cat: str | None = Field(None, description="vai tro; bo trong = theo tu vung (cat_khai_bao) trong tier3_context.yaml")
    box: list[float] = Field(..., min_length=4, max_length=4, description="[x1, y1, x2, y2] chuan hoa 0-1")


class KhaiBao(BaseModel):
    do_vat: list[DoVat]


@app.get("/v1/cameras/{cid}/khai_bao", dependencies=[Depends(auth)])
def get_declared(cid: str):
    p = ST.engine.declared_path(cid)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"do_vat": []}


@app.put("/v1/cameras/{cid}/khai_bao", dependencies=[Depends(auth)])
def put_declared(cid: str, kb: KhaiBao):
    """Khai bao do vat co dinh cua camera (den trang tri, ban tho, bep...) — Tier 3 tin khai bao hon detector."""
    p = ST.engine.declared_path(cid)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"camera_id": cid, "do_vat": [d.model_dump() for d in kb.do_vat]}, ensure_ascii=False, indent=1),
                 encoding="utf-8")
    if cid in ST.cameras:
        ST.cameras[cid].cam.reload_declared()
    return {"da_luu": str(p.relative_to(ROOT)), "so_do_vat": len(kb.do_vat)}
