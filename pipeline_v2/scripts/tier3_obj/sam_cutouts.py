"""Anh cat nen trong suot (RGBA) bang SAM 2.1 cho lop Objaverse KHONG co (ban tho, lu huong, nhang) — 19/10/2026.
Nguon: anh tai theo chuyen muc (wc_/vq_), box thay khoanh DUNG lop goi y (apply_filter.filt + filter_params). Moi box -> SAM
(prompt = box) -> mat na -> cat RGBA -> synth/renders2/cXX/sam_<anh>_<i>.png. Bo mat na < 30% dien tich box (SAM lech)."""
import json
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apply_filter import filt  # noqa: E402
from objclasses import CLASSES  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
D = "E:/firesmoke_obj/data"
OUT = "E:/firesmoke_obj/synth/renders2"
WANT = {"bàn thờ": 150, "lư hương": 150, "nhang": 120}


def main():
    from ultralytics import SAM
    sam = SAM("E:/firesmoke_obj/weights/sam2.1_b.pt")
    raw = json.load(open(f"{D}/teacher_raw2.json", encoding="utf-8"))
    index = json.load(open(f"{D}/dom_index.json", encoding="utf-8"))
    P = json.load(open(f"{D}/filter_params.json"))["params"]
    cls_of = {vi: i for i, (vi, en) in enumerate(CLASSES)}
    got = {k: 0 for k in WANT}
    for name, rows in raw.items():
        hint = set(index.get(name, {}).get("hint", []))
        if not name.startswith(("vq_", "wc_")) or not hint & set(WANT):
            continue
        boxes = [b for b in filt(rows, P, hint) if b[5] in WANT and b[5] in hint and got[b[5]] < WANT[b[5]]
                 and min(b[2] - b[0], b[3] - b[1]) >= 48]
        if not boxes:
            continue
        img = cv2.imread(f"{D}/images/dom/{name}.jpg")
        r = sam(img, bboxes=[b[:4] for b in boxes], verbose=False)[0]
        if r.masks is None:
            continue
        for i, b in enumerate(boxes):
            m = r.masks.data[i].cpu().numpy() > 0.5
            x1, y1, x2, y2 = [int(v) for v in b[:4]]
            if m[y1:y2, x1:x2].sum() < 0.3 * (x2 - x1) * (y2 - y1):
                continue
            ys, xs = np.where(m)
            a1, b1, a2, b2 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
            rgba = np.dstack([img[b1:b2, a1:a2], (m[b1:b2, a1:a2] * 255).astype(np.uint8)])
            d = f"{OUT}/c{cls_of[b[5]]:02d}"
            os.makedirs(d, exist_ok=True)
            cv2.imwrite(f"{d}/sam_{name[:40]}_{i}.png", rgba)
            got[b[5]] += 1
    print("XONG CAT SAM:", got)


if __name__ == "__main__":
    main()
