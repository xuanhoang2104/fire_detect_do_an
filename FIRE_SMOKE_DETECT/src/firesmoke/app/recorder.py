"""Tab "Quay video": ghi hinh GOC tu camera vao 1 thu muc - KHONG chay Tier 0 / YOLO / Tier 2, khong Telegram,
khong ghi vao lich su kiem thu. Dung de quay du lieu danh gia (vd lo eval S8) ngay trong app.

Chay trong 1 luong nen cua web app (khac giam sat truc tiep chay tien trinh rieng): chi doc RTSP + ghi mp4,
giu khung moi nhat (jpeg) de trang web xem truoc.
"""

from __future__ import annotations

import re
import threading
import time
import unicodedata
from collections.abc import Callable
from pathlib import Path

import cv2

from firesmoke.camera.rtsp_client import RtspClient, redact


def safe_label(label: str) -> str:
    """Ten canh -> phan dau ten file: bo dau tieng Viet, chi giu chu/so/_/-, toi da 40 ky tu."""
    s = unicodedata.normalize("NFKD", (label or "").replace("đ", "d").replace("Đ", "D"))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^A-Za-z0-9_-]+", "_", s).strip("_-")[:40].strip("_-")


class CameraRecorder:
    """1 lan quay tai 1 thoi diem. client_factory(config) -> context manager co .stream() (RtspClient)."""

    def __init__(self, client_factory: Callable = RtspClient, preview_interval_sec: float = 0.2):
        self._factory = client_factory
        self._preview_interval = preview_interval_sec
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._preview: bytes | None = None
        self._st = {"recording": False, "file": None, "dir": None, "frames": 0, "elapsed": 0.0,
                    "seconds": None, "fps": 0.0, "error": None, "started_at": None}

    def start(self, config, out_dir: Path, label: str, seconds: float | None, fps: float) -> Path:
        with self._lock:
            if self._st["recording"]:
                raise RuntimeError("Dang quay - dung lan quay hien tai truoc")
            out_dir.mkdir(parents=True, exist_ok=True)
            stem = "_".join(x for x in (safe_label(label), time.strftime("%Y%m%d_%H%M%S")) if x)
            path = out_dir / f"{stem}.mp4"
            self._stop.clear()
            self._preview = None
            self._st = {"recording": True, "file": path.name, "dir": str(out_dir), "frames": 0, "elapsed": 0.0,
                        "seconds": seconds, "fps": 0.0, "error": None, "started_at": time.time()}
            self._thread = threading.Thread(target=self._run, args=(config, path, seconds, fps), daemon=True)
            self._thread.start()
            return path

    def stop(self) -> None:
        self._stop.set()

    def status(self) -> dict:
        with self._lock:
            return dict(self._st)

    def preview(self) -> bytes | None:
        return self._preview

    def _run(self, config, path: Path, seconds: float | None, fps: float) -> None:
        writer, t0, last_preview, n = None, None, 0.0, 0
        try:
            with self._factory(config) as client:
                for frame, _ts in client.stream():
                    now = time.monotonic()
                    if writer is None:
                        h, w = frame.shape[:2]
                        writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
                        t0 = now
                    writer.write(frame)          # khung GOC - khong ve gi len
                    n += 1
                    if now - last_preview >= self._preview_interval:
                        ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                        if ok:
                            self._preview = buf.tobytes()
                        last_preview = now
                    elapsed = now - t0
                    with self._lock:
                        self._st.update(frames=n, elapsed=round(elapsed, 1),
                                        fps=round((n - 1) / elapsed, 1) if elapsed > 0 else 0.0)
                    if self._stop.is_set() or (seconds and elapsed >= seconds):
                        break
        except Exception as exc:  # noqa: BLE001 - loi ket noi/ghi file -> bao len trang, khong lam sap web app
            with self._lock:
                self._st["error"] = redact(str(exc))   # khong de lo mat khau camera len trang
        finally:
            if writer is not None:
                writer.release()
            if n == 0:
                path.unlink(missing_ok=True)
            with self._lock:
                self._st["recording"] = False
