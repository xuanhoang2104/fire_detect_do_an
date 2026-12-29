"""E1 — Tai lap TPT/AVT cua de Venancio et al. (2023), NCAA 35(13):9349–9361.

Doi chieu ma nguon cong khai cua tac gia (github.com/pedbrgs/Fire-Detection, `detect.py` va
`temporal/tracker.py`, tra 01/10/2026):
- TPT (persistence): cua so `window_size=20` khung; giu canh bao neu so khung co phat hien
  > `persistence_thresh * window_size` (mac dinh 0.5).
- AVT (tracker): voi moi doi tuong duoc theo doi, tinh he so bien thien Pearson
  (`scipy.stats.variation` = std/mean) cua dien tich box tren `window_size` khung gan nhat;
  **dap** box neu CV < `area_thresh` (mac dinh 0.05) va doi tuong chua tung "thay doi".
  Tac gia khuyen TPT cho canh trong nha, AVT cho ngoai troi (README).
O day AVT dung tong dien tich cac box thay cho tung doi tuong (khong co tracker) — ghi ro
khi bao cao la "tai lap gan dung". Bai bao noi 30 khung; ma nguon de mac dinh 20 -> ca 2 gia
tri deu chay duoc qua tham so.
"""
from __future__ import annotations

import numpy as np

from .features import VideoLog, detected


def first_alarm(log: VideoLog, method: str = "tpt", window: int = 20, persistence_thresh: float = 0.5,
                area_thresh: float = 0.05, conf: float = 0.25) -> float | None:
    """Thoi diem (giay) canh bao dau tien, None neu khong canh bao."""
    det = detected(log.df, conf)
    area = (log.df["area_fire"] + log.df["area_smoke"]).to_numpy(dtype=np.float64)
    t = log.df["t_sec"].to_numpy()
    changed = False
    for i in range(len(det)):
        if not det[i]:
            continue
        lo = max(0, i - window + 1)
        tpt_ok = det[lo:i + 1].sum() > persistence_thresh * window
        a = area[lo:i + 1][det[lo:i + 1]]
        cv = a.std() / a.mean() if len(a) >= 2 and a.mean() > 0 else 0.0
        if cv >= area_thresh:
            changed = True
        avt_ok = changed
        ok = {"tpt": tpt_ok, "avt": avt_ok, "tpt+avt": tpt_ok and avt_ok}[method]
        if ok:
            return float(t[i])
    return None
