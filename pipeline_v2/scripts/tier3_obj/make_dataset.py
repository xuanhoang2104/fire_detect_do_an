"""Dung bo train detector do vat: anh cong khai (oi, lvis) + anh dung mien co nhan gia (dom) + BAN SAO tang cuong:
  ir/  : gia hong ngoai (xam, gamma, tuong phan cao, mo + nhieu) cho --ir_frac anh mau (nhan giu nguyen)
  fe/  : gia meo ong kinh goc rong (barrel, k ngau nhien) cho --fe_frac anh cong khai; box bien doi theo diem bien
Val (chi de theo doi khi train, KHONG phai bo do): anh dom tu VAL_VIDEOS + --val_pub anh cong khai ngau nhien.
Ra: <data>/lists/{train,val}.txt, <data>/data.yaml (ten lop tieng Anh = loi nhac khoi tao YOLOE)."""
import argparse
import glob
import json
import os
import random
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from objclasses import CLASSES  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
VAL_VIDEOS = ("12_nen_tu-sang_khach_dem_canh", "13_nen_led-mau_tu-sang_khach_dem_canh",
              "07_giay_tu-nhien_cua-bep_ngay_canh", "08_giay_tu-nhien_cua-bep_ngay_canh")


def read_labels(p):
    if not os.path.exists(p):
        return []
    return [list(map(float, l.split())) for l in open(p) if l.strip()]


def write_labels(p, rows):
    with open(p, "w") as f:
        for c, cx, cy, w, h in rows:
            if w > 0.003 and h > 0.003:
                f.write(f"{int(c)} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}\n")


def ir_like(im, rng):
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
    g = np.power(g, rng.uniform(0.6, 1.1))
    g = np.clip((g - g.mean()) * rng.uniform(1.1, 1.6) + g.mean() + rng.uniform(-0.05, 0.1), 0, 1)
    g = cv2.GaussianBlur(g, (0, 0), rng.uniform(0.3, 1.2))
    g = np.clip(g + np.random.default_rng(rng.randint(0, 1 << 30)).normal(0, rng.uniform(0.01, 0.04), g.shape), 0, 1)
    return cv2.cvtColor((g * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)


def fisheye(im, rows, k):
    """Meo thung: anh dich lay mau anh goc tai r_u = r_d (1 + k r_d^2) (toa do chuan hoa theo nua duong cheo)."""
    H, W = im.shape[:2]
    cx, cy, R = W / 2, H / 2, np.hypot(W / 2, H / 2)
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    xd, yd = (xs - cx) / R, (ys - cy) / R
    f = 1 + k * (xd ** 2 + yd ** 2)
    out = cv2.remap(im, (xd * f * R + cx).astype(np.float32), (yd * f * R + cy).astype(np.float32), cv2.INTER_LINEAR,
                    borderMode=cv2.BORDER_CONSTANT)
    new = []
    for c, bx, by, bw, bh in rows:
        x1, y1, x2, y2 = (bx - bw / 2) * W, (by - bh / 2) * H, (bx + bw / 2) * W, (by + bh / 2) * H
        t = np.linspace(0, 1, 16)
        px = np.concatenate([x1 + (x2 - x1) * t, np.full(16, x2), x2 - (x2 - x1) * t, np.full(16, x1)])
        py = np.concatenate([np.full(16, y1), y1 + (y2 - y1) * t, np.full(16, y2), y2 - (y2 - y1) * t])
        ux, uy = (px - cx) / R, (py - cy) / R
        ru = np.hypot(ux, uy)
        rd = ru.copy()
        for _ in range(8):  # giai r_u = r_d (1 + k r_d^2)
            rd = ru / (1 + k * rd ** 2)
        s = np.where(ru > 1e-9, rd / np.maximum(ru, 1e-9), 1)
        qx, qy = ux * s * R + cx, uy * s * R + cy
        a1, b1, a2, b2 = max(qx.min(), 0), max(qy.min(), 0), min(qx.max(), W), min(qy.max(), H)
        if a2 > a1 and b2 > b1:
            new.append((c, (a1 + a2) / 2 / W, (b1 + b2) / 2 / H, (a2 - a1) / W, (b2 - b1) / H))
    return out, new


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="E:/firesmoke_obj/data")
    ap.add_argument("--ir_frac", type=float, default=0.15)
    ap.add_argument("--fe_frac", type=float, default=0.10)
    ap.add_argument("--val_pub", type=int, default=400)
    ap.add_argument("--dom", type=int, default=1, help="0 = chi anh cong khai (ban A)")
    ap.add_argument("--pub", type=int, default=0, help="1 = them anh cong khai OI/LVIS (17/10: mac dinh TAT - nhan thieu lop "
                                                        "lam ban A mat recall tren bo do .313 -> .115)")
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    D = a.data
    rng = random.Random(0)
    dom_index = json.load(open(f"{D}/dom_index.json", encoding="utf-8")) if a.dom else {}
    pub = sorted(glob.glob(f"{D}/images/oi/*.jpg") + glob.glob(f"{D}/images/lvis/*.jpg")) if (a.pub or not a.dom) else []
    dom = sorted(glob.glob(f"{D}/images/dom/*.jpg")) if a.dom else []
    # anh tai theo chuyen muc (wc_ Commons, vq_ Viet VQA) ma thay khong khoanh duoc vat nao (hinh ve, banner, canh ngoai troi...)
    # -> bo, tranh thanh hang tram anh nen nhieu (17/10)
    n0 = len(dom)
    dom = [p for p in dom if not os.path.basename(p).startswith(("wc_", "vq_"))
           or read_labels(p.replace("\\", "/").replace("/images/", "/labels/")[:-4] + ".txt")]
    print(f"anh mien: {len(dom)}/{n0} (bo {n0 - len(dom)} anh wc_/vq_ khong co nhan -> bo)")
    rng.shuffle(pub)
    val = set(pub[:a.val_pub])
    for p in dom:
        n = os.path.splitext(os.path.basename(p))[0]
        if any(v in dom_index.get(n, {}).get("src", "") for v in VAL_VIDEOS):
            val.add(p)
    train = [p for p in pub + dom if p not in val]
    IR, FE = f"ir{a.tag}", f"fe{a.tag}"
    for sub in (IR, FE):
        os.makedirs(f"{D}/images/{sub}", exist_ok=True)
        os.makedirs(f"{D}/labels/{sub}", exist_ok=True)
    extra = []
    color = [p for p in train if "/dom/" not in p.replace("\\", "/") or not os.path.basename(p).startswith(("ez02", "ez03"))]
    for p in rng.sample(color, int(a.ir_frac * len(color))):
        im = cv2.imread(p)
        src = p.replace("\\", "/").split("/images/")[1].replace("/", "_")
        q = f"{D}/images/{IR}/{src}"
        cv2.imwrite(q, ir_like(im, rng), [cv2.IMWRITE_JPEG_QUALITY, 90])
        write_labels(f"{D}/labels/{IR}/{src[:-4]}.txt", read_labels(p.replace("/images/", "/labels/").replace("\\images\\", "\\labels\\")[:-4] + ".txt"))
        extra.append(q)
    pub_train = [p for p in train if "/dom/" not in p.replace("\\", "/")]
    for p in rng.sample(pub_train, int(a.fe_frac * len(pub_train))):
        im = cv2.imread(p)
        rows = read_labels(p.replace("/images/", "/labels/").replace("\\images\\", "\\labels\\")[:-4] + ".txt")
        out, new = fisheye(im, rows, rng.uniform(0.15, 0.35))
        src = p.replace("\\", "/").split("/images/")[1].replace("/", "_")
        q = f"{D}/images/{FE}/{src}"
        cv2.imwrite(q, out, [cv2.IMWRITE_JPEG_QUALITY, 90])
        write_labels(f"{D}/labels/{FE}/{src[:-4]}.txt", new)
        extra.append(q)
    os.makedirs(f"{D}/lists", exist_ok=True)
    train_all = train + extra
    open(f"{D}/lists/train{a.tag}.txt", "w").write("\n".join(p.replace("\\", "/") for p in train_all) + "\n")
    open(f"{D}/lists/val{a.tag}.txt", "w").write("\n".join(p.replace("\\", "/") for p in sorted(val)) + "\n")
    names = "\n".join(f"  {i}: {en}" for i, (vi, en) in enumerate(CLASSES))
    open(f"{D}/data{a.tag}.yaml", "w", encoding="utf-8").write(
        f"# detector do vat Tier 3 (vi theo thu tu: {', '.join(vi for vi, en in CLASSES)})\n"
        f"path: {D}\ntrain: lists/train{a.tag}.txt\nval: lists/val{a.tag}.txt\nnames:\n{names}\n")
    cnt = np.zeros(len(CLASSES), int)
    for p in train_all:
        for r in read_labels(p.replace("/images/", "/labels/")[:-4] + ".txt"):
            cnt[int(r[0])] += 1
    print(f"train {len(train_all)} anh (goc {len(train)}, ir {int(a.ir_frac * len(color))}, fe {int(a.fe_frac * len(pub_train))}), val {len(val)}")
    print("box/lop train:", {CLASSES[i][0]: int(c) for i, c in enumerate(cnt)})


if __name__ == "__main__":
    main()
