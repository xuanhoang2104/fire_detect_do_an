"""Test loi xu ly cua app: YoloDetector, bo quyet dinh tam, pipeline, do camera.

Khong can GPU / camera: model YOLO, Tier 0, mang LAN deu duoc thay bang doi tuong gia.
"""

from __future__ import annotations

import numpy as np
import pytest

from firesmoke.camera import discovery
from firesmoke.cascade.pipeline import CascadePipeline
from firesmoke.decision.base import Decision, Level, make_decider
from firesmoke.decision.simple import SimpleDecider
from firesmoke.detection.yolo_detector import Detection, YoloDetector

FIRE = [Detection("fire", 0.8, (0, 0, 10, 10))]
SMOKE = [Detection("smoke", 0.5, (0, 0, 10, 10))]


# ---------------- YoloDetector ----------------

class _Boxes:
    def __init__(self, cls, conf, xyxy):
        self.cls, self.conf, self.xyxy = np.array(cls), np.array(conf), np.array(xyxy)


class _Result:
    names = {0: "fire", 1: "smoke"}

    def __init__(self, boxes):
        self.boxes = boxes


class _FakeYolo:
    def __init__(self, boxes):
        self._boxes = boxes
        self.calls = []

    def predict(self, frame, **kwargs):
        self.calls.append(kwargs)
        return [_Result(self._boxes)]


def test_area_ratio():
    d = Detection("fire", 0.9, (0, 0, 32, 24))
    assert d.area_ratio(48, 64) == pytest.approx(0.25)


def test_detect_maps_class_names_and_passes_thresholds():
    fake = _FakeYolo(_Boxes([1, 0], [0.4, 0.9], [[1, 2, 3, 4], [5, 6, 7, 8]]))
    det = YoloDetector("x.pt", conf_threshold=0.3, iou_threshold=0.5, imgsz=320, model=fake)
    out = det.detect(np.zeros((10, 10, 3), np.uint8))
    assert [(d.cls_name, d.confidence) for d in out] == [("smoke", pytest.approx(0.4)),
                                                          ("fire", pytest.approx(0.9))]
    assert out[1].bbox_xyxy == (5.0, 6.0, 7.0, 8.0)
    assert fake.calls[0] == {"conf": 0.3, "iou": 0.5, "imgsz": 320, "verbose": False}
    assert det.detect_best(np.zeros((10, 10, 3), np.uint8)).cls_name == "fire"


def test_detect_best_none_when_empty():
    det = YoloDetector("x.pt", model=_FakeYolo(_Boxes([], [], np.zeros((0, 4)))))
    assert det.detect(np.zeros((4, 4, 3), np.uint8)) == []
    assert det.detect_best(np.zeros((4, 4, 3), np.uint8)) is None


# ---------------- SimpleDecider ----------------

def _feed(dec, t0, t1, dets, fps=10):
    """Dua cung 1 ket qua phat hien vao bo quyet dinh tu t0 den t1 (khong gom t1)."""
    out = None
    for i in range(int(round((t1 - t0) * fps))):
        out = dec.update(t0 + i / fps, dets)
    return out


def test_decider_needs_min_samples():
    dec = SimpleDecider(window_sec=4, min_samples=8)
    for i in range(7):
        assert dec.update(i * 0.1, FIRE) is None
    assert dec.update(0.7, FIRE) is not None


def test_decider_safe_without_detections():
    d = _feed(SimpleDecider(), 0, 10, [])
    assert d.level is Level.SAFE and d.fire_ratio == 0


def test_decider_smoke_gives_suspicious_not_danger():
    d = _feed(SimpleDecider(), 0, 20, SMOKE)
    assert d.level is Level.SUSPICIOUS and d.smoke_ratio == pytest.approx(1.0)


def test_decider_fire_reaches_danger_only_after_holding():
    dec = SimpleDecider(window_sec=4, danger_fire_ratio=0.6, danger_windows=2)
    # fire tu t=0: dieu kien >=60% dung ngay khi du mau; can giu them 1 cua so (4 s) moi Nguy hiem
    assert _feed(dec, 0, 3, FIRE).level is Level.SUSPICIOUS
    assert _feed(dec, 3, 4.5, FIRE).level is Level.SUSPICIOUS
    assert _feed(dec, 4.5, 6, FIRE).level is Level.DANGER


def test_decider_level_changes_reported_once():
    dec = SimpleDecider()
    changes = []
    for i in range(100):
        d = dec.update(i / 10, SMOKE)
        if d is not None and d.changed:
            changes.append(d.level)
    assert changes == [Level.SUSPICIOUS]


def test_decider_release_has_hysteresis():
    dec = SimpleDecider(window_sec=4, release_windows=2)
    _feed(dec, 0, 10, SMOKE)
    # het khoi: cua so 4 s xa dan -> dieu kien sai tu ~t=12.8; phai sai lien tuc 8 s moi ha
    assert _feed(dec, 10, 18, []).level is Level.SUSPICIOUS
    assert _feed(dec, 18, 22, []).level is Level.SAFE


def test_decider_short_gap_does_not_release():
    dec = SimpleDecider(window_sec=4, release_windows=2)
    _feed(dec, 0, 10, SMOKE)
    _feed(dec, 10, 15, [])
    assert _feed(dec, 15, 16, SMOKE).level is Level.SUSPICIOUS
    assert _feed(dec, 16, 25, SMOKE).level is Level.SUSPICIOUS


def test_decider_time_going_back_resets():
    dec = SimpleDecider()
    _feed(dec, 0, 20, SMOKE)
    assert dec.update(0.0, []) is None  # video moi -> lam lai tu dau, chua du mau


def test_make_decider_backends():
    assert isinstance(make_decider({"backend": "simple", "simple": {"window_sec": 3}}), SimpleDecider)
    with pytest.raises(ValueError, match="decision.tier2"):   # Tier 2 da co (S5) - thieu cau hinh thi bao ro
        make_decider({"backend": "tier2"})
    with pytest.raises(ValueError):
        make_decider({"backend": "khac"})


# ---------------- CascadePipeline ----------------

class _Gate:
    def __init__(self, pattern):
        self.pattern, self.i = pattern, 0

    def process(self, frame):
        trig = self.pattern[self.i % len(self.pattern)]
        self.i += 1
        return type("R", (), {"triggered": trig})()

    def reset(self):
        self.i = 0


class _Det:
    def __init__(self, dets):
        self.dets, self.calls = dets, 0

    def detect(self, frame):
        self.calls += 1
        return self.dets


def test_pipeline_runs_yolo_only_when_gate_triggers():
    det = _Det(FIRE)
    pipe = CascadePipeline(_Gate([True, False]), det, SimpleDecider(min_samples=2))
    frame = np.zeros((8, 8, 3), np.uint8)
    results = [pipe.process_frame(frame, i / 10) for i in range(10)]
    assert det.calls == 5
    assert results[0].decision is None          # chua du mau: khong phai "an toan"
    assert results[1].detections == []          # gate khong kich hoat -> coi nhu khong thay gi
    assert results[-1].decision.fire_ratio == pytest.approx(0.5)
    s = pipe.get_stats()
    assert s["total_frames"] == 10 and s["tier1_runs"] == 5
    assert s["wakeup_rate"] == pytest.approx(0.5) and s["compute_saved"] == pytest.approx(0.5)


def test_pipeline_calls_on_alert_on_level_change():
    seen = []
    pipe = CascadePipeline(_Gate([True]), _Det(SMOKE), SimpleDecider(), on_alert=seen.append)
    frame = np.zeros((8, 8, 3), np.uint8)
    for i in range(60):
        pipe.process_frame(frame, i / 10)
    assert [r.decision.level for r in seen] == [Level.SUSPICIOUS]
    assert seen[0].total_ms >= 0
    pipe.reset()
    assert pipe.get_stats()["total_frames"] == 0


# ---------------- discovery ----------------

def test_url_with_ip_keeps_credentials_and_path():
    url = "rtsp://admin:p%40ss@192.168.1.3:554/H.264"
    assert discovery.url_with_ip(url, "10.0.0.7") == "rtsp://admin:p%40ss@10.0.0.7:554/H.264"
    assert discovery.ip_of(url) == "192.168.1.3"


@pytest.mark.parametrize("ip,ok", [("192.168.1.11", True), ("256.1.1.1", False),
                                   ("1.2.3", False), ("abc", False), ("", False)])
def test_is_valid_ipv4(ip, ok):
    assert discovery.is_valid_ipv4(ip) is ok


def test_discover_keeps_only_verified_candidates(monkeypatch):
    monkeypatch.setattr(discovery, "scan_subnet", lambda net: {
        "192.168.1.5": {80} | {554}, "192.168.1.11": {554, 8000, 9010}, "192.168.1.20": {22}})
    monkeypatch.setattr(discovery, "get_local_subnet", lambda: None)
    tried = []

    def verify(url):
        tried.append(url)
        return "192.168.1.11" in url

    found = discovery.discover("rtsp://admin:x@192.168.1.3:554/H.264", verify=verify)
    assert [c["ip"] for c in found] == ["192.168.1.11", "192.168.1.5"]
    assert [c["verified"] for c in found] == [True, False]
    assert len(tried) == 2  # thiet bi chi mo cong 22 khong bi thu


def test_update_camera_ip_keeps_password(tmp_path):
    p = tmp_path / "camera.local.yaml"
    p.write_text('camera:\n  source: "rtsp://admin:se%40cret@192.168.1.3:554/H.264"\n', encoding="utf-8")
    assert discovery.save_camera_ip("192.168.1.11", path=p) == p
    assert "admin:se%40cret@192.168.1.11:554/H.264" in p.read_text(encoding="utf-8")


def test_decider_gap_clears_timers():
    """Mat camera 60 s roi co lai: khong duoc dung bo dem 'Nguy hiem' cu de bo qua thoi gian giu."""
    dec = SimpleDecider(window_sec=4, danger_windows=2)
    _feed(dec, 0, 3, FIRE)
    d = _feed(dec, 63, 64, FIRE)  # 10 khung lua sau khoang trong
    assert d.level is Level.SUSPICIOUS


def test_save_camera_ip_without_port(tmp_path):
    p = tmp_path / "camera.local.yaml"
    p.write_text('camera:\n  source: "rtsp://admin:pw@192.168.1.3/H.264"\n', encoding="utf-8")
    assert discovery.save_camera_ip("192.168.1.11", path=p) == p
    assert "admin:pw@192.168.1.11/H.264" in p.read_text(encoding="utf-8")


def test_redact_hides_unencoded_at_in_password():
    from firesmoke.camera.rtsp_client import redact

    assert redact("rtsp://admin:p@ss@1.2.3.4:554/H.264") == "rtsp://admin:***@1.2.3.4:554/H.264"
    assert redact("loi rtsp://a:x@1.2.3.4/x va rtsp://b:y@5.6.7.8/y") == \
        "loi rtsp://a:***@1.2.3.4/x va rtsp://b:***@5.6.7.8/y"


# ---------------- LatchingDecider ----------------

from firesmoke.decision.latch import LatchingDecider  # noqa: E402


def _latch(**kw):
    return LatchingDecider(SimpleDecider(window_sec=4, danger_windows=2, release_windows=2), **kw)


def test_latch_keeps_danger_after_fire_disappears():
    dec = _latch()
    assert _feed(dec, 0, 10, FIRE).level is Level.DANGER
    d = _feed(dec, 10, 60, [])                     # 50 s khong thay gi
    assert d.level is Level.DANGER and d.latched
    assert d.observed is Level.SAFE
    assert d.clear_for_sec == pytest.approx(60 - 0.1 - 10, abs=0.2)


def test_latch_survives_camera_gap():
    dec = _latch()
    _feed(dec, 0, 10, FIRE)
    d = dec.update(200.0, [])                      # mat hinh 190 s: bo quyet dinh ben trong lam lai tu dau
    assert d is not None and d.level is Level.DANGER and d.latched


def test_ack_clears_latch_but_rearms_if_fire_still_there():
    dec = _latch()
    _feed(dec, 0, 10, FIRE)
    _feed(dec, 10, 30, [])
    dec.ack()
    assert _feed(dec, 30, 31, []).level is Level.SAFE
    dec2 = _latch()
    _feed(dec2, 0, 10, FIRE)
    dec2.ack()                                     # bam xac nhan trong khi van con lua
    d = dec2.update(10.0, FIRE)
    assert d.level is Level.DANGER and d.changed


def test_suspicious_held_for_hold_time():
    dec = _latch(suspicious_hold_sec=60)
    _feed(dec, 0, 10, SMOKE)
    assert _feed(dec, 10, 60, []).level is Level.SUSPICIOUS   # moi 50 s
    d = _feed(dec, 60, 75, [])
    assert d.level is Level.SAFE and not d.latched


class _ScriptedInner:
    """Bo quyet dinh ben trong tra lan luot cac muc da dinh (gia lap Tier 2)."""

    def __init__(self, levels):
        self.levels = list(levels)

    def update(self, timestamp, detections, frame=None):
        lv = self.levels.pop(0) if len(self.levels) > 1 else self.levels[0]
        return Decision(lv, 0.0, 0.0, 1, observed=lv)

    def reset(self):
        pass


def test_suspicious_hold_not_refreshed_by_boxes_inner_judged_safe():
    """Den LED bi YOLO bat box moi 30 s nhung Tier 2 noi An toan -> Nghi ngo phai nha sau hold."""
    dec = LatchingDecider(_ScriptedInner([Level.SUSPICIOUS, Level.SAFE]), suspicious_hold_sec=60)
    assert dec.update(0.0, SMOKE).level is Level.SUSPICIOUS
    last = None
    for t in range(1, 601):
        last = dec.update(float(t), SMOKE if t % 30 == 0 else [])
    assert last.level is Level.SAFE


def test_latch_change_flags_once():
    dec = _latch()
    levels = []
    for i in range(400):
        d = dec.update(i / 10, FIRE if i < 100 else [])
        if d is not None and d.changed:
            levels.append(d.level)
    assert levels == [Level.SUSPICIOUS, Level.DANGER]


def test_make_decider_wraps_with_latch():
    dec = make_decider({"backend": "simple", "latch": {"danger": True, "suspicious_hold_sec": 30}})
    assert isinstance(dec, LatchingDecider) and dec.suspicious_hold_sec == 30
    assert isinstance(make_decider({"backend": "simple"}), SimpleDecider)


# ---------------- Tier 2 S1: giao dien frame + reason ----------------

def test_pipeline_passes_frame_to_decider():
    seen = []

    class RecDecider:
        def update(self, t, dets, frame=None):
            seen.append(frame)
            return None

        def reset(self):
            pass

    frame = np.zeros((8, 8, 3), np.uint8)
    pipe = CascadePipeline(_Gate([False]), _Det([]), RecDecider())
    pipe.process_frame(frame, 0.0)
    assert seen[0] is frame  # Tier 0 khong kich hoat van phai co khung (Tier 2 do anh sang ca canh)


def test_simple_decider_accepts_frame_and_gives_reason():
    dec = SimpleDecider()
    for i in range(50):
        d = dec.update(i / 10, FIRE, frame=np.zeros((4, 4, 3), np.uint8))
    assert d.reason and "lửa" in d.reason


def test_latch_forwards_frame_and_reason():
    got = []

    class Inner:
        def update(self, t, dets, frame=None):
            got.append(frame)
            from firesmoke.decision.base import Decision
            return Decision(Level.DANGER, 1.0, 0.0, 10, reason="ly do cua tier ben trong")

        def reset(self):
            pass

    frame = np.zeros((4, 4, 3), np.uint8)
    d = LatchingDecider(Inner()).update(0.0, FIRE, frame)
    assert got == [frame] and d.reason == "ly do cua tier ben trong"


def test_latch_reason_explains_hold_when_fire_gone():
    dec = _latch()
    _feed(dec, 0, 10, FIRE)
    d = _feed(dec, 10, 40, [])
    assert d.latched and "chốt" in d.reason
