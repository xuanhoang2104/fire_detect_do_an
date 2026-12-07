"""Bo quyet dinh "he thong nhom v2": goi goi trien khai firesmoke_deploy (pipeline_v2 cua nhom) qua HTTP.

Goi do co may chu rieng (server/app.py: MOG2 -> YOLO26n -> vet + logic mo -> ngu canh do vat) va dung 1 ten thu vien
`firesmoke` trung voi du an nay, nen KHONG nap chung tien trinh: FireWatch tu doc camera/video, day TUNG KHUNG toi
POST /v1/cameras/{id}/frame (README cua goi, muc 3.3) roi doi ket qua sang Decision cua app. Khong sua code cua goi.

Quy doi muc (goi co 4 muc):  0 an_toan, 1 theo_doi -> An toan (theo doi = im lang, dung thiet ke cua nhom)
                              2 nghi_ngo -> Nghi ngo ; 3 nguy_hiem -> Nguy hiem (goi tu CHOT, khong boc LatchingDecider)
Bo quyet dinh nay TU PHAT HIEN: `own_detections` (box cua goi, de ve) va `own_awake` (Tier 0 cua goi co danh thuc YOLO).
"""

from __future__ import annotations

import http.client
import json
import logging
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np

from firesmoke.decision.base import Decision, Level
from firesmoke.detection.yolo_detector import Detection

logger = logging.getLogger(__name__)

LEVEL_OF = {0: Level.SAFE, 1: Level.SAFE, 2: Level.SUSPICIOUS, 3: Level.DANGER}
TEN_MUC = {0: "An toàn", 1: "Theo dõi", 2: "Nghi ngờ", 3: "Nguy hiểm"}
# Phien ban endpoint rieng cua FireWatch ma scripts/v2_server.py gan vao may chu (POST /firewatch/tier1_conf).
# May chu bat tu ban launcher cu (trang thai khong co so nay) -> khoi dong lai de co endpoint.
FIREWATCH_API = 3   # 1: POST dat nguong; 2: + GET doc nguong / so camera; 3: + lich quet do vat Tier 3 tung camera


def http_transport(base_url: str, api_key: str | None = None, timeout: float = 10.0) -> Callable:
    """transport(method, path, params=None, data=None) -> dict JSON. data = bytes BMP/PNG/JPEG (gui dang multipart 'file').

    Giu 1 ket noi HTTP/1.1 (keep-alive) cho ca lan chay: 27/11 do bang cProfile, mo ket noi TCP moi cho moi khung
    ton ~5,6 ms tren Windows. Ket noi cu bi may chu dong (het han keep-alive) -> mo lai va gui lai 1 lan: may chu
    dong ket noi truoc khi doc yeu cau nen khung khong bi xu ly 2 lan."""
    u = urllib.parse.urlsplit(base_url)
    conn_cls = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
    host, port, prefix = u.hostname or "127.0.0.1", u.port, u.path.rstrip("/")
    state: dict = {"conn": None}
    lock = threading.Lock()
    stale = (http.client.RemoteDisconnected, ConnectionResetError, ConnectionAbortedError, BrokenPipeError,
             http.client.CannotSendRequest, http.client.BadStatusLine)

    def _drop() -> None:
        conn, state["conn"] = state["conn"], None
        if conn is not None:
            try:
                conn.close()
            except OSError:
                pass

    def call(method: str, path: str, params: dict | None = None, data: bytes | None = None) -> dict:
        url = prefix + path + (("?" + urllib.parse.urlencode(params)) if params else "")
        headers = {"X-API-Key": api_key} if api_key else {}
        body = None
        if data is not None:
            boundary = uuid.uuid4().hex
            if data[:2] == b"BM":
                ext, mime = "bmp", "image/bmp"
            elif data[:4] == b"\x89PNG":
                ext, mime = "png", "image/png"
            else:
                ext, mime = "jpg", "image/jpeg"
            body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"f.{ext}\"\r\n"
                    f"Content-Type: {mime}\r\n\r\n").encode() + data + f"\r\n--{boundary}--\r\n".encode()
            headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        with lock:
            for attempt in (0, 1):
                reused = state["conn"] is not None
                if not reused:
                    state["conn"] = conn_cls(host, port, timeout=timeout)
                try:
                    state["conn"].request(method, url, body=body, headers=headers)
                    r = state["conn"].getresponse()
                    status, raw = r.status, r.read()
                    if r.will_close:
                        _drop()
                    break
                except stale as exc:
                    _drop()
                    if reused and attempt == 0:
                        continue   # ket noi keep-alive cu da bi dong -> thu lai 1 lan bang ket noi moi
                    raise ConnectionError(f"Khong ket noi duoc may chu he thong nhom (v2) {base_url}: {exc}") from exc
                except (TimeoutError, OSError, http.client.HTTPException) as exc:
                    _drop()
                    raise ConnectionError(f"Khong ket noi duoc may chu he thong nhom (v2) {base_url}: {exc}") from exc
        if status >= 400:
            raise ConnectionError(f"May chu he thong nhom (v2) loi {status} o {path}: "
                                  f"{raw.decode('utf-8', 'replace')[:200]}")
        return json.loads(raw.decode("utf-8") or "{}")

    return call


def _project_root() -> Path:
    from firesmoke.config import PROJECT_ROOT

    return PROJECT_ROOT


def read_server_state(state_path: Path) -> dict | None:
    """Trang thai may chu v2 do scripts/v2_server.py ghi (pid, tier3_overrides, phien_ban). None = khong co / hong."""
    try:
        return json.loads(Path(state_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _same_dir(a: str | None, b: str | None) -> bool:
    try:
        return Path(str(a)).resolve() == Path(str(b)).resolve()
    except (OSError, ValueError):
        return str(a) == str(b)


def needs_restart(state: dict | None, tier3_overrides: dict, settings_overrides: dict | None = None,
                  package_dir: str | None = None) -> bool:
    """May chu DANG chay co dung thiet lap (Tier 3 + config.yaml + GOI) mong muon khong. Khong co trang thai (may chu khong
    do FireWatch bat, vd chay tay theo README) -> KHONG tu tat tien trinh la (chi canh bao).
    27/11: so ca thu muc goi - truoc day doi decision.v2.package_dir khong khoi dong lai may chu -> app dung tiep goi cu."""
    return state is not None and ((state.get("tier3_overrides") or {}) != (tier3_overrides or {})
                                  or (state.get("settings_overrides") or {}) != (settings_overrides or {})
                                  or state.get("firewatch_api") != FIREWATCH_API
                                  or (package_dir is not None and state.get("package") is not None
                                      and not _same_dir(state["package"], package_dir)))


def ensure_server(url: str, *, auto_start: bool, python: str | None, package_dir: str | None,
                  start_timeout: float = 180.0, log_path: Path | None = None,
                  tier3_overrides: dict | None = None, settings_overrides: dict | None = None,
                  state_path: Path | None = None) -> None:
    """May chu cua goi dang chay dung thiet lap? Chua chay (hoac khac thiet lap Tier 3) va auto_start -> khoi dong qua
    scripts/v2_server.py (ghi de Tier 3, khong sua goi) roi cho san sang (nap mo hinh 15-60 s)."""
    tier3_overrides, settings_overrides = tier3_overrides or {}, settings_overrides or {}
    root = _project_root()
    state_path = Path(state_path or root / "runs" / "detect" / "app" / "v2_server_state.json")
    health = http_transport(url, timeout=3.0)

    def healthy() -> bool:
        try:
            return bool(health("GET", "/health").get("ok"))
        except ConnectionError:
            return False

    if healthy():
        state = read_server_state(state_path)
        if needs_restart(state, tier3_overrides, settings_overrides, package_dir):
            try:
                busy = int(health("GET", "/health").get("so_camera", 0))
            except ConnectionError:
                busy = 0
            if busy:   # dang co lan chay khac dung may chu (app / danh gia) -> khong duoc tat ngang cua ho
                raise ConnectionError(
                    f"May chu he thong nhom (v2) dang phuc vu {busy} camera voi thiet lap khac "
                    f"(Tier 3 {state.get('tier3_overrides')}, config {state.get('settings_overrides')}) - "
                    "doi lan chay do xong roi thu lai")
        if not needs_restart(state, tier3_overrides, settings_overrides, package_dir):
            if state is None and tier3_overrides:
                logger.warning("May chu v2 dang chay khong do FireWatch bat -> khong ap duoc tier3_overrides %s", tier3_overrides)
            return
        if not auto_start:
            logger.warning("May chu v2 dang chay khac cau hinh (auto_start tat - giu nguyen)")
            return
        import psutil

        logger.info("May chu v2 dang chay khac thiet lap -> khoi dong lai (Tier 3 %s, config %s)",
                    tier3_overrides, settings_overrides)
        try:   # chi tat dung launcher cua FireWatch: PID cu co the da duoc cap cho tien trinh khac
            proc = psutil.Process(int(state["pid"]))
            ours = any("v2_server.py" in part for part in proc.cmdline())
        except (psutil.Error, KeyError, ValueError):
            ours = False
        if not ours:
            raise ConnectionError(f"May chu v2 o {url} khong do FireWatch khoi dong (pid trong {state_path} khong "
                                  "con la scripts/v2_server.py) - tat may chu do roi chay lai de app tu khoi dong")
        proc.kill()
        end = time.monotonic() + 15
        while healthy() and time.monotonic() < end:
            time.sleep(0.5)
    if not auto_start:
        raise ConnectionError(f"May chu he thong nhom (v2) chua chay o {url} (decision.v2.auto_start = false)")
    if not python or not Path(python).is_file() or not package_dir or not Path(package_dir).is_dir():
        raise ConnectionError(f"Khong khoi dong duoc may chu v2: kiem tra decision.v2.python ({python}) va "
                              f"decision.v2.package_dir ({package_dir}) trong configs/app.yaml")
    port = urllib.parse.urlparse(url).port or 8001
    cmd = [python, str(root / "scripts" / "v2_server.py"), "--package", str(package_dir), "--port", str(port),
           "--tier3-overrides", json.dumps(tier3_overrides), "--settings-overrides", json.dumps(settings_overrides),
           "--state", str(state_path)]
    if log_path is None:   # log de trong du an nay - khong ghi gi vao thu muc goi cua nhom
        log_path = root / "runs" / "detect" / "app" / "server_v2.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log = open(log_path, "ab")   # noqa: SIM115 - giu mo cho tien trinh con
    flags = (subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW) if sys.platform == "win32" else 0
    # cwd = thu muc goc cua goi (README: "luon chay tu thu muc goc"); song tiep sau khi lan chay nay ket thuc
    subprocess.Popen(cmd, cwd=package_dir, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                     creationflags=flags, start_new_session=sys.platform != "win32")
    logger.info("Dang khoi dong may chu he thong nhom (v2): Tier 3 %s, config %s", tier3_overrides, settings_overrides)
    end = time.monotonic() + start_timeout
    while time.monotonic() < end:
        time.sleep(2.0)
        if healthy():
            return
    raise ConnectionError(f"May chu he thong nhom (v2) khong san sang sau {start_timeout:.0f} s - xem {log_path}")


class V2Decider:
    """Moi doi tuong = 1 camera rieng tren may chu cua goi (trang thai sach cho moi lan chay / moi video).

    tier1_conf: nguong tin cay YOLO26n cua goi (thanh truot trong app). Dat 1 lan truoc khung dau qua endpoint cua
    launcher, co hieu luc ngay (khong nap lai mo hinh). None = nguong goc cua may chu (config.yaml + settings_overrides).
    Nguong la cua CA may chu - FireWatch chi cho 1 lan chay mot luc nen khong dung nhau."""

    def __init__(self, url: str = "http://127.0.0.1:8001", fps: float = 15.0, jpeg_quality: int = 90,
                 timeout: float = 10.0, api_key: str | None = None, auto_start: bool = True,
                 python: str | None = None, package_dir: str | None = None, start_timeout: float = 180.0,
                 tier3_overrides: dict | None = None, settings_overrides: dict | None = None,
                 tier1_conf: float | None = None, transport: Callable | None = None, camera_id: str | None = None,
                 tier3_schedule: dict | None = None, kind: str | None = None):
        self.url, self.fps, self.quality = url, float(fps), int(jpeg_quality)
        # 30/11: lich quet do vat Tier 3 theo loai nguon (video | live) - {"first_s": 3, "every_s": 60}; None = cach cua goi
        self.tier3_plan = (tier3_schedule or {}).get(kind or "") if kind else None
        self._plan_set = False
        self.tier1_conf = None if tier1_conf is None else float(tier1_conf)
        self._conf_set = False
        self._call = transport or http_transport(url, api_key, timeout)
        self._server = None if transport is not None else dict(
            auto_start=auto_start, python=python, package_dir=package_dir, start_timeout=start_timeout,
            tier3_overrides=tier3_overrides or {}, settings_overrides=settings_overrides or {})
        self.cid = camera_id or f"firewatch_{uuid.uuid4().hex[:8]}"
        self.own_detections: list[Detection] = []
        self.own_awake = False
        self._prev: Level = Level.SAFE
        self._ready = transport is not None

    # ---- giao dien Decider
    def update(self, timestamp: float, detections: list[Detection], frame: np.ndarray | None = None) -> Decision | None:
        if frame is None:
            return None
        if not self._ready:
            ensure_server(self.url, **self._server)
            self._ready = True
        if not self._conf_set:
            self._set_conf()
            self._conf_set = True
        if not self._plan_set:
            self._set_tier3_plan()
            self._plan_set = True
        # jpeg_quality <= 0 -> khong mat mat: goi nhan DUNG khung da giai ma nhu luc kiem dinh. 25/11: JPEG q90
        # lam Tier 2 cua goi GScV8b bao Nguy hiem sai (canh tay, 3.mp4 ~38 s) va bo sot 2.mp4 - nhieu khoi JPEG = "doi hinh dang"
        # 27/11: BMP thay PNG (van giong het tung diem anh): PNG muc nen 1 ton ~23 ms/khung, BMP < 1 ms.
        if self.quality <= 0:
            ok, buf = cv2.imencode(".bmp", frame)
        else:
            ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, self.quality])
        if not ok:
            return None
        res = self._call("POST", f"/v1/cameras/{self.cid}/frame",
                         params={"t": round(float(timestamp), 3), "fps": self.fps}, data=buf.tobytes())
        h, w = frame.shape[:2]
        self.own_awake = bool(res.get("tier0_thuc", True))
        # 07/12 (A1, docs/44 muc 1; cung ban va nhanh Hoang 04/12): chi ve vet >= Nghi ngo (muc >= 2). Vet muc Theo doi la
        # "im lang" theo thiet ke (nguoi dung khong thay), truoc day van bi ve -> box tren nguoi / da nguoi (docs/44 muc 5.8).
        # Muc, canh bao, cau giai thich, fire_ratio / smoke_ratio duoi day van tinh MOI vet.
        self.own_detections = [
            Detection("fire" if v.get("lop") == "lua" else "smoke", (v.get("rui_ro") or 0.0) / 100.0,
                      (v["box"][0] * w, v["box"][1] * h, v["box"][2] * w, v["box"][3] * h))
            for v in res.get("vet", []) if int(v.get("muc") or 0) >= 2]
        level, observed = LEVEL_OF[int(res["muc_chot"])], LEVEL_OF[int(res["muc"])]
        changed, self._prev = level != self._prev, level
        lops = {v.get("lop") for v in res.get("vet", [])}
        return Decision(level, float("lua" in lops), float("khoi" in lops), 1, changed=changed, observed=observed,
                        latched=level is Level.DANGER and observed is not Level.DANGER,
                        reason=self._reason(res))

    def _set_conf(self) -> None:
        """Gui nguong cua lan chay nay (khong chon -> dua may chu ve nguong goc, khong ke thua lan chay truoc).
        Nguong la cua ca may chu: dang co camera khac (vd evaluate_system chay cung luc app) voi nguong khac -> bao loi,
        khong doi ngam nguong cua lan chay do."""
        try:
            cur = self._call("GET", "/firewatch/tier1_conf")
        except ConnectionError as exc:
            self._no_conf_endpoint(exc)
            return
        want = cur.get("mac_dinh") if self.tier1_conf is None else self.tier1_conf
        now, busy = cur.get("tier1_conf"), int(cur.get("so_camera") or 0)
        if busy and want is not None and now is not None and abs(float(now) - float(want)) > 1e-9:
            raise ConnectionError(f"May chu he thong nhom (v2) dang phuc vu {busy} camera voi nguong {now} - "
                                  f"doi lan chay do xong roi thu lai voi nguong {want} (khong con lan chay nao -> "
                                  "camera sot lai tu lan bi buoc dung: tat may chu v2 de app khoi dong lai)")
        self._call("POST", "/firewatch/tier1_conf", params={} if self.tier1_conf is None else {"conf": self.tier1_conf})

    def _set_tier3_plan(self) -> None:
        """Dat lich quet do vat Tier 3 cho camera nay truoc khung dau (giam giat: detector do vat 0,3-1 s / lan)."""
        if not self.tier3_plan:
            return
        params = {"camera_id": self.cid, "first_s": float(self.tier3_plan.get("first_s", 3.0)),
                  "every_s": float(self.tier3_plan.get("every_s", 60.0))}
        try:
            self._call("POST", "/firewatch/tier3_lich", params=params)
        except ConnectionError as exc:
            logger.warning("May chu v2 khong nhan lich quet do vat (%s) - dung nhip cua goi", exc)

    def _no_conf_endpoint(self, exc: ConnectionError) -> None:
        """May chu khong co endpoint dat nguong (vd chay tay theo README cua goi)."""
        if self.tier1_conf is None:
            logger.warning("May chu v2 khong co endpoint dat nguong - dung nguong cua may chu (%s)", exc)
            return
        try:
            now = self._call("GET", "/health").get("tier1_conf")
        except ConnectionError:
            now = None
        if now is not None and abs(float(now) - self.tier1_conf) <= 1e-9:
            logger.warning("May chu v2 khong co endpoint dat nguong nhung da dung san nguong %s", now)
            return
        raise ConnectionError(
            f"Khong dat duoc nguong tin cay {self.tier1_conf} cho he thong nhom (v2) o {self.url} (may chu dang dung "
            f"nguong {now}): {exc}. May chu khong do FireWatch khoi dong thi tat no de app tu khoi dong lai") from exc

    def _reason(self, res: dict) -> str:
        alert = res.get("canh_bao")
        if alert:   # "NGUY HIEM — <ma camera noi bo>: phat hien lua ..." -> bo ma noi bo (app/Telegram da co ten camera)
            text = (alert.get("noi_dung") or "").replace(f" — {self.cid}:", ":")
            return " · ".join(x for x in (text, alert.get("luat")) if x)
        vet = res.get("vet") or []
        if not vet:
            return f"Hệ thống nhóm (v2): {TEN_MUC[int(res['muc_chot'])]}"
        top = max(vet, key=lambda v: (v.get("muc", 0), v.get("rui_ro") or 0))
        lop = "lửa" if top.get("lop") == "lua" else "khói"
        parts = [f"{TEN_MUC[int(res['muc_chot'])]} (v2)", f"vệt {lop}", top.get("ly_do"),
                 top.get("ngu_canh") or top.get("vi_tri"), "bị che" if top.get("trang_thai") == "hidden" else None]
        return " · ".join(p for p in parts if p)

    def ack(self) -> None:
        """Nut "Da kiem tra - an toan" cua app -> bo muc chot o may chu cua goi."""
        self._call("POST", f"/v1/cameras/{self.cid}/xac_nhan")

    def reset(self) -> None:
        self._prev = Level.SAFE
        if self._ready:
            try:
                self._call("POST", f"/v1/cameras/{self.cid}/reset")
            except ConnectionError:
                pass   # camera chua tung duoc tao tren may chu (chua gui khung nao)

    def close(self) -> None:
        """Xoa camera tren may chu khi lan chay ket thuc (giai phong bo nho cua goi)."""
        if self._ready:
            try:
                self._call("DELETE", f"/v1/cameras/{self.cid}")
            except ConnectionError:
                pass
