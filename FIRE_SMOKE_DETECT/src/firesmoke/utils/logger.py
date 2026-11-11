"""Ghi log ra man hinh va ra file.

BUOC: 0 (viet som, dung xuyen suot)

VI SAO CAN: Buoc 9 phai do do tre end-to-end (tu luc co lua den luc dien thoai rung).
Muon do duoc thi moi tang phai ghi lai moc thoi gian. Log co timestamp den mili-giay
chinh la du lieu de ban lam bang do tre trong bao cao.

TU KIEM TRA:
    log = get_logger("thu")
    log.info("xin chao")
    -> Thay dong log tren man hinh VA trong file logs/thu.log
    -> Goi get_logger("thu") lan thu hai khong duoc lam log bi in lap 2 lan.
"""

from __future__ import annotations

import logging
from pathlib import Path


def get_logger(name: str, log_dir: str | Path = "logs") -> logging.Logger:
    """Tao (hoac lay lai) logger ghi ra ca console va file logs/<name>.log.

    Yeu cau:
      - Dinh dang co timestamp den mili-giay (can cho viec do do tre).
      - Goi nhieu lan voi cung `name` khong duoc them handler trung lap,
        neu khong moi dong log se bi in 2-3 lan.
        GOI Y: kiem tra `logger.handlers` da co gi chua truoc khi them.
      - Tu tao thu muc logs/ neu chua co.
      - File log dung encoding utf-8 (de ghi duoc tieng Viet co dau).
    """
    raise NotImplementedError("TODO Buoc 0: cau hinh logging")
