"""Cua so truot luu lich su phat hien qua nhieu khung hinh.

BUOC: 7

VI SAO CAN: 3 dac trung thoi gian khong the tinh tren 1 khung hinh. Phai tich luy
du lieu vai giay roi moi tinh duoc. File nay lo viec tich luy va tu dong loai bo
du lieu qua cu.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class DetectionSample:
    """Du lieu ghi lai tu 1 khung hinh.

    ⚠️ Luu ca khung hinh KHONG co phat hien (detected=False). Rat quan trong:
    persistence = ti le khung hinh CO phat hien / TONG so khung hinh. Neu chi luu
    khung hinh co phat hien thi persistence luon = 1.0 va dac trung nay mat tac dung.
    """

    timestamp: float        # giay
    detected: bool          # YOLO co tim thay gi khong
    confidence: float       # 0 neu khong phat hien
    bbox_area_ratio: float  # ti le dien tich vung phat hien (0-1), 0 neu khong phat hien
    mean_intensity: float   # do sang trung binh - dung de tinh nhap nhay


class DetectionWindow:
    """Giu cac mau trong khoang `window_sec` gan nhat, tu dong bo mau qua cu.

    Nghi ky ve cau hoi: do sang mean_intensity nen tinh tren CA KHUNG HINH
    hay chi tren VUNG BBOX?

      - Ca khung hinh: don gian, nhung bi anh huong boi thay doi anh sang chung
        (bat den, may bay ngang cua so) -> nhieu.
      - Chi vung bbox: sat voi ngon lua hon, it nhieu hon. Nhung bbox di chuyen
        va doi kich thuoc giua cac khung hinh -> do sang thay doi mot phan vi bbox doi
        chu khong phai vi lua nhap nhay.

    Khong co dap an duy nhat dung. Hay thu ca hai tren video that o Buoc 7, so sanh
    bang so lieu xem cach nao tach lua that ra khoi nhang ro rang hon, roi ghi lua chon
    va bang so lieu doi chung vao bao cao. Day la mot diem tot de the hien nang luc phan tich.
    """

    def __init__(self, window_sec: float = 4.0):
        raise NotImplementedError("TODO Buoc 7: khoi tao (goi y: collections.deque)")

    def add(self, sample: DetectionSample) -> None:
        """Them mau moi va loai bo cac mau cu hon window_sec so voi mau moi nhat.

        ⚠️ Loai theo THOI GIAN, khong phai theo SO LUONG mau. Neu fps thay doi
        (may cham, camera treo), so mau trong 4 giay se khac nhau. Dung so luong co dinh
        se lam cua so bi co gian ve mat thoi gian -> tan so FFT tinh ra sai.
        """
        raise NotImplementedError("TODO Buoc 7: them mau + loai mau cu theo thoi gian")

    def samples(self) -> list[DetectionSample]:
        """Danh sach mau hien co, theo thu tu thoi gian tang dan."""
        raise NotImplementedError("TODO Buoc 7")

    def is_ready(self, min_samples: int = 8) -> bool:
        """Da du mau de tinh dac trung chua?

        VI SAO CAN: FFT tren 3-4 diem du lieu cho ket qua vo nghia. Phai doi du mau.
        Tra ve False thi pipeline bo qua khung hinh nay, khong ket luan gi ca -
        khong duoc coi la "an toan", chi la "chua du du lieu".
        """
        raise NotImplementedError("TODO Buoc 7")

    def effective_fps(self) -> float:
        """FPS thuc te tinh tu cac mau dang co: (so_mau - 1) / (thoi_gian_cuoi - thoi_gian_dau).

        ⚠️ BAT BUOC dung ham nay khi tinh FFT, KHONG duoc dung fps ghi trong config.
        Ly do: fps thuc te luon khac fps cau hinh (may cham, YOLO xu ly lau, mang tre).
        FFT dung sai fps se cho tan so sai theo ti le - vi du fps thuc 7 nhung khai 10
        thi tan so tinh ra sai khoang 40%. Loi nay rat kho phat hien vi khong bao loi.
        """
        raise NotImplementedError("TODO Buoc 7: tinh fps thuc te tu timestamp")

    def clear(self) -> None:
        """Xoa het mau (goi khi chuyen video khac trong danh gia hang loat)."""
        raise NotImplementedError("TODO Buoc 7")
