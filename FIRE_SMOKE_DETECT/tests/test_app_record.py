"""Test API tab "Quay video" (/api/record...) - camera gia, khong can mang."""

from __future__ import annotations

import ipaddress
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient

from firesmoke.app.recorder import CameraRecorder
from firesmoke.server.api import create_app

APP_CFG = {
    "app": {"output_dir": "runs/detect/app", "video_dirs": ["DATA"], "recommended_model": "good"},
    "decision": {"backend": "simple"},
    "recorder": {"default_folder": "DATA/eval/nhieu_moi", "fps": 15},
}


class _Fake:
    def __init__(self, n):
        self.n = n

    def __call__(self, config):
        self.config = config
        return self

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def stream(self):
        for i in range(self.n):
            time.sleep(0.002)
            yield np.zeros((96, 160, 3), np.uint8), i / 15


@pytest.fixture
def env(tmp_path):
    w = tmp_path / "runs" / "detect" / "good" / "weights"
    w.mkdir(parents=True)
    (w / "best.pt").write_bytes(b"x")
    (tmp_path / "DATA").mkdir()
    fake = _Fake(n=20)
    app = create_app(root=tmp_path, app_cfg=APP_CFG, spawn=lambda *a: 4242, pid_alive=lambda pid: True,
                     saved_url_fn=lambda: "rtsp://admin:secret@192.168.1.3:554/H.264",
                     subnet_fn=lambda: ipaddress.ip_network("192.168.1.0/24"),
                     recorder=CameraRecorder(client_factory=fake))
    return {"c": TestClient(app), "root": tmp_path, "fake": fake}


def _wait_done(c):
    for _ in range(250):
        if not c.get("/api/record").json()["status"]["recording"]:
            return
        time.sleep(0.02)
    raise AssertionError("van dang quay")


def test_record_to_default_folder_and_list(env):
    c = env["c"]
    st = c.get("/api/record").json()
    assert st["folder"] == "DATA/eval/nhieu_moi" and st["files"] == [] and not st["status"]["recording"]
    r = c.post("/api/record/start", json={"ip": "192.168.1.3", "label": "den dau IR", "seconds": 0})
    assert r.status_code == 200 and r.json()["file"].startswith("den_dau_IR_")
    assert env["fake"].config.source.endswith("@192.168.1.3:554/H.264")      # dung IP da chon, mat khau tu file
    assert env["fake"].config.target_fps == 15
    _wait_done(c)
    st = c.get("/api/record").json()
    assert [f["name"] for f in st["files"]] == [r.json()["file"]]
    assert (env["root"] / "DATA" / "eval" / "nhieu_moi" / r.json()["file"]).is_file()
    assert "secret" not in str(st)


def test_record_folder_must_stay_inside_data(env):
    c = env["c"]
    for bad in ("../outside", "runs/detect", "C:/Windows"):
        r = c.post("/api/record/start", json={"ip": "192.168.1.3", "folder": bad})
        assert r.status_code == 400, bad
    assert c.get("/api/record", params={"folder": "../x"}).status_code == 400
    r = c.post("/api/record/start", json={"ip": "192.168.1.3", "folder": "DATA/quay_thu"})
    assert r.status_code == 200
    _wait_done(c)
    assert len(list((env["root"] / "DATA" / "quay_thu").glob("*.mp4"))) == 1


def test_record_rejects_ip_outside_lan(env):
    assert env["c"].post("/api/record/start", json={"ip": "8.8.8.8"}).status_code == 400


def test_record_and_live_monitoring_exclude_each_other(env):
    c = env["c"]
    env["fake"].n = 100_000
    assert c.post("/api/record/start", json={"ip": "192.168.1.3"}).status_code == 200
    assert c.post("/api/record/start", json={"ip": "192.168.1.3"}).status_code == 409       # dang quay
    r = c.post("/api/runs", json={"kind": "live", "ip": "192.168.1.3", "model": "good"})
    assert r.status_code == 409 and "quay" in r.json()["detail"].lower()
    assert c.post("/api/record/stop").status_code == 200
    _wait_done(c)
    assert c.post("/api/runs", json={"kind": "live", "ip": "192.168.1.3", "model": "good"}).status_code == 200
    assert c.post("/api/record/start", json={"ip": "192.168.1.3"}).status_code == 409       # dang giam sat


def test_record_preview_stream(env):
    c = env["c"]
    env["fake"].n = 100_000
    c.post("/api/record/start", json={"ip": "192.168.1.3"})
    for _ in range(100):
        if c.get("/api/record").json()["status"]["frames"] > 0:
            break
        time.sleep(0.02)
    r = c.get("/api/record/stream.mjpg", params={"limit": 1})
    assert r.status_code == 200 and b"image/jpeg" in r.content
    c.post("/api/record/stop")
    _wait_done(c)
