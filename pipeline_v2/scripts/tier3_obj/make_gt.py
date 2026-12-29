"""Gop nhan tay (gt_rough_*.json) -> gt.json: moi box tay duoc SAM 2.1 (prompt = box tay) siet lai; chi nhan box SAM neu
IoU(SAM, tay) >= 0.5 (SAM khong lech sang vat khac), nguoc lai giu box tay. Vung bo qua ('') giu nguyen. Ve anh kiem tra."""
import glob
import json
import os
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding="utf-8")
T = sys.argv[1]
FONT = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 16)


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    i = ix * iy
    return i / max((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i, 1e-9)


def nhom(fid, src):
    if "My Phone" in src:
        g = "dien_thoai"
    elif "_cao" in src:
        g = "goc_cao"
    else:
        g = "goc_ngang"
    ir = "hong-ngoai" in src or "hong_ngoai" in src
    return g, ir


def main():
    from ultralytics import SAM
    sam = SAM("E:/firesmoke_obj/weights/sam2.1_b.pt")
    rough = {}
    for f in sorted(glob.glob(f"{T}/gt_rough_*.json")):
        rough.update({k: v for k, v in json.load(open(f, encoding="utf-8")).items() if not k.startswith("_")})
    cand = json.load(open(f"{T}/cand.json", encoding="utf-8"))
    os.makedirs(f"{T}/gt_check", exist_ok=True)
    gt, n_sam, n_keep = {}, 0, 0
    for fid, objs in sorted(rough.items()):
        img = cv2.imread(f"{T}/frames/{fid}.jpg")
        H, W = img.shape[:2]
        lab = [o for o in objs if o[0]]
        boxes = [[max(0, b[0]), max(0, b[1]), min(W, b[2]), min(H, b[3])] for _, b in lab]
        tight = []
        if boxes:
            r = sam(img, bboxes=boxes, verbose=False)[0]
            for k, b in enumerate(boxes):
                m = r.masks.data[k].cpu().numpy() > 0.5 if r.masks is not None and k < len(r.masks.data) else None
                if m is not None and m.any():
                    ys, xs = np.where(m)
                    sb = [float(xs.min()), float(ys.min()), float(xs.max() + 1), float(ys.max() + 1)]
                    if iou(sb, b) >= 0.5:
                        tight.append(sb)
                        n_sam += 1
                        continue
                tight.append([float(v) for v in b])
                n_keep += 1
        out = [{"box": [round(v, 1) for v in t], "ok": o[0].split("|")} for o, t in zip(lab, tight)]
        out += [{"box": [float(v) for v in o[1]], "ok": []} for o in objs if not o[0]]
        g, ir = nhom(fid, cand[fid]["src"])
        gt[fid] = {"W": W, "H": H, "nhom": g, "ir": ir, "src": cand[fid]["src"], "objs": out}
        im = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
        d = ImageDraw.Draw(im)
        for o in out:
            col = (255, 255, 0) if not o["ok"] else (60, 255, 60)
            d.rectangle(o["box"], outline=col, width=3)
            if o["ok"]:
                d.text((o["box"][0] + 3, o["box"][1] + 3), "|".join(o["ok"][:2]), fill=col, font=FONT,
                       stroke_width=2, stroke_fill=(0, 0, 0))
        k = 1920 / max(W, H) if max(W, H) < 1000 else 1.0
        im = im.resize((int(W * k), int(H * k)))
        im.save(f"{T}/gt_check/{fid}.jpg", quality=85)
    json.dump(gt, open(f"{T}/gt.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    n = sum(len([o for o in g["objs"] if o["ok"]]) for g in gt.values())
    print(f"gt.json: {len(gt)} khung, {n} do vat (SAM siet {n_sam}, giu box tay {n_keep}), "
          f"{sum(len(g['objs']) for g in gt.values()) - n} vung bo qua")


if __name__ == "__main__":
    main()
