"""Loi trien khai he thong bao chay: Engine (nap mo hinh 1 lan, dung chung) + Camera (trang thai rieng tung camera).

    from firesmoke.pipeline import Engine
    eng = Engine()                                   # doc config.yaml, nap T_26n (+ YOLOE-26l, CLIP neu bat Tier 3)
    cam = eng.camera("bep_tang1", fps=15)            # 1 doi tuong / camera, giu vet lua, ban do do vat, muc da chot
    res = cam.process(frame_bgr, t)                  # t: giay ke tu luc camera bat dau; tra dict JSON duoc
    if res["canh_bao"]: gui_thong_bao(res["canh_bao"])

Luong moi khung (giong het luc kiem dinh, scripts/tier2/31_run_hybrid.py):
  Tier 0 MOG2 (canh tinh -> khong chay YOLO) -> Tier 1 YOLO26n "T_26n" (conf 0.03) -> Tier 2 vet + logic mo (4 muc) ->
  Tier 3 ngu canh (YOLOE-26l + CLIP, chi chay theo su kien) -> muc tuc thoi + muc DA CHOT + canh bao.
Muc: 0 An toan, 1 Theo doi (im lang), 2 Nghi ngo, 3 Nguy hiem (chot den khi nguoi dung xac nhan: Camera.acknowledge()).
"""
from __future__ import annotations

import os
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

os.environ.setdefault("YOLO_AUTOINSTALL", "false")  # may chu: ultralytics khong tu pip install
os.environ.setdefault("YOLO_OFFLINE", "true")

import cv2  # noqa: E402
import numpy as np  # noqa: E402
import yaml  # noqa: E402

from . import __version__  # noqa: E402
from .common.boxes import Det  # noqa: E402
from .tier0.mog2_gate import Mog2Gate  # noqa: E402
from .tier2.hybrid import AN_TOAN, LEVEL_NAME, LEVEL_VI, NGHI_NGO, NGUY_HIEM, HybridTier2  # noqa: E402
from .tier2.hybrid import load_cfg as load_t2  # noqa: E402
from .tier3.context import ContextModule, describe, location_text  # noqa: E402
from .tier3.context import load_cfg as load_t3  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def load_settings(path: str | Path | None = None) -> dict[str, Any]:
    p = Path(path) if path else ROOT / "config.yaml"
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def _abs(p: str | Path) -> Path:
    p = Path(p)
    return p if p.is_absolute() else ROOT / p


class Engine:
    """Mo hinh dung chung cho moi camera. Goi mo hinh khong an toan da luong -> moi lan goi GPU qua `gpu_lock`."""

    def __init__(self, settings: dict[str, Any] | str | Path | None = None, device: str | None = None, warmup: bool = True):
        self.s = settings if isinstance(settings, dict) else load_settings(settings)
        import torch
        from ultralytics import YOLO
        self.device = device or self.s.get("device") or ("cuda:0" if torch.cuda.is_available() else "cpu")
        self.gpu_lock = threading.RLock()
        self.t1 = YOLO(str(_abs(self.s["tier1"]["weights"])))
        self.t2_cfg = load_t2(_abs(self.s["tier2"]["config"]))
        t3 = self.s.get("tier3", {})
        self.t3_cfg = load_t3(_abs(t3["config"])) if t3.get("enabled") else None
        if self.t3_cfg is not None:
            self.t3_cfg.setdefault("verify", {})["enabled"] = bool(t3.get("verify_clip", True) and self.t3_cfg["verify"].get("enabled"))
        self.khai_bao_dir = _abs(t3.get("khai_bao_dir", "configs/khai_bao"))
        self._t3 = ContextModule(self.t3_cfg, self.device) if self.t3_cfg is not None else None
        if warmup:
            self.warmup()

    def warmup(self):
        """Nap het mo hinh + chay thu 1 khung (khung dau that khong bi cham ~1-3 s)."""
        dummy = np.zeros((360, 640, 3), np.uint8)
        self.detect(dummy)
        if self._t3 is not None:
            with self.gpu_lock:
                self._t3.load_models()
                self._t3.detect(dummy)
                self._t3.verify(dummy, [])
            self._t3.reset()

    def detect(self, frame: np.ndarray) -> list[Det]:
        d = self.s["tier1"]
        with self.gpu_lock:
            r = self.t1.predict(frame, imgsz=d["imgsz"], conf=d["conf"], device=self.device, verbose=False)[0]
        return [Det(int(c), *map(float, xy), float(s)) for c, s, xy in
                zip(r.boxes.cls.tolist(), r.boxes.conf.tolist(), r.boxes.xyxyn.tolist())]

    def new_context(self) -> ContextModule | None:
        return None if self._t3 is None else self._t3.clone_empty()

    def declared_path(self, camera_id: str) -> Path:
        return self.khai_bao_dir / f"{camera_id}.json"

    def camera(self, camera_id: str, fps: float | None = None, name: str | None = None) -> "Camera":
        return Camera(self, camera_id, fps or float(self.s.get("target_fps", 15)), name)

    def info(self) -> dict[str, Any]:
        return {"phien_ban": __version__, "thiet_bi": self.device, "tier0": self.s["tier0"]["enabled"],
                "tier1": Path(self.s["tier1"]["weights"]).name, "tier1_conf": self.s["tier1"]["conf"],
                "tier3": self.t3_cfg is not None, "tier3_clip": bool(self.t3_cfg and self.t3_cfg["verify"]["enabled"]),
                "tier3_gop": bool(self.t3_cfg and self.t3_cfg["detector"].get("ensemble", {}).get("enabled"))}


class Camera:
    """Trang thai 1 camera. `process` phai duoc goi theo DUNG thu tu thoi gian, voi toc do ~`fps` khung/giay
    (Tier 0 va dac trung theo thoi gian cua Tier 2 tinh theo fps nay)."""

    def __init__(self, engine: Engine, camera_id: str, fps: float, name: str | None = None):
        self.e, self.id, self.name, self.fps = engine, camera_id, name or camera_id, float(fps)
        self.lock = threading.RLock()
        self.mute_until = -1.0
        self.reset()

    def reset(self):
        """Ve trang thai dau (xoa vet, ban do do vat, muc chot); nap lai do vat khai bao cua camera."""
        with self.lock:
            self.gate = Mog2Gate(self.fps)
            self.ctx = self.e.new_context()
            if self.ctx is not None:
                self.ctx.reset(self.e.declared_path(self.id))
            self.t2 = HybridTier2(self.e.t2_cfg, context=None if self.ctx is None else self._ctx_locked)
            self.prev_latched, self.n, self.awake_n = AN_TOAN, 0, 0
            self.sent_hist: deque = deque(maxlen=3)  # sentinel (AUTO2 vong 5): 3 lan YOLO canh gac gan nhat co box >= nguong?
            self.sent_until, self.sent_n = -1.0, 0
            self.last: tuple | None = None  # (frame, decision, dets, awake) de ve anh khi can
            self.last_result: dict[str, Any] | None = None

    def reload_declared(self):
        """Sau khi sua file khai bao do vat (configs/khai_bao/<camera>.json): nap lai, giu vet dang theo doi."""
        with self.lock:
            if self.ctx is not None:
                self.ctx.reset(self.e.declared_path(self.id))

    def _ctx_locked(self, t, frame, tracks):
        with self.e.gpu_lock:
            self.ctx(t, frame, tracks)

    def acknowledge(self, mute_s: float = 0.0):
        """Nguoi dung xac nhan da xu ly: bo muc chot. Lua con thi he thong bao lai — tru khi `mute_s` > 0 (tam im canh bao)."""
        with self.lock:
            self.t2.latched, self.t2.latched_at, self.t2.susp_until = AN_TOAN, None, -1.0
            self.prev_latched = AN_TOAN
            t = self.last[1].t if self.last else 0.0
            self.mute_until = t + mute_s if mute_s > 0 else -1.0

    def process(self, frame: np.ndarray, t: float) -> dict[str, Any]:
        with self.lock:
            g = self.gate.process(frame)
            t0 = self.e.s["tier0"]
            # hold_while_track (AUTO2 vong 3): con vet song -> YOLO van chay du canh 'tinh' (lua nho dung yen khong lam thuc MOG2)
            awake = g.awake or not t0["enabled"] or (bool(t0.get("hold_while_track", False))
                                                      and any(tr.state in ("visible", "hidden") for tr in self.t2.tracks))
            dets = None
            every = int(t0.get("sentinel_every", 0))
            if every > 0 and not awake:  # sentinel (AUTO2 vong 5): cong ngu -> YOLO canh gac thua moi `every` khung;
                if t < self.sent_until:  # 2/3 lan gan nhat co box >= sentinel_conf -> thuc `sentinel_hold` giay
                    awake = True
                elif self.n % every == 0:
                    sd = self.e.detect(frame)
                    self.sent_hist.append(any(d.score >= float(t0.get("sentinel_conf", 0.10)) for d in sd))
                    if sum(self.sent_hist) >= 2:
                        self.sent_until, awake, dets = t + float(t0.get("sentinel_hold", 10.0)), True, sd
                        self.sent_n += 1
            if dets is None:
                dets = self.e.detect(frame) if awake else []
            dec = self.t2.update(t, frame, dets, self.gate.last_fg)
            self.n += 1
            self.awake_n += awake
            self.last = (frame, dec, dets, awake)
            res = self._result(dec, awake)
            self.last_result = res
            return res

    def _result(self, dec, awake: bool) -> dict[str, Any]:
        top = max(dec.tracks, key=lambda tr: (tr.level, tr.risk or 0), default=None)
        res = {"camera_id": self.id, "t": round(dec.t, 3), "muc": dec.level, "muc_chot": dec.latched,
               "ten_muc": LEVEL_NAME[dec.latched], "nhan_muc": LEVEL_VI[dec.latched], "che_do": dec.mode,
               "tier0_thuc": bool(awake), "lan_dau": {k: None if v is None else round(v, 2) for k, v in dec.first.items()},
               "vet": [self._track(tr) for tr in dec.tracks], "canh_bao": None}
        if dec.latched > self.prev_latched and dec.latched >= NGHI_NGO and dec.t > self.mute_until:
            res["canh_bao"] = self._alert(dec, top)
        self.prev_latched = dec.latched
        return res

    @staticmethod
    def _track(tr) -> dict[str, Any]:
        b = tr.box
        return {"id": tr.tid, "lop": "lua" if tr.cls == 0 else "khoi", "muc": tr.level, "trang_thai": tr.state,
                "rui_ro": None if tr.risk is None else round(tr.risk, 1), "ly_do": tr.reason,
                "box": [round(b.x1, 4), round(b.y1, 4), round(b.x2, 4), round(b.y2, 4)], "vi_tri": location_text(b),
                "ngu_canh": describe(tr.context) if tr.context else None,
                "vat_chay": list(tr.context["vat_chay"]) if tr.context and tr.context.get("vat_chay") else None}

    def _alert(self, dec, top) -> dict[str, Any]:
        lop = "lửa" if top is None or top.cls == 0 else "khói"
        where = describe(top.context) if top is not None and top.context else (f"vị trí {location_text(top.box)}" if top else "")
        return {"camera_id": self.id, "camera": self.name, "muc": dec.latched, "ten_muc": LEVEL_NAME[dec.latched],
                "t": round(dec.t, 2), "luc": datetime.now().astimezone().isoformat(timespec="seconds"),
                "noi_dung": f"{LEVEL_VI[dec.latched]} — {self.name}: phát hiện {lop} · {where}",
                "luat": top.reason if top is not None else "", "box": self._track(top)["box"] if top is not None else None}

    def render(self, out_w: int | None = None, title: str | None = None) -> np.ndarray | None:
        from .render import render
        with self.lock:
            if self.last is None:
                return None
            frame, dec, dets, awake = self.last
            return render(frame, dec, dets, awake, title or self.name, out_w or self.e.s["render"]["out_w"], self.ctx)

    def stats(self) -> dict[str, Any]:
        c = self.ctx
        st = {"so_khung": self.n, "tier0_thuc": round(self.awake_n / max(1, self.n), 3), "canh_gac_danh_thuc": self.sent_n}
        if c is not None:
            st["tier3"] = {"so_lan_goi": c.n_calls, "ms_trung_vi": round(float(np.median(c.ms)), 1) if c.ms else None,
                           "xac_minh_lan": len(c.ms_verify),
                           "xac_minh_ms_trung_vi": round(float(np.median(c.ms_verify)), 1) if c.ms_verify else None,
                           "do_vat": sorted({o.name for o in c.objects}), "khai_bao": sorted({o.name for o in c.declared}),
                           "doi_nhan": sorted({f"{a}->{b}" for a, b, tag in c.relabels if tag == "doi"})}
        return st


def process_video(engine: Engine, path: str | Path, out_video: str | Path | None = None, camera_id: str = "video",
                  name: str | None = None, target_fps: float | None = None,
                  progress: Callable[[float], None] | None = None) -> dict[str, Any]:
    """Chay ca video (file / URL ma OpenCV doc duoc) -> tom tat + dong thoi gian (moi 0,5 s) + danh sach canh bao.
    Lay khung cach deu ve ~target_fps (mac dinh config) — giong het luc kiem dinh 49 video."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError(f"Khong mo duoc video: {path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 15.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    stride = max(1, round(fps / (target_fps or engine.s.get("target_fps", 15))))
    cam = Camera(engine, camera_id, fps / stride, name or Path(str(path)).stem)
    writer, timeline, alerts, res = None, [], [], None
    t0, i = time.time(), 0
    while True:
        if i % stride:
            if not cap.grab():
                break
            i += 1
            continue
        ok, frame = cap.read()
        if not ok:
            break
        t = i / fps
        i += 1
        res = cam.process(frame, t)
        if res["canh_bao"]:
            alerts.append(res["canh_bao"])
        if out_video is not None:
            img = cam.render()
            if writer is None:
                Path(out_video).parent.mkdir(parents=True, exist_ok=True)
                writer = cv2.VideoWriter(str(out_video), cv2.VideoWriter_fourcc(*"mp4v"), fps / stride, (img.shape[1], img.shape[0]))
            writer.write(img)
        if not timeline or t - timeline[-1]["t"] >= 0.5:
            timeline.append({k: res[k] for k in ("t", "muc", "muc_chot", "vet")})
        if progress is not None and total and cam.n % 30 == 0:
            progress(min(1.0, i / total))
    cap.release()
    if writer is not None:
        writer.release()
    levels = [x["muc"] for x in timeline]
    return {"video": str(path), "camera": cam.name, "fps_xu_ly": round(fps / stride, 2), "so_khung": cam.n,
            "giay_xu_ly": round(time.time() - t0, 1), "muc_cao_nhat": max(levels + [0]),
            "nhan_muc_cao_nhat": LEVEL_VI[max(levels + [0])], "muc_chot_cuoi": res["muc_chot"] if res else 0,
            "lan_dau": res["lan_dau"] if res else {}, "canh_bao": alerts, "thong_ke": cam.stats(),
            "video_ra": None if out_video is None else str(out_video), "dong_thoi_gian": timeline}
