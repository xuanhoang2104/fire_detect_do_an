"""Kiem tra goi trien khai voi mo hinh THAT (T_26n; YOLOE-26l + CLIP o test cuoi): dinh dang ket qua, chot / xac nhan,
dung chung mo hinh giua camera, chay ca video."""
import copy
import tempfile
from pathlib import Path

import cv2
import numpy as np

from firesmoke.common.boxes import Det
from firesmoke.pipeline import Camera, Engine, load_settings, process_video
from firesmoke.tier2.hybrid import AN_TOAN, NGUY_HIEM

_ENG = {}


def _engine(tier3: bool) -> Engine:
    if tier3 not in _ENG:
        s = copy.deepcopy(load_settings())
        s["tier3"]["enabled"] = tier3
        _ENG[tier3] = Engine(s)
    return _ENG[tier3]


def _frames(n, rng, fire=True):
    for i in range(n):
        f = np.full((360, 640, 3), 50, np.uint8)
        if fire:  # dom sang cam doi hinh moi khung
            m = rng.random((80, 60)) > 0.4
            f[200:280, 300:360][m] = (0, 140, 255)
        yield f


def test_result_format_and_render():
    cam = _engine(False).camera("thu", fps=15)
    rng = np.random.default_rng(0)
    for i, f in enumerate(_frames(30, rng)):
        r = cam.process(f, i / 15)
    for k in ("camera_id", "t", "muc", "muc_chot", "ten_muc", "nhan_muc", "che_do", "tier0_thuc", "lan_dau", "vet", "canh_bao"):
        assert k in r, k
    assert 0 <= r["muc"] <= 3 and r["camera_id"] == "thu"
    for v in r["vet"]:
        assert v["lop"] in ("lua", "khoi") and len(v["box"]) == 4
    img = cam.render(out_w=640)
    assert img is not None and img.shape[1] == 640


def test_acknowledge_clears_latch_and_mutes():
    cam = _engine(False).camera("xac_nhan", fps=15)
    cam.process(np.zeros((360, 640, 3), np.uint8), 0.0)
    cam.t2.latched = cam.prev_latched = NGUY_HIEM
    cam.acknowledge(mute_s=30)
    assert cam.t2.latched == AN_TOAN and cam.prev_latched == AN_TOAN and cam.mute_until == 30.0


def test_process_video_smoke():
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "thu.mp4"
        w = cv2.VideoWriter(str(src), cv2.VideoWriter_fourcc(*"mp4v"), 15, (640, 360))
        for f in _frames(45, np.random.default_rng(1)):
            w.write(f)
        w.release()
        res = process_video(_engine(False), src, Path(d) / "ra.mp4")
        assert res["so_khung"] == 45 and Path(res["video_ra"]).stat().st_size > 0
        assert res["dong_thoi_gian"] and isinstance(res["canh_bao"], list)


def _stub_engine(**tier0):
    """Dung lai cau hinh that, YOLO GIA luon thay 1 box lua 0,5 (de kiem co che cong, khong phu thuoc mo hinh)."""
    base = _engine(False)

    class Stub:
        s, t2_cfg, gpu_lock, calls = copy.deepcopy(base.s), base.t2_cfg, base.gpu_lock, 0

        def new_context(self):
            return None

        def declared_path(self, cid):
            return base.declared_path(cid)

        def detect(self, frame):
            self.calls += 1
            return [Det(0, 0.45, 0.45, 0.5, 0.5, 0.5)]

    st = Stub()
    st.s["tier0"].update(enabled=True, hold_while_track=False, **tier0)
    return st


def test_sentinel_wakes_sleeping_gate():
    """AUTO2 vong 5: canh tinh -> cong MOG2 ngu; YOLO canh gac moi 5 khung thay box >= 0,10 2/3 lan -> thuc 10 s.
    Tat canh gac (0) -> canh tinh khong bao gio goi YOLO sau khi cong ngu."""
    f = np.full((360, 640, 3), 60, np.uint8)
    off = Camera(_stub_engine(sentinel_every=0), "tat", 15)
    r_off = [off.process(f, i / 15) for i in range(90)]
    on = Camera(_stub_engine(sentinel_every=5, sentinel_conf=0.10, sentinel_hold=10.0), "bat", 15)
    r_on = [on.process(f, i / 15) for i in range(90)]
    assert not any(r["tier0_thuc"] for r in r_off[45:]), "canh tinh: cong phai ngu"
    assert on.sent_n >= 1 and all(r["tier0_thuc"] for r in r_on[45:])
    assert on.stats()["canh_gac_danh_thuc"] == on.sent_n


def test_tier3_models_shared_between_cameras():
    eng = _engine(True)
    a, b = eng.camera("a"), eng.camera("b")
    assert a.ctx is not b.ctx  # ban do do vat rieng
    assert a.ctx._model is b.ctx._model is not None  # model dung chung (nap 1 lan)
    assert eng.t3_cfg["verify"]["enabled"] == (a.ctx._verifier is not None)
    r = a.process(np.full((360, 640, 3), 80, np.uint8), 0.0)
    assert r["muc"] == AN_TOAN
