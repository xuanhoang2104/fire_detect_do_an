"""So sanh 4 phuong an Tier 2 tren cung log video, cung bo chi so ONFIRE.

Phuong an khong can train (E1 TPT/AVT, E2 fuzzy) chay thang tren moi video. Phuong an hoc
(E3 GBT, E4 MIL) dung **cross-validation nhom theo video**: video o fold test khong bao gio
xuat hien luc train (khong chia theo cua so — cac cua so lien ke cua 1 video gan nhu giong het).
"""
from __future__ import annotations

from typing import Sequence

import numpy as np
import pandas as pd

from .onfire_metrics import VideoGT, onfire_metrics
from .baseline_tpt_avt import first_alarm
from .features import VideoLog, segment_matrix, sliding_windows
from .fuzzy import MamdaniSystem
from .gbt import fit_predict, window_labels
from .mil_temporal import MilModel

LEVEL_RANK = {"safe": 0, "suspicious": 1, "danger": 2}


def video_folds(gts: dict[str, VideoGT], n_folds: int, seed: int = 42) -> list[list[str]]:
    """Chia video thanh fold, xen ke duong/am de fold nao cung co ca hai."""
    rng = np.random.default_rng(seed)
    pos = [v for v, g in gts.items() if g.fire_start is not None]
    neg = [v for v, g in gts.items() if g.fire_start is None]
    rng.shuffle(pos)
    rng.shuffle(neg)
    folds: list[list[str]] = [[] for _ in range(n_folds)]
    for i, v in enumerate(pos + neg):
        folds[i % n_folds].append(v)
    return [f for f in folds if f]


def _first_time(t: np.ndarray, flags: np.ndarray, awake: np.ndarray | None = None) -> float | None:
    ok = flags if awake is None else flags & awake
    idx = np.flatnonzero(ok)
    return float(t[idx[0]]) if len(idx) else None


def compare(logs: Sequence[VideoLog], gts: dict[str, VideoGT], cfg: dict, respect_gate: bool = False,
            seed: int = 42) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Tra ve (bang chi so theo phuong an, bang thoi diem canh bao theo video x phuong an)."""
    t2 = cfg["tier2"]
    conf = t2.get("det_conf", 0.25)
    logs = [lg for lg in logs if lg.video_id in gts]
    by_id = {lg.video_id: lg for lg in logs}
    wins = {lg.video_id: sliding_windows(lg, t2["window_sec"], t2["step_sec"], conf) for lg in logs}
    alarms: dict[str, dict[str, float | None]] = {}

    # E1 — luat cung da cong bo
    for m in ("tpt", "avt", "tpt+avt"):
        alarms[f"E1_{m}"] = {v: first_alarm(lg, m, t2["tpt_avt"]["window"], t2["tpt_avt"]["persistence_thresh"],
                                            t2["tpt_avt"]["area_thresh"], conf) for v, lg in by_id.items()}

    # E2 — fuzzy
    fz = MamdaniSystem(t2["fuzzy"])
    alarm_rank = LEVEL_RANK[t2["fuzzy"].get("alarm_level", "danger")]
    alarms["E2_fuzzy"] = {}
    for v, w in wins.items():
        if w.empty:
            alarms["E2_fuzzy"][v] = None
            continue
        lv = np.array([LEVEL_RANK[fz.infer(r).level] for r in w.to_dict("records")])
        aw = w["awake_any"].to_numpy().astype(bool) if respect_gate else None
        alarms["E2_fuzzy"][v] = _first_time(w["t_end"].to_numpy(), lv >= alarm_rank, aw)

    # E3/E4 — hoc, CV theo video
    positive = {v: g.fire_start for v, g in gts.items()}
    feats = t2["gbt"]["features"]
    alarms["E3_gbt"], alarms["E4_mil"] = {}, {}
    folds = video_folds({v: gts[v] for v in by_id}, t2.get("cv_folds", 5), seed)
    for test_ids in folds:
        train_ids = [v for v in by_id if v not in test_ids]
        tr = pd.concat([wins[v] for v in train_ids if not wins[v].empty], ignore_index=True)
        for v in test_ids:
            w = wins[v]
            if w.empty or tr.empty:
                alarms["E3_gbt"][v] = None
                continue
            p = fit_predict(tr, window_labels(tr, positive), w, feats, seed)
            aw = w["awake_any"].to_numpy().astype(bool) if respect_gate else None
            alarms["E3_gbt"][v] = _first_time(w["t_end"].to_numpy(), p >= t2["gbt"]["threshold"], aw)

        mil_cfg = t2["mil"]
        bags, labels = [], []
        for v in train_ids:
            x, _ = segment_matrix(by_id[v], mil_cfg["segment_sec"], conf)
            bags.append(x)
            labels.append(int(gts[v].fire_start is not None))
        try:
            mil = MilModel(bags[0].shape[1], epochs=mil_cfg["epochs"], lr=mil_cfg["lr"], seed=seed)
            mil.fit(bags, labels)
        except (ValueError, IndexError):
            mil = None
        for v in test_ids:
            x, t = segment_matrix(by_id[v], mil_cfg["segment_sec"], conf)
            if mil is None or len(x) == 0:
                alarms["E4_mil"][v] = None
                continue
            alarms["E4_mil"][v] = _first_time(t, mil.score(x) >= mil_cfg["threshold"])

    rows = []
    for method, al in alarms.items():
        m = onfire_metrics(al, {v: gts[v] for v in by_id}, t2.get("onfire_delta", 5.0))
        cats = m.pop("fpr_by_category")
        rows.append({"method": method, **m, **{f"fpr_{c}": f for c, f in cats.items()}})
    table = pd.DataFrame(rows)
    per_video = pd.DataFrame(alarms)
    per_video.index.name = "video_id"
    return table, per_video
