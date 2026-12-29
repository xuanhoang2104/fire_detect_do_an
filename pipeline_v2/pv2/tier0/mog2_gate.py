"""Tier 0 v2 — risk gate dua tren tru nen MOG2, nhan biet IR va tre hai nguong.

Sua 3 loi da do o Buoc 5 (docs/04, docs/12):

1. Luat mau khoi HSV khop voi anh sang trong nha noi chung (trung vi 0,46 tren video KHONG co
   khoi, gap 23 lan nguong). -> Chi xet mau tren **pixel tien canh dong** (MOG2): tuong sang,
   rem trang dung yen bi loai ngay tu dau. Chen et al. (ICIP 2004) cung ket hop mau voi
   chuyen dong vi ly do nay.
2. `absdiff` giua 2 khung bat nhieu cam bien tren canh tinh ban dem. -> MOG2 hoc phan phoi
   tung pixel theo thoi gian (Zivkovic, ICPR 2004), nen nhieu hat on dinh bi hap thu vao nen.
3. Bat/tat lien tuc (chattering) lam so lan danh thuc tang tu 90 len 290/gio. -> Tre hai
   nguong: can `on_frames` khung kich hoat lien tiep moi danh thuc, va giu trang thai thuc it
   nhat `hold_sec` giay.

Khung IR (mat mau): tat 2 nhanh mau, chi dung chuyen dong + nhap nhay (+ CNN neu co).
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Callable

import cv2
import numpy as np

from ..data.ir_utils import is_ir_frame


@dataclass
class GateConfig:
    work_width: int = 320
    mog2_history: int = 300
    mog2_var_threshold: float = 25.0
    min_motion_ratio: float = 0.003
    fire_color_ratio: float = 0.0015        # ti le pixel (dong & mau lua) tren toan khung
    smoke_color_ratio: float = 0.004        # ti le pixel (dong & xam nhat) tren toan khung
    flicker_band: tuple[float, float] = (1.0, 15.0)
    flicker_min_energy: float = 0.25        # ti le nang luong pho trong dai / tong (bo DC)
    flicker_window_sec: float = 2.0
    cnn_threshold: float = 0.3
    min_branches: int = 1
    on_frames: int = 3
    hold_sec: float = 10.0
    max_ir_colorfulness: float = 4.0


@dataclass
class GateOutput:
    awake: bool
    woke_up: bool                # True dung tai khung chuyen tu ngu -> thuc (de dem so lan/gio)
    is_ir: bool
    branches: dict[str, bool] = field(default_factory=dict)
    values: dict[str, float] = field(default_factory=dict)


def fire_color_mask(bgr: np.ndarray) -> np.ndarray:
    """Rut gon tu luat YCbCr cua Celik & Demirel (Fire Safety Journal 44(2), 2009):
    Y>Cb, Cr>Cb, Y>mean(Y), Cr>mean(Cr)."""
    ycc = cv2.cvtColor(bgr, cv2.COLOR_BGR2YCrCb).astype(np.int16)
    y, cr, cb = ycc[..., 0], ycc[..., 1], ycc[..., 2]
    return (y > cb) & (cr > cb) & (y > y.mean()) & (cr > cr.mean())


def smoke_color_mask(bgr: np.ndarray, s_max: int = 40, v_min: int = 70, v_max: int = 230) -> np.ndarray:
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    return (hsv[..., 1] <= s_max) & (hsv[..., 2] >= v_min) & (hsv[..., 2] <= v_max)


def band_energy_ratio(signal: np.ndarray, fps: float, band: tuple[float, float]) -> tuple[float, float]:
    """(ti le nang luong trong dai, tan so troi trong dai). Dai bi cat o Nyquist = fps/2."""
    x = np.asarray(signal, dtype=np.float64)
    if len(x) < 8 or np.allclose(x, x[0]):
        return 0.0, 0.0
    x = (x - x.mean()) * np.hanning(len(x))
    power = np.abs(np.fft.rfft(x)) ** 2
    freqs = np.fft.rfftfreq(len(x), d=1.0 / fps)
    lo, hi = band[0], min(band[1], fps / 2.0)
    sel = (freqs >= lo) & (freqs <= hi)
    total = power[1:].sum()
    if total <= 0 or not sel.any():
        return 0.0, 0.0
    in_band = power[sel]
    return float(in_band.sum() / total), float(freqs[sel][int(np.argmax(in_band))])


class Mog2Gate:
    def __init__(self, fps: float, cfg: GateConfig | None = None,
                 cnn_score: Callable[[np.ndarray, np.ndarray | None], float] | None = None):
        self.fps, self.cfg, self.cnn_score = fps, cfg or GateConfig(), cnn_score
        self.bg = cv2.createBackgroundSubtractorMOG2(history=self.cfg.mog2_history,
                                                     varThreshold=self.cfg.mog2_var_threshold,
                                                     detectShadows=False)
        self.luma = deque(maxlen=max(8, int(round(self.cfg.flicker_window_sec * fps))))
        self.prev_small: np.ndarray | None = None
        self.consecutive = 0
        self.awake_until = -1.0
        self.awake = False
        self.t = 0.0
        self.last_fg: np.ndarray | None = None  # mat na tien canh khung vua xu ly (Tier 2 ket hop dung, docs/30)

    def _resize(self, frame: np.ndarray) -> np.ndarray:
        h, w = frame.shape[:2]
        if w <= self.cfg.work_width:
            return frame
        # Giu ti le khung — docs/12 §5.5 tung bi meo ti le khi resize co dinh
        return cv2.resize(frame, (self.cfg.work_width, int(round(h * self.cfg.work_width / w))),
                          interpolation=cv2.INTER_AREA)

    def process(self, frame_bgr: np.ndarray) -> GateOutput:
        c = self.cfg
        small = self._resize(frame_bgr)
        ir = is_ir_frame(small, c.max_ir_colorfulness)
        fg = self.bg.apply(small) > 0
        fg = cv2.morphologyEx(fg.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
        self.last_fg = fg
        n = fg.size
        motion = fg.sum() / n

        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        self.luma.append(float(gray[fg].mean()) if fg.any() else float(gray.mean()))
        energy, dom_freq = band_energy_ratio(np.array(self.luma), self.fps, c.flicker_band)

        values = {"motion": motion, "flicker_energy": energy, "flicker_freq": dom_freq}
        branches = {"motion": motion >= c.min_motion_ratio,
                    "flicker": energy >= c.flicker_min_energy and motion > 0}
        if not ir:
            fire_r = (fire_color_mask(small) & fg).sum() / n
            smoke_r = (smoke_color_mask(small) & fg).sum() / n
            values.update(fire_color=fire_r, smoke_color=smoke_r)
            branches["fire_color"] = fire_r >= c.fire_color_ratio
            branches["smoke_color"] = smoke_r >= c.smoke_color_ratio
        if self.cnn_score is not None:
            s = float(self.cnn_score(small, self.prev_small))
            values["cnn"] = s
            branches["cnn"] = s >= c.cnn_threshold
        self.prev_small = small

        # Chuyen dong la dieu kien can (lua/khoi luon dong); cac nhanh con lai la bang chung.
        evidence = sum(v for k, v in branches.items() if k != "motion")
        active = branches["motion"] and evidence >= c.min_branches

        self.consecutive = self.consecutive + 1 if active else 0
        woke = False
        if self.consecutive >= c.on_frames:
            if not self.awake:
                woke = True
            self.awake = True
            self.awake_until = self.t + c.hold_sec
        elif self.awake and self.t > self.awake_until:
            self.awake = False
        self.t += 1.0 / self.fps
        return GateOutput(self.awake, woke, ir, branches, values)
