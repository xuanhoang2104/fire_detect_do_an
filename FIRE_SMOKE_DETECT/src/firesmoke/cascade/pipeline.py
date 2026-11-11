"""Pipeline: Tier 0 -> Tier 1 -> bo quyet dinh 3 muc.

BUOC: 9
CHAY QUA: scripts/run_pipeline.py (hoac app: scripts/run_app.py)

LUONG XU LY 1 KHUNG HINH:

    khung hinh moi
        +--> TIER 0 (moi khung)
                khong kich hoat -> coi nhu "khong thay gi" (danh sach phat hien rong)
                kich hoat       -> TIER 1 (YOLO)
        +--> bo quyet dinh (simple bay gio, Tier 2 sau nay) nhan ket qua cua MOI khung
                chua du mau -> decision = None ("chua du thong tin", KHAC "an toan")
                muc thay doi -> goi on_alert(result)

Vi sao khung Tier 0 khong kich hoat van dua vao bo quyet dinh: neu bo qua, cua so truot
chi con cac khung "dang ngo" -> ti le lua/khoi bi thoi phong.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from firesmoke.decision.base import Decider, Decision, Level
from firesmoke.detection.yolo_detector import Detection


@dataclass
class CascadeResult:
    """Ket qua xu ly 1 khung hinh, kem thoi gian tung tang (do do tre)."""

    timestamp: float
    gate_triggered: bool
    detections: list[Detection] = field(default_factory=list)
    decision: Decision | None = None  # None = chua du thong tin ket luan
    tier0_ms: float = 0.0
    tier1_ms: float = 0.0
    tier2_ms: float = 0.0

    @property
    def total_ms(self) -> float:
        return self.tier0_ms + self.tier1_ms + self.tier2_ms

    @property
    def level(self) -> Level | None:
        return self.decision.level if self.decision else None


class CascadePipeline:
    """Dieu phoi cac tang. KHONG tu gui canh bao - chi goi `on_alert(result)` khi muc thay doi
    (danh gia hang loat dung pipeline ma khong gui tin that; doi kenh canh bao khong phai sua day)."""

    def __init__(self, edge_gate, yolo_detector, decider: Decider,
                 on_alert: Callable[[CascadeResult], None] | None = None):
        self.edge_gate = edge_gate
        self.yolo_detector = yolo_detector
        self.decider = decider
        self.on_alert = on_alert
        self._reset_stats()

    def _reset_stats(self) -> None:
        self._stats = {"total_frames": 0, "tier0_triggers": 0, "tier1_runs": 0, "tier2_evaluations": 0}
        self._ms = {"tier0": 0.0, "tier1": 0.0, "tier2": 0.0}

    def process_frame(self, frame_bgr: np.ndarray, timestamp: float) -> CascadeResult:
        t0 = time.perf_counter()
        triggered = bool(self.edge_gate.process(frame_bgr).triggered)
        t1 = time.perf_counter()
        detections = self.yolo_detector.detect(frame_bgr) if triggered else []
        t2 = time.perf_counter()
        decision = self.decider.update(timestamp, detections, frame_bgr)
        t3 = time.perf_counter()
        own = getattr(self.decider, "own_detections", None)
        if own is not None:   # bo quyet dinh tu phat hien (he thong nhom v2): ve box cua no, Tier 0 cua no
            detections, triggered = list(own), bool(getattr(self.decider, "own_awake", True))

        result = CascadeResult(timestamp, triggered, detections, decision,
                               (t1 - t0) * 1000, (t2 - t1) * 1000, (t3 - t2) * 1000)
        s = self._stats
        s["total_frames"] += 1
        s["tier0_triggers"] += triggered
        s["tier1_runs"] += triggered
        s["tier2_evaluations"] += decision is not None
        self._ms["tier0"] += result.tier0_ms
        self._ms["tier1"] += result.tier1_ms
        self._ms["tier2"] += result.tier2_ms

        if decision is not None and decision.changed and self.on_alert is not None:
            self.on_alert(result)
        return result

    def get_stats(self) -> dict:
        """Thong ke tich luy. compute_saved = phan khung KHONG phai chay YOLO nho Tier 0."""
        s = dict(self._stats)
        n = s["total_frames"]
        s["wakeup_rate"] = s["tier0_triggers"] / n if n else 0.0
        s["compute_saved"] = 1 - s["tier1_runs"] / n if n else 0.0
        s["mean_tier0_ms"] = self._ms["tier0"] / n if n else 0.0
        s["mean_tier1_ms"] = self._ms["tier1"] / s["tier1_runs"] if s["tier1_runs"] else 0.0
        s["mean_total_ms"] = sum(self._ms.values()) / n if n else 0.0
        return s

    def reset(self) -> None:
        """Xoa toan bo trang thai - BAT BUOC goi giua cac video khi danh gia hang loat."""
        self.edge_gate.reset()
        self.decider.reset()
        self._reset_stats()
