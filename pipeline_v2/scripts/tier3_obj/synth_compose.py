"""Ghep anh MO PHONG: vat 3D render nhieu goc (render_views.py) dan len khung camera THAT -> images/syn + labels/syn. 18/10/2026.
Nen: anh train cua bo B (lists/train_B.txt, chi anh mien: uu tien khung Ezviz + o cat), giu nhan san co cua nen (bo box nen
bi vat dan che >= 60%). Moi anh 1-4 vat; chieu cao vat log-deu 3-35% chieu cao khung (nhieu vat NHO = o xa); khop sang toi theo
vung nen, nen IR -> vat xam; mo + nhieu ngau nhien; lat ngang; 20% cho phep vat bi cat o mep (giu box neu >= 50% con thay).
Ghi lists/train_S.txt (= train_B + anh mo phong), data_S.yaml (val = val_B)."""
import glob
import json
import math
import os
import random
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from objclasses import CLASSES  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
D = "E:/firesmoke_obj/data"
R = "E:/firesmoke_obj/synth/renders"
RS = ["E:/firesmoke_obj/synth/renders"]
SURFACE = False  # vong 4 (tag syn3): dat vat len mat do / san + bong
SUPPORT = {"bàn", "tủ", "bàn thờ", "ghế", "giường", "sofa"}
BIG = {"sofa", "giường", "nệm", "bàn", "ghế", "tủ", "rèm cửa", "cửa", "bàn thờ", "TV", "người", "thảm", "chăn", "bếp gas"}


def read_labels(p):
    return [list(map(float, l.split())) for l in open(p) if l.strip()] if os.path.exists(p) else []


def load_cutouts():
    cuts = {}
    for f in [f for r in RS for f in glob.glob(f"{r}/c*/*.png")]:
        c = int(os.path.basename(os.path.dirname(f))[1:])
        cuts.setdefault(c, []).append(f)
    return cuts


def cutout(path):
    im = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if im is None or im.shape[2] < 4:
        return None
    a = im[:, :, 3]
    ys, xs = np.where(a > 20)
    if len(xs) < 50:
        return None
    return im[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def is_ir(img):
    b, g, r = [img[:, :, i].astype(np.float32) for i in range(3)]
    return float(np.mean(np.abs(b - g)) + np.mean(np.abs(g - r))) < 6


def paste(bg, cut, x, y, rng, ir):
    H, W = bg.shape[:2]
    h, w = cut.shape[:2]
    rgb, a = cut[:, :, :3].astype(np.float32), cut[:, :, 3].astype(np.float32) / 255
    a = cv2.GaussianBlur(cv2.erode(a, np.ones((2, 2), np.uint8)), (3, 3), 0)
    x1, y1, x2, y2 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x2 <= x1 or y2 <= y1:
        return None
    sub = bg[y1:y2, x1:x2].astype(np.float32)
    c_rgb, c_a = rgb[y1 - y:y2 - y, x1 - x:x2 - x], a[y1 - y:y2 - y, x1 - x:x2 - x]
    if ir:
        g = cv2.cvtColor(c_rgb.astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32)
        c_rgb = np.repeat(g[:, :, None], 3, axis=2) * rng.uniform(1.0, 1.4)
    m = max(float((c_rgb.mean(axis=2) * c_a).sum() / max(c_a.sum(), 1)), 1)
    c_rgb = np.clip(c_rgb * (float(sub.mean()) / m) ** rng.uniform(0.3, 0.8) * rng.uniform(0.8, 1.2), 0, 255)
    sig = rng.uniform(0, 1.2) * max(1, h / 120)
    if sig > 0.3:
        c_rgb = cv2.GaussianBlur(c_rgb, (0, 0), sig)
    c_rgb = np.clip(c_rgb + np.random.default_rng(rng.randint(0, 1 << 30)).normal(0, rng.uniform(1, 6), c_rgb.shape), 0, 255)
    bg[y1:y2, x1:x2] = (sub * (1 - c_a[:, :, None]) + c_rgb * c_a[:, :, None]).astype(np.uint8)
    ys, xs = np.where(c_a > 0.5)
    if len(xs) < 4:
        return None
    vis = len(xs) / max(float((a > 0.5).sum()), 1)
    return (x1 + xs.min(), y1 + ys.min(), x1 + xs.max() + 1, y1 + ys.max() + 1), vis


def main():
    global RS, SURFACE
    n_out = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
    tag = sys.argv[2] if len(sys.argv) > 2 else "syn"          # v2: syn2
    lst = sys.argv[3] if len(sys.argv) > 3 else "train_S"      # v2: train_S2
    base_lst = sys.argv[4] if len(sys.argv) > 4 else "train_B"  # v2: train_S (giu ca anh mo phong vong 1)
    SURFACE = tag.startswith("syn3")
    if tag != "syn":
        RS = ["E:/firesmoke_obj/synth/renders", "E:/firesmoke_obj/synth/renders2"]
    rng = random.Random(1)
    cuts = load_cutouts()
    print("vat cat:", {CLASSES[c][0]: len(v) for c, v in sorted(cuts.items())}, flush=True)
    train_b = [l.strip() for l in open(f"{D}/lists/{base_lst}.txt") if l.strip()]
    dom = [p for p in train_b if "/dom/" in p.replace("\\", "/") or "\\dom\\" in p]
    ez = [p for p in dom if os.path.basename(p).startswith("ez")]
    other = [p for p in dom if not os.path.basename(p).startswith("ez")]
    os.makedirs(f"{D}/images/{tag}", exist_ok=True)
    os.makedirs(f"{D}/labels/{tag}", exist_ok=True)
    classes = sorted(cuts)
    out = []
    for k in range(n_out):
        bp = rng.choice(ez) if rng.random() < 0.6 else rng.choice(other)
        bg = cv2.imread(bp)
        if bg is None:
            continue
        H, W = bg.shape[:2]
        ir = is_ir(bg)
        rows = read_labels(bp.replace("\\", "/").replace("/images/", "/labels/")[:-4] + ".txt")
        boxes = [(int(r[0]), ((r[1] - r[3] / 2) * W, (r[2] - r[4] / 2) * H, (r[1] + r[3] / 2) * W, (r[2] + r[4] / 2) * H)) for r in rows]
        cover = np.zeros((H, W), np.uint8)
        new = []
        for _ in range(rng.randint(1, 4)):
            c = rng.choice(classes)
            cut = cutout(rng.choice(cuts[c]))
            if cut is None:
                continue
            lo, hi = (0.12, 0.6) if CLASSES[c][0] in BIG else (0.03, 0.35)
            if SURFACE:  # vong 4: dat vat LEN mat do (mep tren ban/tu/ban tho/ghe/giuong co san) hoac SAN; to nho theo phoi canh
                sup = [b for cc, b in boxes if CLASSES[cc][0] in SUPPORT and b[2] - b[0] > 20]
                if CLASSES[c][0] not in BIG and sup and rng.random() < 0.6:
                    sb = rng.choice(sup)
                    foot = (rng.uniform(sb[0], sb[2]), sb[1] + 0.08 * (sb[3] - sb[1]))
                else:
                    foot = (rng.uniform(0, W), rng.uniform(0.5 * H, 0.99 * H))
                lo, hi = lo * (0.5 + foot[1] / H), hi * (0.5 + foot[1] / H)
            th = int(H * min(0.9, math.exp(rng.uniform(math.log(lo), math.log(hi)))))
            s = th / cut.shape[0]
            cut = cv2.resize(cut, (max(4, int(cut.shape[1] * s)), max(4, th)), interpolation=cv2.INTER_AREA)
            if rng.random() < 0.5:
                cut = cut[:, ::-1]
            h, w = cut.shape[:2]
            if SURFACE:
                x, y = int(foot[0] - w / 2), int(foot[1] - h)
                sh = np.zeros((H, W), np.float32)  # bong mo duoi chan vat
                cv2.ellipse(sh, (int(foot[0]), int(foot[1])), (max(2, int(0.45 * w)), max(1, int(0.08 * w))), 0, 0, 360, 1.0, -1)
                sh = cv2.GaussianBlur(sh, (0, 0), max(1.0, 0.06 * w)) * rng.uniform(0.2, 0.45)
                bg[:] = (bg.astype(np.float32) * (1 - sh[:, :, None])).astype(np.uint8)
            else:
                edge = rng.random() < 0.2
                x = rng.randint(-w // 2 if edge else 0, max(W - (w // 2 if edge else w), 1))
                y = rng.randint(int(0.1 * H), max(int(H - (h // 2 if edge else h)), int(0.1 * H) + 1))
            if any(max(0, min(x + w, b[2]) - max(x, b[0])) * max(0, min(y + h, b[3]) - max(y, b[1])) > 0.3 * w * h
                   for _, b in new):
                continue
            r = paste(bg, cut, x, y, rng, ir)
            if r is None or r[1] < 0.5:
                continue
            (bx1, by1, bx2, by2), _ = r
            cover[int(by1):int(by2), int(bx1):int(bx2)] = 1
            new.append((c, (bx1, by1, bx2, by2)))
        if not new:
            continue
        keep = []
        for c, b in boxes:
            x1, y1, x2, y2 = [int(max(0, v)) for v in b]
            area = max((x2 - x1) * (y2 - y1), 1)
            if cover[y1:y2, x1:x2].sum() < 0.6 * area:
                keep.append((c, b))
        name = f"{tag}_{k:05d}"
        cv2.imwrite(f"{D}/images/{tag}/{name}.jpg", bg, [cv2.IMWRITE_JPEG_QUALITY, int(rng.uniform(70, 95))])
        with open(f"{D}/labels/{tag}/{name}.txt", "w") as f:
            for c, (x1, y1, x2, y2) in keep + new:
                f.write(f"{c} {(x1 + x2) / 2 / W:.6f} {(y1 + y2) / 2 / H:.6f} {(x2 - x1) / W:.6f} {(y2 - y1) / H:.6f}\n")
        out.append(f"{D}/images/{tag}/{name}.jpg")
    open(f"{D}/lists/{lst}.txt", "w").write("\n".join(train_b + out) + "\n")
    y = open(f"{D}/data_B.yaml", encoding="utf-8").read().replace("lists/train_B.txt", f"lists/{lst}.txt")
    open(f"{D}/data_{lst.replace('train_', '')}.yaml", "w", encoding="utf-8").write(y)
    print(f"XONG GHEP: {len(out)} anh mo phong; {lst} = {len(train_b)} + {len(out)}", flush=True)


if __name__ == "__main__":
    main()
