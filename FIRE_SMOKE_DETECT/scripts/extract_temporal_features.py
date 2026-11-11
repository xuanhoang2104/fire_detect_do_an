"""BUOC 7 - Do 3 dac trung thoi gian tren video that.

    python scripts/extract_temporal_features.py --video <duong dan> --plot
    python scripts/extract_temporal_features.py --dir data/hard_negatives --csv out.csv

⭐ SCRIPT NAY TAO RA BANG SO LIEU QUAN TRONG NHAT CUA CA DO AN.
Bang do tra loi truc tiep cau hoi "lam sao phan biet nhang ban tho voi lua that",
va gan nhu chac chan se duoc hoi khi bao ve.

QUY TRINH:
    1. Doc video, chay YOLO tung khung hinh
    2. Ghi mau vao DetectionWindow
    3. Moi khi du mau -> tinh 3 dac trung, in ra / luu vao CSV
    4. --plot: ve do thi 3 dac trung theo thoi gian

BANG PHAI LAP DUOC (chay tren TAT CA video da quay, lay gia tri trung binh):

    Nguon              | flicker (Hz) | spread | persistence
    -------------------|--------------|--------|-------------
    Lua that           |              |        |
    Nhang ban tho      |              |        |
    Den LED do         |              |        |
    Nang qua rem       |              |        |
    Khoi bep           |              |        |
    Hoi nuoc           |              |        |

⚠️ KIEM TRA KY TRUOC KHI SANG BUOC 8: cac hang trong bang co KHAC BIET RO RANG khong?
  - Neu lua that va nhang cho so lieu gan giong nhau -> dac trung dang tinh SAI,
    hoac cach do (do sang ca khung hinh vs chi vung bbox) chua phu hop.
    Sua o day, dung sang Buoc 8. He mo khong the phan biet duoc thu ma dac trung
    dau vao da khong phan biet duoc.
  - Neu khac biet ro -> ban da co so lieu de thiet ke ham thanh vien o Buoc 8,
    va co bang so lieu manh nhat cho bao cao.

DO THI NEN VE (rat hop dua vao bao cao):
    Truc X: thoi gian. Truc Y: tan so nhap nhay.
    Ve CHONG duong cua lua that va duong cua nhang tren cung mot bieu do.
    Hai duong tach bach ro rang chinh la hinh anh minh chung suc thuyet phuc nhat
    cho toan bo y tuong cua do an.

⚠️ Nho dung fps THUC TE (DetectionWindow.effective_fps()), khong dung fps trong config.
Sai fps -> toan bo tan so trong bang deu sai theo ti le.
"""

from __future__ import annotations


def main() -> None:
    raise NotImplementedError("TODO Buoc 7: do 3 dac trung tren video, xuat CSV + do thi")


if __name__ == "__main__":
    main()
