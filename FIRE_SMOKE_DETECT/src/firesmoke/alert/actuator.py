"""Dieu khien thiet bi chap hanh: coi, ngat van gas, ngat dien.

BUOC: 9

⚠️ CANH BAO AN TOAN - DOC KY TRUOC KHI NOI PHAN CUNG THAT:
  - Dien 220V nguy hiem chet nguoi. Chi dung module relay co cach ly quang (opto-isolated),
    dau noi dung ky thuat, va nen nho nguoi co chuyen mon dien kiem tra.
  - Van gas: dung loai van dien tu chuyen dung, khong tu che.
  - Voi do an, DEMO BANG DEN LED thay cho tai that la hoan toan chap nhan duoc va an toan.
    Hoi dong quan tam den logic dieu khien va kien truc, khong yeu cau ban dau dien 220V.
  - Mac dinh nen de backend = dry_run.

VI SAO CO LOP TRUU TUONG (abstract) O DAY:
  May phat trien la Windows, khong co chan GPIO. Neu goi thang thu vien GPIO thi
  khong chay duoc tren may ban. Tach thanh 2 backend: dry_run (in ra man hinh)
  va gpio (phan cung that) -> code pipeline khong can biet dang chay tren cai nao.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class ActuatorBackend(ABC):
    """Giao dien chung cho moi cach dieu khien thiet bi."""

    @abstractmethod
    def activate(self, device_name: str, config: dict) -> None:
        """Kich hoat 1 thiet bi."""

    @abstractmethod
    def deactivate(self, device_name: str) -> None:
        """Tat 1 thiet bi."""


class DryRunBackend(ActuatorBackend):
    """Che do mo phong: chi ghi log, khong dieu khien phan cung.

    Dung khi phat trien va khi chay danh gia hang loat o Buoc 10
    (khong ai muon coi hu lien tuc trong luc chay 100 video test).
    """

    def activate(self, device_name: str, config: dict) -> None:
        raise NotImplementedError("TODO Buoc 9: ghi log '[MO PHONG] kich hoat <ten>'")

    def deactivate(self, device_name: str) -> None:
        raise NotImplementedError("TODO Buoc 9: ghi log")


class GpioBackend(ActuatorBackend):
    """Dieu khien relay that qua chan GPIO (Raspberry Pi hoac tuong duong).

    CHI VIET KHI DA CO PHAN CUNG. Neu khong co, bo qua lop nay hoan toan -
    dung dat cong suc vao day, no khong anh huong den diem do an.

    Neu lam:
      - Thu vien: gpiozero (de dung hon RPi.GPIO)
      - Khoi tao chan o trang thai TAT
      - `latch=True` (van gas, ngat dien): giu trang thai den khi reset TAY.
        ⚠️ Khong duoc tu dong mo lai van gas - neu he thong doc sai va tu mo lai
        khi dang ro gas that thi hau qua nghiem trong. Con nguoi phai la nguoi quyet dinh
        mo lai. Day la mot nguyen tac thiet ke an toan dang viet vao bao cao.
      - `duration_sec` (coi): tu tat sau khoang thoi gian nay
    """

    def activate(self, device_name: str, config: dict) -> None:
        raise NotImplementedError("Chi lam khi co phan cung that")

    def deactivate(self, device_name: str) -> None:
        raise NotImplementedError("Chi lam khi co phan cung that")


class ActuatorManager:
    """Chon backend theo cau hinh va kich hoat thiet bi theo cap do canh bao."""

    def __init__(self, alert_cfg: dict):
        """Doc configs/alert.yaml muc actuators.

        backend = "dry_run" -> DryRunBackend; "gpio" -> GpioBackend.
        Gia tri la -> bao loi ro rang, dung im lang chon mac dinh.
        """
        raise NotImplementedError("TODO Buoc 9: chon backend theo cau hinh")

    def trigger(self, device_names: list[str]) -> None:
        """Kich hoat danh sach thiet bi (vd ["buzzer", "gas_valve_cutoff"] khi nguy hiem).

        Thiet bi khong co trong cau hinh -> ghi canh bao ra log va bo qua,
        KHONG duoc nem loi (mot ten sai khong duoc lam hong ca quy trinh canh bao).
        """
        raise NotImplementedError("TODO Buoc 9")

    def reset_all(self) -> None:
        """Tat het thiet bi, mo lai cac thiet bi dang o trang thai giu (latch).

        Day la thao tac CO CHU Y CUA CON NGUOI sau khi da kiem tra hien truong.
        Buoc 9 nen cho nut nay len dashboard.
        """
        raise NotImplementedError("TODO Buoc 9")
