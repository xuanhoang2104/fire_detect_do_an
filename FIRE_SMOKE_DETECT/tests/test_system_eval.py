"""Test S6 - chi so danh gia (evaluation/metrics.py) va tong hop ket qua theo video (evaluation/system_eval.py)."""

from __future__ import annotations

import pytest

from firesmoke.decision.base import Level
from firesmoke.evaluation.metrics import (
    compute_binary_metrics,
    compute_cascade_efficiency,
    compute_cohens_kappa,
    compute_fpr_by_category,
)
from firesmoke.evaluation.system_eval import LevelTimeline, summarize, video_row

# ---------------- metrics.py ----------------


def test_binary_metrics_and_zero_division():
    m = compute_binary_metrics([1, 1, 1, 0, 0, 0, 0], [1, 1, 0, 1, 0, 0, 0])
    assert (m.tp, m.fn, m.fp, m.tn) == (2, 1, 1, 3)
    assert m.recall == pytest.approx(2 / 3) and m.false_positive_rate == pytest.approx(1 / 4)
    assert m.precision == pytest.approx(2 / 3) and m.f1 == pytest.approx(2 / 3)
    empty = compute_binary_metrics([], [])
    assert empty.recall == 0.0 and empty.false_positive_rate == 0.0 and empty.f1 == 0.0


def test_fpr_by_category_only_negatives():
    fpr = compute_fpr_by_category([0, 0, 0, 1, 0], [1, 0, 1, 1, 0], ["nen", "nen", "led", "lua", "led"])
    assert fpr == {"nen": 0.5, "led": 0.5}


def test_cohens_kappa():
    assert compute_cohens_kappa(["safe", "danger"] * 5, ["safe", "danger"] * 5) == pytest.approx(1.0)
    assert compute_cohens_kappa(["a", "a", "b", "b"], ["a", "b", "a", "b"]) == pytest.approx(0.0)
    assert compute_cohens_kappa(["a", "a"], ["a", "a"]) == 1.0           # 1 nhan duy nhat -> dong thuan


def test_cascade_efficiency():
    e = compute_cascade_efficiency({"total_frames": 100, "tier0_triggers": 30, "tier1_runs": 30})
    assert e == {"wakeup_rate": 0.3, "yolo_run_rate": 0.3, "compute_saved_pct": 70.0}


# ---------------- system_eval.py ----------------

def test_level_timeline_times_and_firsts():
    tl = LevelTimeline()
    for i in range(100):                                    # 10 s o 10 fps
        t = i / 10
        lv = Level.SAFE if t < 3 else Level.SUSPICIOUS if t < 6 else Level.DANGER
        tl.update(t, lv)
    tl.finish(10.0)
    assert tl.first(Level.SUSPICIOUS) == pytest.approx(3.0) and tl.first(Level.DANGER) == pytest.approx(6.0)
    assert tl.max_level is Level.DANGER
    assert tl.fraction(Level.DANGER) == pytest.approx(0.4, abs=0.02)
    assert tl.fraction(Level.SAFE) == pytest.approx(0.3, abs=0.02)


def test_level_timeline_none_counts_as_previous_level():
    tl = LevelTimeline()
    tl.update(0.0, None)                                    # chua du thong tin -> giu muc truoc (An toan)
    tl.update(1.0, Level.SUSPICIOUS)
    tl.update(2.0, None)
    tl.finish(3.0)
    assert tl.fraction(Level.SUSPICIOUS) == pytest.approx(2 / 3)


def _rows():
    meta_fire = {"video": "lua.mp4", "category": "lua_ngay", "expected": "danger"}
    meta_nen = {"video": "nen.mp4", "category": "nen_mau", "expected": "safe"}
    meta_nen2 = {"video": "nen2.mp4", "category": "nen_mau", "expected": "safe"}
    rows = []
    for dec, fire_lv, nen_lv in (("simple", Level.DANGER, Level.DANGER), ("tier2", Level.DANGER, Level.SUSPICIOUS)):
        for meta, lv in ((meta_fire, fire_lv), (meta_nen, nen_lv), (meta_nen2, Level.SAFE)):
            tl = LevelTimeline()
            tl.update(0.0, Level.SAFE)
            tl.update(5.0, lv)
            tl.finish(10.0)
            rows.append(video_row(meta, dec, tl))
    return rows


def test_video_row_fields():
    r = _rows()[0]
    assert r["decider"] == "simple" and r["max_level"] == "danger" and r["first_alert_s"] == 5.0
    assert r["alarm_susp"] == 1 and r["alarm_danger"] == 1 and r["pct_danger"] == pytest.approx(50.0)


def test_summarize_reports_both_conventions_and_fpr_by_type():
    md = summarize(_rows())
    assert "Nghi ngờ tính là báo" in md and "chỉ Nguy hiểm tính là báo" in md
    assert "| simple | 1/1 |" in md                         # recall lua
    assert "nen_mau" in md
    # nen_mau: simple bao 1/2 video (Nguy hiem); tier2 bao 1/2 neu tinh Nghi ngo, 0/2 neu chi Nguy hiem
    assert "| nen_mau | 2 | 1/2 | 1/2 | 1/2 | 0/2 |" in md
