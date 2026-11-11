"""BUOC 6 - Danh gia YOLO tren test set va phan tich loi.

    python scripts/eval_yolo.py --weights runs/train/<ten>/weights/best.pt

⚠️ ĐÁNH GIÁ KHONG PHAI CHI LA CHAY model.val() ROI CHEP CON SO VAO BAO CAO.
Phan gia tri nhat la PHAN TICH LOI: model sai o dau va vi sao.
Bao cao co phan tich loi luon duoc danh gia cao hon bao cao chi co bang so.

SCRIPT NAY NEN LAM 3 VIEC:

1. CHAY DANH GIA CHUAN
       results = model.val(data=..., split="test")
   In ra: mAP50, mAP50-95, precision, recall cho tung lop.

2. XUAT ANH DU DOAN SAI (phan quan trong nhat)
   Chay model tren tung anh test, so voi nhan that, tach ra 2 thu muc:
       errors/false_negative/  - CO lua that nhung model KHONG bat duoc  <- nguy hiem nhat
       errors/false_positive/  - KHONG co lua nhung model bao co

   Mo cac anh nay ra xem va tra loi trong bao cao:
     - Cac truong hop bo sot co diem gi chung? (lua nho? bi che? thieu sang? o xa?)
     - Cac truong hop bao nham la gi? (den? phan chieu? vat mau cam?)
   Day chinh la muc "phan tich loi" - va thuong la phan hoi dong hoi ky nhat.

3. CHAY RIENG TREN VIDEO NHIEU TU QUAY
   Chay model tren anh cat tu video nhang, den LED, nang rem.
   Dem xem bao nham bao nhieu %.

   ⚠️ Con so nay se KHA CAO (YOLO chi nhin 1 khung hinh, khong biet dong hoc theo thoi gian).
   Do la ket qua DUNG NHU DU DOAN, khong phai that bai. No chinh la BANG CHUNG
   cho su can thiet cua Tier 2. Hay dua so nay vao bao cao va so sanh voi
   con so sau khi co Tier 2 (Buoc 10) - do la cach chung minh gia tri cua Tier 2
   thuyet phuc nhat.

⚠️ CHI CHAY TEST SET MOT LAN, khi da chon xong model. Neu chay test nhieu lan
roi quay lai chinh sieu tham so cho hop, ban da vo tinh dung test set de tuning
va ket qua bao cao khong con trung thuc. Muon so sanh nhieu lan train thi dung val set.
"""

from __future__ import annotations


def main() -> None:
    raise NotImplementedError("TODO Buoc 6: danh gia YOLO + xuat anh du doan sai")


if __name__ == "__main__":
    main()
