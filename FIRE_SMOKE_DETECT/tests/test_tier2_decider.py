"""Test S5 - Tier2Decider (ghep tach vet + dac trung + logic mo) va AssocDecider (moc so sanh AAIML)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from firesmoke.config import load_config
from firesmoke.decision.assoc import AssocDecider
from firesmoke.decision.base import Level, make_decider
from firesmoke.decision.latch import LatchingDecider
from firesmoke.decision.tier2 import Tier2Decider
from firesmoke.detection.yolo_detector import Detection
from firesmoke.fuzzy.inference import InferenceResult

H, W, FPS = 120, 160, 15.0


def box_pct(cx, cy, pct):
    a = pct / 100 * H * W
    w = math.sqrt(a * 4 / 3)
    h = a / w
    return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def frame_with_core(box, level=60, flicker_phase=None):
    """Khung xam (hong ngoai), loi sang 255 chiem ~50% box (nen IR do that: 0,62-0,88);
    flicker_phase -> loi sang nhay qua lai."""
    fr = np.full((H, W, 3), level, np.uint8)
    x1, y1, x2, y2 = (int(v) for v in box)
    cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
    rw, rh = max(1, round((x2 - x1) * 0.38)), max(1, round((y2 - y1) * 0.38))
    dx = 0 if flicker_phase is None else (rw if flicker_phase % 2 else -rw)
    fr[cy - rh:cy + rh, cx - rw + dx:cx + rw + dx] = 255
    return fr


def tier2():
    cfg = load_config("app")["decision"]["tier2"]
    return Tier2Decider(cfg, load_config(cfg["fuzzy_config"]))


def run(dec, seconds, make, t0=0.0):
    """make(i, t) -> (dets, frame). Tra ve list (t, Decision|None)."""
    out = []
    for i in range(int(seconds * FPS)):
        t = t0 + i / FPS
        dets, fr = make(i, t)
        out.append((t, dec.update(t, dets, fr)))
    return out


def levels(out):
    return [d.level for _, d in out if d is not None]


# ---------------- Tier2Decider ----------------

def test_no_detection_gives_safe_with_reason():
    out = run(tier2(), 2, lambda i, t: ([], np.full((H, W, 3), 60, np.uint8)))
    d = out[-1][1]
    assert d.level is Level.SAFE and d.reason


def test_frame_is_required():
    with pytest.raises(ValueError, match="frame"):
        tier2().update(0.0, [], None)


def test_candle_like_track_never_danger():
    b = box_pct(80, 60, 0.4)                 # nho, dung yen, loi sang khong doi (nen)
    out = run(tier2(), 30, lambda i, t: ([Detection("smoke", 0.6, b)], frame_with_core(b)))
    lv = levels(out)
    assert Level.DANGER not in lv and lv[-1] is Level.SAFE
    assert "R1" in out[-1][1].reason


def test_growing_flickering_fire_reaches_danger_with_reason():
    def make(i, t):
        pct = 1.0 + 7.0 * min(1.0, t / 20)   # 1% -> 8% trong 20 s
        b = box_pct(80, 60, pct)
        return [Detection("fire", 0.8, b)], frame_with_core(b, flicker_phase=i)

    out = run(tier2(), 30, make)
    dangers = [(t, d) for t, d in out if d is not None and d.level is Level.DANGER]
    assert dangers, "dam chay dang lan phai len Nguy hiem"
    assert "Nguy hiểm" in dangers[0][1].reason and "vệt #" in dangers[0][1].reason


class FakeEngine:
    """Logic mo gia: Nguy hiem trong [start, end), con lai An toan."""

    def __init__(self, start, end):
        self.start, self.end = start, end
        self.t = 0.0

    def infer_detail(self, inputs, variant=None, rule_set=None):
        lab = "danger" if self.start <= self.t < self.end else "safe"
        return InferenceResult(85.0 if lab == "danger" else 10.0, lab, [], {}, False)


def _with_fake(start, end):
    dec = tier2()
    fake = FakeEngine(start, end)
    dec.engine = fake
    b = box_pct(80, 60, 2.0)

    def make(i, t):
        fake.t = t
        return [Detection("fire", 0.8, b)], frame_with_core(b)

    return run(dec, 20, make)


def test_short_danger_burst_is_not_reported():
    out = _with_fake(10.0, 11.5)             # Nguy hiem 1,5 s < 2 s
    assert Level.DANGER not in levels(out)
    assert Level.SUSPICIOUS in levels(out)   # trong luc cho xac nhan = Nghi ngo


def test_sustained_danger_confirmed_after_two_seconds():
    out = _with_fake(10.0, 14.0)
    first = next(t for t, d in out if d is not None and d.level is Level.DANGER)
    assert 12.0 <= first <= 12.6             # 2 s xac nhan (+ chu ky danh gia 0,5 s)


def test_time_going_back_resets():
    dec = tier2()
    b = box_pct(80, 60, 2.0)
    run(dec, 10, lambda i, t: ([Detection("fire", 0.8, b)], frame_with_core(b)))
    d = dec.update(0.0, [], np.full((H, W, 3), 60, np.uint8))
    assert d.level is Level.SAFE and not dec.assoc.tracks[1:]


def test_make_decider_builds_tier2_and_assoc_wrapped_in_latch():
    cfg = dict(load_config("app")["decision"])
    for backend, cls in (("tier2", Tier2Decider), ("assoc", AssocDecider)):
        dec = make_decider({**cfg, "backend": backend})
        assert isinstance(dec, LatchingDecider) and isinstance(dec.inner, cls)


# ---------------- AssocDecider (moc so sanh AAIML) ----------------

def assoc():
    return AssocDecider(start_conf=0.4, extend_conf=0.25, confirm_n=3, confirm_sec=1.0, hold_sec=3.0)


def test_assoc_confident_fire_alarms_and_holds_then_releases():
    a = assoc()
    b = box_pct(80, 60, 2.0)
    frame = np.full((H, W, 3), 60, np.uint8)
    out = run(a, 2, lambda i, t: ([Detection("fire", 0.8, b)], frame))
    assert out[-1][1].level is Level.DANGER
    out = run(a, 2.5, lambda i, t: ([], frame), t0=2.0)          # mat box 2,5 s < hold 3 s
    assert out[-1][1].level is Level.DANGER
    out = run(a, 2, lambda i, t: ([], frame), t0=4.5)
    assert out[-1][1].level is Level.SAFE


def test_assoc_low_confidence_or_smoke_never_alarms():
    a = assoc()
    b = box_pct(80, 60, 2.0)
    frame = np.full((H, W, 3), 60, np.uint8)
    out = run(a, 5, lambda i, t: ([Detection("fire", 0.3, b), Detection("smoke", 0.9, box_pct(30, 30, 2))], frame))
    assert set(levels(out)) == {Level.SAFE}


def test_assoc_alarms_on_steady_candle_unlike_tier2():
    """Diem khac biet chinh: nen dung yen, YOLO bat on dinh -> assoc bao Nguy hiem; Tier 2 thi khong."""
    b = box_pct(80, 60, 0.4)
    make = lambda i, t: ([Detection("fire", 0.7, b)], frame_with_core(b))  # noqa: E731
    assert Level.DANGER in levels(run(assoc(), 10, make))
    assert Level.DANGER not in levels(run(tier2(), 30, make))


# ---------------- S7: xac nhan Nguy hiem theo khung (vet bi dut) ----------------

def test_frame_scope_confirms_danger_across_track_switches():
    """2 vet thay nhau bi danh gia Nguy hiem (YOLO chap chon lam vet dut): 'track' khong bao gio du 2 s,
    'frame' thi du vi luc nao cung co 1 vet Nguy hiem."""
    from firesmoke.decision.tier2 import Tier2Judge
    from firesmoke.temporal.features import TrackFeatures

    class AlwaysDanger:
        def infer_detail(self, inputs, variant=None, rule_set=None):
            return InferenceResult(85.0, "danger", [], {}, False)

    f = TrackFeatures(5.0, 0.3, 0.0, 2.0, "mau", 10, 0.5)
    out = {}
    for scope in ("track", "frame"):
        j = Tier2Judge(AlwaysDanger(), danger_confirm=2.0, scope=scope)
        levels_seen = []
        for k in range(12):                      # 6 s, moi 0,5 s; vet doi moi 1,5 s
            t = k * 0.5
            tid = (k // 3) % 2
            j.judge(t, [(tid, "fire", f)])
            levels_seen.append(j.worst().level)
        out[scope] = levels_seen
    assert Level.DANGER not in out["track"]
    assert Level.DANGER in out["frame"]
