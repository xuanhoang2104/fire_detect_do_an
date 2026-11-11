"""Test S2 - tach vet (temporal/tracker.py). Khong can YOLO: box gia."""

from __future__ import annotations

import pytest

from firesmoke.detection.yolo_detector import Detection
from firesmoke.temporal.tracker import TrackAssociator

HW = (360, 640)  # (cao, rong) khung hinh


def fire(x1, y1, x2, y2, conf=0.8):
    return Detection("fire", conf, (float(x1), float(y1), float(x2), float(y2)))


def smoke(x1, y1, x2, y2, conf=0.6):
    return Detection("smoke", conf, (float(x1), float(y1), float(x2), float(y2)))


def run(assoc, frames, fps=15.0, t0=0.0):
    """frames: danh sach (danh sach box) cho tung khung lien tiep."""
    out = None
    for i, dets in enumerate(frames):
        out = assoc.update(t0 + i / fps, dets, HW)
    return out


def test_two_separate_boxes_make_two_confirmed_tracks():
    a = TrackAssociator()
    tracks = run(a, [[fire(10, 10, 40, 40), fire(300, 200, 330, 240)]] * 5)
    assert len(tracks) == 2
    assert all(t.confirmed for t in tracks)
    assert {t.id for t in tracks} == {0, 1}


def test_short_gap_keeps_same_track_and_records_misses():
    a = TrackAssociator(drop_sec=3.0)
    box = fire(100, 100, 150, 150)
    run(a, [[box]] * 5)
    run(a, [[]] * 30, t0=5 / 15)                      # mat 2 giay
    tracks = run(a, [[box]] * 3, t0=35 / 15)
    assert len(tracks) == 1 and tracks[0].id == 0
    misses = [s for s in tracks[0].samples if not s.detected]
    assert len(misses) == 30 and all(s.area_ratio == 0 for s in misses)


def test_long_gap_drops_track_and_starts_new_one():
    a = TrackAssociator(drop_sec=3.0)
    box = fire(100, 100, 150, 150)
    run(a, [[box]] * 5)
    run(a, [[]] * 60, t0=5 / 15)                      # mat 4 giay -> dong vet
    tracks = run(a, [[box]] * 3, t0=65 / 15)
    assert [t.id for t in tracks] == [1]


def test_single_flash_is_never_confirmed():
    a = TrackAssociator()
    tracks = run(a, [[fire(10, 10, 30, 30)]] + [[]] * 10)
    assert len(tracks) == 1 and not tracks[0].confirmed
    assert run(a, [[]] * 50, t0=11 / 15) == []        # sau 3 s bi dong, khong de lai gi


def test_two_hits_in_one_second_not_enough():
    a = TrackAssociator(confirm_n=3, confirm_sec=1.0)
    b = fire(10, 10, 30, 30)
    tracks = run(a, [[b], [], [], [], [], [], [], [], [], [], [b]])  # 2 box cach nhau ~0.67 s
    assert not tracks[0].confirmed


def test_fire_and_smoke_at_same_place_are_separate_tracks():
    a = TrackAssociator()
    tracks = run(a, [[fire(100, 100, 150, 150), smoke(100, 100, 150, 150)]] * 4)
    assert sorted(t.cls for t in tracks) == ["fire", "smoke"]


def test_moving_box_keeps_identity_and_is_smoothed():
    a = TrackAssociator(smooth=0.6)
    frames = [[fire(100 + 4 * i, 100, 150 + 4 * i, 150)] for i in range(10)]
    tracks = run(a, frames)
    assert len(tracks) == 1
    # vi tri lam muot: tre hon box moi nhat mot chut nhung khong qua xa
    assert 130 < tracks[0].box[0] < 136


def test_center_match_when_box_size_jumps():
    """YOLO doi tu khoanh ca dam chay sang chi khoanh loi -> IoU nho nhung tam trung: van cung vet."""
    a = TrackAssociator(iou_match=0.1)
    run(a, [[fire(100, 100, 300, 300)]] * 3)
    tracks = run(a, [[fire(190, 190, 210, 210)]], t0=3 / 15)
    assert len(tracks) == 1


def test_samples_trimmed_to_keep_sec():
    a = TrackAssociator(keep_sec=10.0)
    tracks = run(a, [[fire(10, 10, 40, 40)]] * (15 * 30))  # 30 giay
    s = tracks[0].samples
    assert s[-1].t - s[0].t <= 10.0 + 1e-9


def test_area_ratio_and_time_going_back_resets():
    a = TrackAssociator()
    tracks = run(a, [[fire(0, 0, 64, 36)]] * 3)            # 64x36 / 640x360 = 1%
    assert tracks[0].samples[-1].area_ratio == pytest.approx(0.01)
    tracks = a.update(0.0, [fire(0, 0, 64, 36)], HW)        # thoi gian chay lui = video moi
    assert len(tracks) == 1 and tracks[0].id == 0 and len(tracks[0].samples) == 1


def test_samples_between():
    a = TrackAssociator()
    tracks = run(a, [[fire(10, 10, 40, 40)]] * 60)          # 4 giay o 15 fps
    win = tracks[0].samples_between(2.0, 4.0)
    assert all(2.0 < s.t <= 4.0 for s in win) and len(win) == 29
