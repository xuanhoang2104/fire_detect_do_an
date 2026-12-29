import importlib.util
from pathlib import Path

import torch

from pv2.tier1.custom_modules import C2SimAM, SimAM


def _transplant_module():
    p = Path(__file__).resolve().parents[1] / "scripts" / "tier1" / "18_transplant.py"
    spec = importlib.util.spec_from_file_location("tp18", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_simam_shape_and_no_params():
    x = torch.randn(2, 8, 5, 7)
    assert SimAM()(x).shape == x.shape
    assert sum(p.numel() for p in SimAM().parameters()) == 0


def test_c2simam_keeps_channels():
    m = C2SimAM(16, 16)
    assert m(torch.randn(1, 16, 6, 6)).shape == (1, 16, 6, 6)


def test_transplant_key_mapping():
    tp = _transplant_module()
    assert tp.map_key("model.4.cv1.conv.weight") == "model.4.cv1.conv.weight"      # backbone giu nguyen
    assert tp.map_key("model.17.conv.weight") == "model.20.conv.weight"            # neck lech 3 (nhanh P2)
    assert tp.map_key("model.22.m.0.cv1.conv.weight") == "model.25.m.0.cv1.conv.weight"
    assert tp.map_key("model.23.cv3.2.0.0.conv.weight") == "model.26.cv3.2.0.0.conv.weight"  # P5 van tang 2
    assert tp.map_key("model.23.one2one_cv2.0.0.conv.weight") == "model.26.one2one_cv2.0.0.conv.weight"


def test_robust_dataset_waits_only_when_folder_missing(tmp_path=None):
    import pickle
    import tempfile
    import pv2.tier1.robust_data as rd
    ds = rd.RobustYOLODataset.__new__(rd.RobustYOLODataset)
    assert pickle.loads(pickle.dumps(rd.RobustYOLODataset)) is rd.RobustYOLODataset  # worker spawn unpickle duoc
    calls = []
    def fail(self, i, rect_mode=True):
        calls.append(i)
        raise FileNotFoundError("x")
    orig, rd.YOLODataset.load_image = rd.YOLODataset.load_image, fail
    old_sleep, rd.time.sleep = rd.time.sleep, lambda s: None
    try:
        d = tempfile.mkdtemp()
        ds.im_files = [d + "/khong_co.jpg"]          # thu muc con ton tai -> loi ngay, khong cho
        try:
            ds.load_image(0)
            assert False
        except FileNotFoundError:
            assert len(calls) == 1
        calls.clear()
        rd.MAX_WAIT_S, rd.POLL_S = 180, 60           # thu muc mat (o Drive mat) -> cho 3 lan roi moi bao loi
        ds.im_files = ["Z:/o_khong_ton_tai/a.jpg"]
        try:
            ds.load_image(0)
            assert False
        except FileNotFoundError:
            assert len(calls) == 4
    finally:
        rd.YOLODataset.load_image, rd.time.sleep = orig, old_sleep
        rd.MAX_WAIT_S, rd.POLL_S = 6 * 3600, 60


def test_nir_aug_gray_shape_and_range():
    import importlib.util
    import random
    from pathlib import Path
    import numpy as np
    p = Path(__file__).resolve().parents[1] / "scripts" / "data" / "make_nir_aug.py"
    spec = importlib.util.spec_from_file_location("make_nir_aug", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    img = np.zeros((64, 80, 3), np.uint8)
    img[..., 2] = 200  # do -> sang trong NIR
    img[:, :40, 0] = 200  # xanh duong -> toi
    out = m.to_nir(img, random.Random(0))
    assert out.shape == img.shape and out.dtype == np.uint8
    assert (out[..., 0] == out[..., 1]).all() and (out[..., 1] == out[..., 2]).all()  # 3 kenh giong nhau (xam)
    assert out[:, 40:].mean() > 30
