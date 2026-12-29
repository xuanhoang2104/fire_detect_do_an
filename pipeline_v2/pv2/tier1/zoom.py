"""B2 — phong to co muc tieu cho lua nho (docs/44 muc 4 + giao thuc muc 4.1, chot 07/12/2026).

Luot chinh cua Tier 1 thu ca khung ve 640. Lua rong 5-15 px o 640 thi YOLO cho diem < 0,03 (docs/44 muc 0).
O day, chi o vung UNG VIEN, cat mot o vuong roi chay lai YOLO o cung imgsz => phong 2x so voi luot chinh.

Ung vien (tinh tren anh lam viec cua Tier 0, rong 320, cung luoi voi mat na tien canh `Mog2Gate.last_fg`):
  M: tien canh MOG2 & mau lua (`fire_color_mask`, rut gon tu Celik & Demirel 2009); chi khung mau (bo qua khung IR).
  B: box LUA yeu cua luot chinh (0,03 <= diem < 0,25) co it nhat 1 diem anh tien canh trong box.
Ung vien qua lon (canh > 1/4 canh dai cua khung) bi bo: luot chinh da thay ro.

Moi khung toi da `max_crops` o. O cat tu khung GOC (khi trien khai: luong chinh cua camera), canh = canh dai / 2
(gioi han boi canh ngan), dat tam o ung vien roi day vao trong khung. Tu ket qua cua o, chi giu box LUA cat vung
ung vien (noi rong `keep_grow` moi phia) — box moi chi duoc mo / noi vet, Tier 2 van quyet dinh muc nhu box thuong.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Sequence

import cv2
import numpy as np

from ..common.boxes import Det
from ..tier0.mog2_gate import fire_color_mask

MODES = ("", "M", "B", "MB")


@dataclass
class ZoomConfig:
    mode: str = ""                # "" = tat; "M" mau lua; "B" box yeu; "MB" ca hai
    max_crops: int = 2            # so o phong to toi da moi khung (chi phi: +max_crops lan YOLO)
    crop_frac: float = 0.5        # canh o = crop_frac * canh dai cua khung => phong 1/crop_frac lan so voi luot chinh
    weak_lo: float = 0.03         # box yeu: weak_lo <= diem < weak_hi
    weak_hi: float = 0.25
    min_px: int = 2               # thanh phan M: so diem anh (mau lua & tien canh) toi thieu tren anh 320
    max_side_frac: float = 0.25   # ung vien co canh > max_side_frac * canh dai -> bo (luot chinh da thay)
    keep_grow: float = 0.5        # box phong to phai cat vung ung vien noi rong 50% moi phia
    keep_min_frac: float = 1 / 40  # vung giu toi thieu (theo canh dai) quanh tam ung vien

    def __post_init__(self):
        if self.mode not in MODES:
            raise ValueError(f"zoom mode {self.mode!r} khong thuoc {MODES}")


@dataclass
class Cand:
    kind: str                     # "B" | "M"
    x1: float                     # toa do chuan hoa [0, 1] theo khung goc
    y1: float
    x2: float
    y2: float
    weight: float                 # B: diem box; M: so diem anh

    @property
    def cx(self) -> float:
        return (self.x1 + self.x2) / 2

    @property
    def cy(self) -> float:
        return (self.y1 + self.y2) / 2


@dataclass
class Crop:
    x1: int                       # diem anh khung goc
    y1: int
    side: int
    cands: list[Cand] = field(default_factory=list)

    def contains(self, c: Cand, W: int, H: int) -> bool:
        px, py = c.cx * W, c.cy * H
        return self.x1 <= px < self.x1 + self.side and self.y1 <= py < self.y1 + self.side


def _too_big(x1: float, y1: float, x2: float, y2: float, W: int, H: int, cfg: ZoomConfig) -> bool:
    return max((x2 - x1) * W, (y2 - y1) * H) > cfg.max_side_frac * max(W, H)


def _work_image(frame: np.ndarray, fg: np.ndarray) -> np.ndarray:
    """Anh cung luoi voi mat na tien canh (giong het `Mog2Gate._resize`: INTER_AREA, giu ti le)."""
    h, w = fg.shape[:2]
    if frame.shape[:2] == (h, w):
        return frame
    return cv2.resize(frame, (w, h), interpolation=cv2.INTER_AREA)


def weak_candidates(dets: Sequence[Det], fg: np.ndarray, W: int, H: int, cfg: ZoomConfig) -> list[Cand]:
    hf, wf = fg.shape[:2]
    out = []
    for d in dets:
        if d.cls != 0 or not (cfg.weak_lo <= d.score < cfg.weak_hi) or _too_big(d.x1, d.y1, d.x2, d.y2, W, H, cfg):
            continue
        x1, y1 = max(0, int(d.x1 * wf)), max(0, int(d.y1 * hf))
        x2, y2 = min(wf, int(np.ceil(d.x2 * wf))), min(hf, int(np.ceil(d.y2 * hf)))
        if x2 > x1 and y2 > y1 and fg[y1:y2, x1:x2].any():
            out.append(Cand("B", d.x1, d.y1, d.x2, d.y2, d.score))
    return sorted(out, key=lambda c: -c.weight)


def color_candidates(work: np.ndarray, fg: np.ndarray, dets: Sequence[Det], W: int, H: int, cfg: ZoomConfig) -> list[Cand]:
    hf, wf = fg.shape[:2]
    m = fire_color_mask(work) & fg.astype(bool)
    if not m.any():
        return []
    n, lab, st, _ = cv2.connectedComponentsWithStats(cv2.dilate(m.astype(np.uint8), np.ones((3, 3), np.uint8)), connectivity=8)
    cnt = np.bincount(lab[m], minlength=n)
    strong = [d for d in dets if d.cls == 0 and d.score >= cfg.weak_hi]
    out = []
    for k in range(1, n):
        if cnt[k] < cfg.min_px:
            continue
        x, y, w, h = (int(v) for v in st[k, :4])
        c = Cand("M", x / wf, y / hf, (x + w) / wf, (y + h) / hf, float(cnt[k]))
        if _too_big(c.x1, c.y1, c.x2, c.y2, W, H, cfg):
            continue
        if any(d.x1 <= c.cx <= d.x2 and d.y1 <= c.cy <= d.y2 for d in strong):  # luot chinh da thay ro
            continue
        out.append(c)
    return sorted(out, key=lambda c: -c.weight)


def select_crops(cands: Sequence[Cand], W: int, H: int, cfg: ZoomConfig) -> list[Crop]:
    side = int(round(min(cfg.crop_frac * max(W, H), min(W, H))))
    crops: list[Crop] = []
    for c in cands:
        host = next((cr for cr in crops if cr.contains(c, W, H)), None)
        if host is not None:
            host.cands.append(c)
            continue
        if len(crops) >= cfg.max_crops:
            continue
        x1 = int(np.clip(round(c.cx * W - side / 2), 0, W - side))
        y1 = int(np.clip(round(c.cy * H - side / 2), 0, H - side))
        crops.append(Crop(x1, y1, side, [c]))
    return crops


def _keeps(d: Det, cands: Sequence[Cand], W: int, H: int, cfg: ZoomConfig) -> bool:
    L = max(W, H)
    for c in cands:
        gx = max(cfg.keep_grow * (c.x2 - c.x1), 0.5 * cfg.keep_min_frac * L / W)
        gy = max(cfg.keep_grow * (c.y2 - c.y1), 0.5 * cfg.keep_min_frac * L / H)
        if d.x1 < c.x2 + gx and d.x2 > c.x1 - gx and d.y1 < c.y2 + gy and d.y2 > c.y1 - gy:
            return True
    return False


def zoom_dets(predict: Callable[[np.ndarray], list[Det]], frame: np.ndarray, dets: Sequence[Det],
              fg: np.ndarray | None, is_ir: bool, cfg: ZoomConfig) -> tuple[list[Det], int]:
    """-> (box lua them tu cac o phong to, toa do chuan hoa theo khung goc; so lan goi YOLO them).
    `predict(anh)` tra Det chuan hoa theo chinh anh do (vd `yolo_dets` cua runner / `Engine.detect`)."""
    if not cfg.mode or fg is None or frame.ndim != 3:
        return [], 0
    H, W = frame.shape[:2]
    cands: list[Cand] = []
    if "B" in cfg.mode:
        cands += weak_candidates(dets, fg, W, H, cfg)
    if "M" in cfg.mode and not is_ir:
        cands += color_candidates(_work_image(frame, fg), fg, dets, W, H, cfg)
    crops = select_crops(cands, W, H, cfg)
    out: list[Det] = []
    for cr in crops:
        for d in predict(frame[cr.y1:cr.y1 + cr.side, cr.x1:cr.x1 + cr.side]):
            if d.cls != 0:
                continue
            g = Det(0, (cr.x1 + d.x1 * cr.side) / W, (cr.y1 + d.y1 * cr.side) / H,
                    (cr.x1 + d.x2 * cr.side) / W, (cr.y1 + d.y2 * cr.side) / H, d.score, "zoom")
            if _keeps(g, cr.cands, W, H, cfg):
                out.append(g)
    return out, len(crops)
