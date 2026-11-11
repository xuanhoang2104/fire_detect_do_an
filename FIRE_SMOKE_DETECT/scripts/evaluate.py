"""BUOC 10 - Danh gia toan he thong + ablation study.

    python scripts/evaluate.py --manifest data/eval/manifest.csv
    python scripts/evaluate.py --manifest ... --ablation

⭐ DAY LA SCRIPT TAO RA PHAN QUAN TRONG NHAT CUA BAO CAO.

CAC BANG PHAI XUAT RA:

    1. KET QUA TONG THE
       Recall, FPR, Precision cua ca he thong.
       Ghi ro quy uoc: "suspicious" tinh la bao hay khong bao (nen bao cao ca 2 cach).

    2. FPR THEO TUNG LOAI NHIEU  ⭐ bang dac trung nhat cua do an
       nhang / den LED / nang rem / khoi bep / hoi nuoc - moi loai mot con so rieng.
       Day la thu tra loi truc tiep muc tieu ban dat ra tu dau.

    3. ABLATION - dong gop cua tung thanh phan
       Bo Tier 0 / bo Tier 2 / bo tung dac trung -> ket qua thay doi ra sao.
       Chung minh khong co thanh phan nao thua.

    4. TIET KIEM TAI NGUYEN
       Ti le khung hinh phai chay YOLO. Nen do them thoi gian CPU thuc te
       giua cascade day du va che do luon chay YOLO.

    5. COHEN'S KAPPA
       Muc dong thuan giua he thong va nhan cua nguoi ve 3 muc canh bao.

    6. DO TRE END-TO-END
       Tu khung hinh co lua den luc gui canh bao xong, tach theo tung tang.

⚠️ BA NGUYEN TAC PHAI GIU (neu vi pham, so lieu bao cao khong con trung thuc):

    1. Tap danh gia phai TACH BIET voi du lieu da dung de tuning nguong (Buoc 5)
       va train model (Buoc 4, 6).
    2. Moi phuong an trong ablation dung DUNG MOT tap danh gia va MOT quy tac ket luan.
    3. Chay xong roi thi khong quay lai chinh tham so nua. Neu chinh thi phai
       quay lai buoc tuning voi tap khac, roi danh gia lai tu dau.

⚠️ ĐỪNG chi luu bang tong hop. Hay luu ket qua TUNG VIDEO ra CSV. Khi ban thay
recall thap hon mong doi, ban can biet CU THE video nao bi bo sot de mo ra xem lai.
Phan tich vai truong hop sai cu the co gia tri hon nhieu so voi mot con so trung binh,
va do chinh la noi dung cua muc "phan tich loi" trong bao cao.

NEN XUAT RA: JSON (day du), CSV (de mo Excel), PNG (bieu do cot cho bang FPR).
Nho kem ngay chay va cau hinh da dung.
"""

from __future__ import annotations


def main() -> None:
    raise NotImplementedError("TODO Buoc 10: chay danh gia + ablation, xuat bang bieu")


if __name__ == "__main__":
    main()
