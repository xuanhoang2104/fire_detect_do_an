"""Dieu phoi canh bao: nhan ket qua tu pipeline -> quyet dinh gui gi, kich hoat gi.

BUOC: 9

VI SAO CAN LOP RIENG thay vi goi thang Zalo tu pipeline:
  Co cac quy tac nghiep vu khong thuoc ve viec phat hien:
    - Chong gui lap (dedup): dang chay thi moi khung hinh deu "nguy hiem",
      khong the gui 10 tin/giay -> nguoi dung se tat thong bao ngay lap tuc.
    - Tu dong nang cap: "nghi ngo" keo dai qua lau ma khong tu het -> co the la chay that.
    - Anh xa cap do -> hanh dong: nghi ngo thi chi nhan tin; nguy hiem thi nhan tin + coi + ngat gas.
"""

from __future__ import annotations

from firesmoke.cascade.pipeline import CascadeResult


class AlertManager:
    """Nhan CascadeResult, ap quy tac, roi goi Zalo va thiet bi chap hanh."""

    def __init__(self, cascade_cfg: dict, alert_cfg: dict, camera_name: str):
        """Chuan bi ZaloOaClient, ActuatorManager va cac quy tac tu cau hinh.

        Can nho:
          - Thoi diem gui gan nhat cua tung cap do (de chong gui lap)
          - Thoi diem bat dau trang thai "nghi ngo" (de tu dong nang cap)
        """
        raise NotImplementedError("TODO Buoc 9: khoi tao")

    def handle(self, result: CascadeResult) -> None:
        """Xu ly 1 ket qua tu pipeline. Day chinh la ham truyen vao `on_alert`.

        TRINH TU:
          1. "safe" -> xoa trang thai theo doi "nghi ngo", ket thuc
          2. Xet tu dong nang cap: "nghi ngo" keo dai > escalate_suspicious_after_sec
             -> nang thanh "nguy hiem"
          3. Xet chong gui lap: vua gui cap do nay trong dedup_window_sec -> bo qua
             ⚠️ Nhung "nguy hiem" co nen bi chong gui lap giong "nghi ngo" khong?
             Neu dam chay dang lan rong, im lang 60 giay co on khong?
             Ban tu quyet dinh va ghi ly do - day la mot quyet dinh thiet ke that su,
             khong co dap an may moc.
          4. Luu anh hien truong ra file
          5. Kich hoat thiet bi theo cau hinh cua cap do do
             ⚠️ Kich hoat thiet bi TRUOC khi gui Zalo. Coi hu ngay lap tuc quan trong hon
             tin nhan, va gui mang co the mat vai giay.
          6. Gui Zalo
          7. Cap nhat thoi diem gui gan nhat

        ⚠️ Toan bo ham nay khong duoc nem loi ra ngoai. Loi trong khau canh bao
        khong duoc lam sap vong lap xu ly video - he thong phai tiep tuc giam sat.
        """
        raise NotImplementedError("TODO Buoc 9: ap quy tac va thuc thi canh bao")

    def _should_escalate(self, timestamp: float) -> bool:
        """Trang thai 'nghi ngo' da keo dai du lau de nang len 'nguy hiem' chua?"""
        raise NotImplementedError("TODO Buoc 9")

    def _is_duplicate(self, level: str, timestamp: float) -> bool:
        """Vua gui canh bao cap do nay trong khoang dedup_window_sec chua?"""
        raise NotImplementedError("TODO Buoc 9")
