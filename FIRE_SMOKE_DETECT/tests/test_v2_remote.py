"""Test bo quyet dinh 'he thong nhom v2' (decision/v2_remote.py) - may chu firesmoke_deploy GIA, khong can mang/GPU."""

from __future__ import annotations

import numpy as np
import pytest

from firesmoke.cascade.pipeline import CascadePipeline
from firesmoke.decision.base import Level, make_decider
from firesmoke.decision.v2_remote import FIREWATCH_API, V2Decider


def _res(muc, muc_chot, vet=(), canh_bao=None, awake=True):
    return {"camera_id": "c", "t": 0.0, "muc": muc, "muc_chot": muc_chot, "tier0_thuc": awake,
            "vet": list(vet), "canh_bao": canh_bao}


FIRE = {"id": 0, "lop": "lua", "muc": 3, "trang_thai": "visible", "rui_ro": 84.0, "ly_do": "84đ R6",
        "box": [0.25, 0.5, 0.5, 1.0], "vi_tri": "chính giữa", "ngu_canh": "cạnh nồi · vị trí chính giữa", "vat_chay": None}


class _FakeServer:
    """transport(method, path, params=None, data=None) -> dict; tra lan luot cac ket qua khung da dinh."""

    def __init__(self, results):
        self.results = list(results)
        self.calls = []

    def __call__(self, method, path, params=None, data=None):
        self.calls.append((method, path, dict(params or {}), data is not None))
        if path.endswith("/frame"):
            return self.results.pop(0)
        return {"ok": True}


def _dec(results, **kw):
    srv = _FakeServer(results)
    return V2Decider(url="http://x", fps=15, transport=srv, camera_id="cam1", **kw), srv


FRAME = np.zeros((384, 640, 3), np.uint8)


def test_maps_four_levels_to_three_and_reports_change():
    d, srv = _dec([_res(0, 0), _res(1, 1), _res(2, 2), _res(3, 3)])
    levels = [d.update(t, [], FRAME) for t in (0.0, 0.1, 0.2, 0.3)]
    assert [x.level for x in levels] == [Level.SAFE, Level.SAFE, Level.SUSPICIOUS, Level.DANGER]   # theo_doi = im lang
    # khung dau An toan khong phai thay doi (giong LatchingDecider)
    assert [x.changed for x in levels] == [False, False, True, True]
    assert srv.calls[0] == ("GET", "/firewatch/tier1_conf", {}, False)    # hoi nguong hien tai truoc
    assert srv.calls[1] == ("POST", "/firewatch/tier1_conf", {}, False)   # khong chon nguong -> nguong goc cua may chu
    method, path, params, has_file = srv.calls[2]
    assert (method, path, has_file) == ("POST", "/v1/cameras/cam1/frame", True)
    assert params == {"t": 0.0, "fps": 15}
    assert sum(c[1] == "/firewatch/tier1_conf" for c in srv.calls) == 2   # hoi + dat nguong 1 lan moi lan chay


def test_latched_danger_and_reason_from_alert():
    alert = {"noi_dung": "NGUY HIỂM — cam1: phát hiện lửa · trên TÚI NILON", "luat": "84đ R6"}
    d, _ = _dec([_res(3, 3, [FIRE], canh_bao=alert), _res(0, 3, [])])
    first = d.update(1.0, [], FRAME)
    assert first.level is Level.DANGER and not first.latched
    assert first.reason == "NGUY HIỂM: phát hiện lửa · trên TÚI NILON · 84đ R6"     # bo ma camera noi bo
    later = d.update(1.1, [], FRAME)
    assert later.level is Level.DANGER and later.latched and later.observed is Level.SAFE


def test_own_detections_in_pixels_and_gate_flag():
    d, _ = _dec([_res(2, 2, [FIRE, {**FIRE, "id": 1, "lop": "khoi", "rui_ro": None}], awake=False)])
    dec = d.update(0.0, [], FRAME)
    assert [(x.cls_name, x.bbox_xyxy) for x in d.own_detections] == [
        ("fire", (160.0, 192.0, 320.0, 384.0)), ("smoke", (160.0, 192.0, 320.0, 384.0))]
    assert d.own_detections[0].confidence == pytest.approx(0.84)
    assert d.own_awake is False
    assert "84đ R6" in dec.reason and "cạnh nồi" in dec.reason


def test_own_detections_only_suspicious_or_danger_tracks():
    """A1 (07/12): vet muc Theo doi (1) la im lang -> khong ve; muc 2, 3 -> ve. Muc / ty le lua khoi van tinh moi vet."""
    watch = {**FIRE, "id": 5, "muc": 1}
    smoke2 = {**FIRE, "id": 6, "lop": "khoi", "muc": 2}
    d, _ = _dec([_res(3, 3, [watch, smoke2, FIRE])])
    dec = d.update(0.0, [], FRAME)
    assert [x.cls_name for x in d.own_detections] == ["smoke", "fire"]
    assert dec.level is Level.DANGER and dec.fire_ratio == 1.0 and dec.smoke_ratio == 1.0
    d, _ = _dec([_res(1, 1, [watch])])
    d.update(0.0, [], FRAME)
    assert d.own_detections == []


def test_jpeg_quality_zero_sends_lossless_frame():
    """25/11: goi GScV8b chi khop kiem dinh khi nhan khung KHONG nen lai (JPEG q90 -> bao Nguy hiem sai canh tay).
    27/11: khong mat mat = BMP (nhanh hon PNG, giong het tung diem anh)."""
    import cv2

    sent = []

    def srv(method, path, params=None, data=None):
        if path.endswith("/frame"):
            sent.append(data)
            return _res(0, 0)
        return {"ok": True}

    frame = np.random.default_rng(0).integers(0, 256, (360, 640, 3), dtype=np.uint8)
    for q, magic in ((0, b"BM"), (90, b"\xff\xd8")):
        sent.clear()
        V2Decider(url="http://x", fps=15, transport=srv, camera_id="c", jpeg_quality=q).update(0.0, [], frame)
        assert sent[0][:len(magic)] == magic
    back = cv2.imdecode(np.frombuffer(
        (lambda: (sent.clear(), V2Decider(url="http://x", fps=15, transport=srv, camera_id="c", jpeg_quality=0)
                  .update(0.0, [], frame), sent[0])[2])(), np.uint8), cv2.IMREAD_COLOR)
    assert np.array_equal(back, frame)


def test_ack_reset_close_call_server_and_no_frame_means_no_decision():
    d, srv = _dec([])
    assert d.update(0.0, [], None) is None and srv.calls == []
    d.ack()
    d.reset()
    d.close()
    assert [(m, p) for m, p, _, _ in srv.calls] == [
        ("POST", "/v1/cameras/cam1/xac_nhan"), ("POST", "/v1/cameras/cam1/reset"), ("DELETE", "/v1/cameras/cam1")]


def test_pipeline_draws_engine_boxes_and_skips_own_yolo():
    class NeverGate:
        def process(self, frame):
            return type("R", (), {"triggered": False})()

        def reset(self):
            pass

    class MustNotRun:
        def detect(self, frame):
            raise AssertionError("YOLO cua FireWatch khong duoc chay khi dung v2")

    d, _ = _dec([_res(3, 3, [FIRE])])
    res = CascadePipeline(NeverGate(), MustNotRun(), d).process_frame(FRAME, 0.0)
    assert res.level is Level.DANGER and [x.cls_name for x in res.detections] == ["fire"] and res.gate_triggered


def test_make_decider_v2_is_not_wrapped_in_latch():
    d = make_decider({"backend": "v2", "v2": {"url": "http://127.0.0.1:8001", "fps": 15, "auto_start": False,
                                              "package_dir": "../firesmoke_deploy"},
                      "latch": {"danger": True, "suspicious_hold_sec": 60}})
    assert isinstance(d, V2Decider)        # nhom tu chot Nguy hiem - boc them LatchingDecider se chot 2 lan
    assert d._server["package_dir"].endswith("firesmoke_deploy") and ".." not in d._server["package_dir"]
    assert d.tier1_conf is None


def test_make_decider_v2_takes_threshold_and_ignores_ui_default():
    d = make_decider({"backend": "v2", "v2": {"url": "http://127.0.0.1:8001", "auto_start": False, "default_conf": 0.03,
                                              "tier1_conf": 0.08}})
    assert isinstance(d, V2Decider) and d.tier1_conf == 0.08


def test_restart_only_when_our_server_has_other_tier3_settings(tmp_path):
    from firesmoke.decision.v2_remote import needs_restart, read_server_state

    want = {"timing": {"refresh_s": 1.0}}
    assert read_server_state(tmp_path / "khong_co.json") is None
    assert not needs_restart(None, want)                              # may chu la (chay tay) -> khong tu tat
    api = {"firewatch_api": FIREWATCH_API}
    assert not needs_restart({"pid": 1, "tier3_overrides": want, **api}, want)
    assert needs_restart({"pid": 1, "tier3_overrides": {}, **api}, want)      # dang chay nhip cu cua nhom -> bat lai
    assert needs_restart({"pid": 1, **api}, want) and not needs_restart({"pid": 1, **api}, {})


def test_launcher_deep_merge_keeps_other_tier3_settings():
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location("v2_server", Path(__file__).parents[1] / "scripts" / "v2_server.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    base = {"timing": {"refresh_s": 10.0, "event_every_s": 1.0, "keep_s": 600.0}, "verify": {"enabled": True}}
    out = mod.deep_merge(base, {"timing": {"refresh_s": 1.0}})
    assert out == {"timing": {"refresh_s": 1.0, "event_every_s": 1.0, "keep_s": 600.0}, "verify": {"enabled": True}}
    assert base["timing"]["refresh_s"] == 10.0                        # khong sua cau hinh goc


def test_restart_when_config_overrides_change():
    from firesmoke.decision.v2_remote import needs_restart

    t3 = {"timing": {"refresh_s": 1.0}}
    st = {"pid": 1, "tier3_overrides": t3, "settings_overrides": {"tier1": {"conf": 0.1}}, "firewatch_api": FIREWATCH_API}
    assert not needs_restart(st, t3, {"tier1": {"conf": 0.1}})
    assert needs_restart(st, t3, {})                                   # ve nguong goc cua nhom -> bat lai
    assert needs_restart({"pid": 1, "tier3_overrides": t3, "firewatch_api": FIREWATCH_API}, t3, {"tier1": {"conf": 0.1}})


def test_never_restarts_server_while_other_cameras_use_it(tmp_path, monkeypatch):
    import json as _json

    import firesmoke.decision.v2_remote as vr

    state = tmp_path / "st.json"
    state.write_text(_json.dumps({"pid": 999999, "tier3_overrides": {}, "settings_overrides": {}}), encoding="utf-8")
    monkeypatch.setattr(vr, "http_transport", lambda *a, **k: (lambda m, p, **kw: {"ok": True, "so_camera": 2}))
    killed = []
    monkeypatch.setattr("psutil.Process", lambda pid: killed.append(pid))
    with pytest.raises(ConnectionError, match="dang phuc vu 2 camera"):
        vr.ensure_server("http://127.0.0.1:8001", auto_start=True, python=None, package_dir=None,
                         settings_overrides={"tier1": {"conf": 0.1}}, state_path=state)
    assert killed == []


def test_threshold_slider_sent_before_first_frame():
    d, srv = _dec([_res(0, 0), _res(0, 0)], tier1_conf=0.08)
    d.update(0.0, [], FRAME)
    d.update(0.1, [], FRAME)
    assert srv.calls[1] == ("POST", "/firewatch/tier1_conf", {"conf": 0.08}, False)
    assert [c[1] for c in srv.calls[2:]] == ["/v1/cameras/cam1/frame"] * 2


def test_server_without_threshold_endpoint():
    """May chu chay tay (khong qua scripts/v2_server.py) khong co endpoint dat nguong."""
    def broken(method, path, params=None, data=None):
        if path == "/firewatch/tier1_conf":
            raise ConnectionError("May chu he thong nhom (v2) loi 404 o /firewatch/tier1_conf")
        return _res(0, 0)

    chosen = V2Decider(url="http://x", transport=broken, camera_id="c", tier1_conf=0.1)
    with pytest.raises(ConnectionError, match="nguong"):
        chosen.update(0.0, [], FRAME)                                 # nguoi dung chon nguong -> bao loi ro, khong lo di
    default = V2Decider(url="http://x", transport=broken, camera_id="c")
    assert default.update(0.0, [], FRAME).level is Level.SAFE         # khong chon -> chay voi nguong cua may chu

    def manual_same(method, path, params=None, data=None):
        if path == "/firewatch/tier1_conf":
            raise ConnectionError("loi 404")
        return {"ok": True, "tier1_conf": 0.03} if path == "/health" else _res(0, 0)

    same = V2Decider(url="http://x", transport=manual_same, camera_id="c", tier1_conf=0.03)
    assert same.update(0.0, [], FRAME).level is Level.SAFE            # may chu tay dung san nguong muon -> chay duoc


def test_old_server_without_endpoint_is_restarted():
    from firesmoke.decision.v2_remote import needs_restart

    assert needs_restart({"pid": 1, "tier3_overrides": {}, "settings_overrides": {}}, {}, {})


def test_server_running_another_package_is_restarted(tmp_path):
    """27/11: doi decision.v2.package_dir -> may chu (cua FireWatch) dang chay goi cu phai khoi dong lai."""
    from firesmoke.decision.v2_remote import FIREWATCH_API, needs_restart

    old, new = tmp_path / "goi_cu", tmp_path / "goi_moi"
    old.mkdir()
    new.mkdir()
    st = {"pid": 1, "tier3_overrides": {}, "settings_overrides": {}, "firewatch_api": FIREWATCH_API, "package": str(old)}
    assert needs_restart(st, {}, {}, str(new))
    assert not needs_restart(st, {}, {}, str(old))
    assert not needs_restart(st, {}, {}, str(old) + "/.")              # cung thu muc, viet khac
    assert not needs_restart(st, {}, {})                                # khong biet goi mong muon -> khong tat
    assert not needs_restart({**st, "package": None}, {}, {}, str(new))  # trang thai cu khong ghi goi


def test_launcher_threshold_endpoint_changes_engine_conf_live():
    import importlib.util
    from pathlib import Path

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    spec = importlib.util.spec_from_file_location("v2_server", Path(__file__).parents[1] / "scripts" / "v2_server.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    class St:
        engine = None

    app = FastAPI()
    assert mod.FIREWATCH_API == FIREWATCH_API                          # launcher va FireWatch cung phien ban endpoint
    mod.add_firewatch_routes(app, St, auth=lambda: None, default_conf=0.03)
    c = TestClient(app)
    assert c.post("/firewatch/tier1_conf", params={"conf": 0.1}).status_code == 503   # dang nap mo hinh
    St.engine = type("E", (), {"s": {"tier1": {"conf": 0.03, "imgsz": 640}}})()
    St.cameras = {"a": 1}
    assert c.get("/firewatch/tier1_conf").json() == {"tier1_conf": 0.03, "mac_dinh": 0.03, "so_camera": 1}
    r = c.post("/firewatch/tier1_conf", params={"conf": 0.1})
    assert r.status_code == 200 and r.json() == {"tier1_conf": 0.1, "mac_dinh": 0.03}
    assert St.engine.s["tier1"]["conf"] == 0.1                         # Engine.detect doc gia tri nay moi khung
    assert c.post("/firewatch/tier1_conf").json()["tier1_conf"] == 0.03   # khong gui conf -> ve nguong goc
    assert c.post("/firewatch/tier1_conf", params={"conf": 0.0}).status_code == 422
    assert c.post("/firewatch/tier1_conf", params={"conf": 0.96}).status_code == 422


def _shared(conf_now, cameras, default=0.03):
    calls = []

    def call(method, path, params=None, data=None):
        calls.append((method, path, dict(params or {})))
        if path == "/firewatch/tier1_conf" and method == "GET":
            return {"tier1_conf": conf_now, "mac_dinh": default, "so_camera": cameras}
        return _res(0, 0) if path.endswith("/frame") else {"ok": True}

    return call, calls


def test_does_not_change_threshold_under_another_running_camera():
    call, calls = _shared(0.10, cameras=1)                             # vd app dang giam sat voi 0.10
    with pytest.raises(ConnectionError, match="0.1"):
        V2Decider(url="http://x", transport=call, camera_id="c").update(0.0, [], FRAME)   # evaluate muon ve 0.03
    assert not any(m == "POST" for m, *_ in calls)
    call, calls = _shared(0.10, cameras=1)
    V2Decider(url="http://x", transport=call, camera_id="c", tier1_conf=0.10).update(0.0, [], FRAME)   # cung nguong
    call, calls = _shared(0.10, cameras=0)
    V2Decider(url="http://x", transport=call, camera_id="c", tier1_conf=0.05).update(0.0, [], FRAME)   # ranh -> doi
    assert ("POST", "/firewatch/tier1_conf", {"conf": 0.05}) in calls


def test_restart_never_kills_a_process_that_is_not_our_launcher(tmp_path, monkeypatch):
    import json as _json

    import firesmoke.decision.v2_remote as vr

    state = tmp_path / "st.json"
    state.write_text(_json.dumps({"pid": 4321, "tier3_overrides": {}, "settings_overrides": {}}), encoding="utf-8")
    monkeypatch.setattr(vr, "http_transport", lambda *a, **k: (lambda m, p, **kw: {"ok": True, "so_camera": 0}))
    killed = []

    class Proc:                                                        # PID cu da duoc Windows cap cho tien trinh khac
        def __init__(self, pid):
            self.pid = pid

        def cmdline(self):
            return ["notepad.exe"]

        def kill(self):
            killed.append(self.pid)

    monkeypatch.setattr("psutil.Process", Proc)
    with pytest.raises(ConnectionError, match="khong do FireWatch"):
        vr.ensure_server("http://127.0.0.1:8001", auto_start=True, python=None, package_dir=None, state_path=state)
    assert killed == []


def test_tier3_schedule_sent_once_per_kind_before_first_frame():
    """30/11: lich quet do vat Tier 3 theo loai nguon - gui 1 lan, truoc khung dau; khong co loai -> khong gui."""
    sched = {"video": {"first_s": 3, "every_s": 60}, "live": {"first_s": 3, "every_s": 30}}
    for kind, every in (("video", 60.0), ("live", 30.0)):
        d, srv = _dec([_res(0, 0), _res(0, 0)], tier3_schedule=sched, kind=kind)
        d.update(0.0, [], FRAME)
        d.update(0.1, [], FRAME)
        lich = [c for c in srv.calls if c[1] == "/firewatch/tier3_lich"]
        assert lich == [("POST", "/firewatch/tier3_lich", {"camera_id": "cam1", "first_s": 3.0, "every_s": every}, False)]
        assert srv.calls.index(lich[0]) < [c[1] for c in srv.calls].index("/v1/cameras/cam1/frame")
    d, srv = _dec([_res(0, 0)], tier3_schedule=sched)          # evaluate_system: khong co loai nguon -> nhip cua goi
    d.update(0.0, [], FRAME)
    assert not any(c[1] == "/firewatch/tier3_lich" for c in srv.calls)
