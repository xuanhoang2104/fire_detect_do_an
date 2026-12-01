"""Dac trung thoi gian cua Tier 2.

BUOC: Tier 2 - S3 (thiet ke: docs/21_thiet_ke_tier2.md muc 5)
DEMO: scripts/tier2_demo.py --stage features --video <duong dan>
TEST: tests/test_tier2_features.py (dac trung moi), tests/test_temporal.py (3 ham cu)

4 DAC TRUNG MOI (moi vet da xac nhan, cua so 4 s) - chon theo so do T1/T1b (docs/04, Nhan dinh 16-18):
    kich_thuoc     trung vi dien tich box (% khung)                      -> lua to vs nen/den nho
    doi_hinh_dang  1 - IoU vung diem anh sang giua 2 khung lien nhau    -> lua chap chon vs nen/den dung yen
    lon_len        log2(dien tich hien tai / luc vet xuat hien), lay MAX  -> lua dang lan (da tung to len)
                   (vet lua con lay them tong dien tich lua ca khung so voi 20 s truoc - chiu duoc vet bi tach)
    dao_dong_canh  do sang ca khung dao dong (%)                        -> dam chay lon lam sang/toi ca phong

3 HAM CU (thiet ke ban dau): compute_flicker_frequency, compute_spread_rate, compute_persistence.
Giu lai de SO SANH trong bao cao - so do cho thay chung KHONG tach duoc lua voi nen ban tho (AUC ~0,5).
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass

import numpy as np

from firesmoke.camera.rtsp_client import looks_infrared
from firesmoke.detection.yolo_detector import Detection
from firesmoke.temporal.tracker import Track
from firesmoke.temporal.window import DetectionSample


# ============================================================ canh chung (moi khung 1 lan)

class SceneState:
    """Thong tin ca khung dung chung cho moi vet: che do camera, do sang, vung sang, tong dien tich lua."""

    def __init__(self, bright_threshold: int = 220, mode_vote_sec: float = 2.0, jump_threshold: float = 25.0,
                 transition_sec: float = 1.0, keep_sec: float = 40.0):
        self.bright_threshold = bright_threshold
        self.mode_vote_sec = mode_vote_sec
        self.jump_threshold = jump_threshold
        self.transition_sec = transition_sec
        self.keep_sec = keep_sec
        self.reset()

    def reset(self) -> None:
        self.mode = "mau"
        self.mask: np.ndarray | None = None
        self.prev_mask: np.ndarray | None = None
        self._votes: deque = deque()          # (t, la_hong_ngoai)
        self.brightness: deque = deque()      # (t, do_sang_trung_binh, dang_chuyen_canh)
        self.fire_cover: deque = deque()      # (t, ti le khung bi box lua che)
        self._transition_until = -math.inf
        self._last_t: float | None = None

    def update(self, t: float, frame: np.ndarray, detections: list[Detection]) -> None:
        if self._last_t is not None and t < self._last_t:
            self.reset()
        self._last_t = t
        is_ir = looks_infrared(frame)
        y = float(frame.mean())
        # chuyen canh: camera vua doi hong ngoai <-> mau, hoac do sang ca khung nhay manh
        if self._votes and is_ir != self._votes[-1][1]:
            self._transition_until = t + self.transition_sec
        if self.brightness and abs(y - self.brightness[-1][1]) > self.jump_threshold:
            self._transition_until = t + self.transition_sec
        self._votes.append((t, is_ir))
        while self._votes[0][0] <= t - self.mode_vote_sec:
            self._votes.popleft()
        mode = "ir" if 2 * sum(v for _, v in self._votes) > len(self._votes) else "mau"
        if mode != self.mode and len(self.brightness):
            self._transition_until = t + self.transition_sec
        self.mode = mode

        self.prev_mask = self.mask
        self.mask = frame.max(axis=2) >= self.bright_threshold
        h, w = frame.shape[:2]
        cover = np.zeros((h, w), bool)
        for d in detections:
            if d.cls_name == "fire":
                x1, y1, x2, y2 = (int(round(v)) for v in d.bbox_xyxy)
                cover[max(0, y1):max(0, y2), max(0, x1):max(0, x2)] = True
        self.brightness.append((t, y, self.in_transition(t)))
        self.fire_cover.append((t, float(cover.mean())))
        for q in (self.brightness, self.fire_cover):
            while q and q[0][0] < t - self.keep_sec:
                q.popleft()

    def in_transition(self, t: float) -> bool:
        return t < self._transition_until

    def median_cover(self, t_from: float, t_to: float) -> float:
        v = [c for (tt, c) in self.fire_cover if t_from < tt <= t_to]
        return float(np.median(v)) if v else math.nan


def shape_change(mask: np.ndarray, prev_mask: np.ndarray | None, box, pad: float = 0.2) -> float:
    """1 - IoU cua vung sang (2 khung lien nhau) trong box noi rong `pad`. nan neu khong do duoc."""
    if prev_mask is None:
        return math.nan
    h, w = mask.shape
    x1, y1, x2, y2 = box
    dx, dy = (x2 - x1) * pad, (y2 - y1) * pad
    xa, ya = max(0, int(x1 - dx)), max(0, int(y1 - dy))
    xb, yb = min(w, int(math.ceil(x2 + dx))), min(h, int(math.ceil(y2 + dy)))
    if xb <= xa or yb <= ya:
        return math.nan
    m, p = mask[ya:yb, xa:xb], prev_mask[ya:yb, xa:xb]
    union = np.count_nonzero(m | p)
    if union == 0:
        return math.nan
    return 1.0 - np.count_nonzero(m & p) / union


def bright_core(mask: np.ndarray, box) -> float:
    """Ti le diem anh sang trong box (khong noi rong). Nen hong ngoai 0,62-0,88; khoi cua dam chay
    trung vi 0,21-0,26 (do 13/10, docs/04) -> dung de nhan ra nen/lua ma YOLO goi nham la 'smoke'."""
    h, w = mask.shape
    x1, y1, x2, y2 = box
    xa, ya, xb, yb = max(0, int(x1)), max(0, int(y1)), min(w, int(math.ceil(x2))), min(h, int(math.ceil(y2)))
    if xb <= xa or yb <= ya:
        return math.nan
    return float(mask[ya:yb, xa:xb].mean())


# ============================================================ 4 dac trung cua 1 vet

@dataclass
class TrackFeatures:
    kich_thuoc: float      # % khung
    doi_hinh_dang: float   # 0..1
    lon_len: float         # log2, >= 0
    dao_dong_canh: float   # %
    mode: str              # "mau" | "ir"
    n_detected: int        # so khung co box trong cua so
    loi_sang: float = 0.0  # trung vi ti le diem anh sang trong box (4 s) - chon bo luat cho vet khoi o IR


def _detrended_cv(values: list[float]) -> float:
    """Do lech chuan / trung binh sau khi bo xu huong tuyen tinh (vd camera tu chinh phoi sang)."""
    v = np.asarray(values, float)
    if len(v) < 8 or v.mean() <= 0:
        return 0.0
    x = np.arange(len(v))
    resid = v - np.polyval(np.polyfit(x, v, 1), x)
    return float(resid.std() / v.mean())


class FeatureExtractor:
    """Goi observe() MOI KHUNG (sau tracker), compute() khi can dac trung cua 1 vet."""

    def __init__(self, window_sec: float = 4.0, min_detected: int = 3, roi_pad: float = 0.2,
                 scene_growth_sec: float = 20.0, **_ignored):
        self.window_sec = window_sec
        self.min_detected = min_detected
        self.roi_pad = roi_pad
        self.scene_growth_sec = scene_growth_sec
        self.reset()

    def reset(self) -> None:
        self._base: dict[int, float] = {}        # dien tich "luc xuat hien" cua tung vet
        self._max_growth: dict[int, float] = {}  # log2 lon nhat tung dat cua tung vet
        self._scene_max_growth = 0.0

    def _window_areas(self, track: Track, t: float) -> list[float]:
        return [s.area_ratio for s in track.samples_between(t - self.window_sec, t) if s.detected]

    def observe(self, t: float, tracks: list[Track], scene: SceneState) -> None:
        """Dien doi_hinh_dang cho mau moi nhat cua moi vet; cap nhat moc dien tich va muc to len."""
        transition = scene.in_transition(t)
        for tr in tracks:
            s = tr.samples[-1]
            if s.t == t:
                s.shape_change = math.nan if transition or scene.mask is None else \
                    shape_change(scene.mask, scene.prev_mask, s.box, self.roi_pad)
                if s.detected and scene.mask is not None:
                    s.bright_core = bright_core(scene.mask, s.box)
            if not tr.confirmed or t - tr.born_at < self.window_sec:
                continue
            areas = self._window_areas(tr, t)
            if len(areas) < self.min_detected:
                continue
            now = float(np.median(areas))
            base = self._base.setdefault(tr.id, now)   # cua so day du dau tien = "luc xuat hien"
            if base > 0 and now > 0:
                self._max_growth[tr.id] = max(self._max_growth.get(tr.id, 0.0), math.log2(now / base))
        alive = {tr.id for tr in tracks}
        for d in (self._base, self._max_growth):     # quen vet da dong
            for tid in [k for k in d if k not in alive]:
                del d[tid]
        # tong dien tich lua ca khung: hien tai vs scene_growth_sec giay truoc
        now_c = scene.median_cover(t - self.window_sec, t)
        past_c = scene.median_cover(t - self.scene_growth_sec - self.window_sec, t - self.scene_growth_sec)
        has_past = scene.fire_cover and scene.fire_cover[0][0] <= t - self.scene_growth_sec - self.window_sec + 1e-9
        if has_past and now_c > 0 and past_c > 0:
            self._scene_max_growth = max(self._scene_max_growth, math.log2(now_c / past_c))

    def compute(self, track: Track, scene: SceneState, t: float) -> TrackFeatures | None:
        """4 dac trung cua vet tai thoi diem t; None neu vet chua du dieu kien (chua xac nhan, < 4 s,
        it hon min_detected khung co box trong cua so)."""
        if not track.confirmed or t - track.born_at < self.window_sec:
            return None
        win = track.samples_between(t - self.window_sec, t)
        areas = [s.area_ratio for s in win if s.detected]
        if len(areas) < self.min_detected:
            return None
        shapes = [s.shape_change for s in win if not math.isnan(s.shape_change)]
        cores = [s.bright_core for s in win if s.detected and not math.isnan(s.bright_core)]
        bright = [y for (tt, y, tr_) in scene.brightness if t - self.window_sec < tt <= t and not tr_]
        growth = self._max_growth.get(track.id, 0.0)
        if track.cls == "fire":
            growth = max(growth, self._scene_max_growth)
        return TrackFeatures(
            kich_thuoc=float(np.median(areas)) * 100,
            doi_hinh_dang=float(np.median(shapes)) if shapes else 0.0,
            lon_len=max(0.0, growth),
            dao_dong_canh=_detrended_cv(bright) * 100,
            mode=scene.mode,
            n_detected=len(areas),
            loi_sang=float(np.median(cores)) if cores else 0.0,
        )


# ============================================================ 3 ham cu (thiet ke ban dau - de so sanh)

@dataclass
class TemporalFeatures:
    """Dac trung theo thiet ke ban dau (giu de so sanh)."""

    flicker_freq_hz: float
    spread_rate: float
    persistence: float
    mean_confidence: float


def compute_flicker_frequency(samples: list[DetectionSample], fps: float, min_hz: float = 1.0,
                              max_hz: float = 15.0) -> float:
    """Tan so troi cua do sang trong dai [min_hz, min(max_hz, fps/2)] (FFT sau khi tru trung binh).

    Gioi han Nyquist: chi do duoc toi fps/2. Tra 0 neu < 4 mau hoac tin hieu khong dao dong.
    T1 (docs/04, Nhan dinh 16): KHONG tach duoc lua voi nen ban tho (AUC 0,57).
    """
    if len(samples) < 4:
        return 0.0
    x = np.array([s.mean_intensity for s in samples], float)
    x = x - x.mean()
    spec = np.abs(np.fft.rfft(x)) ** 2
    freqs = np.fft.rfftfreq(len(x), d=1.0 / fps)
    band = (freqs >= min_hz) & (freqs <= min(max_hz, fps / 2))
    if not band.any() or spec[band].max() <= 1e-9 * max(1.0, spec.sum()):
        return 0.0
    return float(freqs[band][np.argmax(spec[band])])


def compute_spread_rate(samples: list[DetectionSample]) -> float:
    """Do doc hoi quy dien tich theo thoi gian (chi mau co phat hien), cat ve [0, 1] (giam -> 0).

    T1: trong 4 s bi lan at boi do rung cua box YOLO (AUC 0,51) -> thiet ke moi dung `lon_len` dai han.
    """
    pts = [(s.timestamp, s.bbox_area_ratio) for s in samples if s.detected]
    if len(pts) < 2:
        return 0.0
    t, a = np.array(pts).T
    if np.ptp(t) <= 0:
        return 0.0
    return float(np.clip(np.polyfit(t, a, 1)[0], 0.0, 1.0))


def compute_persistence(samples: list[DetectionSample]) -> float:
    """Ti le mau co phat hien. T1: nen ban tho con ben hon lua (AUC 0,39) -> chi dung de xac nhan vet."""
    return float(np.mean([s.detected for s in samples])) if samples else 0.0


def extract_features(samples: list[DetectionSample], fps: float) -> TemporalFeatures:
    det = [s.confidence for s in samples if s.detected]
    return TemporalFeatures(compute_flicker_frequency(samples, fps), compute_spread_rate(samples),
                            compute_persistence(samples), float(np.mean(det)) if det else 0.0)
