"""Doc luong video: webcam / file video / camera RTSP that (EZVIZ CS-H1c).

BUOC: 9
CHAY THU QUA: scripts/test_camera.py  (chay script nay TRUOC khi ghep vao pipeline)

⭐ THU TU KHUYEN NGHI KHI PHAT TRIEN: webcam laptop -> file video -> camera RTSP that.
Ly do: webcam khong can mang, khong can mat khau, khong can biet IP - cam laptop la
chay ngay. Viet xong va test o day roi moi chuyen sang RTSP that; luc do neu loi,
ban biet chac loi nam o RTSP (mang/mat khau/duong dan) chu khong phai o logic doc frame.

CA 3 NGUON DUNG CHUNG 1 CLASS, VI cv2.VideoCapture nhan ca 3 kieu gia tri:
    cv2.VideoCapture(0)                          -> webcam laptop (so 0 = camera mac dinh)
    cv2.VideoCapture("data/video_test/fire.mp4")  -> file video co san
    cv2.VideoCapture("rtsp://admin:pass@ip:554/H.264", cv2.CAP_FFMPEG)  -> camera that

KET NOI CAMERA EZVIZ CS-H1c THAT (da lam va kiem chung - xem docs/12_camera_setup_report.md):
  1. App EZVIZ -> camera -> Cai dat -> "Cai dat Dich vu Cuc bo" -> bat RTSP -> bam "Luu".
     Mac dinh RTSP TAT: cong 554 dong, khong phan mem nao doc duoc luong.
  2. Duong dan: rtsp://admin:<MAT_KHAU_ADMIN>@<IP_CAMERA>:554/H.264
     ⚠️ Mat khau la mat khau ADMIN tu dat, KHONG phai "Verification Code" in duoi day camera
        (dung ma do se bi 401 Unauthorized).
     ⚠️ Ky tu dac biet trong mat khau phai ma hoa URL: "@" -> "%40".
  3. Thu bang VLC TRUOC. VLC khong mo duoc thi code cung khong mo duoc.
  4. Ghi duong dan vao configs/camera.local.yaml (da .gitignore), khong vao camera.yaml.
"""

from __future__ import annotations

import logging
import os
import re
import sys
import time
from collections.abc import Iterator
from dataclasses import dataclass

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# rtsp://user:MAT_KHAU@host -> rtsp://user:***@host
# Che den dau "@" CUOI CUNG truoc host: mat khau dan vao chua ma hoa "@" (p@ss) van bi che het.
_CREDENTIALS_RE = re.compile(r"(rtsp://[^:/@\s]+:)\S*(@)(?=[^@\s]*(?:\s|$))")


def redact(source: str | int) -> str:
    """An mat khau trong URL truoc khi in ra terminal/log.

    Log thuong bi chup man hinh dua vao bao cao hoac gui cho nguoi khac xem loi -
    in nguyen URL la lo mat khau camera trong nha.
    """
    return _CREDENTIALS_RE.sub(r"\1***\2", str(source))


def looks_infrared(frame_bgr: np.ndarray, tolerance: float = 3.0) -> bool:
    """Camera dang o che do hong ngoai ban dem? (anh xam: 3 kenh B, G, R gan nhu bang nhau)

    Can biet dieu nay vi o che do hong ngoai, 2 nhanh mau cua Tier 0 hong hoan toan:
    nhanh mau lua khong bao gio kich hoat, nhanh mau khoi kich hoat tren ~70% khung hinh.
    Lay mau thua (moi 8 diem anh) cho nhanh - chi can uoc luong, khong can chinh xac tung diem.
    """
    if frame_bgr.ndim != 3 or frame_bgr.shape[2] != 3:
        return True
    sample = frame_bgr[::8, ::8].astype(np.int16)
    b, g, r = sample[..., 0], sample[..., 1], sample[..., 2]
    mean_channel_gap = (np.mean(np.abs(b - g)) + np.mean(np.abs(g - r))) / 2
    return bool(mean_channel_gap < tolerance)


@dataclass
class RtspConfig:
    """Cau hinh doc tu configs/camera.yaml (muc camera).

    source: 3 dang gia tri deu hop le, tuy giai doan phat trien
        0 (so nguyen)                    -> webcam laptop / USB, 0 la camera mac dinh
        "data/video_test/nhang_01.mp4"   -> file video co san (lap lai duoc, tien debug)
        "rtsp://admin:pass@192.168.1.100:554/H.264" -> camera EZVIZ that

    ⚠️ transport (tcp/udp) CHI co y nghia voi nguon RTSP. Voi webcam/file thi bo qua,
    khong bao loi gi ca - ke ca truyen nham gia tri cung khong sao.

    max_reconnect_attempts: None = thu ket noi lai VO HAN (dung cho he thong chay 24/7).
        Dat 1 so nho khi TEST de sai mat khau thi bao loi ngay, khong treo mai.
    """

    source: str | int
    transport: str = "tcp"
    target_fps: float = 10.0
    frame_size: tuple[int, int] | None = (640, 384)
    reconnect_interval_sec: float = 5.0
    stale_frame_timeout_sec: float = 10.0
    max_reconnect_attempts: int | None = None

    def __post_init__(self) -> None:
        # Tu dong lenh "--video 0" hay YAML "source: '0'" deu la chuoi -> doi ve so webcam
        if isinstance(self.source, str) and self.source.strip().isdigit():
            self.source = int(self.source.strip())
        if self.frame_size is not None:
            self.frame_size = (int(self.frame_size[0]), int(self.frame_size[1]))

    @property
    def is_rtsp(self) -> bool:
        """True neu source la luong RTSP that (dung de quyet dinh co ap dung
        transport/reconnect hay khong - webcam va file khong can 2 thu do)."""
        return isinstance(self.source, str) and self.source.startswith("rtsp://")

    @property
    def is_live(self) -> bool:
        """Nguon truc tiep (webcam/RTSP) - khung hinh den theo thoi gian thuc, khong doc truoc duoc."""
        return self.is_rtsp or isinstance(self.source, int)

    @classmethod
    def from_config(cls, camera_cfg: dict, health_cfg: dict | None = None) -> RtspConfig:
        """Dung tu dict doc boi load_config("camera") - muc 'camera' va 'health_check'."""
        size = camera_cfg.get("frame_size")
        return cls(
            source=camera_cfg["source"],
            transport=camera_cfg.get("transport", "tcp"),
            target_fps=float(camera_cfg.get("target_fps", 10.0)),
            frame_size=tuple(size) if size else None,
            reconnect_interval_sec=float(camera_cfg.get("reconnect_interval_sec", 5.0)),
            stale_frame_timeout_sec=float((health_cfg or {}).get("stale_frame_timeout_sec", 10.0)),
        )


class RtspClient:
    """Doc khung hinh lien tuc tu webcam / file video / camera RTSP - cung 1 giao dien.

    ⚠️ HE THONG CHAY VOI CAMERA THAT PHAI HOAT DONG 24/7. Wifi trong nha chap chon,
    camera co the khoi dong lai. Neu mat ket noi ma chuong trinh thoat thi he thong
    ngung bao ve nha ma khong ai biet. => Tu ket noi lai la yeu cau bat buoc voi RTSP.
    (Voi webcam/file thi khong can tu ket noi lai - webcam hoac co hoac khong,
    file video het thi coi nhu ket thuc, khong phai "mat ket noi".)

    Cach dung:
        with RtspClient(RtspConfig(source=0)) as client:
            for frame, timestamp in client.stream():
                ...
    """

    def __init__(self, config: RtspConfig):
        self.config = config
        self._cap: cv2.VideoCapture | None = None
        self._closed = False
        self._opened_at: float | None = None
        self._last_frame_at: float | None = None

        self.reconnect_count = 0
        # Thong tin nguon GOC (truoc khi resize) - de in ra khi kiem tra camera
        self.source_resolution: tuple[int, int] | None = None
        self.source_fps: float | None = None

    def __enter__(self) -> RtspClient:
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()

    def _open(self) -> None:
        """Mo VideoCapture - cung 1 dong code cho ca webcam/file/RTSP.

        ⚠️ CHON TCP HAY UDP (chi khi source la RTSP that):
        UDP nhanh hon nhung mat goi tin -> khung hinh vo/nhoe. TCP cham hon chut
        nhung on dinh, phu hop wifi trong nha. Phai dat bien moi truong TRUOC khi
        tao VideoCapture - FFmpeg chi doc bien nay luc mo luong, dat sau khong co tac dung.

        ⚠️ TIMEOUT: khong dat thi khi rut day mang/tat camera, cap.read() co the TREO
        vo han thay vi tra ve False - vong lap tu ket noi lai se khong bao gio chay toi.

        ⚠️ BO DEM NHO (CAP_PROP_BUFFERSIZE = 1): neu khong, OpenCV giu hang chuc khung hinh
        trong hang doi va ta xu ly canh tuong cua vai giay TRUOC - voi he thong bao chay
        thi do tre do la khong chap nhan duoc.
        """
        cfg = self.config
        self._release_capture()

        if cfg.is_rtsp:
            os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = f"rtsp_transport;{cfg.transport}"
            timeout_ms = int(cfg.stale_frame_timeout_sec * 1000)
            cap = cv2.VideoCapture(
                cfg.source, cv2.CAP_FFMPEG,
                [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, timeout_ms,
                 cv2.CAP_PROP_READ_TIMEOUT_MSEC, timeout_ms],
            )
        elif isinstance(cfg.source, int):
            # DirectShow mo webcam tren Windows nhanh hon nhieu so voi backend mac dinh (MSMF)
            backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
            cap = cv2.VideoCapture(cfg.source, backend)
        else:
            cap = cv2.VideoCapture(str(cfg.source))

        if not cap.isOpened():
            cap.release()
            hint = ""
            if cfg.is_rtsp:
                hint = (" | Kiem tra theo thu tu: RTSP da bat trong app EZVIZ chua? VLC mo duoc "
                        "chua? Mat khau la mat khau ADMIN (khong phai ma xac thuc)? Ky tu '@' da "
                        "doi thanh '%40' chua?")
            raise ConnectionError(f"Khong mo duoc nguon video: {redact(cfg.source)}{hint}")

        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self._cap = cap
        self._opened_at = time.monotonic()
        self.source_resolution = (int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                                  int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))
        fps = cap.get(cv2.CAP_PROP_FPS)
        self.source_fps = float(fps) if 0 < fps < 240 else None

    def _connect_with_retry(self) -> None:
        """Mo (hoac mo lai) luong RTSP, thu lai den khi duoc hoac het so lan cho phep."""
        cfg = self.config
        had_connection = self._opened_at is not None
        attempt = 0
        while not self._closed:
            try:
                self._open()
                if had_connection:
                    self.reconnect_count += 1
                    logger.warning("Da ket noi lai camera (lan thu %d)", self.reconnect_count)
                return
            except ConnectionError as exc:
                attempt += 1
                if cfg.max_reconnect_attempts is not None and attempt > cfg.max_reconnect_attempts:
                    raise
                logger.warning("%s -> thu lai sau %.0f giay (lan %d)",
                               exc, cfg.reconnect_interval_sec, attempt)
                time.sleep(cfg.reconnect_interval_sec)

    def stream(self) -> Iterator[tuple[np.ndarray, float]]:
        """Sinh lien tuc (khung_hinh, timestamp_giay).

        - RTSP mat ket noi -> tu ket noi lai, KHONG nem loi ra ngoai lam sap chuong trinh.
        - Webcam bi rut / file video het -> ket thuc generator binh thuong (khong phai loi).
        - Bo bot khung hinh cho dung target_fps:
            * Nguon truc tiep (webcam/RTSP): van DOC moi khung hinh de xa hang doi (giu do tre
              thap), chi TRA RA khung hinh khi den han theo dong ho that.
            * File video: bo theo SO THU TU khung hinh. Bo theo dong ho that la sai - file doc
              nhanh hon thoi gian thuc rat nhieu, se bi bo gan het khung hinh.
        - timestamp: nguon truc tiep dung time.monotonic() (khong nhay lui khi may dong bo lai
          dong ho); file video dung thoi diem trong video, de dac trung thoi gian o Tier 2
          (tan so nhap nhay, toc do lan rong) tinh dung du file doc nhanh hay cham.
        """
        cfg = self.config
        if self._cap is None:
            if cfg.is_rtsp:
                self._connect_with_retry()
            else:
                self._open()  # webcam/file: mo khong duoc la loi that, bao ngay

        period = 1.0 / cfg.target_fps if cfg.target_fps > 0 else 0.0
        step = 1
        if not cfg.is_live and self.source_fps and cfg.target_fps > 0:
            step = max(1, round(self.source_fps / cfg.target_fps))
        effective_file_fps = (self.source_fps or cfg.target_fps or 1.0)

        next_due = 0.0
        # File video: dem tu vi tri hien tai cua dau doc (sau seek() khong con la khung 0) -> timestamp dung thoi diem trong video
        frame_index = -1 if cfg.is_live or self._cap is None else int(self._cap.get(cv2.CAP_PROP_POS_FRAMES)) - 1

        while not self._closed:
            if self._cap is None:
                return
            ok, frame = self._cap.read()

            if not ok or frame is None:
                if not cfg.is_rtsp:
                    return
                logger.warning("Mat khung hinh tu %s - dang ket noi lai", redact(cfg.source))
                self._connect_with_retry()
                continue

            now = time.monotonic()
            self._last_frame_at = now
            frame_index += 1

            if cfg.is_live:
                if now < next_due:
                    continue
                next_due = next_due + period if next_due + period > now else now + period
                timestamp = now
            else:
                if frame_index % step:
                    continue
                timestamp = frame_index / effective_file_fps

            if cfg.frame_size is not None:
                frame = cv2.resize(frame, cfg.frame_size, interpolation=cv2.INTER_AREA)
            yield frame, timestamp

    def seek(self, t_sec: float) -> float:
        """File video: dua dau doc toi giay `t_sec` (khung gan nhat, gioi han trong video); tra ve thoi diem that cua khung do.
        Goi giua 2 lan stream() (khong goi khi generator cu dang doc o luong khac). Nguon truc tiep: ValueError."""
        if self.config.is_live:
            raise ValueError("Chi tua duoc file video, khong tua duoc webcam / RTSP")
        if self._cap is None:
            self._open()
        fps = self.source_fps or self.config.target_fps or 1.0
        k = max(0, int(round(max(0.0, float(t_sec)) * fps)))
        n = int(self._cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if n > 0:
            k = min(k, n - 1)
        self._cap.set(cv2.CAP_PROP_POS_FRAMES, k)
        return k / fps

    def is_stale(self) -> bool:
        """Da qua lau khong nhan duoc khung hinh moi? (dung de canh bao mat camera)"""
        reference = self._last_frame_at or self._opened_at
        if reference is None:
            return False
        return time.monotonic() - reference > self.config.stale_frame_timeout_sec

    def close(self) -> None:
        """Giai phong ket noi. Goi nhieu lan khong sao."""
        self._closed = True
        self._release_capture()

    def _release_capture(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None
