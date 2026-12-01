"""Test web app bang FastAPI TestClient - worker, camera, mang deu gia (khong can GPU/camera)."""

from __future__ import annotations

import base64
import ipaddress
import json
import time

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from firesmoke.app.worker import pending_controls
from firesmoke.detection.yolo_detector import Detection
from firesmoke.server import api
from firesmoke.server.api import create_app

APP_CFG = {
    "app": {"output_dir": "runs/detect/app", "video_dirs": ["DATA", "."],
            "recommended_model": "good", "recommended_reason": "ly do"},
    "decision": {"backend": "simple"},
}
SAVED_URL = "rtsp://admin:secret@192.168.1.3:554/H.264"


@pytest.fixture
def env(tmp_path):
    for name in ("good", "other"):
        w = tmp_path / "runs" / "detect" / name / "weights"
        w.mkdir(parents=True)
        (w / "best.pt").write_bytes(b"x")
    (tmp_path / "DATA").mkdir()
    (tmp_path / "DATA" / "fire.mp4").write_bytes(b"x")
    spawned, saved_ips, killed = [], [], []
    alive = {"value": True}

    def kill(pid):
        killed.append(pid)
        if alive.get("kill_raises"):
            import psutil
            raise psutil.NoSuchProcess(pid)

    def spawn(root, run_id, source, log_path):
        if alive.get("spawn_raises"):
            import subprocess
            raise subprocess.TimeoutExpired("launcher", 30)
        spawned.append((run_id, source))
        return 4242

    mock_detections = [Detection("smoke", 0.4, (0.0, 0.0, 40.0, 20.0)), Detection("fire", 0.85, (10.0, 10.0, 50.0, 50.0))]
    detect_calls = []

    def detect_image(weights_path, img, conf):
        detect_calls.append((weights_path, img.shape, conf))
        return list(mock_detections)

    app = create_app(
        root=tmp_path, app_cfg=APP_CFG, spawn=spawn,
        discover_fn=lambda url: [{"ip": "192.168.1.11", "ports": [554, 8000, 9010], "verified": True}],
        probe_fn=lambda url: "192.168.1.11" in url,
        saved_url_fn=lambda: SAVED_URL,
        save_ip_fn=lambda ip: saved_ips.append(ip) or "configs/camera.local.yaml",
        pid_alive=lambda pid: alive["value"],
        kill_fn=kill,
        subnet_fn=lambda: ipaddress.ip_network("192.168.1.0/24"),
        detect_image_fn=detect_image,
    )
    return {"client": TestClient(app), "root": tmp_path, "spawned": spawned, "saved_ips": saved_ips,
            "alive": alive, "killed": killed, "live": tmp_path / "runs" / "detect" / "app" / "_live",
            "mock_detections": mock_detections, "detect_calls": detect_calls, "detect_image": detect_image}


def test_index_and_catalog(env):
    c = env["client"]
    assert c.get("/").status_code == 200
    models = c.get("/api/models").json()
    assert models["models"][0]["name"] == "good" and models["models"][0]["recommended"]
    vids = c.get("/api/videos").json()["videos"]
    assert [v["name"] for v in vids] == ["fire.mp4"]


def test_fixed_model_path_is_the_only_choice(env, tmp_path):
    (tmp_path / "weights").mkdir()
    (tmp_path / "weights" / "best(c).pt").write_bytes(b"x")
    cfg = {**APP_CFG, "app": {**APP_CFG["app"], "model_path": "weights/best(c).pt"}}
    c = TestClient(create_app(root=tmp_path, app_cfg=cfg, spawn=lambda *a: 4242, pid_alive=lambda pid: True))
    m = c.get("/api/models").json()
    assert [x["name"] for x in m["models"]] == ["best(c)"] and m["recommended"] == "best(c)"
    assert "model_path" in m["reason"]
    assert c.post("/api/runs", json={"kind": "video", "source": "DATA/fire.mp4", "model": "good"}).status_code == 400
    r = c.post("/api/runs", json={"kind": "video", "source": "DATA/fire.mp4", "model": "best(c)"})
    assert r.status_code == 200 and r.json()["model"] == "best(c)"


def test_fixed_model_path_missing_fails_at_startup(tmp_path):
    cfg = {**APP_CFG, "app": {**APP_CFG["app"], "model_path": "weights/khong_co.pt"}}
    with pytest.raises(FileNotFoundError, match="model_path"):
        create_app(root=tmp_path, app_cfg=cfg)


def test_create_video_run_spawns_worker_and_blocks_second(env):
    c = env["client"]
    r = c.post("/api/runs", json={"kind": "video", "source": "DATA/fire.mp4", "model": "good", "conf": 0.3})
    assert r.status_code == 200, r.text
    run = r.json()
    assert run["status"] == "running" and run["pid"] == 4242 and run["conf"] == 0.3
    assert env["spawned"][0][1].endswith("fire.mp4")
    r2 = c.post("/api/runs", json={"kind": "video", "source": "DATA/fire.mp4", "model": "good"})
    assert r2.status_code == 409
    st = c.get("/api/status").json()
    assert st["active"]["id"] == run["id"] and st["status"]["state"] == "starting"


def test_dead_worker_is_cleaned_up(env):
    c = env["client"]
    run = c.post("/api/runs", json={"kind": "video", "source": "DATA/fire.mp4", "model": "good"}).json()
    env["alive"]["value"] = False
    assert c.get("/api/status").json()["active"] is None
    assert c.get(f"/api/runs/{run['id']}").json()["run"]["status"] == "error"
    assert c.post("/api/runs", json={"kind": "video", "source": "DATA/fire.mp4", "model": "good"}).status_code == 200


@pytest.mark.parametrize("body,code", [
    ({"kind": "video", "source": "DATA/none.mp4", "model": "good"}, 400),
    ({"kind": "video", "source": "", "model": "good"}, 400),
    ({"kind": "video", "source": "DATA/fire.mp4", "model": "nope"}, 400),
    ({"kind": "live", "ip": "999.1.1.1", "model": "good"}, 400),
    ({"kind": "other", "source": "DATA/fire.mp4", "model": "good"}, 422),
    ({"kind": "video", "source": "DATA/fire.mp4", "model": "good", "conf": 2}, 422),
])
def test_create_run_validation(env, body, code):
    assert env["client"].post("/api/runs", json=body).status_code == code
    assert env["spawned"] == []


def test_live_run_keeps_password_out_of_db(env):
    c = env["client"]
    run = c.post("/api/runs", json={"kind": "live", "ip": "192.168.1.11", "model": "good"}).json()
    assert env["spawned"][0][1] == "rtsp://admin:secret@192.168.1.11:554/H.264"  # chi worker nhan URL that
    assert "secret" not in json.dumps(c.get(f"/api/runs/{run['id']}").json())
    assert "secret" not in json.dumps(c.get("/api/runs").json())
    r = c.post(f"/api/runs/{run['id']}/camera", json={"ip": "192.168.1.20"})
    assert r.status_code == 200
    ctl = pending_controls(env["live"])[-1]
    assert ctl == {"run_id": run["id"], "cmd": "set_ip", "ip": "192.168.1.20"}


def test_stop_writes_control_and_force_kills(env):
    c = env["client"]
    run = c.post("/api/runs", json={"kind": "video", "source": "DATA/fire.mp4", "model": "good"}).json()
    assert c.post(f"/api/runs/{run['id']}/stop").json()["status"] == "stopping"
    assert pending_controls(env["live"])[-1]["cmd"] == "stop"
    assert c.post(f"/api/runs/{run['id']}/stop?force=true").json()["status"] == "stopped"
    assert env["killed"] == [4242]
    assert c.get("/api/status").json()["active"] is None


def test_camera_test_and_discover(env):
    c = env["client"]
    assert c.get("/api/camera").json() == {"configured": True, "ip": "192.168.1.3"}
    assert c.post("/api/camera/test", json={"ip": "192.168.1.3"}).json()["ok"] is False
    assert env["saved_ips"] == []
    assert c.post("/api/camera/test", json={"ip": "192.168.1.11"}).json()["ok"] is True
    assert env["saved_ips"] == ["192.168.1.11"]
    assert c.post("/api/camera/test", json={"ip": "abc"}).status_code == 400
    cams = c.post("/api/camera/discover").json()["cameras"]
    assert cams[0]["ip"] == "192.168.1.11" and cams[0]["verified"]


def test_files_endpoint_blocks_traversal(env):
    c = env["client"]
    app_dir = env["root"] / "runs" / "detect" / "app"
    (app_dir / "r1" / "events").mkdir(parents=True)
    (app_dir / "r1" / "events" / "a.jpg").write_bytes(b"\xff\xd8x")
    (env["root"] / "secret.jpg").write_bytes(b"x")
    assert c.get("/api/files/r1/events/a.jpg").status_code == 200
    assert c.get("/api/files/../../../secret.jpg").status_code == 404
    assert c.get("/api/files/%2E%2E/%2E%2E/%2E%2E/secret.jpg").status_code == 404
    assert c.get("/api/files/firewatch.db").status_code == 404


def test_ack_writes_control(env):
    c = env["client"]
    run = c.post("/api/runs", json={"kind": "live", "ip": "192.168.1.11", "model": "good"}).json()
    assert c.post(f"/api/runs/{run['id']}/ack").status_code == 200
    assert pending_controls(env["live"])[-1] == {"run_id": run["id"], "cmd": "ack"}
    assert c.post("/api/runs/999/ack").status_code == 409


def test_seek_writes_control_only_for_running_file_test(env):
    c = env["client"]
    run = c.post("/api/runs", json={"kind": "video", "source": "DATA/fire.mp4", "model": "good"}).json()
    assert c.post(f"/api/runs/{run['id']}/seek", json={"t": 12.5}).status_code == 200
    assert pending_controls(env["live"])[-1] == {"run_id": run["id"], "cmd": "seek", "t": 12.5}
    assert c.post(f"/api/runs/{run['id']}/seek", json={"t": -1}).status_code == 422
    assert c.post("/api/runs/999/seek", json={"t": 1}).status_code == 409


def test_seek_rejected_for_live_run(env):
    c = env["client"]
    run = c.post("/api/runs", json={"kind": "live", "ip": "192.168.1.11", "model": "good"}).json()
    assert c.post(f"/api/runs/{run['id']}/seek", json={"t": 3}).status_code == 409
    assert not [x for x in pending_controls(env["live"]) if x.get("cmd") == "seek"]


def test_mjpeg_stream_sends_frames(env):
    (env["live"] / "latest.jpg").write_bytes(b"\xff\xd8jpg1")
    with env["client"].stream("GET", "/api/stream.mjpg?limit=1") as r:
        assert r.headers["content-type"].startswith("multipart/x-mixed-replace")
        body = b"".join(r.iter_bytes())
    assert b"--frame" in body and b"\xff\xd8jpg1" in body


def test_status_flags_stale_heartbeat(env):
    c = env["client"]
    run = c.post("/api/runs", json={"kind": "video", "source": "DATA/fire.mp4", "model": "good"}).json()
    st = {"run_id": run["id"], "kind": "video", "state": "running", "heartbeat": time.time() - 10}
    (env["live"] / "status.json").write_text(json.dumps(st), encoding="utf-8")
    s = c.get("/api/status").json()["status"]
    assert s["stale"] is True and s["heartbeat_age"] >= 9.5
    st["heartbeat"] = time.time()
    (env["live"] / "status.json").write_text(json.dumps(st), encoding="utf-8")
    assert c.get("/api/status").json()["status"]["stale"] is False


@pytest.mark.parametrize("state", ["connecting", "camera_lost", "starting"])
def test_status_not_stale_while_worker_waits_for_camera(env, state):
    """Worker dang ket noi / do camera (chan toi ~40 s, khong ghi heartbeat) -> khong bao 'khong phan hoi'."""
    c = env["client"]
    run = c.post("/api/runs", json={"kind": "video", "source": "DATA/fire.mp4", "model": "good"}).json()
    st = {"run_id": run["id"], "kind": "video", "state": state, "heartbeat": time.time() - 30}
    (env["live"] / "status.json").write_text(json.dumps(st), encoding="utf-8")
    s = c.get("/api/status").json()["status"]
    assert s["heartbeat_age"] >= 29.5 and s["stale"] is False


def test_status_stale_only_with_active_run_and_heartbeat(env):
    c = env["client"]
    # status.json cu con sot lai, khong co lan chay nao dang chay -> khong stale
    st = {"run_id": 999, "kind": "video", "state": "running", "heartbeat": time.time() - 30}
    env["live"].mkdir(parents=True, exist_ok=True)
    (env["live"] / "status.json").write_text(json.dumps(st), encoding="utf-8")
    s = c.get("/api/status").json()["status"]
    assert s["stale"] is False
    # dang chay nhung chua co heartbeat -> heartbeat_age None, khong stale
    run = c.post("/api/runs", json={"kind": "video", "source": "DATA/fire.mp4", "model": "good"}).json()
    (env["live"] / "status.json").write_text(
        json.dumps({"run_id": run["id"], "kind": "video", "state": "running"}), encoding="utf-8")
    s = c.get("/api/status").json()["status"]
    assert s["heartbeat_age"] is None and s["stale"] is False


def test_serves_new_ui_and_legacy(env):
    c = env["client"]
    assert c.get("/legacy").status_code == 200 and "app.js" in c.get("/legacy").text
    r = c.get("/")
    assert r.status_code == 200 and '<div id="root">' in r.text
    assert r.headers["cache-control"] == "no-cache"
    assert c.get("/legacy").headers["cache-control"] == "no-cache"
    asset = next(p for p in (api.STATIC_DIR / "app" / "assets").iterdir() if p.suffix == ".js")
    assert c.get(f"/app/assets/{asset.name}").status_code == 200


def test_root_falls_back_to_legacy_without_build(env, monkeypatch, tmp_path):
    monkeypatch.setattr(api, "APP_DIR", tmp_path / "missing")
    assert "app.js" in env["client"].get("/").text


def test_events_endpoint_lists_recent_events_across_runs(env):
    from firesmoke.app.store import Store
    store = Store(env["root"] / "runs" / "detect" / "app" / "firewatch.db")
    now = time.time()
    run_a = store.create_run(kind="video", source="old.mp4", model="m", decider="simple", conf=0.25,
                             out_dir=str(env["root"] / "runs" / "detect" / "app" / "a"))
    run_b = store.create_run(kind="live", source="rtsp://admin:***@192.168.1.3:554/H.264", model="m",
                             decider="simple", conf=0.25,
                             out_dir=str(env["root"] / "runs" / "detect" / "app" / "b"))
    store.add_event(run_a, level="danger")
    store.add_event(run_b, level="suspicious")
    store.add_event(run_b, level="danger")
    store._conn.execute("UPDATE events SET ts = ? WHERE run_id = ?", (now - 2 * 86400, run_a))
    store._conn.execute("UPDATE events SET ts = ? WHERE run_id = ? AND level = 'suspicious'", (now - 60, run_b))
    store._conn.execute("UPDATE events SET ts = ? WHERE run_id = ? AND level = 'danger'", (now - 30, run_b))
    store._conn.commit()
    r = env["client"].get("/api/events").json()["events"]
    assert [e["level"] for e in r] == ["danger", "suspicious"]  # moi nhat truoc, bo su kien > 24 h
    assert {"run_kind", "run_source", "rel_dir"} <= r[0].keys() and "run_out_dir" not in r[0]
    assert "secret" not in json.dumps(r)
    assert len(env["client"].get("/api/events?since=0&limit=1").json()["events"]) == 1
    assert env["client"].get("/api/events?limit=0").status_code == 422
    assert env["client"].get("/api/events?limit=1001").status_code == 422


def _jpeg_b64(h=80, w=120, prefix=True):
    ok, buf = cv2.imencode(".jpg", np.zeros((h, w, 3), dtype=np.uint8))
    assert ok
    b64 = base64.b64encode(buf.tobytes()).decode("ascii")
    return "data:image/jpeg;base64," + b64 if prefix else b64


def test_image_test_runs_selected_model(env):
    r = env["client"].post("/api/image/test", json={"image_b64": _jpeg_b64(), "model": "other", "conf": 0.4})
    assert r.status_code == 200
    data = r.json()
    weights, shape, conf = env["detect_calls"][-1]
    assert weights == env["root"] / "runs" / "detect" / "other" / "weights" / "best.pt"
    assert shape == (80, 120, 3) and conf == 0.4
    assert (data["model"], data["engine"], data["width"], data["height"]) == ("other", "", 120, 80)
    assert data["counts"] == {"fire": 1, "smoke": 1}
    assert [d["cls_name"] for d in data["detections"]] == ["fire", "smoke"]   # do tin cay giam dan
    assert data["detections"][0]["area_ratio"] == round(40 * 40 / (80 * 120), 4)
    assert data["annotated_url"].startswith("data:image/jpeg;base64,")
    assert "level" not in data   # 1 anh tinh: khong suy ra muc canh bao


def test_image_test_defaults_and_no_detection(env):
    env["mock_detections"].clear()
    data = env["client"].post("/api/image/test", json={"image_b64": _jpeg_b64(prefix=False)}).json()
    assert data["model"] == "good" and data["conf"] == 0.25
    assert data["counts"] == {"fire": 0, "smoke": 0} and data["detections"] == []


def test_image_test_rejects_bad_input(env, monkeypatch):
    c = env["client"]
    assert c.post("/api/image/test", json={}).status_code == 422
    assert c.post("/api/image/test", json={"image_b64": "khong-phai-base64!!"}).status_code == 400
    not_image = base64.b64encode(b"day khong phai anh").decode("ascii")
    assert c.post("/api/image/test", json={"image_b64": not_image}).status_code == 400
    assert c.post("/api/image/test", json={"image_b64": _jpeg_b64(), "model": "../../x"}).status_code == 400
    assert c.post("/api/image/test", json={"image_b64": _jpeg_b64(), "conf": 2}).status_code == 422
    monkeypatch.setattr(api, "MAX_IMAGE_BYTES", 10)
    assert c.post("/api/image/test", json={"image_b64": _jpeg_b64()}).status_code == 413
    assert env["detect_calls"] == []


def test_image_test_v2_uses_team_yolo26n(env, tmp_path):
    # chua cau hinh v2 -> 400
    assert env["client"].post("/api/image/test", json={"image_b64": _jpeg_b64(), "engine": "v2"}).status_code == 400

    pkg = tmp_path / "goi_v2"
    (pkg / "weights").mkdir(parents=True)
    (pkg / "weights" / "T_26n.pt").write_bytes(b"x")
    (pkg / "config.yaml").write_text("tier1:\n  weights: weights/T_26n.pt\n", encoding="utf-8")
    cfg = {**APP_CFG, "decision": {"backend": "simple", "v2": {"package_dir": "goi_v2", "default_conf": 0.03}}}
    c = TestClient(create_app(root=tmp_path, app_cfg=cfg, detect_image_fn=env["detect_image"]))
    data = c.post("/api/image/test", json={"image_b64": _jpeg_b64(), "engine": "v2"}).json()
    weights, _, conf = env["detect_calls"][-1]
    assert weights == pkg / "weights" / "T_26n.pt" and conf == 0.03
    assert data["engine"] == "v2" and data["model"] == "nhom_v2 (T_26n)"
