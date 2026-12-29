"""Ve chu thich tieng Viet len khung (giong video kiem dinh scripts/tier2/31_run_hybrid.py): bang muc da chot, vet lua/khoi
(net dut = lua bi che), box tho cua YOLO >= 0.10, ban do do vat Tier 3 (khai bao tay = net day "(KB)", CLIP doi nhan = "*"),
dong ngu canh + dac trung cua vet nguy hiem nhat. Font DejaVu (kem trong goi, du dau tieng Viet, chay duoc tren Linux)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .common.boxes import Det, iou
from .tier2.hybrid import LEVEL_VI, NGHI_NGO, NGUY_HIEM, THEO_DOI
from .tier3.context import describe

FONT_DIR = Path(__file__).resolve().parents[1] / "fonts"
COL = {0: (40, 150, 70), 1: (90, 105, 130), 2: (235, 140, 0), 3: (215, 30, 30)}
BOX = {THEO_DOI: (175, 175, 175), NGHI_NGO: (255, 165, 0), NGUY_HIEM: (255, 40, 40)}
CTX_COL = {"nguon_hop_le": (120, 220, 120), "nguon_sang": (120, 220, 120), "de_chay_cao": (255, 120, 220),
           "de_chay_vua": (200, 150, 255), "dien": (255, 230, 0)}


@lru_cache(maxsize=16)
def _fonts(out_w: int):
    p = FONT_DIR / "DejaVuSans.ttf"
    return ImageFont.truetype(str(p), max(18, out_w // 38)), ImageFont.truetype(str(p), max(13, out_w // 70))


def _dashed(dr: ImageDraw.ImageDraw, xy, color, w=3, dash=10):
    x1, y1, x2, y2 = xy
    for (a, b, c, d) in ((x1, y1, x2, y1), (x2, y1, x2, y2), (x2, y2, x1, y2), (x1, y2, x1, y1)):
        n = max(1, int(max(abs(c - a), abs(d - b)) // dash))
        for i in range(0, n, 2):
            dr.line((a + (c - a) * i / n, b + (d - b) * i / n, a + (c - a) * min(i + 1, n) / n, b + (d - b) * min(i + 1, n) / n),
                    fill=color, width=w)


def render(frame: np.ndarray, dec, dets, awake: bool, title: str, out_w: int = 1280, ctx=None) -> np.ndarray:
    h, w = frame.shape[:2]
    if h > w:  # video doc: giu chieu cao ~900
        out_w = max(360, int(round(w * 900 / h)))
    img = cv2.resize(frame, (out_w, int(round(h * out_w / w))), interpolation=cv2.INTER_AREA)
    pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    dr = ImageDraw.Draw(pil)
    W, Hh = pil.size
    f, fs = _fonts(out_w)
    if ctx is not None:
        for o in ctx.all_objects:
            col = CTX_COL.get(o.cat)
            if col and o.score >= ctx.g["min_score"].get(o.cat, 1.0):
                kb = o.n_seen >= 999
                dr.rectangle((o.box.x1 * W, o.box.y1 * Hh, o.box.x2 * W, o.box.y2 * Hh), outline=col, width=3 if kb else 1)
                dr.text((o.box.x1 * W + 2, o.box.y1 * Hh + 1), o.name + (" (KB)" if kb else "*" if o.verify == "doi" else ""),
                        fill=col, font=fs)
    shown: list[Det] = []
    for d in sorted(dets, key=lambda d: -d.score):
        if d.score >= 0.10 and all(k.cls != d.cls or iou(k, d) <= 0.5 for k in shown):
            shown.append(d)
            dr.rectangle((d.x1 * W, d.y1 * Hh, d.x2 * W, d.y2 * Hh), outline=(0, 200, 230), width=1)
            dr.text((d.x1 * W + 2, d.y2 * Hh + 1), f"{'L' if d.cls == 0 else 'K'}{d.score:.2f}", fill=(0, 200, 230), font=fs)
    top = None
    for tr in dec.tracks:
        b = tr.box
        xy = (b.x1 * W, b.y1 * Hh, b.x2 * W, b.y2 * Hh)
        c = BOX.get(tr.level, BOX[THEO_DOI])
        if tr.state == "hidden":
            _dashed(dr, xy, c)
        else:
            dr.rectangle(xy, outline=c, width=3)
        lab = f"#{tr.tid} {'lửa' if tr.cls == 0 else 'khói'} {LEVEL_VI[tr.level]} {tr.reason}"[:70]
        tw = dr.textlength(lab, font=fs)
        ty = max(0, xy[1] - fs.size - 4)
        dr.rectangle((xy[0], ty, xy[0] + tw + 4, ty + fs.size + 3), fill=(0, 0, 0))
        dr.text((xy[0] + 2, ty + 1), lab, fill=c, font=fs)
        if top is None or (tr.level, tr.risk or 0) > (top.level, top.risk or 0):
            top = tr
    bh = int(f.size * 1.6)
    dr.rectangle((0, 0, W, bh), fill=COL[dec.latched])
    txt = LEVEL_VI[dec.latched]
    if dec.latched == NGUY_HIEM and dec.first["nguy_hiem"] is not None:
        txt += f" (chốt {dec.first['nguy_hiem']:.1f}s)"
    dr.text((8, (bh - f.size) // 2), txt, fill=(255, 255, 255), font=f)
    info = f"tức thời: {LEVEL_VI[dec.level]} · t={dec.t:.1f}s · Tier0 {'thức' if awake else 'ngủ'} · {'hồng ngoại' if dec.mode == 'ir' else 'màu'}"
    dr.rectangle((0, bh, W, bh + fs.size + 6), fill=(0, 0, 0))
    dr.text((8, bh + 3), info, fill=(255, 255, 255), font=fs)
    lines = [title]
    if top is not None and top.context:
        lines.append("Ngữ cảnh: " + describe(top.context))
    if top is not None and top.features:
        ft = top.features
        lines.append(f"#{top.tid}: KT {ft.get('kich_thuoc', 0):.1f}% · HD {ft.get('doi_hinh_dang', 0):.2f} · LL {ft.get('lon_len', 0):.1f} · "
                     f"DĐC {ft.get('dao_dong_canh', 0):.1f}% · YOLO {ft.get('diem_yolo', 0):.2f} · TC {ft.get('tien_canh', 0):.2f}")
    ph = (fs.size + 4) * len(lines) + 6
    dr.rectangle((0, Hh - ph, W, Hh), fill=(0, 0, 0))
    for i, ln in enumerate(lines):
        dr.text((8, Hh - ph + 3 + i * (fs.size + 4)), ln[:110], fill=(255, 255, 255) if i else (255, 230, 120), font=fs)
    return cv2.cvtColor(np.asarray(pil), cv2.COLOR_RGB2BGR)
