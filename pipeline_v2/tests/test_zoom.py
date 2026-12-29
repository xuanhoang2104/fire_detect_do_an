"""Test B2 phong to co muc tieu (pv2/tier1/zoom.py, docs/44 muc 4.1) bang khung gia + YOLO gia (biet truoc dap an)."""
import numpy as np

from pv2.common.boxes import Det
from pv2.tier1.zoom import ZoomConfig, select_crops, weak_candidates, zoom_dets, Cand

W, H = 1280, 720            # khung goc 16:9; luoi Tier 0 = 320 x 180
FW, FH = 320, 180


def _frame(blobs=()):
    """Nen xam toi; moi blob = (x, y, r) diem anh khung goc -> dom cam sang (qua luat mau lua)."""
    f = np.full((H, W, 3), 70, np.uint8)
    for x, y, r in blobs:
        f[y - r:y + r, x - r:x + r] = (40, 140, 255)  # BGR cam sang: Y > Cb, Cr > Cb, sang hon trung binh
    return f


def _fg(blobs=(), pad=1):
    m = np.zeros((FH, FW), bool)
    for x, y, r in blobs:
        s = FW / W
        m[max(0, int((y - r) * s) - pad):int((y + r) * s) + pad + 1, max(0, int((x - r) * s) - pad):int((x + r) * s) + pad + 1] = True
    return m


class FakeYolo:
    """Tra box co dinh theo toa do chuan hoa CUA ANH DUOC GOI (o cat); ghi lai kich thuoc anh moi lan goi."""

    def __init__(self, boxes=()):
        self.boxes, self.calls = list(boxes), []

    def __call__(self, img):
        self.calls.append(img.shape[:2])
        return list(self.boxes)


def test_off_mode_never_calls_yolo():
    y = FakeYolo([Det(0, 0.4, 0.4, 0.6, 0.6, 0.9)])
    out, n = zoom_dets(y, _frame([(900, 200, 6)]), [], _fg([(900, 200, 6)]), False, ZoomConfig(mode=""))
    assert out == [] and n == 0 and y.calls == []


def test_color_candidate_crop_is_2x_and_box_maps_back():
    blob = (640, 360, 6)                                  # giua khung -> o cat khong bi day, tam o = dom lua
    y = FakeYolo([Det(0, 0.45, 0.45, 0.55, 0.55, 0.4)])  # box giua o cat
    out, n = zoom_dets(y, _frame([blob]), [], _fg([blob]), False, ZoomConfig(mode="M"))
    assert n == 1 and y.calls == [(640, 640)]           # canh o = 1280 / 2 => YOLO 640 thay phong 2x
    assert len(out) == 1 and out[0].source == "zoom" and out[0].cls == 0
    cx, cy = (out[0].x1 + out[0].x2) / 2 * W, (out[0].y1 + out[0].y2) / 2 * H
    assert abs(cx - 640) < 12 and abs(cy - 360) < 12, (cx, cy)   # tam box ve dung cho dom lua
    y2 = FakeYolo([Det(0, 0.45, 0.45, 0.55, 0.55, 0.4)])           # dom gan mep tren: o bi day xuong,
    out2, _ = zoom_dets(y2, _frame([(900, 200, 6)]), [], _fg([(900, 200, 6)]), False, ZoomConfig(mode="M"))
    assert out2 == []                                               # box giua o luc nay xa dom lua -> bo


def test_crop_is_pushed_inside_frame_and_portrait_side():
    c = Cand("M", 0.99, 0.99, 1.0, 1.0, 5)
    cr = select_crops([c], W, H, ZoomConfig(mode="M"))[0]
    assert cr.side == 640 and cr.x1 == W - 640 and cr.y1 == H - 640
    crp = select_crops([Cand("M", 0.5, 0.5, 0.51, 0.51, 5)], 480, 854, ZoomConfig(mode="M"))[0]
    assert crp.side == 427 and 0 <= crp.x1 <= 480 - 427   # doc: canh = canh dai / 2


def test_far_box_and_smoke_box_are_dropped():
    blob = (900, 200, 6)
    y = FakeYolo([Det(0, 0.0, 0.0, 0.08, 0.08, 0.9),     # goc o cat: xa ung vien
                  Det(1, 0.45, 0.45, 0.55, 0.55, 0.9)])   # khoi: B2 chi them box lua
    out, n = zoom_dets(y, _frame([blob]), [], _fg([blob]), False, ZoomConfig(mode="M"))
    assert n == 1 and out == []


def test_color_needs_foreground_and_color_mode():
    blob = (900, 200, 6)
    y = FakeYolo([Det(0, 0.45, 0.45, 0.55, 0.55, 0.4)])
    assert zoom_dets(y, _frame([blob]), [], _fg(), False, ZoomConfig(mode="M")) == ([], 0)       # dung yen
    assert zoom_dets(y, _frame([blob]), [], _fg([blob]), True, ZoomConfig(mode="M")) == ([], 0)  # khung IR
    assert y.calls == []


def test_weak_box_branch():
    blob = (640, 360, 4)
    weak = Det(0, 630 / W, 350 / H, 650 / W, 370 / H, 0.08)
    strong = Det(0, 630 / W, 350 / H, 650 / W, 370 / H, 0.30)
    cfg = ZoomConfig(mode="B")
    assert [c.kind for c in weak_candidates([weak], _fg([blob]), W, H, cfg)] == ["B"]
    assert weak_candidates([weak], _fg(), W, H, cfg) == []                   # khong co tien canh trong box
    assert weak_candidates([strong], _fg([blob]), W, H, cfg) == []           # da >= 0,25: khong can phong
    assert weak_candidates([Det(1, 630 / W, 350 / H, 650 / W, 370 / H, 0.08)], _fg([blob]), W, H, cfg) == []  # khoi
    y = FakeYolo([Det(0, 0.45, 0.45, 0.55, 0.55, 0.5)])
    out, n = zoom_dets(y, _frame(), [weak], _fg([blob]), True, cfg)        # nhanh B chay ca khung IR
    assert n == 1 and len(out) == 1


def test_at_most_two_crops_and_shared_crop():
    blobs = [(100, 100, 4), (1180, 100, 4), (100, 620, 4), (1180, 620, 4), (130, 110, 4)]
    y = FakeYolo()
    _, n = zoom_dets(y, _frame(blobs), [], _fg(blobs), False, ZoomConfig(mode="M"))
    assert n == 2   # 5 ung vien, o thu nhat chua luon dom (130, 110)


def test_large_component_or_already_strong_is_skipped():
    big = (640, 360, 120)   # dom canh 240 px
    y = FakeYolo()
    _, n = zoom_dets(y, _frame([big]), [], _fg([big]), False, ZoomConfig(mode="M", max_side_frac=0.15))
    assert n == 0                                         # 240 > 0,15 * 1280 = 192 -> bo
    small = (900, 200, 6)
    strong = Det(0, 880 / W, 180 / H, 920 / W, 220 / H, 0.6)
    _, n = zoom_dets(y, _frame([small]), [strong], _fg([small]), False, ZoomConfig(mode="M"))
    assert n == 0 and y.calls == []                       # luot chinh da co box lua >= 0,25 tai do
