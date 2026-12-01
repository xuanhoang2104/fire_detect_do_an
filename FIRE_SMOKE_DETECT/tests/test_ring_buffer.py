"""Test cho ring buffer (Buoc 5).

    pytest tests/test_ring_buffer.py -v

Dung khung hinh gia (mang NumPy nho, moi khung mang 1 gia tri rieng de phan biet)
de kiem tra dung logic gioi han thoi gian va chong loi alias bo nho.
"""

from __future__ import annotations

import numpy as np

from firesmoke.camera.ring_buffer import RingBuffer, RingBufferConfig, TriggeredClipRecorder


def _make_frame(value: int) -> np.ndarray:
    return np.full((4, 4, 3), fill_value=value % 256, dtype=np.uint8)


class TestRingBuffer:
    def test_bo_dem_rong_luc_dau(self):
        ring = RingBuffer(RingBufferConfig())
        assert ring.get_pre_trigger_frames() == []
        assert ring.latest_frame() is None

    def test_giu_dung_khoang_thoi_gian_pre_trigger(self):
        """Day 10 giay du lieu (fps=10), pre_trigger_sec=4 -> chi con ~4 giay gan nhat."""
        cfg = RingBufferConfig(pre_trigger_sec=4.0, post_trigger_sec=6.0, max_frames=1000)
        ring = RingBuffer(cfg)
        fps = 10.0

        for i in range(100):  # 0.0 -> 9.9 giay
            ring.push(_make_frame(i), timestamp=i / fps)

        frames = ring.get_pre_trigger_frames()
        # Khung hinh cuoi cung o t=9.9, cutoff = 9.9 - 4.0 = 5.9. Khung tai dung t=5.9
        # (i=59) thoa "t < cutoff" la SAI (5.9 khong nho hon 5.9) nen van duoc giu.
        assert len(frames) == 41
        assert frames[0][0, 0, 0] == 59
        assert frames[-1][0, 0, 0] == 99

    def test_khong_bi_alias_bo_nho(self):
        """Moi khung hinh trong bo dem phai doc lap, khong cung tro ve 1 vung nho."""
        ring = RingBuffer(RingBufferConfig(pre_trigger_sec=10.0, max_frames=1000))
        shared_frame = np.zeros((4, 4, 3), dtype=np.uint8)

        for i in range(5):
            shared_frame[:] = i  # gia lap OpenCV tai su dung cung 1 buffer
            ring.push(shared_frame, timestamp=i)

        values = [f[0, 0, 0] for f in ring.get_pre_trigger_frames()]
        assert values == [0, 1, 2, 3, 4]  # khong phai [4, 4, 4, 4, 4]

    def test_gioi_han_theo_so_luong_max_frames(self):
        """fps tang dot bien -> deque(maxlen=...) van chan tran bo nho."""
        cfg = RingBufferConfig(pre_trigger_sec=1000.0, max_frames=5)  # thoi gian rat rong
        ring = RingBuffer(cfg)

        for i in range(20):
            ring.push(_make_frame(i), timestamp=i)

        assert len(ring.get_pre_trigger_frames()) == 5

    def test_latest_frame_la_khung_moi_nhat(self):
        ring = RingBuffer(RingBufferConfig())
        for i in range(5):
            ring.push(_make_frame(i), timestamp=i)
        assert ring.latest_frame()[0, 0, 0] == 4

    def test_clear_xoa_sach(self):
        ring = RingBuffer(RingBufferConfig())
        ring.push(_make_frame(1), timestamp=0.0)
        ring.clear()
        assert ring.get_pre_trigger_frames() == []
        assert ring.latest_frame() is None


class TestTriggeredClipRecorder:
    def test_clip_bat_dau_tu_pre_trigger_ket_thuc_dung_post_trigger(self):
        """Kich hoat o giay 10 -> clip phai bat dau tu giay 6 (dung tieu chi Buoc 5)."""
        cfg = RingBufferConfig(pre_trigger_sec=4.0, post_trigger_sec=6.0, max_frames=1000)
        ring = RingBuffer(cfg)
        recorder = TriggeredClipRecorder(cfg)
        fps = 10.0

        for i in range(200):  # 0 -> 19.9 giay
            t = i / fps
            frame = _make_frame(i)
            ring.push(frame, t)

            if i == 100:  # dung t = 10.0 giay
                recorder.start(ring, trigger_time=t)
            elif i > 100 and not recorder.is_complete():
                recorder.add_frame(frame, t)

        clip = recorder.get_clip()
        assert clip[0][0, 0, 0] == 60  # giay 6.0
        assert clip[-1][0, 0, 0] == 160  # giay 16.0 = 10.0 + post_trigger_sec
        assert len(clip) == 101

    def test_khong_bi_alias_o_ca_pre_va_post(self):
        cfg = RingBufferConfig(pre_trigger_sec=2.0, post_trigger_sec=2.0, max_frames=1000)
        ring = RingBuffer(cfg)
        recorder = TriggeredClipRecorder(cfg)

        for i in range(5):
            ring.push(_make_frame(i), timestamp=i)
        recorder.start(ring, trigger_time=4)

        for i in range(5, 8):
            recorder.add_frame(_make_frame(i), timestamp=i)

        values = [f[0, 0, 0] for f in recorder.get_clip()]
        assert values == sorted(set(values))  # tang dan, khong trung lap gia tri
