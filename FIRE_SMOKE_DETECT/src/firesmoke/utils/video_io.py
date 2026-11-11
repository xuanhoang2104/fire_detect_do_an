"""Doc/ghi video va anh.

BUOC: 3 (khi bat dau chay thu tren video tu quay)

Dung o nhieu noi: chay Tier 0 tren video test, luu anh hien truong gui Zalo,
xuat clip pre-trigger tu ring buffer, chay tap danh gia o Buoc 10.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import numpy as np


def read_video_frames(
    video_path: str | Path, target_fps: float | None = None
) -> Iterator[tuple[np.ndarray, float]]:
    """Doc lan luot tung khung hinh cua 1 file video.

    Yields:
        (frame, timestamp_giay) - frame dang BGR (chuan cua OpenCV),
        timestamp tinh tu dau video.

    Args:
        target_fps: neu dat (vi du 10), bo bot khung hinh de con dung so fps nay.
            Vi sao can: video goc 30fps nhung he thong chi xu ly 10fps
            -> phai bo bot cho giong dieu kien chay that.

    GOI Y:
      - cv2.VideoCapture, doc fps goc bang cap.get(cv2.CAP_PROP_FPS)
      - Buoc nhay = round(fps_goc / target_fps), lay khung hinh khi index % buoc_nhay == 0
      - Dung yield (generator) thay vi tra ve list: video dai se an het RAM
      - Nho cap.release() khi xong

    ⚠️ LUU Y: ham nay tra ve fps THUC TE sau khi bo bot khung hinh. Ghi nho con so do,
    Buoc 7 tinh FFT can dung fps chinh xac, sai fps -> tan so tinh ra sai het.
    """
    raise NotImplementedError("TODO Buoc 3: doc video bang cv2.VideoCapture")


def save_image(frame: np.ndarray, out_path: str | Path) -> Path:
    """Luu 1 khung hinh thanh file anh (dung lam anh hien truong gui kem Zalo).

    Nho tao thu muc cha neu chua ton tai.
    """
    raise NotImplementedError("TODO Buoc 3: cv2.imwrite")


def save_video(frames: list[np.ndarray], out_path: str | Path, fps: float = 10.0) -> Path:
    """Ghi danh sach khung hinh thanh file video (dung xuat clip tu ring buffer o Buoc 5).

    GOI Y: cv2.VideoWriter voi fourcc "mp4v". Lay kich thuoc tu frames[0].shape.
    ⚠️ Moi khung hinh phai cung kich thuoc, neu khong file video se hong ma khong bao loi.
    """
    raise NotImplementedError("TODO Buoc 5: cv2.VideoWriter")
