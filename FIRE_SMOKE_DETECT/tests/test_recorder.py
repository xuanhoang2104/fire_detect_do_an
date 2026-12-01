"""Test bo ghi hinh cua tab "Quay video" (app/recorder.py) - camera gia, khong can mang."""

from __future__ import annotations

import time

import cv2
import numpy as np
import pytest

from firesmoke.app.recorder import CameraRecorder, safe_label


class _FakeClient:
    """Gia RtspClient: sinh n khung (gia tri tang dan), co the treo de test lenh dung."""

    def __init__(self, n=30, delay=0.0, fail=False):
        self.n, self.delay, self.fail = n, delay, fail

    def __call__(self, config):          # client_factory(config) -> client
        self.config = config
        return self

    def __enter__(self):
        if self.fail:
            raise ConnectionError("Khong mo duoc nguon video: rtsp://***@192.168.1.3:554/H.264")
        return self

    def __exit__(self, *a):
        pass

    def stream(self):
        for i in range(self.n):
            time.sleep(self.delay)
            yield np.full((96, 160, 3), (i * 7) % 256, np.uint8), i / 15


def _wait(rec, timeout=5.0):
    end = time.time() + timeout
    while rec.status()["recording"] and time.time() < end:
        time.sleep(0.02)
    assert not rec.status()["recording"]


def test_records_all_frames_raw_to_named_file(tmp_path):
    rec = CameraRecorder(client_factory=_FakeClient(n=30))
    path = rec.start(config=object(), out_dir=tmp_path / "out", label="den dau/IR", seconds=None, fps=15)
    _wait(rec)
    assert path.parent == tmp_path / "out" and path.name.startswith("den_dau_IR_") and path.suffix == ".mp4"
    cap = cv2.VideoCapture(str(path))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    ok, first = cap.read()
    cap.release()
    assert n == 30 and ok and first.mean() < 5          # khung goc, khong ve gi len
    st = rec.status()
    assert st["frames"] == 30 and st["file"] == path.name and st["error"] is None
    assert rec.preview() is not None                       # co anh xem truoc (jpeg)


def test_stops_after_requested_seconds(tmp_path):
    rec = CameraRecorder(client_factory=_FakeClient(n=10_000, delay=0.005))
    rec.start(config=object(), out_dir=tmp_path, label="", seconds=0.3, fps=15)
    _wait(rec)
    assert 0 < rec.status()["frames"] < 10_000


def test_stop_command_and_busy_guard(tmp_path):
    rec = CameraRecorder(client_factory=_FakeClient(n=10_000, delay=0.005))
    rec.start(config=object(), out_dir=tmp_path, label="a", seconds=None, fps=15)
    with pytest.raises(RuntimeError):
        rec.start(config=object(), out_dir=tmp_path, label="b", seconds=None, fps=15)
    time.sleep(0.1)
    rec.stop()
    _wait(rec)
    assert rec.status()["frames"] > 0


def test_connection_error_is_reported_not_raised(tmp_path):
    rec = CameraRecorder(client_factory=_FakeClient(fail=True))
    rec.start(config=object(), out_dir=tmp_path, label="x", seconds=None, fps=15)
    _wait(rec)
    st = rec.status()
    assert st["frames"] == 0 and "Khong mo duoc" in st["error"] and "secret" not in st["error"]
    assert list(tmp_path.glob("*.mp4")) == []              # khong de lai file rong


def test_safe_label():
    assert safe_label("Đèn dầu / IR 01") == "Den_dau_IR_01"     # bo dau tieng Viet, chi giu ky tu an toan
    assert safe_label("../../etc") == "etc"
    assert safe_label("") == ""
