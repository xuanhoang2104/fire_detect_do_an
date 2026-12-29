"""KHO MAU (prototype / kNN) de dat lai TEN cho box detector — 18/10/2026.
build : cat vat mau -> nhung DINOv2 (base/large, token CLS) + CLIP ViT-L/14 (anh) -> data/gallery_<model>.npz
        nguon: OpenImages/LVIS (box NGUOI ve, toi da --cap/lop), anh tai theo chuyen muc (wc_/vq_) chi box thay khoanh DUNG
        lop goi y (lop khong co trong OI/LVIS: ban tho, lu huong, nhang...), + lop "nen" = o ngau nhien khong chong box nao
        tren khung canh TRAIN (khong dung canh bo do / dev).
relabel: python knn_gallery.py relabel <he_goc> <ten_ra> --test <thu muc khung> --feat dino_base|dino_large|clip --mode knn|fuse
        doc preds/<he_goc>.json (box + diem detector), cat moi box -> kNN (k=10, cosine) tren kho mau -> xac suat lop;
        knn : nhan = top-1 kNN; top-1 = "nen" -> bo box. fuse: p = .5 p_kNN + .5 p_CLIP-chu. Diem moi = diem * sqrt(p_nhan)."""
import argparse
import glob
import json
import os
import random
import sys

import cv2
import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from objclasses import CLASSES  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
D = "E:/firesmoke_obj/data"
O = "E:/firesmoke_obj"
NAMES = [vi for vi, en in CLASSES] + ["nền"]
PV2 = "G:/.shortcut-targets-by-id/1SZUQ1V8Xi460VLLE3izF3QmNnTOHE2QJ/uploads/Cuong/pipeline_v2"
VAL_KEYS = ("12_nen_tu-sang_khach_dem_canh", "13_nen_led-mau_tu-sang", "07_giay_tu-nhien_cua-bep", "08_giay_tu-nhien_cua-bep")


class Embedder:
    def __init__(self, kind, device="cuda"):
        self.kind, self.device = kind, device
        if kind.startswith("dino"):
            from transformers import AutoImageProcessor, AutoModel
            path = f"E:/hf_models/dinov2_{kind.split('_')[1]}"
            self.proc = AutoImageProcessor.from_pretrained(path)
            self.model = AutoModel.from_pretrained(path).to(device).eval().half()
        else:
            import clip
            self.model, self.prep = clip.load(f"{PV2}/weights/ViT-L-14.pt" if os.path.exists(f"{PV2}/weights/ViT-L-14.pt")
                                              else "ViT-L/14", device=device)

    @torch.no_grad()
    def __call__(self, crops_bgr, bs=64):
        from PIL import Image
        out = []
        for i in range(0, len(crops_bgr), bs):
            ims = [Image.fromarray(c[:, :, ::-1].copy()) for c in crops_bgr[i:i + bs]]
            if self.kind.startswith("dino"):
                x = self.proc(images=ims, return_tensors="pt")["pixel_values"].to(self.device).half()
                f = self.model(pixel_values=x).pooler_output.float()
            else:
                x = torch.stack([self.prep(im) for im in ims]).to(self.device)
                f = self.model.encode_image(x).float()
            out.append(torch.nn.functional.normalize(f, dim=-1).cpu().numpy())
        return np.concatenate(out) if out else np.zeros((0, 1), np.float32)


def crop(img, b, pad=0.1):
    H, W = img.shape[:2]
    pw, ph = pad * (b[2] - b[0]), pad * (b[3] - b[1])
    x1, y1 = int(max(0, b[0] - pw)), int(max(0, b[1] - ph))
    x2, y2 = int(min(W, b[2] + pw)), int(min(H, b[3] + ph))
    return img[y1:max(y2, y1 + 2), x1:max(x2, x1 + 2)]


def collect(cap, rng):
    """-> [(duong_dan_anh, box pixel, lop)]"""
    items = {c: [] for c in range(len(NAMES))}
    for src in ("oi", "lvis"):
        for lp in sorted(glob.glob(f"{D}/labels/{src}/*.txt")):
            ip = lp.replace("/labels/", "/images/").replace("\\labels\\", "\\images\\")[:-4] + ".jpg"
            rows = [list(map(float, l.split())) for l in open(lp) if l.strip()]
            for c, cx, cy, w, h in rows:
                items[int(c)].append((ip, (cx, cy, w, h), "norm"))
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from apply_filter import filt
    raw = json.load(open(f"{D}/teacher_raw2.json", encoding="utf-8"))
    index = json.load(open(f"{D}/dom_index.json", encoding="utf-8"))
    P = json.load(open(f"{D}/filter_params.json"))["params"]
    cls_of = {vi: i for i, vi in enumerate(NAMES)}
    for name, rows in raw.items():
        hint = set(index.get(name, {}).get("hint", []))
        if not name.startswith(("vq_", "wc_")) or not hint:
            continue
        for b in filt(rows, P, hint):
            if b[5] in hint:
                items[cls_of[b[5]]].append((f"{D}/images/dom/{name}.jpg", tuple(b[:4]), "px"))
    # nen: o ngau nhien tren khung TRAIN (ez*, khong thuoc video val), khong chong box thay nao
    bg = [n for n in raw if n.startswith("ez") and not any(v in index[n]["src"] for v in VAL_KEYS)]
    bg += [n for n in raw if n.startswith(("im_", "vq_"))][:300]
    for _ in range(3000):
        if len(items[len(NAMES) - 1]) >= cap * 2:
            break
        n = rng.choice(bg)
        img_wh = index[n].get("wh")
        im = cv2.imread(f"{D}/images/dom/{n}.jpg")
        H, W = im.shape[:2]
        s = rng.uniform(0.06, 0.35) * min(W, H)
        x, y = rng.uniform(0, W - s), rng.uniform(0, H - s * 0.8)
        b = (x, y, x + s, y + s * rng.uniform(0.6, 1.4))
        if all(max(0, min(b[2], r[2]) - max(b[0], r[0])) * max(0, min(b[3], r[3]) - max(b[1], r[1])) < 0.1 * s * s for r in raw[n]):
            items[len(NAMES) - 1].append((f"{D}/images/dom/{n}.jpg", b, "px"))
    out = []
    for c, lst in items.items():
        rng.shuffle(lst)
        out += [(p, b, k, c) for p, b, k in lst[:cap * (2 if c == len(NAMES) - 1 else 1)]]
    return out


def build(a):
    rng = random.Random(0)
    items = collect(a.cap, rng)
    crops, labels = [], []
    cache = {}
    for p, b, kind, c in items:
        if p not in cache:
            if len(cache) > 200:
                cache.clear()
            cache[p] = cv2.imread(p)
        im = cache[p]
        if im is None:
            continue
        H, W = im.shape[:2]
        if kind == "norm":
            cx, cy, w, h = b
            b = ((cx - w / 2) * W, (cy - h / 2) * H, (cx + w / 2) * W, (cy + h / 2) * H)
        if min(b[2] - b[0], b[3] - b[1]) < 24:
            continue
        crops.append(crop(im, b, 0.1))
        labels.append(c)
    print("kho mau:", len(crops), "anh cat;", {NAMES[c]: labels.count(c) for c in sorted(set(labels))}, flush=True)
    for feat in a.feats.split(","):
        e = Embedder(feat)
        f = e(crops)
        np.savez_compressed(f"{D}/gallery_{feat}.npz", feats=f.astype(np.float16), labels=np.array(labels))
        print("ghi", feat, f.shape, flush=True)
        del e
        torch.cuda.empty_cache()


def knn_probs(q, G, gl, k=10, temp=0.05):
    sim = q @ G.T
    idx = np.argsort(-sim, axis=1)[:, :k]
    P = np.zeros((len(q), len(NAMES)))
    for i in range(len(q)):
        w = np.exp(sim[i, idx[i]] / temp)
        for j, ww in zip(idx[i], w):
            P[i, gl[j]] += ww
        P[i] /= P[i].sum()
    return P


def relabel(a):
    g = np.load(f"{D}/gallery_{a.feat}.npz")
    G, gl = g["feats"].astype(np.float32), g["labels"]
    if a.no_bg:
        m = gl != len(NAMES) - 1
        G, gl = G[m], gl[m]
    e = Embedder(a.feat)
    clipv = None
    if a.mode == "fuse":
        sys.path.insert(0, PV2)
        os.chdir(PV2)
        from pv2.tier3.context import ClipVerifier, load_cfg
        cfg = load_cfg()
        clipv = ClipVerifier(cfg["verify"], cfg["vocabulary"])
    preds = json.load(open(f"{O}/preds/{a.base}.json", encoding="utf-8"))
    out = {}
    for fid, ps in preds.items():
        img = cv2.imread(f"{a.test}/frames/{fid}.jpg")
        if img is None or not ps:
            out[fid] = []
            continue
        H, W = img.shape[:2]
        keep = [p for p in ps if min(p[2] - p[0], p[3] - p[1]) >= 12]
        small = [p for p in ps if min(p[2] - p[0], p[3] - p[1]) < 12]
        P = knn_probs(e([crop(img, p) for p in keep]), G, gl, a.k)
        if clipv is not None:
            from pv2.common.boxes import Det
            pc = clipv.probs(img, [Det(0, p[0] / W, p[1] / H, p[2] / W, p[3] / H) for p in keep])
            Pc = np.array([[d.get(n, 0.0) for n in NAMES] for d in pc])
            P = a.w * P + (1 - a.w) * Pc
        res = [list(p) for p in small]
        for p, pr in zip(keep, P):
            c = int(pr.argmax())
            if NAMES[c] == "nền":
                continue
            res.append(p[:4] + [float(p[4]) if a.keep_score else float(p[4]) * float(np.sqrt(pr[c])), NAMES[c], "knn"])
        out[fid] = res
    json.dump(out, open(f"{O}/preds/{a.name}.json", "w", encoding="utf-8"), ensure_ascii=False)
    print("ghi preds", a.name, sum(len(v) for v in out.values()), "box")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd")
    ap.add_argument("base", nargs="?")
    ap.add_argument("name", nargs="?")
    ap.add_argument("--cap", type=int, default=150)
    ap.add_argument("--feats", default="dino_base,dino_large,clip")
    ap.add_argument("--feat", default="dino_base")
    ap.add_argument("--mode", default="knn")
    ap.add_argument("--w", type=float, default=0.5)
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("--no_bg", action="store_true", help="bo lop nen khoi kho mau")
    ap.add_argument("--keep_score", action="store_true", help="giu diem detector (chi doi ten)")
    ap.add_argument("--test", default=f"{O}/testset")
    a = ap.parse_args()
    build(a) if a.cmd == "build" else relabel(a)


if __name__ == "__main__":
    main()
