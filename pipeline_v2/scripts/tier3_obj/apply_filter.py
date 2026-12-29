"""Loc box THO cua thay (teacher_raw2.json) -> nhan gia. Tham so chon tren BO DEV (devset/gt.json, Claude khoanh tay; khong phai
bo do): python apply_filter.py --tune  -> quet luoi, chon F1 cao nhat (IoU .5, dung nhan) -> data/filter_params.json
          python apply_filter.py --write -> ghi labels/dom/*.txt (anh goc + o cat suy tu anh goc) theo filter_params.json
Hang raw: [x1,y1,x2,y2, diem_llmdet, nhan, p_clip_nhan, hang_clip_nhan, top1_clip, p_top1] (p/hang = -1: box < 16 px)."""
import argparse
import itertools
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from eval_objects import evaluate  # noqa: E402
from objclasses import CLASSES  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
D = "E:/firesmoke_obj/data"
DEV = "E:/firesmoke_obj/devset"


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    i = ix * iy
    return i / max((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i, 1e-9)


def filt(rows, P, hint=()):
    """-> [[x1,y1,x2,y2,diem,nhan]] theo tham so P."""
    keep = []
    for r in rows:
        s, vi, p, rank, top1, ptop = r[4], r[5], r[6], r[7], r[8], r[9]
        h = vi in hint
        if s < (P["thr_hint"] if h else P["thr"]):
            continue
        if rank < 0:  # box nho, khong co CLIP
            if s >= P["thr_small"]:
                keep.append(r[:5] + [vi])
            continue
        if P["relabel"] and top1 != vi and ptop >= P["relabel_p"]:  # CLIP rat chac nhan khac -> doi nhan
            keep.append(r[:4] + [s * ptop, top1])
            continue
        k = P["rank_hint"] if h else P["rank"]
        if rank < k and p >= (P["clip_p_hint"] if h else P["clip_p"]):
            keep.append(r[:4] + [s, vi])
    keep.sort(key=lambda d: -d[4])
    out = []
    for d in keep:  # NMS khong theo lop
        if all(iou(d, o) <= P["nms"] for o in out):
            out.append(d)
    res = []
    for d in sorted(out, key=lambda d: -(d[2] - d[0]) * (d[3] - d[1])):  # bo box con nam trong box lon cung nhan
        a = (d[2] - d[0]) * (d[3] - d[1])
        if any(o[5] == d[5] and max(0, min(d[2], o[2]) - max(d[0], o[0])) * max(0, min(d[3], o[3]) - max(d[1], o[1])) >= P["contain"] * a
               for o in res):
            continue
        res.append(d)
    return res


GRID = {"thr": [0.25, 0.3, 0.35], "thr_hint": [0.25], "thr_small": [0.35, 0.45], "rank": [1, 2], "clip_p": [0.2, 0.35],
        "rank_hint": [2], "clip_p_hint": [0.15], "relabel": [0, 1], "relabel_p": [0.6], "nms": [0.5, 0.7], "contain": [0.7, 1.01]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tune", action="store_true")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    raw = json.load(open(f"{D}/teacher_raw2.json", encoding="utf-8"))
    index = json.load(open(f"{D}/dom_index.json", encoding="utf-8"))
    if a.tune:
        gt = json.load(open(f"{DEV}/gt.json", encoding="utf-8"))
        gt = {k: v for k, v in gt.items() if k in raw}
        print("dev co box tho:", len(gt), "/ 7 anh", sorted(gt))
        cat_of = {vi: "x" for vi, en in CLASSES}
        res = []
        keys = list(GRID)
        for vals in itertools.product(*[GRID[k] for k in keys]):
            P = dict(zip(keys, vals))
            preds = {f: [d + [""] for d in filt(raw[f], P, set(index.get(f, {}).get("hint", [])))] for f in gt}
            r = evaluate(gt, preds, {"x": 0.0}, cat_of)
            res.append((r["F1"], r["P"], r["R"], P))
        res.sort(key=lambda x: -x[0])
        for f1, p, rr, P in res[:8]:
            print(f"F1 {f1:.3f} P {p:.2f} R {rr:.2f} {P}")
        base = dict(thr=0.3, thr_hint=0.25, thr_small=0.45, rank=1, clip_p=0.35, rank_hint=2, clip_p_hint=0.15, relabel=0,
                    relabel_p=0.6, nms=0.5, contain=0.7)
        preds = {f: [d + [""] for d in filt(raw[f], base, set(index.get(f, {}).get("hint", [])))] for f in gt}
        r = evaluate(gt, preds, {"x": 0.0}, cat_of)
        print(f"(bo loc chot 16/10: F1 {r['F1']:.3f} P {r['P']:.2f} R {r['R']:.2f})")
        json.dump({"params": res[0][3], "dev_F1": res[0][0], "dev_P": res[0][1], "dev_R": res[0][2], "n_dev": len(gt)},
                  open(f"{D}/filter_params.json", "w"), indent=1)
    if a.write:
        P = json.load(open(f"{D}/filter_params.json"))["params"]
        cls_of = {vi: i for i, (vi, en) in enumerate(CLASSES)}
        os.makedirs(f"{D}/labels/dom", exist_ok=True)
        n_img = n_box = 0
        import cv2
        wh = {}
        for name, m in index.items():
            base = name if "tile" not in m else name.rsplit("_o", 1)[0]
            if base not in raw:
                continue
            boxes = filt(raw[base], P, set(index.get(base, {}).get("hint", [])))
            if "tile" in m:
                x1, y1, x2, y2 = m["tile"]
                W, H, ox, oy = x2 - x1, y2 - y1, x1, y1
                cut = []
                for b in boxes:
                    c = [max(b[0], x1), max(b[1], y1), min(b[2], x2), min(b[3], y2)]
                    if c[2] > c[0] and c[3] > c[1] and (c[2] - c[0]) * (c[3] - c[1]) >= 0.5 * (b[2] - b[0]) * (b[3] - b[1]):
                        cut.append(c + b[4:])
                boxes = cut
            else:
                if base not in wh:
                    im = cv2.imread(f"{D}/images/dom/{base}.jpg")
                    wh[base] = (im.shape[1], im.shape[0])
                W, H = wh[base]
                ox = oy = 0
            with open(f"{D}/labels/dom/{name}.txt", "w") as f:
                for b in boxes:
                    cx, cy, w, h = (b[0] + b[2]) / 2 - ox, (b[1] + b[3]) / 2 - oy, b[2] - b[0], b[3] - b[1]
                    f.write(f"{cls_of[b[5]]} {cx / W:.6f} {cy / H:.6f} {w / W:.6f} {h / H:.6f}\n")
            n_img += 1
            n_box += len(boxes)
        print(f"XONG GHI NHAN: {n_img} anh, {n_box} box, tham so {P}")


if __name__ == "__main__":
    main()
