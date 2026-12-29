from pv2.tier1.autolabel.fuse import apply_video_label, fill_gaps, temporal_support, weighted_boxes_fusion
from pv2.tier1.autolabel.select_active import disagreement
from pv2.common.boxes import Det, det_to_yolo, yolo_to_det


def test_yolo_roundtrip():
    d = yolo_to_det(1, 0.5, 0.4, 0.2, 0.1)
    c, cx, cy, w, h = det_to_yolo(d)
    assert c == 1 and abs(cx - 0.5) < 1e-9 and abs(cy - 0.4) < 1e-9 and abs(w - 0.2) < 1e-9 and abs(h - 0.1) < 1e-9


def test_wbf_merges_agreeing_teachers():
    a = [Det(0, 0.10, 0.10, 0.30, 0.30, 0.9, "yolo")]
    b = [Det(0, 0.12, 0.11, 0.31, 0.32, 0.7, "gdino")]
    fused = weighted_boxes_fusion([a, b], iou_thr=0.5)
    assert len(fused) == 1
    assert abs(fused[0].score - 0.8) < 1e-6           # ca 2 teacher dong y -> khong bi phat
    assert 0.10 < fused[0].x1 < 0.12                  # toa do trung binh co trong so


def test_wbf_penalises_single_teacher_box():
    a = [Det(1, 0.5, 0.5, 0.7, 0.7, 0.8, "yolo")]
    fused = weighted_boxes_fusion([a, []])
    assert abs(fused[0].score - 0.4) < 1e-6           # chi 1/2 teacher -> diem chia doi


def test_wbf_keeps_classes_separate():
    a = [Det(0, 0.1, 0.1, 0.3, 0.3, 0.9, "yolo"), Det(1, 0.1, 0.1, 0.3, 0.3, 0.9, "yolo")]
    assert len(weighted_boxes_fusion([a])) == 2


def test_video_label_constraints():
    frames = [[Det(0, 0.1, 0.1, 0.3, 0.3, 0.9, "wbf")]] * 3
    assert apply_video_label(frames, "neg_clean") == [[], [], []]
    assert apply_video_label(frames, "neg_smoke_like") is None
    assert all(len(f) == 1 for f in apply_video_label(frames, "pos"))


def test_temporal_support_drops_isolated_box():
    stable = Det(0, 0.1, 0.1, 0.3, 0.3, 0.9, "wbf")
    blip = Det(1, 0.6, 0.6, 0.7, 0.7, 0.9, "wbf")
    frames = [[stable], [stable, blip], [stable]]
    out = temporal_support(frames, window=1, min_support=2)
    assert [len(f) for f in out] == [1, 1, 1] and out[1][0].cls == 0


def test_fill_gaps_only_adds_missing():
    fused = [Det(0, 0.1, 0.1, 0.3, 0.3, 0.9, "wbf")]
    prop = [Det(0, 0.11, 0.1, 0.3, 0.3, 0.5, "sam2"), Det(0, 0.6, 0.6, 0.8, 0.8, 0.5, "sam2")]
    out = fill_gaps(fused, prop)
    assert len(out) == 2 and out[1].x1 == 0.6


def test_disagreement():
    a = [Det(0, 0.1, 0.1, 0.3, 0.3, 0.9, "a")]
    assert disagreement([a, list(a)]) == 0.0
    assert disagreement([a, []]) == 1.0
