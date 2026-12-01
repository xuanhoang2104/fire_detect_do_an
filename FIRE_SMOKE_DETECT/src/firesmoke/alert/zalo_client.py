"""Gui canh bao qua Zalo Official Account.

BUOC: 9 (nhung viec KIEM TRA TINH KHA THI phai lam tu GD1-W1, cang som cang tot)

⚠️ LAM SOM: Zalo OA co nhieu rang buoc co the pha vo ke hoach neu phat hien muon.
Can xac minh truoc va ghi ket qua vao docs/01_architecture.md:
  - OA co gui duoc tin nhan CHU DONG (khong phai tra loi) toi nguoi dung khong?
    Nhieu nen tang chi cho phep tra loi trong 24h sau khi nguoi dung nhan tin truoc.
  - Nguoi nhan co phai quan tam (follow) OA truoc khong?
  - Gioi han so tin nhan/ngay?
  - Gui kem ANH truc tiep duoc khong, hay chi gui duoc LINK anh?
    (Neu chi gui duoc link -> phai co noi luu tru anh cong khai -> phat sinh cong viec moi)
  - Access token song bao lau? Co phai lam moi dinh ky khong?

Neu khong xin duoc OA that: van co the demo bang phuong an du phong (Telegram Bot
de dang ky hon nhieu), va trinh bay trung thuc trong bao cao rang phan Zalo da thiet ke
xong nhung vuong rang buoc cua nen tang. Diem quan trong la KIEN TRUC co ho tro
nhieu kenh gui, khong phu thuoc cung vao 1 nha cung cap.
"""

from __future__ import annotations

from pathlib import Path


class ZaloOaClient:
    """Goi API Zalo OA de gui tin nhan canh bao."""

    def __init__(self, alert_cfg: dict):
        """Doc cau hinh tu configs/alert.yaml.

        ⚠️ Access token PHAI doc tu bien moi truong (os.environ), khong duoc ghi
        thang vao file cau hinh se commit len git. Lo token len git cong khai
        la loi bao mat nghiem trong, va thuc te xay ra rat thuong xuyen.

        Token khong co (chua cau hinh) thi khong duoc lam sap chuong trinh:
        ghi canh bao ra log va chuyen sang che do mo phong. Ly do: khi dang phat trien
        Tier 0/1/2, ban chua can gui tin that.
        """
        raise NotImplementedError("TODO Buoc 9: doc cau hinh + token tu bien moi truong")

    def send_alert(
        self,
        level: str,
        camera_name: str,
        timestamp: str,
        image_path: str | Path | None = None,
    ) -> bool:
        """Gui canh bao theo cap do.

        Args:
            level: "suspicious" hoac "danger" - quyet dinh dung mau tin nhan nao
                (configs/alert.yaml muc templates)

        Returns:
            True neu gui thanh cong (ke ca qua phuong an du phong).

        YEU CAU:
          - Dien cac bien {camera_name}, {timestamp} vao mau tin nhan
          - Thu lai khi loi mang, gian cach tang dan theo retry_backoff_sec
            (thu lai ngay lap tuc thuong vo ich - mang chua kip hoi phuc)
          - Het so lan thu -> goi phuong an du phong
          - ⚠️ KHONG BAO GIO duoc nem loi ra ngoai lam sap he thong.
            Zalo hong thi coi/ngat gas van phai hoat dong. Bao ve tinh mang quan trong hon
            gui thong bao. Bat het ngoai le, ghi log, tra ve False.
          - Dat timeout cho request (timeout_sec trong config). Khong dat timeout thi
            khi mang treo, ca vong lap xu ly video se dung lai vo thoi han.
        """
        raise NotImplementedError("TODO Buoc 9: goi API Zalo + thu lai + du phong")

    def _send_fallback(self, level: str, message: str) -> bool:
        """Phuong an du phong khi Zalo that bai (sms / email / telegram / thong bao cuc bo).

        De xuat: Telegram Bot - dang ky rat nhanh, khong can duyet, gui anh truc tiep duoc.
        Rat hop de lam duong lui cho do an.
        """
        raise NotImplementedError("TODO Buoc 9: kenh du phong")
