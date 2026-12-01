"""Ring buffer: giu lai video TRUOC thoi diem canh bao.

BUOC: 5

VI SAO CAN (day la tinh nang rat "an diem" khi demo):
    Khi he thong bao chay va gui anh qua Zalo, nguoi dung nhan duoc anh tai thoi diem
    da phat hien. Nhung ho thuong muon biet: truoc do vai giay da xay ra chuyen gi?
    Bat dau chay tu dau? Ai vua di qua?

    Ring buffer luon giu san 3-5 giay gan nhat trong bo nho. Khi co canh bao,
    ghep doan da luu + doan tiep theo -> clip co ca TRUOC va SAU su kien.

    Khong the quay lai qua khu de ghi, nen bat buoc phai luon luon ghi san.

⚠️ BO NHO: 150 khung hinh x 640x384x3 byte ≈ 110 MB. Chap nhan duoc voi 1 camera.
Neu mo rong nhieu camera phai tinh lai, hoac luu anh da nen thay vi mang tho.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

import numpy as np


@dataclass
class RingBufferConfig:
    """Doc tu configs/camera.yaml muc ring_buffer."""

    pre_trigger_sec: float = 4.0
    post_trigger_sec: float = 6.0
    max_frames: int = 150


class RingBuffer:
    """Bo dem vong giu cac khung hinh gan nhat.

    "Vong" nghia la khi day, khung hinh moi tu dong day khung hinh cu nhat ra.
    GOI Y: collections.deque(maxlen=N) lam san viec do.

    CHU Y: can gioi han theo CA HAI:
      - Theo thoi gian (pre_trigger_sec): dam bao dung y nghia "4 giay gan nhat"
      - Theo so luong (max_frames): chan tran bo nho neu fps bat ngo tang cao
    """

    def __init__(self, config: RingBufferConfig):
        self._config = config
        # Moi phan tu: (timestamp, frame). maxlen chan tran bo nho theo SO LUONG;
        # thoi gian (pre_trigger_sec) duoc tu kiem soat rieng trong push().
        self._buffer: deque[tuple[float, np.ndarray]] = deque(maxlen=config.max_frames)

    def push(self, frame: np.ndarray, timestamp: float) -> None:
        """Them khung hinh moi, tu dong bo khung hinh cu hon pre_trigger_sec.

        ⚠️ LUU BAN SAO hay LUU THAM CHIEU?
        OpenCV co the tai su dung cung mot vung nho cho khung hinh tiep theo.
        Neu chi luu tham chieu, cac khung hinh trong bo dem co the cung tro ve
        mot anh duy nhat -> clip xuat ra toan anh giong nhau.
        Kiem tra dieu nay khi test: xuat clip ra xem cac khung hinh co khac nhau khong.
        Neu giong nhau -> dung frame.copy() khi luu.
        """
        self._buffer.append((timestamp, frame.copy()))

        # deque(maxlen=...) da tu dong loai theo SO LUONG khi day. O day loai them
        # theo THOI GIAN: bo cac khung hinh qua cu so voi khung hinh moi nhat.
        cutoff = timestamp - self._config.pre_trigger_sec
        while self._buffer and self._buffer[0][0] < cutoff:
            self._buffer.popleft()

    def get_pre_trigger_frames(self) -> list[np.ndarray]:
        """Lay cac khung hinh dang giu (doan TRUOC su kien)."""
        return [frame for _, frame in self._buffer]

    def latest_frame(self) -> np.ndarray | None:
        """Khung hinh moi nhat (dung lam anh hien truong gui Zalo). None neu bo dem rong."""
        if not self._buffer:
            return None
        return self._buffer[-1][1]

    def clear(self) -> None:
        """Xoa bo dem."""
        self._buffer.clear()


class TriggeredClipRecorder:
    """Sau khi co canh bao, ghi tiep post_trigger_sec roi xuat clip hoan chinh.

    LUONG HOAT DONG:
        start(ring_buffer)  -> chep lai doan pre-trigger dang co
        add_frame(...)      -> tiep tuc them khung hinh moi
        is_complete()       -> da du post_trigger_sec chua?
        get_clip()          -> tra ve toan bo (pre + post) de ghi ra file

    ⚠️ Phai ghi clip o LUONG KHAC (thread rieng) hoac ghi khong dong bo.
    Ghi file video ngay trong vong lap xu ly se lam nghen luong chinh
    va bo lo khung hinh trong luc do - dung luc quan trong nhat.
    """

    def __init__(self, config: RingBufferConfig):
        self._config = config
        self._frames: list[np.ndarray] = []
        self._trigger_time: float | None = None
        self._done = False

    def start(self, ring_buffer: RingBuffer, trigger_time: float) -> None:
        """Chep lai doan pre-trigger dang co trong ring_buffer tai thoi diem bao dong.

        Cac khung hinh lay tu ring_buffer.get_pre_trigger_frames() da duoc RingBuffer
        tu copy() luc push() roi, nen o day khong can copy() lai lan nua.
        """
        self._frames = list(ring_buffer.get_pre_trigger_frames())
        self._trigger_time = trigger_time
        self._done = False

    def add_frame(self, frame: np.ndarray, timestamp: float) -> None:
        """Them 1 khung hinh SAU trigger. Danh dau hoan tat khi du post_trigger_sec."""
        self._frames.append(frame.copy())
        if timestamp - self._trigger_time >= self._config.post_trigger_sec:
            self._done = True

    def is_complete(self) -> bool:
        return self._done

    def get_clip(self) -> list[np.ndarray]:
        """Toan bo clip (pre + post), theo dung thu tu thoi gian."""
        return self._frames
