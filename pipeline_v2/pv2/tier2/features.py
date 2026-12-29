"""Dac trung thoi gian cho Tier 2, tinh tren log tung khung (`cascade/log_video.py`).

Cung 1 bo dac trung cho ca 4 phuong an (luat cung, fuzzy, GBT, MIL) — so sanh cong bang.

| Dac trung        | Dinh nghia                                                         | Nguon y tuong |
|------------------|--------------------------------------------------------------------|---------------|
| persistence      | Ti le khung trong cua so co >= 1 box                               | TPT, de Venancio 2023 |
| area_cv          | He so bien thien (std/mean) dien tich box tren khung co box       | AVT, de Venancio 2023 |
| spread_rate      | Do doc hoi quy dien tich theo thoi gian / dien tich TB (1/giay)   | docs/01 |
| flicker_energy   | Ti le nang luong pho 1–15 Hz cua do sang trong box (cat Nyquist)   | docs/01, Xie et al. 2020 |
| flicker_freq     | Tan so troi trong dai tren                                         | docs/01 |

Luu y Nyquist: EZVIZ chi phat 15 fps (docs/12 §5.3) -> chi do duoc toi 7,5 Hz; dai 1–15 Hz
thuc te bi cat con 1–7,5 Hz. `flicker_energy` on dinh hon `flicker_freq` khi pho phang.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from ..tier0.mog2_gate import band_energy_ratio

WINDOW_FEATURES = ["persistence", "area_cv", "spread_rate", "flicker_energy", "flicker_freq",
                   "mean_conf_fire", "mean_conf_smoke", "mean_motion", "gate_flicker", "ir_fraction"]
FRAME_FEATURES = ["max_conf_fire", "max_conf_smoke", "area_fire", "area_smoke", "motion",
                  "flicker_energy", "is_ir", "has_det"]


@dataclass
class VideoLog:
    video_id: str
    fps: float
    df: pd.DataFrame


def load_log(csv_path: str | Path) -> VideoLog:
    import json
    p = Path(csv_path)
    meta = json.loads(p.with_suffix(".json").read_text(encoding="utf-8"))
    df = pd.read_csv(p)
    return VideoLog(meta["video_id"], float(meta["fps"]), df)


def detected(df: pd.DataFrame, conf: float = 0.25) -> np.ndarray:
    return ((df["max_conf_fire"] >= conf) | (df["max_conf_smoke"] >= conf)).to_numpy()


def window_features(df: pd.DataFrame, fps: float, conf: float = 0.25,
                    band: tuple[float, float] = (1.0, 15.0)) -> dict[str, float]:
    det = detected(df, conf)
    area = (df["area_fire"] + df["area_smoke"]).to_numpy(dtype=np.float64)
    t = np.arange(len(df)) / fps
    out = {k: 0.0 for k in WINDOW_FEATURES}
    out["persistence"] = float(det.mean()) if len(det) else 0.0
    if det.sum() >= 2:
        a = area[det]
        out["area_cv"] = float(a.std() / a.mean()) if a.mean() > 0 else 0.0
    if det.sum() >= 3:
        slope = np.polyfit(t[det], area[det], 1)[0]
        out["spread_rate"] = float(slope / max(area[det].mean(), 1e-6))
    luma = df["luma_in_boxes"].to_numpy(dtype=np.float64)
    if np.isfinite(luma).sum() >= 8:
        s = pd.Series(luma).interpolate(limit_direction="both").to_numpy()
        out["flicker_energy"], out["flicker_freq"] = band_energy_ratio(s, fps, band)
    out["mean_conf_fire"] = float(df["max_conf_fire"].mean())
    out["mean_conf_smoke"] = float(df["max_conf_smoke"].mean())
    out["mean_motion"] = float(df["motion"].mean())
    out["gate_flicker"] = float(df["flicker_energy"].mean())
    out["ir_fraction"] = float(df["is_ir"].mean())
    return out


def sliding_windows(log: VideoLog, window_sec: float = 4.0, step_sec: float = 1.0, conf: float = 0.25
                    ) -> pd.DataFrame:
    """Moi dong = 1 cua so ket thuc tai `t_end` (thoi diem he thong co the ra quyet dinh)."""
    win = max(2, int(round(window_sec * log.fps)))
    step = max(1, int(round(step_sec * log.fps)))
    rows = []
    df = log.df
    for end in range(win, len(df) + 1, step):
        chunk = df.iloc[end - win:end]
        feats = window_features(chunk, log.fps, conf)
        feats.update(video_id=log.video_id, t_end=float(chunk["t_sec"].iloc[-1]),
                     awake_any=int(chunk["awake"].any()))
        rows.append(feats)
    return pd.DataFrame(rows)


def frame_matrix(log: VideoLog, conf: float = 0.25) -> np.ndarray:
    """Ma tran [khung x dac trung] cho mo hinh MIL."""
    df = log.df
    has_det = detected(df, conf).astype(np.float32)
    cols = [df["max_conf_fire"], df["max_conf_smoke"], df["area_fire"] * 10, df["area_smoke"] * 10,
            df["motion"] * 10, df["flicker_energy"], df["is_ir"], has_det]
    return np.stack([np.asarray(c, dtype=np.float32) for c in cols], axis=1)


def segment_matrix(log: VideoLog, seg_sec: float = 1.0, conf: float = 0.25) -> tuple[np.ndarray, np.ndarray]:
    """Gop khung thanh doan `seg_sec` giay (trung binh + max). Tra ve (X[doan, 2*F], t_end[doan])."""
    fm = frame_matrix(log, conf)
    seg = max(1, int(round(seg_sec * log.fps)))
    n = len(fm) // seg
    if n == 0:
        return np.zeros((0, fm.shape[1] * 2), np.float32), np.zeros(0)
    fm = fm[:n * seg].reshape(n, seg, -1)
    t = log.df["t_sec"].to_numpy()[:n * seg].reshape(n, seg)[:, -1]
    return np.concatenate([fm.mean(1), fm.max(1)], axis=1), t
