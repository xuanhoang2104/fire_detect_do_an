"""Test SQLite store, danh muc model/video va worker (video tong hop + detector gia)."""

from __future__ import annotations

import json
import time

import cv2
import numpy as np
import pytest

from firesmoke.app import catalog
from firesmoke.app.store import Store
from firesmoke.app.worker import Job, pending_controls, read_control, run_job, write_control
from firesmoke.decision.simple import SimpleDecider
from firesmoke.detection.yolo_detector import Detection


# ---------------- Store ----------------

def test_store_run_event_minute_roundtrip(tmp_path):
    st = Store(tmp_path / "a.db")
    rid = st.create_run(kind="video", source="x.mp4", model="m", decider="simple", conf=0.25,
                        out_dir="o")
    assert st.get_run(rid)["status"] == "running"
    assert st.active_run()["id"] == rid
    st.add_event(rid, t_video=12.5, level="suspicious", fire_ratio=0.4, smoke_ratio=0.1,
                 max_conf=0.7, snapshot_path="events/a.jpg", latency_ms=20.0)
    st.save_minutes(rid, {0: [600, 120, 30], 1: [600, 0, 0]})
    st.save_minutes(rid, {1: [600, 5, 0]})  # ghi lai cung phut -> cap nhat
    st.finish_run(rid, status="done", frames=1200, yolo_frames=900, fps=31.2,
                  summary={"max_level": "suspicious"})
    run = st.get_run(rid)
    assert run["status"] == "done" and run["frames"] == 1200 and run["summary"]["max_level"] == "suspicious"
    assert run["ended_at"] is not None
    assert st.active_run() is None
    assert [e["level"] for e in st.list_events(rid)] == ["suspicious"]
    assert [m["fire_frames"] for m in st.list_minutes(rid)] == [120, 5]
    assert st.list_runs()[0]["id"] == rid and st.list_runs()[0]["n_events"] == 1


def test_store_second_connection_sees_writes(tmp_path):
    a, b = Store(tmp_path / "a.db"), Store(tmp_path / "a.db")
    rid = a.create_run(kind="live", source="cam", model="m", decider="simple", conf=0.25, out_dir="o")
    assert b.get_run(rid)["kind"] == "live"


# ---------------- Catalog ----------------

def _make_run(root, name):
    w = root / "runs" / "detect" / name / "weights"
    w.mkdir(parents=True)
    (w / "best.pt").write_bytes(b"0" * 10)


def test_list_models_recommended_first_with_metrics(tmp_path):
    _make_run(tmp_path, "a_model")
    _make_run(tmp_path, "b_model")
    (tmp_path / "runs" / "detect" / "predict").mkdir()  # khong co weights -> bo qua
    summary = tmp_path / "summary.json"
    summary.write_text(json.dumps([
        {"model": "b_model", "test_set": "test_ir", "mAP50": 0.12, "recall_fire": 0.16, "recall_smoke": 0.08},
        {"model": "b_model", "test_set": "test_color", "mAP50": 0.81, "recall_fire": 0.69, "recall_smoke": 0.77},
    ]), encoding="utf-8")
    models = catalog.list_models(tmp_path / "runs" / "detect", summary, recommended="b_model")
    assert [m["name"] for m in models] == ["b_model", "a_model"]
    assert models[0]["recommended"] and not models[1]["recommended"]
    assert models[0]["metrics"]["test_ir"]["recall_fire"] == 0.16
    assert models[1]["metrics"] == {}
    assert models[0]["path"].endswith("best.pt")


def test_list_models_without_summary(tmp_path):
    _make_run(tmp_path, "a_model")
    assert catalog.list_models(tmp_path / "runs" / "detect", tmp_path / "nope.json", "x")[0]["name"] == "a_model"


def test_list_models_fixed_path_outside_runs_is_the_only_model(tmp_path):
    _make_run(tmp_path, "a_model")
    (tmp_path / "weights").mkdir()
    (tmp_path / "weights" / "best(c).pt").write_bytes(b"0" * 10)
    models = catalog.list_models(tmp_path / "runs" / "detect", tmp_path / "nope.json", "a_model",
                                 fixed=catalog.configured_model(tmp_path, "weights/best(c).pt"))
    assert [m["name"] for m in models] == ["best(c)"]
    assert models[0]["recommended"] and models[0]["path"].endswith("best(c).pt")


def test_list_models_fixed_path_inside_runs_keeps_run_name_and_metrics(tmp_path):
    _make_run(tmp_path, "a_model")
    _make_run(tmp_path, "b_model")
    summary = tmp_path / "summary.json"
    summary.write_text(json.dumps([{"model": "b_model", "test_set": "test_ir", "mAP50": 0.15}]), encoding="utf-8")
    fixed = catalog.configured_model(tmp_path, "runs/detect/b_model/weights/best.pt")
    models = catalog.list_models(tmp_path / "runs" / "detect", summary, "a_model", fixed=fixed)
    assert [m["name"] for m in models] == ["b_model"]
    assert models[0]["metrics"]["test_ir"]["mAP50"] == 0.15


def test_configured_model_empty_absolute_and_missing(tmp_path):
    assert catalog.configured_model(tmp_path, None) is None
    assert catalog.configured_model(tmp_path, "  ") is None
    pt = tmp_path / "m.pt"
    pt.write_bytes(b"x")
    assert catalog.configured_model(tmp_path / "other", str(pt)) == pt  # duong dan tuyet doi
    assert catalog.configured_model(tmp_path, '"m.pt"') == pt           # dan ca dau ngoac kep
    with pytest.raises(FileNotFoundError, match="model_path"):
        catalog.configured_model(tmp_path, "khong_co.pt")


def test_resolve_model_prefers_fixed_then_runs_dir(tmp_path):
    _make_run(tmp_path, "a_model")
    pt = tmp_path / "weights" / "best(c).pt"
    pt.parent.mkdir()
    pt.write_bytes(b"x")
    assert catalog.resolve_model(tmp_path, "best(c)", pt) == pt
    assert catalog.resolve_model(tmp_path, "a_model", pt) == tmp_path / "runs/detect/a_model/weights/best.pt"
    assert catalog.resolve_model(tmp_path, "a_model", None) == tmp_path / "runs/detect/a_model/weights/best.pt"
    with pytest.raises(FileNotFoundError):
        catalog.resolve_model(tmp_path, "khong_co", None)


def test_list_videos_groups_by_folder(tmp_path):
    (tmp_path / "DATA" / "positives" / "real_fire").mkdir(parents=True)
    (tmp_path / "DATA" / "positives" / "real_fire" / "a.mp4").write_bytes(b"x")
    (tmp_path / "DATA" / "positives" / "real_fire" / "note.txt").write_text("x")
    (tmp_path / "top.mp4").write_bytes(b"x")
    vids = catalog.list_videos(tmp_path, ["DATA/positives", "."])
    assert {(v["group"], v["name"]) for v in vids} == {("positives/real_fire", "a.mp4"), (".", "top.mp4")}


# ---------------- Worker ----------------

class _OpenGate:
    def process(self, frame):
        return type("R", (), {"triggered": True})()

    def reset(self):
        pass


class _BrightIsFire:
    """Detector gia: khung sang (giua video) = co lua."""

    def detect(self, frame):
        if frame.mean() > 128:
            return [Detection("fire", 0.9, (10.0, 10.0, 50.0, 50.0))]
        return []


def _write_video(path, n=260, fps=10, size=(160, 96)):
    vw = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    for i in range(n):
        val = 200 if 40 <= i < 120 else 30
        vw.write(np.full((size[1], size[0], 3), val, np.uint8))
    vw.release()


def test_worker_video_job_end_to_end(tmp_path):
    video = tmp_path / "clip.mp4"
    _write_video(video)  # 26 s: lua tu giay 4 den 12
    st = Store(tmp_path / "w.db")
    out = tmp_path / "out"
    rid = st.create_run(kind="video", source=str(video), model="fake", decider="simple", conf=0.25,
                        out_dir=str(out))
    job = Job(run_id=rid, kind="video", source=str(video), out_dir=out, live_dir=tmp_path / "_live")
    run_job(job, st, gate=_OpenGate(), detector=_BrightIsFire(), decider=SimpleDecider())

    run = st.get_run(rid)
    assert run["status"] == "done"
    assert run["frames"] == 260 and run["yolo_frames"] == 260
    levels = [e["level"] for e in st.list_events(rid)]
    assert levels[:2] == ["suspicious", "danger"]
    assert levels[-1] == "safe"
    ev = st.list_events(rid)[0]
    assert (out / ev["snapshot_path"]).exists()
    assert 5.0 <= ev["t_video"] <= 5.5  # 12/40 khung co lua
    assert (out / "annotated.mp4").stat().st_size > 0
    assert json.loads((out / "summary.json").read_text(encoding="utf-8"))["max_level"] == "danger"
    status = json.loads((tmp_path / "_live" / "status.json").read_text(encoding="utf-8"))
    assert status["state"] == "done" and status["run_id"] == rid and status["progress"] == pytest.approx(1.0)
    assert (tmp_path / "_live" / "latest.jpg").exists()
    assert sum(m["frames"] for m in st.list_minutes(rid)) == 260


def test_worker_seek_jumps_and_resets_detection(tmp_path):
    """Lenh seek (thanh tua): doc tiep tu giay t, timestamp = thoi diem trong video, dat lai Tier 0 + bo quyet dinh."""
    video = tmp_path / "clip.mp4"
    _write_video(video)  # 26 s @ 10 fps, lua tu giay 4 den 12
    st = Store(tmp_path / "w.db")
    live = tmp_path / "_live"
    live.mkdir()
    rid = st.create_run(kind="video", source=str(video), model="fake", decider="simple", conf=0.25,
                        out_dir=str(tmp_path / "o"))
    assert write_control(live, {"run_id": rid, "cmd": "seek", "t": 8.0})
    resets = []

    class _Dec(SimpleDecider):
        def reset(self):
            resets.append(True)
            super().reset()

    job = Job(run_id=rid, kind="video", source=str(video), out_dir=tmp_path / "o", live_dir=live)
    run_job(job, st, gate=_OpenGate(), detector=_BrightIsFire(), decider=_Dec())
    run = st.get_run(rid)
    assert run["status"] == "done"          # tua khong ket thuc lan chay
    assert run["frames"] == 260 - 80        # lenh doc o khung dau tien -> xu ly khung 80..259
    assert resets
    events = st.list_events(rid)
    assert events and events[0]["t_video"] >= 8.0   # thoi diem tinh tu vi tri moi, khong tu 0
    summary = json.loads((tmp_path / "o" / "summary.json").read_text(encoding="utf-8"))
    assert summary["duration_sec"] == pytest.approx(25.9, abs=0.15)


def test_seekable_only_for_video_files(tmp_path):
    """Nguon RTSP / webcam / giam sat truc tiep: lenh seek bi bo qua (khong lam ket thuc lan chay)."""
    from firesmoke.app import worker as w
    assert not w._seekable(Job(run_id=1, kind="video", source="rtsp://cam/1", out_dir=tmp_path, live_dir=tmp_path))
    assert not w._seekable(Job(run_id=1, kind="video", source="0", out_dir=tmp_path, live_dir=tmp_path))
    assert not w._seekable(Job(run_id=1, kind="live", source="x.mp4", out_dir=tmp_path, live_dir=tmp_path))
    assert w._seekable(Job(run_id=1, kind="video", source="x.mp4", out_dir=tmp_path, live_dir=tmp_path))


def test_control_commands_queue_instead_of_overwrite(tmp_path):
    assert write_control(tmp_path, {"run_id": 1, "cmd": "ack"})
    assert write_control(tmp_path, {"run_id": 1, "cmd": "stop"})
    assert [c["cmd"] for c in pending_controls(tmp_path)] == ["ack", "stop"]
    assert read_control(tmp_path, 1)["cmd"] == "ack"
    assert read_control(tmp_path, 1)["cmd"] == "stop"
    assert read_control(tmp_path, 1) is None


def test_control_queue_keeps_order_within_one_clock_tick(tmp_path, monkeypatch):
    # Windows/Python 3.12: time.time_ns() nhay ~15.6 ms -> 2 lenh lien tiep cung 1 gia tri
    monkeypatch.setattr(time, "time_ns", lambda: 1_000)
    for c in ("ack", "set_ip", "stop"):
        assert write_control(tmp_path, {"run_id": 1, "cmd": c})
    assert [c["cmd"] for c in pending_controls(tmp_path)] == ["ack", "set_ip", "stop"]


def test_control_read_failure_keeps_command(tmp_path, monkeypatch):
    from pathlib import Path

    from firesmoke.app import worker as worker_mod
    write_control(tmp_path, {"run_id": 1, "cmd": "stop"})

    def locked(*a, **k):
        raise PermissionError("dang mo")

    with monkeypatch.context() as m:   # Windows: file dang bi mo -> doi ten that bai
        m.setattr(worker_mod.os, "replace", locked)
        assert read_control(tmp_path, 1) is None
    real_read = Path.read_text
    with monkeypatch.context() as m:   # doi ten xong nhung doc that bai -> tra lai hang doi
        m.setattr(Path, "read_text", lambda self, *a, **k: locked() if "taken" in self.name
                  else real_read(self, *a, **k))
        assert read_control(tmp_path, 1) is None
    assert not list(tmp_path.glob("control.taken*"))
    assert read_control(tmp_path, 1) == {"run_id": 1, "cmd": "stop"}


def test_write_control_retries_when_file_is_locked(tmp_path, monkeypatch):
    from firesmoke.app import worker as worker_mod
    real_replace, calls = worker_mod.os.replace, []

    def flaky(src, dst):   # Windows: ben kia dang mo file -> lan dau that bai
        calls.append(dst)
        if len(calls) == 1:
            raise PermissionError("dang mo")
        real_replace(src, dst)

    monkeypatch.setattr(worker_mod.os, "replace", flaky)
    monkeypatch.setattr(worker_mod.time, "sleep", lambda s: None)
    assert write_control(tmp_path, {"run_id": 1, "cmd": "stop"})
    assert len(calls) == 2 and pending_controls(tmp_path) == [{"run_id": 1, "cmd": "stop"}]
    assert not list(tmp_path.glob("*.tmp"))


def test_control_skips_commands_of_other_runs(tmp_path):
    write_control(tmp_path, {"run_id": 7, "cmd": "stop"})
    write_control(tmp_path, {"run_id": 8, "cmd": "ack"})
    assert read_control(tmp_path, 8) == {"run_id": 8, "cmd": "ack"}
    assert pending_controls(tmp_path) == []


def test_legacy_control_json_still_read(tmp_path):
    (tmp_path / "control.json").write_text('{"run_id": 3, "cmd": "stop"}', encoding="utf-8")
    assert read_control(tmp_path, 3) == {"run_id": 3, "cmd": "stop"}
    assert not (tmp_path / "control.json").exists()


def test_worker_stops_on_control_file(tmp_path):
    video = tmp_path / "clip.mp4"
    _write_video(video, n=400)
    st = Store(tmp_path / "w.db")
    live = tmp_path / "_live"
    live.mkdir()
    rid = st.create_run(kind="video", source=str(video), model="fake", decider="simple", conf=0.25,
                        out_dir=str(tmp_path / "o"))
    (live / "control.json").write_text(json.dumps({"run_id": rid, "cmd": "stop"}), encoding="utf-8")
    job = Job(run_id=rid, kind="video", source=str(video), out_dir=tmp_path / "o", live_dir=live)
    run_job(job, st, gate=_OpenGate(), detector=_BrightIsFire(), decider=SimpleDecider())
    run = st.get_run(rid)
    assert run["status"] == "stopped" and run["frames"] < 400
    assert not (live / "control.json").exists()


def test_worker_bad_source_marks_error(tmp_path):
    st = Store(tmp_path / "w.db")
    rid = st.create_run(kind="video", source="nope.mp4", model="fake", decider="simple", conf=0.25,
                        out_dir=str(tmp_path / "o"))
    job = Job(run_id=rid, kind="video", source=str(tmp_path / "nope.mp4"), out_dir=tmp_path / "o",
              live_dir=tmp_path / "_live")
    run_job(job, st, gate=_OpenGate(), detector=_BrightIsFire(), decider=SimpleDecider())
    run = st.get_run(rid)
    assert run["status"] == "error" and "Khong mo duoc" in run["summary"]["error"]


def test_worker_live_rediscovers_camera_on_new_ip(tmp_path, monkeypatch):
    """Camera o IP cu khong mo duoc -> tu do -> thay IP moi da xac minh -> chay tiep -> dung."""
    from firesmoke.app import worker as worker_mod

    live = tmp_path / "_live"
    opened = []

    class FakeClient:
        def __init__(self, cfg):
            self.cfg = cfg
            opened.append(cfg.source)

        def stream(self):
            if "192.168.1.3" in self.cfg.source:
                raise ConnectionError("Khong mo duoc nguon video")
            for i in range(1000):  # luong "vo han" nhu camera that; lenh dung duoc doc moi 0,5 s
                if i == 20:
                    (live / "control.json").write_text(json.dumps({"run_id": rid, "cmd": "stop"}))
                time.sleep(0.01)
                yield np.full((96, 160, 3), 30, np.uint8), 1000.0 + i / 10

        def close(self):
            pass

    monkeypatch.setattr(worker_mod, "RtspClient", FakeClient)
    saved = []
    st = Store(tmp_path / "w.db")
    rid = st.create_run(kind="live", source="rtsp://admin:***@192.168.1.3:554/H.264", model="fake",
                        decider="simple", conf=0.25, out_dir=str(tmp_path / "o"))
    job = Job(run_id=rid, kind="live", source="rtsp://admin:pw@192.168.1.3:554/H.264",
              out_dir=tmp_path / "o", live_dir=live)
    state = run_job(job, st, gate=_OpenGate(), detector=_BrightIsFire(), decider=SimpleDecider(),
                    discover_fn=lambda url: [{"ip": "192.168.1.11", "ports": [554], "verified": True}],
                    save_ip_fn=saved.append)
    assert state == "stopped"
    assert opened == ["rtsp://admin:pw@192.168.1.3:554/H.264", "rtsp://admin:pw@192.168.1.11:554/H.264"]
    assert saved == ["192.168.1.11"]
    assert [e["level"] for e in st.list_events(rid)] == ["camera_lost", "camera_ip"]
    assert st.get_run(rid)["frames"] > 0
    assert list((tmp_path / "o" / "video").glob("*.mp4"))
    status = json.loads((live / "status.json").read_text(encoding="utf-8"))
    assert status["camera_ip"] == "192.168.1.11" and status["state"] == "stopped"


def test_worker_latched_danger_until_ack(tmp_path, monkeypatch):
    """Lua 10 s roi het: van Nguy hiem (khong tu ve An toan) cho toi lenh "ack"."""
    from firesmoke.app import worker as worker_mod
    from firesmoke.decision.latch import LatchingDecider

    live = tmp_path / "_live"
    st = Store(tmp_path / "w.db")
    rid = st.create_run(kind="video", source="fake.mp4", model="fake", decider="simple", conf=0.25,
                        out_dir=str(tmp_path / "o"))
    seen_status = []

    class FakeClient:
        def __init__(self, cfg):
            pass

        def stream(self):
            for i in range(320):
                if i == 250:  # 25 s: lua da tat 15 s -> chup trang thai roi bam xac nhan
                    seen_status.append(json.loads((live / "status.json").read_text(encoding="utf-8")))
                    (live / "control.json").write_text(json.dumps({"run_id": rid, "cmd": "ack"}))
                time.sleep(0.01)
                val = 200 if i < 100 else 30
                yield np.full((96, 160, 3), val, np.uint8), i / 10

        def close(self):
            pass

    monkeypatch.setattr(worker_mod, "RtspClient", FakeClient)
    job = Job(run_id=rid, kind="video", source="fake.mp4", out_dir=tmp_path / "o", live_dir=live,
              status_interval_sec=0.0)
    run_job(job, st, gate=_OpenGate(), detector=_BrightIsFire(),
            decider=LatchingDecider(SimpleDecider(), suspicious_hold_sec=60))
    assert [e["level"] for e in st.list_events(rid)] == ["suspicious", "danger", "ack"]
    s = seen_status[0]
    assert s["level"] == "danger" and s["latched"] and s["observed"] == "safe"
    assert s["clear_for_sec"] > 10
    final = json.loads((live / "status.json").read_text(encoding="utf-8"))
    assert final["level"] == "safe" and not final["latched"]
    assert st.get_run(rid)["summary"]["max_level"] == "danger"


def test_worker_notifies_alerter_live(tmp_path, monkeypatch):
    from firesmoke.app import worker as worker_mod
    from firesmoke.decision.latch import LatchingDecider

    live = tmp_path / "_live"
    calls = []

    class FakeAlerter:
        last_error = None

        def start(self): calls.append("start")
        def stop(self): calls.append("stop")
        def on_level(self, level, jpeg, info): calls.append(("level", level, bool(jpeg)))
        def on_ack(self): calls.append("ack")
        def camera_lost(self, ip): calls.append(("lost", ip))
        def camera_back(self, ip): calls.append(("back", ip))
        def note(self, text): calls.append(("note", "ngừng" in text))

    class FakeClient:
        def __init__(self, cfg):
            self.cfg = cfg

        def stream(self):
            if "192.168.1.3" in self.cfg.source:
                raise ConnectionError("x")
            for i in range(400):
                if i == 300:
                    (live / "control.json").write_text(json.dumps({"run_id": rid, "cmd": "ack"}))
                if i == 360:
                    (live / "control.json").write_text(json.dumps({"run_id": rid, "cmd": "stop"}))
                time.sleep(0.01)
                yield np.full((96, 160, 3), 200 if i < 100 else 30, np.uint8), 1000 + i / 10

        def close(self):
            pass

    monkeypatch.setattr(worker_mod, "RtspClient", FakeClient)
    st = Store(tmp_path / "w.db")
    rid = st.create_run(kind="live", source="cam", model="fake", decider="simple", conf=0.25,
                        out_dir=str(tmp_path / "o"))
    job = Job(run_id=rid, kind="live", source="rtsp://a:b@192.168.1.3:554/H.264", out_dir=tmp_path / "o",
              live_dir=live)
    run_job(job, st, gate=_OpenGate(), detector=_BrightIsFire(), decider=LatchingDecider(SimpleDecider()),
            discover_fn=lambda url: [{"ip": "192.168.1.11", "ports": [554], "verified": True}],
            save_ip_fn=lambda ip: None, alerter=FakeAlerter())
    assert calls[0] == "start" and calls[-2:] == [("note", True), "stop"]
    assert ("lost", "192.168.1.3") in calls and ("back", "192.168.1.11") in calls
    assert ("level", "suspicious", True) in calls and ("level", "danger", True) in calls
    assert "ack" in calls


def test_worker_runs_with_tier2_decider_and_records_reason(tmp_path):
    """App chay voi backend tier2: khong loi, ly do (tieng Viet) nam trong su kien + status.json."""
    from firesmoke.config import load_config
    from firesmoke.decision.base import make_decider

    video = tmp_path / "clip.mp4"
    _write_video(video)                                   # 26 s: lua (box 40x40 tren 160x96) tu giay 4 den 12
    st = Store(tmp_path / "w.db")
    rid = st.create_run(kind="video", source=str(video), model="fake", decider="tier2", conf=0.25,
                        out_dir=str(tmp_path / "o"))
    decider = make_decider({**load_config("app")["decision"], "backend": "tier2"})
    job = Job(run_id=rid, kind="video", source=str(video), out_dir=tmp_path / "o", live_dir=tmp_path / "_live",
              status_interval_sec=0.0)
    assert run_job(job, st, gate=_OpenGate(), detector=_BrightIsFire(), decider=decider) == "done"
    events = st.list_events(rid)
    assert events and all(e["note"] for e in events)
    assert any("vệt #" in e["note"] for e in events)
    status = json.loads((tmp_path / "_live" / "status.json").read_text(encoding="utf-8"))
    assert status["state"] == "done" and "reason" in status


def test_overlay_colors_follow_ui_palette():
    from firesmoke.app.worker import BOX_COLORS, LEVEL_COLORS, LEVEL_TEXT_COLORS
    from firesmoke.decision.base import Level
    bgr = lambda h: (int(h[5:7], 16), int(h[3:5], 16), int(h[1:3], 16))
    assert LEVEL_COLORS[Level.SAFE] == bgr("#0F766E")
    assert LEVEL_COLORS[Level.SUSPICIOUS] == bgr("#F2A900")
    assert LEVEL_COLORS[Level.DANGER] == bgr("#B42318")
    assert LEVEL_COLORS[None] == bgr("#5D6570")
    assert LEVEL_TEXT_COLORS[Level.SUSPICIOUS] == (33, 29, 26)        # chu dam #1A1D21 tren vang
    assert LEVEL_TEXT_COLORS[Level.DANGER] == (255, 255, 255)
    assert BOX_COLORS["smoke"] == (224, 224, 224)                     # khong trung mau brand #94C7DC


class _StubPipeline:
    def get_stats(self):
        return {"compute_saved": 0.0, "mean_total_ms": 0.0}


def _recorder(tmp_path):
    from firesmoke.app.worker import _Recorder
    st = Store(tmp_path / "r.db")
    out = tmp_path / "out"
    rid = st.create_run(kind="video", source="x.mp4", model="fake", decider="simple", conf=0.25,
                        out_dir=str(out))
    job = Job(run_id=rid, kind="video", source="x.mp4", out_dir=out, live_dir=tmp_path / "_live")
    return _Recorder(job, st, _StubPipeline(), None, 10.0), tmp_path / "_live"


def test_status_reports_last_frame_tiers(tmp_path):
    from firesmoke.cascade.pipeline import CascadeResult
    rec, live = _recorder(tmp_path)
    dets = [Detection("fire", 0.9, (1.0, 1.0, 5.0, 5.0)), Detection("smoke", 0.8, (2.0, 2.0, 6.0, 6.0))]
    result = CascadeResult(timestamp=1.0, gate_triggered=True, detections=dets, decision=None,
                           tier0_ms=1.234, tier1_ms=17.81, tier2_ms=0.55)
    rec.on_frame(np.zeros((96, 160, 3), np.uint8), result, 1.0)
    rec.write_status()
    st = json.loads((live / "status.json").read_text(encoding="utf-8"))
    assert st["frame"] == {"gate": True, "n_det": 2, "tier0_ms": 1.2, "tier1_ms": 17.8, "tier2_ms": 0.6}


def test_status_frame_null_before_first_frame(tmp_path):
    rec, live = _recorder(tmp_path)
    rec.write_status()
    assert json.loads((live / "status.json").read_text(encoding="utf-8"))["frame"] is None


def test_video_realtime_plays_at_video_speed(tmp_path):
    """30/11: video_realtime -> file video phat dung toc do that (khong nhanh hon dong ho); tat -> nhanh nhat. Ket qua nhu nhau."""
    import time as _t
    video = tmp_path / "clip.mp4"
    _write_video(video, n=20, fps=10)   # 2 s video
    took = {}
    for rt in (False, True):
        st = Store(tmp_path / f"w{rt}.db")
        out = tmp_path / f"out{rt}"
        rid = st.create_run(kind="video", source=str(video), model="fake", decider="simple", conf=0.25,
                            out_dir=str(out))
        job = Job(run_id=rid, kind="video", source=str(video), out_dir=out, live_dir=tmp_path / f"_live{rt}",
                  target_fps=10, realtime=rt)
        t0 = _t.monotonic()
        run_job(job, st, gate=_OpenGate(), detector=_BrightIsFire(), decider=SimpleDecider())
        took[rt] = _t.monotonic() - t0
        assert st.get_run(rid)["frames"] == 20
    assert took[True] >= 1.8          # khung cuoi o giay 1.9
    assert took[False] < took[True]
