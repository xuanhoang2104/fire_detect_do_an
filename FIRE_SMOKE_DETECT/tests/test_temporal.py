"""Test cho dac trung thoi gian (Buoc 7).

    pytest tests/test_temporal.py -v

⚠️ CHAY TEST NAY TRUOC KHI SANG BUOC 8.
Neu ham tinh tan so sai, moi thu xay tren no (he mo, danh gia, ket luan bao cao)
deu sai theo - va rat kho phat hien vi khong co gi bao loi.

Y TUONG: tao tin hieu nhan tao da biet truoc dap an (sin 5 Hz), kiem tra ham
co tra ve dung 5 Hz khong. Video that thi khong biet dap an dung la bao nhieu,
nen khong dung de kiem tra tinh dung dan cua thuat toan duoc.
"""

from __future__ import annotations

import numpy as np
import pytest

from firesmoke.temporal.features import (
    compute_flicker_frequency,
    compute_persistence,
    compute_spread_rate,
)
from firesmoke.temporal.window import DetectionSample


def make_samples(
    n: int,
    fps: float,
    freq_hz: float,
    area_start: float = 0.05,
    area_growth_per_sample: float = 0.0,
    detected_pattern: list[bool] | None = None,
) -> list[DetectionSample]:
    """Tao chuoi mau nhan tao voi tan so nhap nhay biet truoc.

    Do sang dao dong theo: 128 + 20 * sin(2*pi*freq*t)
    """
    samples = []
    for i in range(n):
        t = i / fps
        intensity = 128 + 20 * np.sin(2 * np.pi * freq_hz * t)
        detected = detected_pattern[i] if detected_pattern else True
        samples.append(
            DetectionSample(
                timestamp=t,
                detected=detected,
                confidence=0.8 if detected else 0.0,
                bbox_area_ratio=area_start + area_growth_per_sample * i if detected else 0.0,
                mean_intensity=float(intensity),
            )
        )
    return samples


class TestFlickerFrequency:
    def test_phat_hien_dung_tan_so_5hz(self):
        """Tin hieu sin 5 Hz -> phai tra ve xap xi 5.

        ⚠️ Do phan giai tan so cua FFT = fps / so_mau. Voi 90 mau o 30fps
        thi moi vach cach nhau 0.33 Hz -> khong the doi chinh xac tuyet doi.
        Cho phep sai so trong khoang +-1 Hz la hop ly.

        NEU TEST NAY FAIL, kiem tra theo thu tu:
          1. Da tru trung binh truoc khi FFT chua? (khong tru -> dinh o tan so 0 at het)
          2. Tham so d cua np.fft.rfftfreq co dung 1.0/fps khong?
          3. Co loc dung dai [min_hz, max_hz] khong?
        """
        samples = make_samples(n=90, fps=30.0, freq_hz=5.0)
        freq = compute_flicker_frequency(samples, fps=30.0)
        assert 4.0 <= freq <= 6.0

    def test_tin_hieu_khong_dao_dong(self):
        """Do sang khong doi (den LED) -> tan so phai gan 0 hoac khong nam trong dai lua."""
        samples = make_samples(n=60, fps=30.0, freq_hz=0.0)
        freq = compute_flicker_frequency(samples, fps=30.0, min_hz=1.0, max_hz=15.0)
        assert freq < 2.0

    def test_qua_it_mau_tra_ve_0(self):
        """Duoi 4 mau thi khong du de tinh FFT -> tra ve 0, khong duoc bao loi."""
        samples = make_samples(n=3, fps=30.0, freq_hz=5.0)
        assert compute_flicker_frequency(samples, fps=30.0) == 0.0

    @pytest.mark.parametrize("freq", [2.0, 5.0, 8.0])
    def test_nhieu_tan_so_khac_nhau(self, freq):
        samples = make_samples(n=150, fps=30.0, freq_hz=freq)
        result = compute_flicker_frequency(samples, fps=30.0)
        assert abs(result - freq) <= 1.5

    def test_gioi_han_nyquist(self):
        """⚠️ Test the hien mot GIOI HAN VAT LY, khong phai loi cua code.

        Tin hieu 12 Hz nhung chi lay mau 10 fps -> khong the do dung duoc
        (chi do duoc toi da fps/2 = 5 Hz).

        Y NGHIA THUC TE: neu he thong chay 10 fps thi KHONG THE phat hien
        nhap nhay tren 5 Hz, du cau hinh ghi max_hz = 15.
        Day la ly do phai can nhac ky target_fps trong configs/camera.yaml,
        va la mot chi tiet dang viet vao bao cao.
        """
        samples = make_samples(n=100, fps=10.0, freq_hz=12.0)
        freq = compute_flicker_frequency(samples, fps=10.0, min_hz=1.0, max_hz=15.0)
        assert freq <= 5.0


class TestSpreadRate:
    def test_dien_tich_tang_cho_spread_duong(self):
        samples = make_samples(n=30, fps=10.0, freq_hz=0.0, area_growth_per_sample=0.01)
        assert compute_spread_rate(samples) > 0

    def test_dien_tich_khong_doi_cho_spread_gan_0(self):
        """Nhang ban tho: kich thuoc khong doi -> khong lan rong."""
        samples = make_samples(n=30, fps=10.0, freq_hz=0.0, area_growth_per_sample=0.0)
        assert compute_spread_rate(samples) < 0.01

    def test_ket_qua_nam_trong_khoang_0_1(self):
        """He mo dinh nghia mien [0, 1] -> gia tri vuot ra ngoai se lam sai ham thanh vien."""
        samples = make_samples(n=30, fps=10.0, freq_hz=0.0, area_growth_per_sample=0.5)
        assert 0.0 <= compute_spread_rate(samples) <= 1.0


class TestPersistence:
    def test_tat_ca_deu_phat_hien(self):
        samples = make_samples(n=10, fps=10.0, freq_hz=5.0)
        assert compute_persistence(samples) == 1.0

    def test_mot_nua_phat_hien(self):
        pattern = [True, False] * 5
        samples = make_samples(n=10, fps=10.0, freq_hz=5.0, detected_pattern=pattern)
        assert compute_persistence(samples) == 0.5

    def test_danh_sach_rong(self):
        assert compute_persistence([]) == 0.0
