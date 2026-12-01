"""Test chon 'He thong nhom v2' trong app (engine=v2 khi tao lan chay) - worker gia, khong can may chu v2."""

from __future__ import annotations

import ipaddress

import pytest
from fastapi.testclient import TestClient

from firesmoke.server.api import create_app


def _app(tmp_path, with_v2=True):
    w = tmp_path / "runs" / "detect" / "good" / "weights"
    w.mkdir(parents=True)
    (w / "best.pt").write_bytes(b"x")
    (tmp_path / "DATA").mkdir()
    (tmp_path / "DATA" / "fire.mp4").write_bytes(b"x")
    (tmp_path / "pkg").mkdir()
    decision = {"backend": "tier2"}
    if with_v2:
        decision["v2"] = {"url": "http://127.0.0.1:8001", "package_dir": "pkg", "default_conf": 0.03}
    spawned = []
    app = create_app(root=tmp_path, app_cfg={"app": {"output_dir": "runs/detect/app", "video_dirs": ["DATA"],
                                                     "recommended_model": "good"}, "decision": decision},
                     spawn=lambda root, rid, src, log: spawned.append((rid, src)) or 4242, pid_alive=lambda pid: False,
                     saved_url_fn=lambda: "rtsp://admin:secret@192.168.1.3:554/H.264",
                     subnet_fn=lambda: ipaddress.ip_network("192.168.1.0/24"))
    return TestClient(app), spawned


def test_engines_listed_and_v2_run_records_decider(tmp_path):
    c, spawned = _app(tmp_path)
    engines = c.get("/api/models").json()["engines"]
    assert [e["id"] for e in engines] == ["", "v2"] and all(e["available"] for e in engines)
    r = c.post("/api/runs", json={"kind": "video", "source": "DATA/fire.mp4", "engine": "v2"})
    assert r.status_code == 200
    run = r.json()
    assert run["decider"] == "v2" and run["model"].startswith("nhom_v2") and spawned


def test_default_engine_keeps_firewatch_backend_and_requires_model(tmp_path):
    c, _ = _app(tmp_path)
    assert c.post("/api/runs", json={"kind": "video", "source": "DATA/fire.mp4"}).status_code == 400   # thieu model
    r = c.post("/api/runs", json={"kind": "video", "source": "DATA/fire.mp4", "model": "good"})
    assert r.status_code == 200 and r.json()["decider"] == "tier2"


@pytest.mark.parametrize("engine", ["v3", "../x"])
def test_unknown_engine_rejected(tmp_path, engine):
    c, _ = _app(tmp_path)
    assert c.post("/api/runs", json={"kind": "video", "source": "DATA/fire.mp4", "engine": engine}).status_code == 422


def test_v2_unavailable_without_config(tmp_path):
    c, _ = _app(tmp_path, with_v2=False)
    assert [e["id"] for e in c.get("/api/models").json()["engines"]] == [""]
    assert c.post("/api/runs", json={"kind": "video", "source": "DATA/fire.mp4", "engine": "v2"}).status_code == 400


def test_v2_threshold_slider_default_and_low_values(tmp_path):
    c, _ = _app(tmp_path)
    v2 = c.get("/api/models").json()["engines"][1]
    assert v2["default_conf"] == 0.03                                   # gia tri ban dau cua thanh truot v2
    r = c.post("/api/runs", json={"kind": "video", "source": "DATA/fire.mp4", "engine": "v2", "conf": 0.03})
    assert r.status_code == 200 and r.json()["conf"] == 0.03
    assert c.post("/api/runs", json={"kind": "video", "source": "DATA/fire.mp4", "engine": "v2",
                                     "conf": 0.005}).status_code == 422


def test_v2_run_without_conf_uses_v2_default_not_yolov8n_threshold(tmp_path):
    c, _ = _app(tmp_path)
    r = c.post("/api/runs", json={"kind": "video", "source": "DATA/fire.mp4", "engine": "v2"})
    assert r.status_code == 200 and r.json()["conf"] == 0.03
    r = c.post("/api/runs", json={"kind": "video", "source": "DATA/fire.mp4", "model": "good"})
    assert r.status_code in (200, 409)
