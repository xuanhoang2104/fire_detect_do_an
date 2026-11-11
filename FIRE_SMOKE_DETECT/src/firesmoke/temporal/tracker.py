"""Tach vet: noi box YOLO qua cac khung thanh tung VET (moi vat - 1 vet).

BUOC: Tier 2 - S2 (thiet ke: docs/21_thiet_ke_tier2.md muc 4)
DEMO: scripts/tier2_demo.py --stage tracker --video <duong dan>

Vi sao can: trong cung khung hinh co the co 2 cay nen + 1 den + 1 dam chay. Neu gop chung, dac trung cua
chung tron vao nhau (vd nen dung yen keo "doi hinh dang" cua dam chay xuong). Tach vet de danh gia tung vat.

Cach lam theo y "lien ket theo thoi gian" cua bai AAIML 2027 (ByteTrack don gian hoa):
    - Noi box vao vet: CUNG LOP va (IoU >= iou_match HOAC tam lech < center_ratio x canh lon nhat).
      Dieu kien "tam gan" giu duoc vet khi YOLO luc khoanh ca dam chay, luc chi khoanh loi lua.
    - Ghep tham lam: cap (vet, box) co IoU cao nhat duoc ghep truoc.
    - Xac nhan vet: >= confirm_n box trong confirm_sec giay (loai box thoang qua 1-2 khung).
    - Dong vet: drop_sec giay khong thay box.
    - Khung KHONG co box van ghi 1 mau (detected=False, dien tich 0) - Tier 2 can biet vat bien mat.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field

import numpy as np

from firesmoke.detection.yolo_detector import Detection


@dataclass
class TrackSample:
    """Du lieu cua 1 vet tai 1 khung."""

    t: float
    detected: bool
    area_ratio: float                          # dien tich box / khung (0 neu khong thay)
    conf: float                                # 0 neu khong thay
    box: tuple[float, float, float, float]     # vi tri vet (da lam muot) tai khung nay
    shape_change: float = math.nan             # Tier 2 - S3 dien sau (doi hinh dang vung sang)
    bright_core: float = math.nan              # Tier 2 - S4: ti le diem anh sang (>= 220) trong box


@dataclass
class Track:
    id: int
    cls: str                                   # "fire" | "smoke"
    box: np.ndarray                            # x1, y1, x2, y2 da lam muot
    born_at: float
    last_seen: float
    confirmed_at: float | None = None
    hits: deque = field(default_factory=deque)        # thoi diem co box (de xac nhan)
    samples: deque = field(default_factory=deque)     # TrackSample theo thoi gian tang dan

    @property
    def confirmed(self) -> bool:
        return self.confirmed_at is not None

    def age(self, t: float) -> float:
        return t - self.born_at

    def samples_between(self, t_from: float, t_to: float) -> list[TrackSample]:
        """Mau co t_from < t <= t_to (cua so truot)."""
        return [s for s in self.samples if t_from < s.t <= t_to]


def iou(a, b) -> float:
    x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def centers_close(a, b, ratio: float) -> bool:
    ca = ((a[0] + a[2]) / 2, (a[1] + a[3]) / 2)
    cb = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
    side = max(a[2] - a[0], a[3] - a[1], b[2] - b[0], b[3] - b[1])
    return math.hypot(ca[0] - cb[0], ca[1] - cb[1]) < ratio * side


class TrackAssociator:
    """Giu cac vet dang song; goi update() moi khung."""

    def __init__(self, iou_match: float = 0.1, center_ratio: float = 0.5, smooth: float = 0.6,
                 confirm_n: int = 3, confirm_sec: float = 1.0, drop_sec: float = 3.0, keep_sec: float = 120.0):
        self.iou_match = iou_match
        self.center_ratio = center_ratio
        self.smooth = smooth
        self.confirm_n = confirm_n
        self.confirm_sec = confirm_sec
        self.drop_sec = drop_sec
        self.keep_sec = keep_sec
        self.reset()

    def reset(self) -> None:
        self.tracks: list[Track] = []
        self._next_id = 0
        self._last_t: float | None = None

    def update(self, t: float, detections: list[Detection], frame_hw: tuple[int, int]) -> list[Track]:
        """Noi box cua khung nay vao cac vet. Tra ve cac vet DANG SONG (ca vet chua xac nhan)."""
        if self._last_t is not None and t < self._last_t:
            self.reset()  # thoi gian chay lui = nguon moi (video khac)
        self._last_t = t
        h, w = frame_hw

        # 1. cac cap (vet, box) hop le, xep theo IoU giam dan -> ghep tham lam
        pairs = []
        for ti, tr in enumerate(self.tracks):
            for di, d in enumerate(detections):
                if d.cls_name != tr.cls:
                    continue
                v = iou(tr.box, d.bbox_xyxy)
                if v >= self.iou_match or centers_close(tr.box, d.bbox_xyxy, self.center_ratio):
                    pairs.append((v, ti, di))
        pairs.sort(reverse=True)
        matched_t, matched_d = {}, set()
        for _, ti, di in pairs:
            if ti in matched_t or di in matched_d:
                continue
            matched_t[ti] = di
            matched_d.add(di)

        # 2. cap nhat vet cu (co box hoac khong)
        for ti, tr in enumerate(self.tracks):
            if ti in matched_t:
                d = detections[matched_t[ti]]
                tr.box = self.smooth * np.asarray(d.bbox_xyxy, float) + (1 - self.smooth) * tr.box
                tr.last_seen = t
                tr.hits.append(t)
                sample = TrackSample(t, True, d.area_ratio(h, w), d.confidence, tuple(tr.box))
            else:
                sample = TrackSample(t, False, 0.0, 0.0, tuple(tr.box))
            self._append(tr, sample, t)

        # 3. box chua ghep -> vet moi
        for di, d in enumerate(detections):
            if di in matched_d:
                continue
            tr = Track(self._next_id, d.cls_name, np.asarray(d.bbox_xyxy, float), born_at=t, last_seen=t)
            self._next_id += 1
            tr.hits.append(t)
            self._append(tr, TrackSample(t, True, d.area_ratio(h, w), d.confidence, tuple(tr.box)), t)
            self.tracks.append(tr)

        # 4. dong vet lau khong thay
        self.tracks = [tr for tr in self.tracks if t - tr.last_seen <= self.drop_sec]
        return list(self.tracks)

    def _append(self, tr: Track, sample: TrackSample, t: float) -> None:
        tr.samples.append(sample)
        while tr.samples and tr.samples[0].t < t - self.keep_sec:
            tr.samples.popleft()
        while tr.hits and tr.hits[0] <= t - self.confirm_sec:
            tr.hits.popleft()
        if tr.confirmed_at is None and len(tr.hits) >= self.confirm_n:
            tr.confirmed_at = t
