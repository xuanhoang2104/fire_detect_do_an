import numpy as np
import pandas as pd
import torch

from pv2.config import load_config
from pv2.tier0.mog2_gate import band_energy_ratio
from pv2.tier2.baseline_tpt_avt import first_alarm
from pv2.tier2.features import VideoLog, window_features
from pv2.tier2.fuzzy import MamdaniSystem, membership
from pv2.tier2.mil_temporal import MilModel, mil_ranking_loss


def test_flicker_sine_5hz():
    fps = 30.0
    t = np.arange(90) / fps
    energy, freq = band_energy_ratio(100 + 20 * np.sin(2 * np.pi * 5 * t), fps, (1, 15))
    assert abs(freq - 5) < 0.5 and energy > 0.8


def test_flicker_band_capped_at_nyquist():
    fps = 10.0
    t = np.arange(40) / fps
    _, freq = band_energy_ratio(np.sin(2 * np.pi * 4 * t), fps, (1, 15))
    assert abs(freq - 4) < 0.5 and freq <= fps / 2


def test_constant_signal_has_no_flicker():
    assert band_energy_ratio(np.full(40, 7.0), 10, (1, 15)) == (0.0, 0.0)


def _log(n, det, area, luma=None, fps=10.0):
    luma = luma if luma is not None else np.where(det, 120.0, np.nan)
    df = pd.DataFrame({
        "t_sec": np.arange(n) / fps, "awake": 1, "is_ir": 0, "motion": 0.01, "flicker_energy": 0.1,
        "max_conf_fire": np.where(det, 0.8, 0.0), "max_conf_smoke": 0.0,
        "area_fire": np.where(det, area, 0.0), "area_smoke": 0.0, "luma_in_boxes": luma,
    })
    return VideoLog("v", fps, df)


def test_window_features_growth_and_persistence():
    n = 40
    lg = _log(n, np.ones(n, bool), np.linspace(0.01, 0.05, n))
    f = window_features(lg.df, lg.fps)
    assert f["persistence"] == 1.0 and f["spread_rate"] > 0.1 and f["area_cv"] > 0.05


def test_tpt_avt_static_vs_growing():
    n = 60
    static = _log(n, np.ones(n, bool), np.full(n, 0.02))
    growing = _log(n, np.ones(n, bool), np.linspace(0.01, 0.06, n))
    assert first_alarm(static, "tpt") is not None          # TPT: ben vung -> canh bao (ca nhang!)
    assert first_alarm(static, "avt") is None              # AVT: dien tich khong doi -> dap
    assert first_alarm(growing, "tpt+avt") is not None


def test_membership_shapes():
    assert membership(0.5, [0, 0.5, 1]) == 1.0
    assert membership(0.0, [0, 0, 0.2, 0.4]) == 1.0       # canh dung trai
    assert membership(1.0, [0.6, 0.8, 1.0, 1.0]) == 1.0   # canh dung phai
    assert abs(membership(0.3, [0, 0, 0.2, 0.4]) - 0.5) < 1e-9


def test_fuzzy_known_scenarios():
    fz = MamdaniSystem(load_config()["tier2"]["fuzzy"])
    fire = fz.infer({"flicker_energy": 0.8, "spread_rate": 0.3, "persistence": 0.95})
    incense = fz.infer({"flicker_energy": 0.05, "spread_rate": 0.0, "persistence": 0.95})
    nothing = fz.infer({"flicker_energy": 0.0, "spread_rate": 0.0, "persistence": 0.0})
    assert fire.level == "danger" and fire.fired
    assert incense.level == "safe"
    assert nothing.level == "safe"


def test_mil_loss_and_training():
    s_pos, s_neg = torch.tensor([0.1, 0.9, 0.2]), torch.tensor([0.1, 0.2])
    assert mil_ranking_loss(s_pos, s_neg, 0, 0).item() < 0.5
    rng = np.random.default_rng(0)
    bags, labels = [], []
    for i in range(8):
        x = rng.normal(0, 1, (12, 4)).astype(np.float32)
        if i % 2 == 0:
            x[5:9, 0] += 4.0          # "lua" chi o 1 doan giua video duong
        bags.append(x)
        labels.append(int(i % 2 == 0))
    m = MilModel(4, epochs=150, lr=5e-3)
    hist = m.fit(bags, labels)
    assert hist[-1] < hist[0]
    s = m.score(bags[0])
    assert s[5:9].mean() > s[:4].mean()
