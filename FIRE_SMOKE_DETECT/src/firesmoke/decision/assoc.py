"""Moc so sanh: lien ket theo thoi gian kieu bai AAIML 2027 (Tier 2 cua bai: ByteTrack don gian hoa).

BUOC: Tier 2 - S5 (thiet ke: docs/21_thiet_ke_tier2.md muc 10, phien ban B)
DUNG: decision.backend: assoc (chi de DANH GIA, so voi Tier 2 logic mo cua do an)

Cach quyet dinh cua bai (muc III-D):
    - box diem >= l (extend_conf) duoc noi vao vet; chi box >= h (start_conf) tinh vao xac nhan
    - vet XAC NHAN khi co >= n box diem >= h trong 1 s -> bao dong
    - giu bao dong H giay (hold_sec) sau box cuoi cua vet da xac nhan
    - CHI lop fire duoc bao dong; chi co 2 muc (An toan / Nguy hiem)
Diem yeu (du doan, can do o S6-S8): nen ban tho dung yen, YOLO bat on dinh -> bi xac nhan -> bao chay.
"""

from __future__ import annotations

import numpy as np

from firesmoke.decision.base import Decision, Level
from firesmoke.detection.yolo_detector import Detection
from firesmoke.temporal.tracker import TrackAssociator


class AssocDecider:
    def __init__(self, start_conf: float = 0.4, extend_conf: float = 0.25, confirm_n: int = 3,
                 confirm_sec: float = 1.0, hold_sec: float = 3.0):
        self.start_conf = start_conf
        self.extend_conf = extend_conf
        self.confirm_n = confirm_n
        self.confirm_sec = confirm_sec
        self.hold_sec = hold_sec
        # tracker chi dung de noi box; xac nhan theo diem tin cay tu tinh ben duoi
        self.assoc = TrackAssociator(confirm_n=1, confirm_sec=confirm_sec, drop_sec=hold_sec)
        self.reset()

    def reset(self) -> None:
        self.assoc.reset()
        self._confirmed: set[int] = set()
        self._alarm_until = -np.inf
        self._alarm_track: int | None = None
        self._level = Level.SAFE
        self._last_t: float | None = None

    def update(self, timestamp: float, detections: list[Detection], frame=None) -> Decision:
        if self._last_t is not None and timestamp < self._last_t:
            self.reset()
        self._last_t = timestamp
        fires = [d for d in detections if d.cls_name == "fire" and d.confidence >= self.extend_conf]
        h, w = frame.shape[:2] if frame is not None else (1, 1)
        tracks = self.assoc.update(timestamp, fires, (h, w))
        for tr in tracks:
            strong = [s for s in tr.samples_between(timestamp - self.confirm_sec, timestamp)
                      if s.detected and s.conf >= self.start_conf]
            if len(strong) >= self.confirm_n:
                self._confirmed.add(tr.id)
            if tr.id in self._confirmed and tr.samples[-1].detected:
                self._alarm_until = timestamp + self.hold_sec
                self._alarm_track = tr.id
        self._confirmed &= {tr.id for tr in tracks}

        level = Level.DANGER if timestamp < self._alarm_until else Level.SAFE
        if level is Level.DANGER:
            reason = (f"Nguy hiểm (kiểu AAIML): vệt lửa #{self._alarm_track} xác nhận ≥ {self.confirm_n} box "
                      f"tin cậy ≥ {self.start_conf:g} trong {self.confirm_sec:g} s, giữ {self.hold_sec:g} s")
        else:
            reason = "Không có vệt lửa đã xác nhận (kiểu AAIML)"
        changed = level != self._level
        self._level = level
        has_fire = any(d.cls_name == "fire" for d in detections)
        has_smoke = any(d.cls_name == "smoke" for d in detections)
        return Decision(level, float(has_fire), float(has_smoke), 1, changed=changed, reason=reason)
