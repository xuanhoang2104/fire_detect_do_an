"""Bam dam chay theo thoi gian ("noi suy") de bao lien tuc khi lua bi vat che / mo dan.

Y tuong ByteTrack (Zhang et al., ECCV 2022): box diem THAP thuong la vat bi che hoac mo, nen khong vut
bo ma dung de NOI DAI track da co neu trung vi tri; chi box diem CAO moi duoc MO track moi -> giu duoc
lua bi che ma khong tang bao nham (box thap le loi khong co track nao de bam).

Khac ByteTrack: camera co dinh va dam chay dung yen/lan cham -> ghep theo IoU noi rong (khong can
Kalman); va them TRE TAT (hold): track da xac nhan duoc giu `hold_s` giay sau lan cuoi co bang chung,
de vuot qua doan lua bi che HOAN TOAN vai giay (tia lua/qua'ng sang thoang qua).

Do (06/10/2026, video thu experiment6_cat_vung1): F1 dat box dung cho o gan nhu moi khung nhung diem
0.05-0.3 -> nguong 0.25 tung khung chi bat 13% khung sau giay 2.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

from ..common.boxes import Det, iou


@dataclass
class TrackCfg:
    high: float = 0.25         # diem toi thieu de MO track moi
    low: float = 0.05          # diem toi thieu de NOI DAI track da co
    confirm_n: int = 2         # so lan co box >= high trong confirm_s giay de XAC NHAN
    confirm_s: float = 1.0
    hold_s: float = 10.0       # giu track da xac nhan bao lau sau bang chung cuoi
    tent_hold_s: float = 1.0   # track chua xac nhan bi xoa sau bao lau khong co bang chung
    match_iou: float = 0.05    # ghep box voi track (noi rong `expand` lan truoc khi tinh IoU)
    expand: float = 1.5
    classes: tuple[int, ...] = (0,)  # lop tinh la "dam chay" (0 = lua; them 1 de tinh ca khoi)
    min_area: float = 0.0      # bo box nho hon ti le dien tich anh nay (luat khoi: khoi that phu vung lon)


@dataclass
class Track:
    tid: int
    cls: int
    box: Det
    born: float
    last: float
    high_times: list[float] = field(default_factory=list)
    confirmed: bool = False


def _grow(d: Det, k: float) -> Det:
    cx, cy, w, h = (d.x1 + d.x2) / 2, (d.y1 + d.y2) / 2, (d.x2 - d.x1) * k, (d.y2 - d.y1) * k
    return Det(d.cls, cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, d.score)


class FireTracker:
    def __init__(self, cfg: TrackCfg | None = None):
        self.cfg = cfg or TrackCfg()
        self.tracks: list[Track] = []
        self._next = 0

    def update(self, t: float, dets: Sequence[Det]) -> tuple[bool, list[Track]]:
        """Cap nhat voi box cua khung tai thoi diem t (giay). Tra ve (dang bao chay?, track xac nhan con song)."""
        c = self.cfg
        dets = sorted((d for d in dets if d.cls in c.classes and d.score >= c.low and d.area >= c.min_area),
                      key=lambda d: -d.score)
        used: set[int] = set()
        for d in dets:  # moi box ghep vao track trung nhat (cung lop), box cao truoc
            best, best_v = None, c.match_iou
            for tr in self.tracks:
                if tr.cls != d.cls or tr.tid in used:
                    continue
                v = iou(_grow(tr.box, c.expand), d)
                if v >= best_v:
                    best, best_v = tr, v
            if best is not None:
                used.add(best.tid)
                best.box, best.last = d, t
                if d.score >= c.high:
                    best.high_times.append(t)
            elif d.score >= c.high:  # chi box CAO moi mo track moi (ByteTrack)
                tr = Track(self._next, d.cls, d, born=t, last=t, high_times=[t])
                self._next += 1
                self.tracks.append(tr)
                used.add(tr.tid)
        for tr in self.tracks:
            tr.high_times = [x for x in tr.high_times if t - x <= max(c.confirm_s, c.hold_s)]
            if not tr.confirmed and sum(1 for x in tr.high_times if t - x <= c.confirm_s) >= c.confirm_n:
                tr.confirmed = True
        self.tracks = [tr for tr in self.tracks
                       if t - tr.last <= (c.hold_s if tr.confirmed else c.tent_hold_s)]
        alive = [tr for tr in self.tracks if tr.confirmed]
        return bool(alive), alive


def run_tracker(frames: Sequence[tuple[float, Sequence[Det]]], cfg: TrackCfg | None = None
                ) -> list[tuple[float, bool, list[Det]]]:
    """[(t, box)] theo thoi gian -> [(t, bao chay?, box cac track xac nhan — box noi suy = box cuoi)]."""
    trk = FireTracker(cfg)
    out = []
    for t, dets in frames:
        on, alive = trk.update(t, dets)
        out.append((t, on, [tr.box for tr in alive]))
    return out


def continuity(series: Sequence[tuple[float, bool]], start: float, end: float) -> dict:
    """Ti le khung trong [start, end] dang bao chay + doan mat bao dai nhat + thoi diem bao dau tien."""
    inside = [(t, on) for t, on in series if start <= t <= end]
    if not inside:
        return {"ti_le": float("nan"), "mat_dai_nhat_s": float("nan"), "bao_dau_s": None}
    gaps, gap_start, longest = 0, None, 0.0
    for t, on in inside:
        if not on and gap_start is None:
            gap_start = t
        if on and gap_start is not None:
            longest = max(longest, t - gap_start)
            gap_start = None
    if gap_start is not None:
        longest = max(longest, inside[-1][0] - gap_start)
    first = next((t for t, on in series if on), None)
    return {"ti_le": sum(on for _, on in inside) / len(inside), "mat_dai_nhat_s": longest, "bao_dau_s": first}
