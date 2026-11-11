"""Nhanh 3 cua Tier 0: uoc luong tho tan so nhap nhay.

BUOC: 3

PHAN BIET VOI BUOC 7 (quan trong, dung nham):
  - O DAY (Tier 0): uoc luong THO, chi dem so lan do sang doi chieu tang/giam.
    Re, chay duoc tren moi khung hinh, do chinh xac thap - chi can du de quyet dinh
    "co dang goi YOLO khong".
  - O BUOC 7 (Tier 2): tinh CHINH XAC bang FFT tren cua so vai giay.
    Dat hon nhieu, chi chay khi da co nghi ngo.

Do la triet ly cua kien truc phan tang: uoc luong re truoc, tinh chinh xac sau.
Neu ban lam ca hai giong nhau thi kien truc phan tang mat y nghia.
"""

from __future__ import annotations

from collections import deque

import numpy as np


class CoarseFlickerDetector:
    """Theo doi do sang trung binh qua nhieu khung hinh, uoc luong tan so dao dong.

    Y TUONG: giu lai N gia tri do sang gan nhat. Lua that lam do sang dao dong len xuong
    lien tuc. Den LED thi do sang gan nhu khong doi.

    CACH UOC LUONG THO:
      1. Tinh dao ham (chenh lech giua cac gia tri lien tiep): np.diff
      2. Dem so lan dao ham DOI DAU (tang -> giam hoac giam -> tang)
      3. Moi chu ky dao dong day du co 2 lan doi dau
         => tan so ~ so_lan_doi_dau / (2 * thoi_gian_cua_so)

    ⚠️ Uoc luong nay rat nhay voi nhieu: nhieu cam bien cung tao ra doi dau.
    Dung ky vong no chinh xac - no chi la bo loc tho.
    """

    def __init__(self, window_frames: int = 15, fps: float = 10.0):
        """
        Args:
            window_frames: giu bao nhieu gia tri do sang gan nhat.
                ⚠️ Cua so ngan qua thi khong du 1 chu ky dao dong de nhan ra.
                Suy nghi: voi fps=10, cua so 15 khung hinh = 1.5 giay. Tan so thap nhat
                ma cua so nay co the phat hien duoc la bao nhieu Hz?
            fps: so khung hinh/giay THUC TE dang xu ly. Sai gia tri nay -> tan so tinh ra sai.
        """
        self._window_frames = window_frames
        self._fps = fps
        self._brightness: deque[float] = deque(maxlen=window_frames)

    def update(self, gray_frame: np.ndarray) -> float:
        """Them 1 khung hinh moi, tra ve uoc luong tan so hien tai (Hz).

        Khi chua du du lieu (moi co 1-2 khung hinh) thi tra ve 0.0.
        """
        self._brightness.append(float(np.mean(gray_frame)))

        if len(self._brightness) < 3:
            return 0.0

        diffs = np.diff(self._brightness)
        signs = np.sign(diffs)
        signs = signs[signs != 0]  # bo qua doan do sang khong doi (khong tinh la dao chieu)

        if len(signs) < 2:
            return 0.0

        sign_changes = int(np.sum(signs[:-1] != signs[1:]))

        duration_sec = (len(self._brightness) - 1) / self._fps
        if duration_sec <= 0:
            return 0.0

        return sign_changes / (2 * duration_sec)

    def reset(self) -> None:
        """Xoa lich su (dung khi chuyen sang video khac, tranh lan du lieu 2 video)."""
        self._brightness.clear()
