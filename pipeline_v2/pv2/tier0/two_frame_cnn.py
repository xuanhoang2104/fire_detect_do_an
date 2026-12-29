"""CNN 2 khung cho Tier 0: dau vao = anh hien tai (RGB) + |hieu khung xam| (4 kenh).

Y tuong lay tu SmokeyNet (Dewangan et al., Remote Sensing 14(4):1007, 2022): dua khung truoc
vao cung khung hien tai de mo hinh "thay" chuyen dong cua khoi. Nhanh CNN cu (MobileNetV3,
1 khung) chi nhin hinh tinh, nen nhang/LED trong anh tinh giong lua deu bi bat.

Huan luyen bang **nhan muc khung suy tu nhan muc video + nhan gia**, khong can bbox:
  - khung co box sau auto-label (video `pos`)      -> 1 (rui ro)
  - khung video `neg_clean`                         -> 0
  - khung video `neg_smoke_like`                    -> bo qua mac dinh (Tier 0 duoc phep danh
    thuc voi nhang; day no ve 0 co the lam giam recall voi khoi mong that).
Kien truc chi Conv-BN-ReLU de quantize INT8 duoc (bai hoc docs/11 §3.4: h-swish/SE cua
MobileNetV3 vo khi quantize hau huan luyen).
"""
from __future__ import annotations

from pathlib import Path
from typing import Sequence

import cv2
import numpy as np
import torch
from torch import nn
from torch.utils.data import Dataset

INPUT_HW = (96, 160)  # (cao, rong) giu ti le 16:9 cua camera


def make_input(cur_bgr: np.ndarray, prev_bgr: np.ndarray | None) -> np.ndarray:
    h, w = INPUT_HW
    cur = cv2.resize(cur_bgr, (w, h), interpolation=cv2.INTER_AREA)
    if prev_bgr is None:
        diff = np.zeros((h, w), np.float32)
    else:
        prev = cv2.resize(prev_bgr, (w, h), interpolation=cv2.INTER_AREA)
        diff = np.abs(cv2.cvtColor(cur, cv2.COLOR_BGR2GRAY).astype(np.float32)
                      - cv2.cvtColor(prev, cv2.COLOR_BGR2GRAY).astype(np.float32))
    rgb = cur[..., ::-1].astype(np.float32) / 255.0
    return np.concatenate([rgb, (diff / 255.0)[..., None]], axis=2).transpose(2, 0, 1).copy()


def _block(cin: int, cout: int) -> nn.Sequential:
    return nn.Sequential(nn.Conv2d(cin, cout, 3, padding=1, bias=False), nn.BatchNorm2d(cout),
                         nn.ReLU(inplace=True), nn.MaxPool2d(2))


class TwoFrameNet(nn.Module):
    def __init__(self, width: int = 24):
        super().__init__()
        self.features = nn.Sequential(_block(4, width), _block(width, width * 2),
                                      _block(width * 2, width * 4), _block(width * 4, width * 4))
        self.head = nn.Sequential(nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Linear(width * 4, 1))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.head(self.features(x)).squeeze(1)


class PairDataset(Dataset):
    """`pairs`: danh sach (duong dan khung hien tai, duong dan khung truoc hoac None, nhan 0/1)."""

    def __init__(self, pairs: Sequence[tuple[str, str | None, int]], augment: bool = False):
        self.pairs, self.augment = list(pairs), augment

    def __len__(self) -> int:
        return len(self.pairs)

    def __getitem__(self, i: int):
        cur_p, prev_p, y = self.pairs[i]
        cur = cv2.imread(cur_p)
        prev = cv2.imread(prev_p) if prev_p else None
        if self.augment and np.random.rand() < 0.5:
            cur = cur[:, ::-1].copy()
            prev = prev[:, ::-1].copy() if prev is not None else None
        return torch.from_numpy(make_input(cur, prev)), torch.tensor(float(y))


def train_two_frame(train_pairs, val_pairs, out_path: str | Path, epochs: int = 20, lr: float = 1e-3,
                    batch: int = 64, pos_weight: float | None = None, device: str | None = None) -> dict:
    """Train nhi phan, luu model co recall(val) cao nhat tai nguong 0.3 — Tier 0 toi uu recall."""
    from torch.utils.data import DataLoader

    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    model = TwoFrameNet().to(device)
    n_pos = sum(1 for *_, y in train_pairs if y == 1)
    n_neg = len(train_pairs) - n_pos
    pw = torch.tensor(pos_weight or max(1.0, n_neg / max(1, n_pos)), device=device)
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=pw)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    tl = DataLoader(PairDataset(train_pairs, augment=True), batch_size=batch, shuffle=True)
    vl = DataLoader(PairDataset(val_pairs), batch_size=batch)
    best = {"recall": -1.0}
    for ep in range(epochs):
        model.train()
        for x, y in tl:
            opt.zero_grad()
            loss = loss_fn(model(x.to(device)), y.to(device))
            loss.backward()
            opt.step()
        model.eval()
        tp = fn = fp = tn = 0
        with torch.no_grad():
            for x, y in vl:
                p = torch.sigmoid(model(x.to(device))).cpu() >= 0.3
                y = y.bool()
                tp += int((p & y).sum()); fn += int((~p & y).sum())
                fp += int((p & ~y).sum()); tn += int((~p & ~y).sum())
        recall = tp / max(1, tp + fn)
        fpr = fp / max(1, fp + tn)
        print(f"[two_frame] epoch {ep + 1}/{epochs} loss={loss.item():.4f} recall={recall:.3f} fpr={fpr:.3f}")
        if recall > best["recall"] or (recall == best["recall"] and fpr < best.get("fpr", 1.0)):
            best = {"epoch": ep + 1, "recall": recall, "fpr": fpr}
            Path(out_path).parent.mkdir(parents=True, exist_ok=True)
            torch.save(model.state_dict(), out_path)
    return best


class TwoFrameScorer:
    """Callable cho `Mog2Gate(cnn_score=...)`."""

    def __init__(self, weights: str | Path, device: str = "cpu"):
        self.model = TwoFrameNet()
        self.model.load_state_dict(torch.load(weights, map_location=device))
        self.model.eval()

    def __call__(self, cur_bgr: np.ndarray, prev_bgr: np.ndarray | None) -> float:
        with torch.no_grad():
            x = torch.from_numpy(make_input(cur_bgr, prev_bgr))[None]
            return float(torch.sigmoid(self.model(x))[0])
