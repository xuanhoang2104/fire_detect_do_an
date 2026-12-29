"""Gop du doan nhieu he (Weighted Boxes Fusion theo lop, Solovyev et al. 2021) + nhan he so diem. 19/10/2026.
python ensemble.py <ra> <he1>:<w1> <he2>:<w2> ... [--iou .55] [--scale 1.0] [--prefix dev_]
Box cung lop, IoU >= iou duoc gop: toa do trung binh co trong so diem, diem = tong(w*diem)/tong(w) cua MOI he (he khong co box
dong gop 0) -> box chi 1 he thay bi ha diem. --scale: nhan diem (hieu chinh nguong min_score cho mo hinh moi)."""
import argparse
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")
O = "E:/firesmoke_obj/preds"


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    i = ix * iy
    return i / max((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i, 1e-9)


def wbf(lists, weights, thr):
    allb = sorted([(p, k) for k, ps in enumerate(lists) for p in ps], key=lambda x: -x[0][4])
    clusters = []
    for p, k in allb:
        for c in clusters:
            if c["lab"] == p[5] and iou(c["box"], p) >= thr:
                c["m"].append((p, k))
                ws = [q[4] * weights[kk] for q, kk in c["m"]]
                c["box"] = [sum(q[i] * w for (q, _), w in zip(c["m"], ws)) / sum(ws) for i in range(4)]
                break
        else:
            clusters.append({"lab": p[5], "box": list(p[:4]), "m": [(p, k)]})
    out = []
    W = sum(weights)
    for c in clusters:
        best = {}
        for q, k in c["m"]:
            best[k] = max(best.get(k, 0), q[4])
        out.append(c["box"] + [sum(weights[k] * s for k, s in best.items()) / W, c["lab"], "wbf"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("systems", nargs="+")
    ap.add_argument("--iou", type=float, default=0.55)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--prefix", default="")
    a = ap.parse_args()
    names = [s.split(":")[0] for s in a.systems]
    ws = [float(s.split(":")[1]) if ":" in s else 1.0 for s in a.systems]
    P = [json.load(open(f"{O}/{a.prefix}{n}.json", encoding="utf-8")) for n in names]
    out = {}
    for fid in P[0]:
        lists = [p.get(fid, []) for p in P]
        res = wbf(lists, ws, a.iou) if len(P) > 1 else [list(x) for x in lists[0]]
        out[fid] = [r[:4] + [min(1.0, r[4] * a.scale)] + r[5:] for r in res]
    json.dump(out, open(f"{O}/{a.prefix}{a.out}.json", "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    main()
