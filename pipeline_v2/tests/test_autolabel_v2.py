from pv2.common.boxes import Det
from pv2.tier1.autolabel.calibrate import calibrate, threshold_for_precision
from pv2.tier1.autolabel.fuse import apply_video_label


def _d(cls, score, x=0.1):
    return Det(cls, x, 0.1, x + 0.2, 0.3, score, "t0")


def test_per_class_thresholds():
    frames = [[_d(0, 0.30), _d(1, 0.30)]]
    out = apply_video_label(frames, "unknown", unknown_min_score={0: 0.25, 1: 0.5})
    assert [d.cls for d in out[0]] == [0]


def test_empty_pos_frames_excluded_not_background():
    frames = [[_d(0, 0.9)], [], [_d(0, 0.9)]]
    kept = apply_video_label(frames, "pos", pos_min_score=0.35, min_support=1)
    assert kept[1] == []  # mac dinh cu: anh nen
    ex = apply_video_label(frames, "pos", pos_min_score=0.35, min_support=1, empty_pos="exclude")
    assert ex[1] is None and len(ex[0]) == 1
    assert apply_video_label(frames, "neg_clean", empty_pos="exclude") == [[], [], []]  # am tinh van la nen


def test_threshold_for_precision_picks_lowest_threshold_meeting_target():
    scored = [(0.9, True), (0.8, True), (0.7, False), (0.6, True), (0.5, False), (0.4, False)]
    t, p, keep = threshold_for_precision(scored, 0.75)
    assert t == 0.6 and abs(p - 0.75) < 1e-9 and keep == 1.0
    t, p, keep = threshold_for_precision(scored, 0.99)
    assert t == 0.8 and keep == 2 / 3


def test_calibrate_end_to_end():
    gts = {"a": [Det(0, 0.1, 0.1, 0.3, 0.3)], "b": [Det(1, 0.5, 0.5, 0.9, 0.9)]}
    preds = {"a": [Det(0, 0.1, 0.1, 0.3, 0.3, 0.8), Det(0, 0.6, 0.6, 0.7, 0.7, 0.3)],
             "b": [Det(1, 0.5, 0.5, 0.9, 0.9, 0.4)]}
    cal = calibrate(preds, gts, 0.9)
    assert cal[0]["threshold"] == 0.8 and cal[1]["threshold"] == 0.4
