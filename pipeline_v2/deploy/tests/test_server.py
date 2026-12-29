"""Kiem tra may chu HTTP (FastAPI TestClient, nap mo hinh that theo config.yaml): suc khoe, day khung, anh chup, khai bao,
xac nhan, tai video -> job -> ket qua + video chu thich. Can goi `httpx`."""
import json
import shutil
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
from fastapi.testclient import TestClient

from firesmoke.pipeline import ROOT


def _jpg(f):
    return cv2.imencode(".jpg", f)[1].tobytes()


def test_server_end_to_end():
    from server.app import app, ST
    kb = ROOT / "configs" / "khai_bao" / "test_cam.json"
    with TestClient(app) as c:
        h = c.get("/health").json()
        assert h["ok"] is True and "thiet_bi" in h
        assert len(c.get("/v1/levels").json()) == 4
        # day khung
        for i in range(5):
            r = c.post("/v1/cameras/test_cam/frame", files={"file": ("f.jpg", _jpg(np.full((360, 640, 3), 60, np.uint8)), "image/jpeg")},
                       params={"t": i / 15})
            assert r.status_code == 200, r.text
            assert r.json()["camera_id"] == "test_cam"
        assert any(x["camera_id"] == "test_cam" for x in c.get("/v1/cameras").json())
        s = c.get("/v1/cameras/test_cam/snapshot.jpg")
        assert s.status_code == 200 and s.headers["content-type"] == "image/jpeg"
        assert c.post("/v1/cameras/test_cam/frame", files={"file": ("x.jpg", b"khong phai anh", "image/jpeg")}).status_code == 400
        # khai bao do vat
        body = {"do_vat": [{"vi": "đèn trang trí", "box": [0.1, 0.6, 0.2, 0.8]}]}
        assert c.put("/v1/cameras/test_cam/khai_bao", json=body).status_code == 200
        assert c.get("/v1/cameras/test_cam/khai_bao").json()["do_vat"][0]["vi"] == "đèn trang trí"
        if ST.engine.t3_cfg is not None:
            assert [o.cat for o in ST.cameras["test_cam"].cam.ctx.declared] == ["nguon_sang"]
        assert c.post("/v1/cameras/test_cam/xac_nhan", params={"tam_im_s": 10}).status_code == 200
        # tai video -> job
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "v.mp4"
            w = cv2.VideoWriter(str(src), cv2.VideoWriter_fourcc(*"mp4v"), 15, (640, 360))
            for _ in range(30):
                w.write(np.full((360, 640, 3), 70, np.uint8))
            w.release()
            r = c.post("/v1/videos", files={"file": ("v.mp4", src.read_bytes(), "video/mp4")}, params={"ten": "thu_video"})
            jid = r.json()["job_id"]
        for _ in range(120):
            j = c.get(f"/v1/jobs/{jid}").json()
            if j["trang_thai"] in ("xong", "loi"):
                break
            time.sleep(0.5)
        assert j["trang_thai"] == "xong", j
        assert j["ket_qua"]["so_khung"] == 30 and "dong_thoi_gian" not in j["ket_qua"]
        v = c.get(f"/v1/jobs/{jid}/video")
        assert v.status_code == 200 and len(v.content) > 1000
        assert isinstance(c.get("/v1/events").json(), list)
        assert c.delete("/v1/cameras/test_cam").status_code == 200
        # camera doc tu NGUON (file mau phat theo toc do that, giong RTSP)
        mau = sorted((ROOT / "mau").glob("*.mp4"))
        if mau:
            r = c.post("/v1/cameras", json={"camera_id": "luong", "source": str(mau[0])})
            assert r.status_code == 200, r.text
            for _ in range(40):
                s = c.get("/v1/cameras/luong", params={"vet": False}).json()
                if s["so_khung"] >= 20:
                    break
                time.sleep(0.5)
            assert s["so_khung"] >= 20 and s["trang_thai"] == "dang_chay", s
            assert c.post("/v1/cameras/luong/frame", files={"file": ("f.jpg", _jpg(np.zeros((8, 8, 3), np.uint8)), "image/jpeg")}).status_code == 409
            assert c.delete("/v1/cameras/luong").status_code == 200
    kb.unlink(missing_ok=True)
    shutil.rmtree(ROOT / "data" / "jobs" / jid, ignore_errors=True)
