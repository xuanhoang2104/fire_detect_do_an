"""Nhanh 2 cua Tier 0: loc theo mau - YCbCr cho lua, HSV cho khoi.

BUOC: 3

VI SAO KHONG DUNG RGB: trong RGB, mau sac va do sang tron lan vao nhau. Cung mot ngon lua
chup luc sang va luc toi cho gia tri R,G,B rat khac nhau -> nguong dat theo RGB rat kem on dinh.
YCbCr tach rieng do sang (Y) khoi thong tin mau (Cb, Cr), nen luat mau on dinh hon
truoc thay doi anh sang. Day la ly do cac nghien cuu phat hien lua (Chen et al.) dung YCbCr.

LUAT MAU LUA (co ban): Y cao (lua sang) AND Cb thap AND Cr cao (thien do/cam)

KHOI thi khac han: khoi gan nhu khong co mau (xam/trang) -> dac trung la DO BAO HOA THAP.
Kenh S trong HSV dien ta truc tiep dieu do, nen dung HSV cho khoi thay vi YCbCr.
"""

from __future__ import annotations

import cv2
import numpy as np


def fire_mask_ycbcr(frame_bgr: np.ndarray, y_min: int, cb_max: int, cr_min: int) -> np.ndarray:
    """Mat na cac diem anh co mau giong lua.

    Returns:
        Anh nhi phan cung kich thuoc (0 = khong phai, 255 = giong mau lua).

    ⚠️ BAY THU TU KENH TRONG OPENCV: cv2.cvtColor(..., cv2.COLOR_BGR2YCrCb) tra ve
    thu tu Y, Cr, Cb - KHONG phai Y, Cb, Cr nhu ten goi thong thuong.
    Nham 2 kenh nay se cho mat na sai hoan toan ma khong bao loi.
    Cach kiem: chay tren 1 anh co lua, mat na phai sang len dung o vung ngon lua.

    TU KIEM TRA (bat buoc, day la buoc de sai nhat Tier 0):
      Hien thi mat na canh anh goc bang cv2.imshow. Neu mat na sang len o vung
      tuong vang, san go, quan ao do... thi nguong dang qua rong -> chinh lai trong
      configs/cascade.yaml. Nhung dung chinh qua chat den muc bo sot lua that.
    """
    ycrcb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2YCrCb)
    y, cr, cb = cv2.split(ycrcb)

    mask = (y >= y_min) & (cb <= cb_max) & (cr >= cr_min)
    return (mask.astype(np.uint8)) * 255


def smoke_mask_hsv(frame_bgr: np.ndarray, v_min: int, v_max: int, saturation_max: int) -> np.ndarray:
    """Mat na cac diem anh co mau giong khoi (xam/trang, do bao hoa thap).

    Dieu kien: v_min <= V <= v_max AND S <= saturation_max

    ⚠️ Nhanh nay se bao nham RAT NHIEU: tuong trang, tran nha, tu lanh, ao trang...
    deu co do bao hoa thap. Dieu do la BINH THUONG o Tier 0. Ket hop voi frame_diff
    (tuong trang thi khong chuyen dong) se loc bot phan lon.
    Dung co gang lam nhanh nay "chinh xac" mot minh no.
    """
    hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
    _, s, v = cv2.split(hsv)

    mask = (v >= v_min) & (v <= v_max) & (s <= saturation_max)
    return (mask.astype(np.uint8)) * 255


def mask_area_ratio(mask: np.ndarray) -> float:
    """Ti le dien tich mat na so voi ca khung hinh (0-1).

    GOI Y: np.count_nonzero(mask) / mask.size
    """
    return np.count_nonzero(mask) / mask.size
