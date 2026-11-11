"""Test S3 - 4 dac trung Tier 2 (temporal/features.py). Khung hinh + box gia, biet truoc dap an."""

from __future__ import annotations

import math

import numpy as np
import pytest

from firesmoke.detection.yolo_detector import Detection
from firesmoke.temporal.features import FeatureExtractor, SceneState, shape_change
from firesmoke.temporal.tracker import TrackAssociator

H, W, FPS = 120, 160, 15.0          # khung 120x160 -> 1% = 192 diem anh


def box_with_area(cx, cy, area_pct, aspect=4 / 3):
    a = area_pct / 100 * H * W
    w = math.sqrt(a * aspect)
    h = a / w
    return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def gray(value):
    return np.full((H, W, 3), value, np.uint8)


class Rig:
    """Ghep Scene + Tracker + Extractor nhu Tier 2 se dung."""

    def __init__(self, **fx):
        self.scene = SceneState(bright_threshold=220, mode_vote_sec=2.0, jump_threshold=25.0, transition_sec=1.0)
        self.assoc = TrackAssociator()
        self.fx = FeatureExtractor(**fx)

    def step(self, t, frame, dets):
        self.scene.update(t, frame, dets)
        tracks = self.assoc.update(t, dets, frame.shape[:2])
        self.fx.observe(t, tracks, self.scene)
        return tracks


# ---------------- doi hinh dang ----------------

def test_shape_change_basic_cases():
    a = np.zeros((10, 10), bool)
    a[2:5, 2:5] = True
    b = np.zeros((10, 10), bool)
    b[6:9, 6:9] = True
    box = (0, 0, 10, 10)
    assert shape_change(a, a, box, pad=0) == 0.0
    assert shape_change(a, b, box, pad=0) == 1.0
    assert math.isnan(shape_change(np.zeros((10, 10), bool), np.zeros((10, 10), bool), box, pad=0))
    assert math.isnan(shape_change(a, None, box, pad=0))


# ---------------- che do camera / chuyen canh ----------------

def test_scene_mode_and_transition():
    s = SceneState(mode_vote_sec=2.0, transition_sec=1.0, jump_threshold=25.0)
    color = np.zeros((H, W, 3), np.uint8)
    color[..., 2] = 200                                 # do -> khong phai hong ngoai
    for i in range(45):                                 # 3 s anh mau
        s.update(i / FPS, color, [])
    assert s.mode == "mau" and not s.in_transition(44 / FPS)
    for i in range(45, 90):                             # chuyen sang anh xam (hong ngoai)
        s.update(i / FPS, gray(80), [])
    assert s.mode == "ir"
    assert s.in_transition(45 / FPS)                    # buoc nhay do sang / doi che do
    assert not s.in_transition(89 / FPS)


# ---------------- 4 dac trung ----------------

def test_none_until_track_confirmed_and_window_full():
    r = Rig()
    det = [Detection("fire", 0.8, box_with_area(80, 60, 1.0))]
    for i in range(45):                                 # 3 s < cua so 4 s
        tracks = r.step(i / FPS, gray(60), det)
    assert r.fx.compute(tracks[0], r.scene, 44 / FPS) is None
    for i in range(45, 70):
        tracks = r.step(i / FPS, gray(60), det)
    f = r.fx.compute(tracks[0], r.scene, 69 / FPS)
    assert f is not None and f.kich_thuoc == pytest.approx(1.0, rel=0.05)


def test_growth_is_remembered_after_fire_shrinks():
    r = Rig()
    t, tracks = 0.0, []
    for area, secs in ((1.0, 5), (4.0, 5), (1.0, 5)):   # 1% -> 4% -> 1%
        for _ in range(int(secs * FPS)):
            tracks = r.step(t, gray(60), [Detection("fire", 0.8, box_with_area(80, 60, area))])
            if t >= 9.9 and area == 4.0:
                peak = r.fx.compute(tracks[0], r.scene, t)
            t += 1 / FPS
    assert peak.lon_len == pytest.approx(2.0, abs=0.15)          # log2(4%/1%)
    end = r.fx.compute(tracks[0], r.scene, t - 1 / FPS)
    assert end.lon_len == pytest.approx(2.0, abs=0.15)           # "da tung to len" - khong giam
    assert end.kich_thuoc == pytest.approx(1.0, rel=0.1)


def test_stable_vs_flickering_bright_shape():
    def run(flicker):
        r = Rig()
        b = box_with_area(80, 60, 4.0)
        tracks = []
        for i in range(75):
            fr = gray(40)
            if flicker and i % 2:
                fr[40:60, 60:80] = 255                  # vung sang nhay qua lai 2 cho trong box
            else:
                fr[60:80, 80:100] = 255
            tracks = r.step(i / FPS, fr, [Detection("fire", 0.8, b)])
        return r.fx.compute(tracks[0], r.scene, 74 / FPS).doi_hinh_dang

    assert run(False) == pytest.approx(0.0, abs=1e-6)
    assert run(True) > 0.9


def test_scene_brightness_oscillation():
    def run(amp):
        r = Rig()
        tracks = []
        for i in range(75):
            t = i / FPS
            y = 100 * (1 + amp * math.sin(2 * math.pi * 2.0 * t))
            tracks = r.step(t, gray(int(round(y))), [Detection("fire", 0.8, box_with_area(80, 60, 2.0))])
        return r.fx.compute(tracks[0], r.scene, 74 / FPS).dao_dong_canh

    assert run(0.05) == pytest.approx(3.54, abs=0.4)    # std cua sin = 5% / sqrt(2)
    assert run(0.0) == pytest.approx(0.0, abs=0.05)


def test_transition_frames_ignored_for_scene_brightness():
    r = Rig()
    tracks = []
    for i in range(75):
        level = 60 if i < 60 else 160                   # nhay 100 (camera doi che do) o giay 4
        tracks = r.step(i / FPS, gray(level), [Detection("fire", 0.8, box_with_area(80, 60, 2.0))])
    f = r.fx.compute(tracks[0], r.scene, 74 / FPS)
    assert f.dao_dong_canh < 1.0                        # buoc nhay khong bi tinh la "dao dong"


def test_scene_growth_survives_track_fragmentation_fire_only():
    """Dam chay bi YOLO tach thanh 2 box moi (vet moi, tu chung khong 'lon len') -> tong dien tich ca
    khung van cho thay to gap 4. Vet khoi khong nhan tang truong cua ca khung."""
    r = Rig(scene_growth_sec=20.0)
    smoke = Detection("smoke", 0.6, box_with_area(20, 20, 1.0))
    t, tracks = 0.0, []
    while t < 33.0:
        if t < 12.0:
            fires = [Detection("fire", 0.8, box_with_area(80, 60, 1.0))]
        else:
            fires = [Detection("fire", 0.8, box_with_area(40, 90, 2.0)),
                     Detection("fire", 0.8, box_with_area(125, 90, 2.0))]
        tracks = r.step(t, gray(60), fires + [smoke])
        t += 1 / FPS
    last = t - 1 / FPS
    feats = {tr.id: (tr.cls, r.fx.compute(tr, r.scene, last)) for tr in tracks}
    fire_growth = [f.lon_len for cls, f in feats.values() if cls == "fire" and f]
    smoke_growth = [f.lon_len for cls, f in feats.values() if cls == "smoke" and f]
    assert fire_growth and min(fire_growth) == pytest.approx(2.0, abs=0.15)
    assert smoke_growth == [pytest.approx(0.0, abs=0.05)]


def test_mode_reported_in_features():
    r = Rig()
    tracks = []
    for i in range(70):
        tracks = r.step(i / FPS, gray(60), [Detection("fire", 0.8, box_with_area(80, 60, 1.0))])
    assert r.fx.compute(tracks[0], r.scene, 69 / FPS).mode == "ir"


def test_bright_core_ratio():
    from firesmoke.temporal.features import bright_core
    m = np.zeros((10, 10), bool)
    m[0:5, 0:10] = True
    assert bright_core(m, (0, 0, 10, 10)) == pytest.approx(0.5)
    assert math.isnan(bright_core(m, (20, 20, 30, 30)))       # box ngoai khung
