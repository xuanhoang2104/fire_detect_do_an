import numpy as np

from pv2.common.boxes import Det
from pv2.tier1.eval_by_group import evaluate, recall_by_size
from pv2.tier2.onfire_metrics import VideoGT, onfire_metrics
from pv2.tier1.pseudo_ir import to_pseudo_ir
from pv2.tier1.train_detector import load_experiment, train_args


def test_onfire_hand_example():
    gts = {"a": VideoGT("a", 10.0), "b": VideoGT("b", 10.0), "c": VideoGT("c", 10.0),
           "n1": VideoGT("n1", None, "incense"), "n2": VideoGT("n2", None, "led")}
    alarms = {"a": 12.0,      # TP, tre 2s
              "b": 3.0,       # bao qua som (< 10-5) -> FP
              "c": None,      # FN
              "n1": 7.0,      # FP tren video nhang
              "n2": None}
    m = onfire_metrics(alarms, gts)
    assert (m["TP"], m["FP"], m["FN"], m["TN"]) == (1, 2, 1, 1)
    assert abs(m["precision"] - 1 / 3) < 1e-9 and abs(m["recall"] - 0.5) < 1e-9
    assert m["mean_delay_s"] == 2.0
    assert m["fpr_by_category"] == {"incense": 1.0, "led": 0.0}


def test_ap_perfect_and_miss():
    g = {"x": [Det(0, 0.1, 0.1, 0.3, 0.3)], "y": [Det(1, 0.5, 0.5, 0.9, 0.9)]}
    p = {"x": [Det(0, 0.1, 0.1, 0.3, 0.3, 0.9)], "y": [Det(1, 0.5, 0.5, 0.9, 0.9, 0.8)]}
    r = evaluate(p, g)
    assert r[0]["ap50"] == 1.0 and r[1]["ap50"] == 1.0 and r[0]["recall"] == 1.0
    r2 = evaluate({"x": [], "y": []}, g)
    assert r2[0]["ap50"] == 0.0 and r2[0]["recall"] == 0.0


def test_recall_by_size_buckets():
    g = {"x": [Det(0, 0.1, 0.1, 0.15, 0.15), Det(0, 0.2, 0.2, 0.8, 0.8)]}
    p = {"x": [Det(0, 0.2, 0.2, 0.8, 0.8, 0.9)]}
    r = recall_by_size(p, g)
    assert r == {"small": 0.0, "large": 1.0}


def test_pseudo_ir_is_gray_and_same_size():
    img = np.random.default_rng(0).integers(0, 255, (60, 80, 3), dtype=np.uint8)
    out = to_pseudo_ir(img, np.random.default_rng(1))
    assert out.shape == img.shape
    assert np.array_equal(out[..., 0], out[..., 1]) and np.array_equal(out[..., 1], out[..., 2])


def test_experiment_inheritance_and_name():
    exp = load_experiment("configs/experiments/C2a_yolov8s.yaml")
    assert exp["name"] == "C2a_yolov8s"           # khong ke thua ten C1
    assert exp["imgsz"] == 960 and exp["model"] == "yolov8s.pt" and exp["flipud"] == 0.0
    args = train_args(exp)
    assert "hypothesis" not in args and args["project"].endswith("runs")
