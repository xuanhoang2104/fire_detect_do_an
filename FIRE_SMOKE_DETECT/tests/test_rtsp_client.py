"""Test cho RtspClient (Buoc 9).

    pytest tests/test_rtsp_client.py -v

Khong can camera that: tu tao 1 file video nho, moi khung hinh mang 1 do sang rieng de truy
vet khung nao duoc giu lai. Phan ket noi RTSP that duoc kiem chung bang scripts/test_camera.py
tren camera EZVIZ (ket qua ghi trong docs/12_camera_setup_report.md).
"""

from __future__ import annotations

import time

import cv2
import numpy as np
import pytest

from firesmoke.camera.rtsp_client import RtspClient, RtspConfig, looks_infrared, redact

SRC_FPS = 25
N_FRAMES = 50  # 2 giay video


@pytest.fixture
def video_file(tmp_path):
    path = tmp_path / "test.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), SRC_FPS, (160, 120))
    for i in range(N_FRAMES):
        writer.write(np.full((120, 160, 3), i * 5, dtype=np.uint8))
    writer.release()
    return path


class TestRtspConfig:
    def test_chuoi_so_thanh_chi_so_webcam(self):
        assert RtspConfig(source="0").source == 0

    def test_nhan_dien_loai_nguon(self):
        assert RtspConfig(source="rtsp://a:b@1.2.3.4:554/H.264").is_rtsp
        assert RtspConfig(source=0).is_live and not RtspConfig(source=0).is_rtsp
        assert not RtspConfig(source="video.mp4").is_live


class TestRedact:
    def test_an_mat_khau(self):
        out = redact("rtsp://admin:Bi%40Mat123@192.168.1.8:554/H.264")
        assert "Bi%40Mat123" not in out
        assert out == "rtsp://admin:***@192.168.1.8:554/H.264"

    def test_khong_doi_nguon_khong_co_mat_khau(self):
        assert redact(0) == "0"
        assert redact("data/video.mp4") == "data/video.mp4"


class TestFileSource:
    def test_seek_doc_tiep_tu_giay_t_va_timestamp_dung(self, video_file):
        """Tua toi 1,2 s (khung 30): stream moi bat dau tu khung 30, timestamp = 1,2 s; vuot cuoi -> khung cuoi."""
        cfg = RtspConfig(source=str(video_file), target_fps=SRC_FPS, frame_size=None)
        with RtspClient(cfg) as client:
            first = next(iter(client.stream()))
            assert first[1] == 0.0
            assert client.seek(1.2) == pytest.approx(1.2)
            items = list(client.stream())
            assert items[0][1] == pytest.approx(1.2)
            assert len(items) == N_FRAMES - 30
            assert abs(float(items[0][0].mean()) - 30 * 5) < 6   # do sang = so thu tu khung x 5
            assert client.seek(999) == pytest.approx((N_FRAMES - 1) / SRC_FPS)

    def test_seek_nguon_truc_tiep_bao_loi(self):
        with pytest.raises(ValueError):
            RtspClient(RtspConfig(source=0)).seek(1.0)

    def test_bo_khung_dung_target_fps(self, video_file):
        """25 fps goc, muc tieu 5 fps -> giu 1 trong 5 khung -> 10 khung trong 2 giay."""
        cfg = RtspConfig(source=str(video_file), target_fps=5, frame_size=None)
        with RtspClient(cfg) as client:
            items = list(client.stream())
        assert len(items) == N_FRAMES // 5

    def test_timestamp_theo_thoi_gian_trong_video(self, video_file):
        """File doc rat nhanh, nhung timestamp phai la thoi diem trong video (0, 0.2, 0.4...)."""
        cfg = RtspConfig(source=str(video_file), target_fps=5, frame_size=None)
        with RtspClient(cfg) as client:
            stamps = [ts for _, ts in client.stream()]
        assert stamps[:3] == pytest.approx([0.0, 0.2, 0.4], abs=1e-6)

    def test_resize(self, video_file):
        cfg = RtspConfig(source=str(video_file), target_fps=25, frame_size=(64, 48))
        with RtspClient(cfg) as client:
            frame, _ = next(iter(client.stream()))
        assert frame.shape == (48, 64, 3)
        assert client.source_resolution == (160, 120)

    def test_het_file_thi_dung_khong_bao_loi(self, video_file):
        cfg = RtspConfig(source=str(video_file), target_fps=25, frame_size=None)
        with RtspClient(cfg) as client:
            assert len(list(client.stream())) == N_FRAMES

    def test_file_khong_ton_tai_bao_loi_ngay(self, tmp_path):
        cfg = RtspConfig(source=str(tmp_path / "khong_co.mp4"))
        with RtspClient(cfg) as client, pytest.raises(ConnectionError):
            next(iter(client.stream()))

    def test_close_dung_stream(self, video_file):
        cfg = RtspConfig(source=str(video_file), target_fps=25, frame_size=None)
        client = RtspClient(cfg)
        count = 0
        for _ in client.stream():
            count += 1
            if count == 3:
                client.close()
        assert count == 3


class TestStale:
    def test_qua_lau_khong_co_khung_hinh_moi(self, video_file):
        cfg = RtspConfig(source=str(video_file), frame_size=None, stale_frame_timeout_sec=0.05)
        with RtspClient(cfg) as client:
            assert not client.is_stale()  # chua mo -> chua the "cu"
            next(iter(client.stream()))
            assert not client.is_stale()
            time.sleep(0.1)
            assert client.is_stale()


class TestRtspReconnect:
    def test_het_so_lan_thu_thi_bao_loi_va_khong_lo_mat_khau(self):
        """Cong 1 tren may nay khong co dich vu -> mo that bai -> thu lai dung 1 lan roi bao loi."""
        cfg = RtspConfig(source="rtsp://admin:MatKhauBiMat@127.0.0.1:1/H.264",
                         reconnect_interval_sec=0.01, stale_frame_timeout_sec=1.0,
                         max_reconnect_attempts=1)
        with RtspClient(cfg) as client, pytest.raises(ConnectionError) as exc_info:
            next(iter(client.stream()))
        assert "MatKhauBiMat" not in str(exc_info.value)


class TestLooksInfrared:
    def test_anh_xam_la_hong_ngoai(self):
        gray = np.random.default_rng(0).integers(0, 255, (120, 160), dtype=np.uint8)
        assert looks_infrared(np.stack([gray] * 3, axis=-1))

    def test_anh_mau_khong_phai_hong_ngoai(self):
        frame = np.zeros((120, 160, 3), dtype=np.uint8)
        frame[..., 2] = 200  # do
        frame[..., 1] = 100
        assert not looks_infrared(frame)
