"""E4 — Mo hinh thoi gian hoc chi tu NHAN MUC VIDEO (Multiple Instance Learning).

Sultani, Chen, Shah (CVPR 2018), "Real-world anomaly detection in surveillance videos": moi
video la 1 "tui" (bag), moi doan 1 giay la 1 "the hien" (instance). Chi biet video duong co lua
o *dau do*, video am thi khong co o dau ca. Ham mat mat xep hang:

    L = max(0, 1 - max_i s(pos_i) + max_j s(neg_j))
        + l1 * sum_i (s(pos_i) - s(pos_{i+1}))^2     # muot theo thoi gian
        + l2 * sum_i s(pos_i)                         # thua: lua chi chiem 1 phan video

-> Day chinh la cach dung video KHONG co bbox, KHONG co moc thoi gian cho Tier 2.

Khac Sultani (dung dac trung C3D tren pixel): o day dau vao la chuoi dac trung theo doan tu log
Tier 0/1 (`features.segment_matrix`), nen mo hinh rat nho (vai nghin tham so) — hop voi so video
it (~40 tu quay + video cong khai). Co 1 lop Conv1D de nhin ngu canh vai giay xung quanh.
"""
from __future__ import annotations

import random
from typing import Sequence

import numpy as np
import torch
from torch import nn


class TemporalScorer(nn.Module):
    def __init__(self, in_dim: int, hidden: int = 32, kernel: int = 5, dropout: float = 0.3):
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv1d(in_dim, hidden, kernel, padding=kernel - 1),  # dem trai -> nhan qua (causal)
            nn.ReLU(), nn.Dropout(dropout),
            nn.Conv1d(hidden, 1, 1),
        )
        self.kernel = kernel

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """x: [doan, F] -> diem [doan] trong (0, 1). Chi dung qua khu (chay truc tuyen duoc)."""
        y = self.net(x.T[None])[0, 0, : x.shape[0]]
        return torch.sigmoid(y)


def mil_ranking_loss(s_pos: torch.Tensor, s_neg: torch.Tensor, l_smooth: float = 8e-5,
                     l_sparse: float = 8e-5) -> torch.Tensor:
    hinge = torch.relu(1.0 - s_pos.max() + s_neg.max())
    smooth = ((s_pos[1:] - s_pos[:-1]) ** 2).sum() if len(s_pos) > 1 else s_pos.sum() * 0
    return hinge + l_smooth * smooth + l_sparse * s_pos.sum()


class MilModel:
    def __init__(self, in_dim: int, epochs: int = 200, lr: float = 1e-3, seed: int = 0, **kw):
        torch.manual_seed(seed)
        self.rng = random.Random(seed)
        self.model = TemporalScorer(in_dim, **kw)
        self.epochs, self.lr = epochs, lr
        self.mean: np.ndarray | None = None
        self.std: np.ndarray | None = None

    def _norm(self, x: np.ndarray) -> torch.Tensor:
        return torch.from_numpy(((x - self.mean) / self.std).astype(np.float32))

    def fit(self, bags: Sequence[np.ndarray], labels: Sequence[int]) -> list[float]:
        allx = np.concatenate([b for b in bags if len(b)])
        self.mean, self.std = allx.mean(0), allx.std(0) + 1e-6
        pos = [self._norm(b) for b, y in zip(bags, labels) if y == 1 and len(b)]
        neg = [self._norm(b) for b, y in zip(bags, labels) if y == 0 and len(b)]
        if not pos or not neg:
            raise ValueError("MIL can it nhat 1 video duong va 1 video am")
        opt = torch.optim.Adam(self.model.parameters(), lr=self.lr, weight_decay=1e-3)
        history = []
        for _ in range(self.epochs):
            self.model.train()
            pairs = [(p, self.rng.choice(neg)) for p in pos]
            loss = sum(mil_ranking_loss(self.model(p), self.model(n)) for p, n in pairs) / len(pairs)
            opt.zero_grad()
            loss.backward()
            opt.step()
            history.append(float(loss.detach()))
        return history

    def score(self, bag: np.ndarray) -> np.ndarray:
        self.model.eval()
        if len(bag) == 0:
            return np.zeros(0)
        with torch.no_grad():
            return self.model(self._norm(bag)).numpy()
