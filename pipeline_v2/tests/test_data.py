import numpy as np

from pv2.data.ingest_videos import assign_splits, check_no_video_leak
from pv2.data.ir_utils import is_ir_frame
from pv2.data.manifest import FrameRecord, yolo_policy
from pv2.data.phash import group_near_duplicates, hamming, phash


def _rec(vid, label, t=0.0):
    return FrameRecord(f"{vid}_{t}.jpg", "s", vid, label, "c", t, 0, "0" * 16)


def test_ir_flag_gray_vs_color():
    rng = np.random.default_rng(0)
    gray = rng.integers(0, 255, (90, 160), dtype=np.uint8)
    assert is_ir_frame(np.stack([gray] * 3, axis=2))
    color = rng.integers(0, 255, (90, 160, 3), dtype=np.uint8)
    assert not is_ir_frame(color)


def test_phash_identical_and_different():
    rng = np.random.default_rng(1)
    a = rng.integers(0, 255, (120, 160, 3), dtype=np.uint8)
    b = rng.integers(0, 255, (120, 160, 3), dtype=np.uint8)
    assert hamming(phash(a), phash(a.copy())) == 0
    assert hamming(phash(a), phash(b)) > 10


def test_group_near_duplicates_banding_finds_close_pairs():
    base = 0x0123456789ABCDEF
    near = base ^ 0b10101                     # lech 3 bit
    far = ~base & ((1 << 64) - 1)             # lech 64 bit
    g = group_near_duplicates([base, near, far], max_dist=6)
    assert g[0] == g[1] and g[0] != g[2]


def test_split_by_video_no_leak_and_holdout():
    recs = [_rec(f"pos{i}", "pos", t) for i in range(5) for t in range(3)]
    recs += [_rec(f"neg{i}", "neg_clean", t) for i in range(5) for t in range(3)]
    recs += [_rec("eval_video", "pos", t) for t in range(3)]
    assign_splits(recs, {"train": 0.6, "valid": 0.4}, seed=0, holdout_patterns=["eval_*"])
    check_no_video_leak(recs)
    assert {r.split for r in recs if r.video_id == "eval_video"} == {"eval_holdout"}
    for label in ("pos", "neg_clean"):
        splits = {r.split for r in recs if r.video_label == label and r.video_id != "eval_video"}
        assert splits == {"train", "valid"}  # phan tang: moi nhan deu co o ca 2 tap


def test_label_policy_matches_docs02():
    assert yolo_policy("neg_smoke_like") == "exclude"
    assert yolo_policy("neg_clean") == "background"
    assert yolo_policy("pos") == "pseudo"
