"""Bo quyet dinh TAM thoi khi chua co Tier 2: dem ti le khung co lua/khoi trong cua so truot.

Vi sao cong don theo thoi gian thay vi xet tung khung: box lua/khoi luc co luc mat
(video chay bep: chi 29% khung co box lua du chay lon - docs/04, Nhan dinh 14).

    Nghi ngo   : khung co lua HOAC khoi >= suspicious_ratio cua cua so
    Nguy hiem  : khung co lua >= danger_fire_ratio, giu lien tuc them (danger_windows - 1) cua so
    Ha muc     : chi khi dieu kien muc hien tai sai lien tuc release_windows cua so (chong nhay muc)

HAN CHE: den LED do, nang qua rem, nhang van gay Nghi ngo vi YOLO bao nham 42-88% khung
tren cac canh nay - loai chung la viec cua Tier 2.
"""

from __future__ import annotations

from collections import deque

from firesmoke.decision.base import Decision, Level
from firesmoke.detection.yolo_detector import Detection


class SimpleDecider:
    def __init__(
        self,
        window_sec: float = 4.0,
        min_samples: int = 8,
        suspicious_ratio: float = 0.3,
        danger_fire_ratio: float = 0.6,
        danger_windows: int = 2,
        release_windows: int = 2,
    ):
        self.window_sec = window_sec
        self.min_samples = min_samples
        self.suspicious_ratio = suspicious_ratio
        self.danger_fire_ratio = danger_fire_ratio
        self.danger_hold_sec = max(0, danger_windows - 1) * window_sec
        self.release_sec = release_windows * window_sec
        self.reset()

    def reset(self) -> None:
        self._samples: deque[tuple[float, bool, bool]] = deque()
        self._n_fire = 0
        self._n_smoke = 0
        self._level = Level.SAFE
        self._danger_since: float | None = None  # dieu kien Nguy hiem dung tu luc nao
        self._below_since: float | None = None   # dieu kien muc hien tai sai tu luc nao

    def update(self, timestamp: float, detections: list[Detection], frame=None) -> Decision | None:
        """frame: khong dung (bo quyet dinh tam chi dem box) - nhan de cung giao dien voi Tier 2."""
        if self._samples and not 0 <= timestamp - self._samples[-1][0] <= self.window_sec:
            # thoi gian chay lui = nguon moi (video khac); khoang trong > 1 cua so = mat hinh
            # (camera mat ket noi) -> bo dem cu khong con y nghia, lam lai tu dau
            self.reset()

        has_fire = any(d.cls_name == "fire" for d in detections)
        has_smoke = any(d.cls_name == "smoke" for d in detections)
        self._samples.append((timestamp, has_fire, has_smoke))
        self._n_fire += has_fire
        self._n_smoke += has_smoke
        while self._samples[0][0] <= timestamp - self.window_sec:
            _, f, s = self._samples.popleft()
            self._n_fire -= f
            self._n_smoke -= s

        n = len(self._samples)
        if n < self.min_samples:
            return None
        fire_ratio, smoke_ratio = self._n_fire / n, self._n_smoke / n

        if fire_ratio >= self.danger_fire_ratio:
            if self._danger_since is None:
                self._danger_since = timestamp
        else:
            self._danger_since = None

        if self._danger_since is not None and timestamp - self._danger_since >= self.danger_hold_sec:
            target = Level.DANGER
        elif max(fire_ratio, smoke_ratio) >= self.suspicious_ratio:
            target = Level.SUSPICIOUS
        else:
            target = Level.SAFE

        previous = self._level
        if target >= self._level:
            self._level = target  # len muc ngay, khong tre
            self._below_since = None
        else:
            if self._below_since is None:
                self._below_since = timestamp
            if timestamp - self._below_since >= self.release_sec:
                self._level = target
                self._below_since = None

        reason = (f"{fire_ratio:.0%} khung có lửa, {smoke_ratio:.0%} khung có khói "
                  f"trong {self.window_sec:g} s gần nhất")
        return Decision(self._level, fire_ratio, smoke_ratio, n, changed=self._level != previous, reason=reason)
