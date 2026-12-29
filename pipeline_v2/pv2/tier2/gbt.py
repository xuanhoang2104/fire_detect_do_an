"""E3 — Gradient Boosted Trees tren dac trung cua so (doi chung cho fuzzy, docs/03 phan C).

Nhan cua so: cua so thuoc video `pos` va ket thuc sau thoi diem bat dau chay -> 1; con lai 0.
Nhan nay suy tu nhan muc video + moc bat dau (khong can bbox).
"""
from __future__ import annotations

from typing import Sequence

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier


def window_labels(win: pd.DataFrame, positive: dict[str, float | None]) -> np.ndarray:
    """`positive[video_id]` = giay bat dau chay (video duong) hoac None (video am)."""
    y = []
    for vid, t in zip(win["video_id"], win["t_end"]):
        g = positive.get(vid)
        y.append(int(g is not None and t >= g))
    return np.array(y)


def make_gbt(seed: int = 42) -> HistGradientBoostingClassifier:
    # Cay nong + hoc cham: du lieu it (vai nghin cua so tu vai chuc video), tranh hoc thuoc video.
    return HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200,
                                          l2_regularization=1.0, class_weight="balanced", random_state=seed)


def fit_predict(train: pd.DataFrame, y_train: np.ndarray, test: pd.DataFrame, features: Sequence[str],
                seed: int = 42) -> np.ndarray:
    if len(set(y_train)) < 2:
        return np.zeros(len(test))
    model = make_gbt(seed).fit(train[list(features)].to_numpy(), y_train)
    return model.predict_proba(test[list(features)].to_numpy())[:, 1]
