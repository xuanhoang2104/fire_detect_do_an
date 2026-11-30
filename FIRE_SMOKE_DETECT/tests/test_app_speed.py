"""27/11 - toi uu toc do phan app (khong doi goi / cau hinh phat hien):
BMP khong mat mat, giu 1 ket noi HTTP, doc truoc khung video o luong phu."""
import http.client

import numpy as np
import pytest

import firesmoke.decision.v2_remote as vr
from firesmoke.app.worker import _WriteBehind, _prefetch


class _Resp:
    def __init__(self, body: bytes, will_close: bool = False):
        self.status, self._b, self.will_close = 200, body, will_close

    def read(self) -> bytes:
        return self._b


def _fake_conn(made: list, fail_on: tuple[int, int] | None = None, close_after: int | None = None):
    class Conn:
        def __init__(self, host, port, timeout=None):
            self.n = 0
            made.append(self)

        def request(self, method, url, body=None, headers=None):
            self.n += 1
            self.last = (method, url, body, headers)

        def getresponse(self):
            if fail_on == (len(made), self.n):  # may chu da dong ket noi keep-alive cu
                raise http.client.RemoteDisconnected("closed")
            return _Resp(b'{"ok": true}', will_close=close_after is not None and self.n == close_after)

        def close(self):
            pass

    return Conn


def test_transport_reuses_one_connection(monkeypatch):
    made = []
    monkeypatch.setattr(vr.http.client, "HTTPConnection", _fake_conn(made))
    call = vr.http_transport("http://127.0.0.1:8001")
    for _ in range(5):
        assert call("GET", "/health") == {"ok": True}
    assert len(made) == 1 and made[0].n == 5


def test_transport_retries_once_when_kept_connection_was_closed(monkeypatch):
    made = []
    monkeypatch.setattr(vr.http.client, "HTTPConnection", _fake_conn(made, fail_on=(1, 3)))
    call = vr.http_transport("http://127.0.0.1:8001")
    for _ in range(4):
        assert call("POST", "/v1/cameras/c/frame", data=b"BM" + bytes(64)) == {"ok": True}
    assert [c.n for c in made] == [3, 2]   # lan 3 tren ket noi cu loi -> gui lai 1 lan tren ket noi moi


def test_transport_opens_new_connection_when_server_says_close(monkeypatch):
    made = []
    monkeypatch.setattr(vr.http.client, "HTTPConnection", _fake_conn(made, close_after=2))
    call = vr.http_transport("http://127.0.0.1:8001")
    for _ in range(3):
        call("GET", "/health")
    assert [c.n for c in made] == [2, 1]


def test_transport_does_not_retry_a_fresh_connection(monkeypatch):
    made = []

    class Refused:
        def __init__(self, *a, **k):
            made.append(self)

        def request(self, *a, **k):
            raise ConnectionRefusedError("no server")

        def close(self):
            pass

    monkeypatch.setattr(vr.http.client, "HTTPConnection", Refused)
    with pytest.raises(ConnectionError):
        vr.http_transport("http://127.0.0.1:8001")("GET", "/health")
    assert len(made) == 1


def test_frame_upload_is_named_bmp(monkeypatch):
    made = []
    monkeypatch.setattr(vr.http.client, "HTTPConnection", _fake_conn(made))
    vr.http_transport("http://127.0.0.1:8001")("POST", "/v1/cameras/c/frame", data=b"BM" + bytes(8))
    body = made[0].last[2]
    assert b'filename="f.bmp"' in body and b"Content-Type: image/bmp" in body


def test_prefetch_keeps_order_and_reraises():
    assert list(_prefetch(iter(range(200)), 4)) == list(range(200))

    def broken():
        yield 1
        raise ValueError("doc khung loi")

    g = _prefetch(broken(), 2)
    assert next(g) == 1
    with pytest.raises(ValueError):
        next(g)


def test_prefetch_stops_its_thread_when_closed_early():
    import threading

    g = _prefetch(iter(range(10_000)), 2)
    assert next(g) == 0
    g.close()
    assert not any(t.name == "frame-prefetch" and t.is_alive() for t in threading.enumerate())


def test_prefetch_close_waits_for_a_slow_read():
    # Tua ngay sau close(): luong doc truoc phai dung han, khong con doc chung VideoCapture voi luong chinh
    import threading
    import time

    def slow():
        yield 0
        time.sleep(2.5)   # 1 lan doc khung cham hon thoi gian cho cu (2 s)
        yield 1

    g = _prefetch(slow(), 2)
    assert next(g) == 0
    g.close()
    assert not any(t.name == "frame-prefetch" and t.is_alive() for t in threading.enumerate())


def test_stream_keeps_the_original_error_when_writer_also_fails(tmp_path):
    import threading
    from types import SimpleNamespace

    from firesmoke.app.worker import _stream

    writer_may_fail = threading.Event()

    def on_frame(frame, result, ts):
        writer_may_fail.wait(5)
        raise OSError("ghi ket qua loi")

    calls = []

    def process_frame(frame, ts):
        calls.append(ts)
        if len(calls) == 2:
            writer_may_fail.set()
            raise RuntimeError("may chu v2 mat ket noi")

    frames = [(np.zeros((8, 8, 3), np.uint8), float(i)) for i in range(5)]
    job = SimpleNamespace(width=8, kind="video", source="a.mp4", live_dir=tmp_path, run_id=1)
    client = SimpleNamespace(stream=lambda: iter(frames))
    with pytest.raises(RuntimeError, match="mat ket noi"):
        _stream(job, client, SimpleNamespace(process_frame=process_frame), SimpleNamespace(on_frame=on_frame))


def test_bmp_frame_is_pixel_identical():
    import cv2

    frame = np.random.default_rng(1).integers(0, 256, (1138, 640, 3), dtype=np.uint8)
    ok, buf = cv2.imencode(".bmp", frame)
    assert ok and np.array_equal(cv2.imdecode(buf, cv2.IMREAD_COLOR), frame)


def test_write_behind_keeps_order_and_drains():
    got = []
    wb = _WriteBehind(lambda i: got.append(i), size=2)
    for i in range(100):
        wb.submit(i)
    wb.drain()
    assert got == list(range(100))
    wb.submit(100)
    wb.close()
    assert got[-1] == 100


def test_write_behind_reraises_errors_in_main_thread():
    def boom(i):
        if i == 3:
            raise OSError("dia day")

    wb = _WriteBehind(boom, size=2)
    with pytest.raises(OSError):
        for i in range(10):
            wb.submit(i)
        wb.close()
