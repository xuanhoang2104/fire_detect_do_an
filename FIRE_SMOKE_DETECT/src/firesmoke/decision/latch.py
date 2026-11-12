"""Chot bao dong: da Nguy hiem thi giu Nguy hiem cho toi khi NGUOI xac nhan.

Vi sao: "khong con thay lua" KHONG co nghia la het chay - khoi day che camera, lua lan ra ngoai
khung hinh, camera chuyen hong ngoai (model nhan lua kem), mat hinh vi chay dut day/mat wifi,
YOLO chap chon (video chay bep chi 29% khung co box). Thiet bi bao chay that cung chot bao dong
cho toi khi reset tay.

Boc NGOAI bo quyet dinh (simple bay gio, Tier 2 sau nay) -> doi bo quyet dinh khong mat tinh nang chot.

    Nguy hiem : chot tu luc bo ben trong bao Nguy hiem, ke ca khi sau do khong thay gi / mat hinh.
                ack() (nut "Da kiem tra - an toan") bo chot; neu van con lua -> bao lai ngay.
    Nghi ngo  : KHONG chot (den LED do, nang... dang bi bao nham, chot se ket canh bao nham cho toi khi
                co Tier 2) nhung giu them `suspicious_hold_sec` giay ke tu lan cuoi bo ben trong con danh gia nghi ngo.
"""

from __future__ import annotations

from firesmoke.decision.base import Decider, Decision, Level
from firesmoke.detection.yolo_detector import Detection


class LatchingDecider:
    def __init__(self, inner: Decider, latch_danger: bool = True, suspicious_hold_sec: float = 60.0):
        self.inner = inner
        self.latch_danger = latch_danger
        self.suspicious_hold_sec = suspicious_hold_sec
        self._clear()

    def _clear(self) -> None:
        self._latched = False
        self._last_seen: float | None = None   # lan cuoi co box lua/khoi (bat ky)
        self._last_alarm: float | None = None  # lan cuoi co box ma ben trong KHONG ket luan an toan
        self._out = Level.SAFE                 # muc da tra ra lan truoc

    def reset(self) -> None:
        """Nguon moi (video khac). Mat camera giua chung KHONG goi ham nay - chot phai giu."""
        self.inner.reset()
        self._clear()

    def ack(self) -> None:
        """Nguoi da kiem tra hien truong va xac nhan an toan."""
        self._clear()

    def update(self, timestamp: float, detections: list[Detection], frame=None) -> Decision | None:
        inner = self.inner.update(timestamp, detections, frame)
        observed = inner.level if inner is not None else None
        if detections:
            self._last_seen = timestamp
            # Tier 2 da ket luan An toan cho box nay (den LED, nang...) -> khong keo dai Nghi ngo
            if observed is None or observed >= Level.SUSPICIOUS:
                self._last_alarm = timestamp

        if observed is Level.DANGER and self.latch_danger:
            self._latched = True
        level = observed if observed is not None else Level.SAFE
        if self._latched:
            level = Level.DANGER
        elif (level < Level.SUSPICIOUS <= self._out and self._last_alarm is not None
              and timestamp - self._last_alarm < self.suspicious_hold_sec):
            level = Level.SUSPICIOUS

        if inner is None and level is Level.SAFE and self._out is Level.SAFE:
            return None  # chua du thong tin va khong co gi dang giu

        changed = level != self._out
        self._out = level
        reason = inner.reason if inner is not None else ""
        if self._latched and observed is not Level.DANGER:
            reason = "Đang chốt Nguy hiểm, chờ người xác nhận an toàn" + (f" (hiện tại: {reason})" if reason else "")
        elif level is Level.SUSPICIOUS and (observed is None or observed < Level.SUSPICIOUS):
            reason = f"Giữ Nghi ngờ {self.suspicious_hold_sec:g} s kể từ lần cuối bộ quyết định còn nghi ngờ"
        return Decision(
            level=level,
            fire_ratio=inner.fire_ratio if inner else 0.0,
            smoke_ratio=inner.smoke_ratio if inner else 0.0,
            samples=inner.samples if inner else 0,
            changed=changed,
            observed=observed,
            latched=self._latched,
            clear_for_sec=timestamp - self._last_seen if self._last_seen is not None else None,
            reason=reason,
        )
