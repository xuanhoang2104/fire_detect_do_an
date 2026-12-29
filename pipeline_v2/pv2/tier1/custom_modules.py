"""Module tu viet cho kien truc detector chinh cho bai toan chay (configs/models/yolo26m-firep2.yaml).

Ultralytics dung module trong YAML qua globals() cua ultralytics.nn.tasks -> goi `register()` TRUOC khi dung
model tu YAML (train_detector.train/resume da goi san). Nap trong so .pt thi khong can (pickle tu import).
"""
from __future__ import annotations

import torch
import torch.nn as nn


class SimAM(nn.Module):
    """Attention KHONG tham so (Yang et al., ICML 2021): trong so 3 chieu tu ham nang luong cua tung no-ron."""

    def __init__(self, e_lambda: float = 1e-4):
        super().__init__()
        self.e_lambda = e_lambda

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        n = x.shape[2] * x.shape[3] - 1
        d = (x - x.mean(dim=(2, 3), keepdim=True)).pow(2)
        y = d / (4 * (d.sum(dim=(2, 3), keepdim=True) / n + self.e_lambda)) + 0.5
        return x * torch.sigmoid(y)


class C2SimAM(nn.Module):
    """Nhu C2PSA (giu cv1/cv2 de chep trong so yolo26m) nhung khoi PSA (attention + FFN, 465k tham so) -> SimAM.

    Do tren F1 (07/10/2026): bo khoi PSA chi tut valid mAP50 0.760 -> 0.747 (khoi 0.733 -> 0.722).
    """

    def __init__(self, c1: int, c2: int, e: float = 0.5):
        super().__init__()
        from ultralytics.nn.modules.conv import Conv
        assert c1 == c2
        self.c = int(c1 * e)
        self.cv1 = Conv(c1, 2 * self.c, 1, 1)
        self.cv2 = Conv(2 * self.c, c1, 1)
        self.m = SimAM()

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        a, b = self.cv1(x).split((self.c, self.c), dim=1)
        return self.cv2(torch.cat((a, self.m(b)), 1))


def register() -> None:
    import ultralytics.nn.tasks as tasks
    for k, v in {"SimAM": SimAM, "C2SimAM": C2SimAM}.items():
        setattr(tasks, k, v)
