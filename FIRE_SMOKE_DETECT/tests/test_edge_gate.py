"""Test cho Tier 0 (Buoc 3).

    pytest tests/test_edge_gate.py -v

Dung anh nhan tao de kiem tra tinh dung dan cua tung nhanh.
Video that dung de kiem tra hanh vi tong the (chay scripts/run_edge_gate.py),
con test tu dong nay kiem tra tung ham co tinh dung cong thuc khong.
"""

from __future__ import annotations

import numpy as np

from firesmoke.edge_gate.color_mask import mask_area_ratio
from firesmoke.edge_gate.frame_diff import compute_motion_ratio


class TestFrameDiff:
    def test_hai_anh_giong_het_nhau(self):
        """Khong co thay doi -> ti le chuyen dong = 0."""
        img = np.full((100, 100), 128, dtype=np.uint8)
        assert compute_motion_ratio(img, img.copy(), threshold=25) == 0.0

    def test_thay_doi_toan_bo(self):
        """Toan bo anh doi tu den sang trang -> ti le = 1."""
        a = np.zeros((100, 100), dtype=np.uint8)
        b = np.full((100, 100), 255, dtype=np.uint8)
        assert compute_motion_ratio(a, b, threshold=25) == 1.0

    def test_thay_doi_mot_phan_tu(self):
        """Doi 1/4 dien tich -> ti le xap xi 0.25."""
        a = np.zeros((100, 100), dtype=np.uint8)
        b = a.copy()
        b[:50, :50] = 255
        assert abs(compute_motion_ratio(a, b, threshold=25) - 0.25) < 0.01

    def test_thay_doi_nho_hon_nguong_bi_bo_qua(self):
        """Chenh lech 10 < nguong 25 -> khong tinh la chuyen dong.

        Y NGHIA: giup bo qua nhieu cam bien cua camera dan dung trong dieu kien thieu sang.
        """
        a = np.full((100, 100), 100, dtype=np.uint8)
        b = np.full((100, 100), 110, dtype=np.uint8)
        assert compute_motion_ratio(a, b, threshold=25) == 0.0


class TestMaskAreaRatio:
    def test_mat_na_rong(self):
        assert mask_area_ratio(np.zeros((100, 100), dtype=np.uint8)) == 0.0

    def test_mat_na_day(self):
        assert mask_area_ratio(np.full((100, 100), 255, dtype=np.uint8)) == 1.0


class TestGateTongThe:
    """TODO Buoc 3: bo sung test cho EdgeGate sau khi viet xong gate.py.

    Cac tinh huong nen kiem tra:
      - Khung hinh dau tien (chua co khung hinh truoc) khong duoc bao loi
      - Anh den hoan toan, tinh -> khong kich hoat
      - Anh co vung mau lua lon -> kich hoat
      - Goi reset() xong thi khung hinh tiep theo duoc coi la khung hinh dau tien
      - tiny_cnn = None van chay duoc binh thuong (3 nhanh con lai)

    ⚠️ Kiem tra ky truong hop khung hinh DAU TIEN: chua co khung hinh truoc de so sanh.
    Day la loi rat de mac (None hoac IndexError) va chi lo ra khi chay that.
    """
