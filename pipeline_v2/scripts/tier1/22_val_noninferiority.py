"""Dieu kien "khong kem hon" cua Tier 1 chi tren tap VALID (bo dung test de chon model — docs/23 muc 4).

    python scripts/tier1/22_val_noninferiority.py --weights F1=...@960 M26=...@640 ... --ref F1 --out E:/firesmoke_tmp/val_ni.json

- Moi model: du doan tren anh valid (conf 0.01), ghep tham lam IoU 0.5 (giong pv2/tier1/eval_by_group.match).
- mAP50 kieu VOC; bootstrap GHEP CAP theo anh (cung bo trong so cho moi model) -> khoang tin cay 95% cua
  delta = mAP50(model) - mAP50(ref).
- Du dieu kien: can duoi khoang tin cay >= -margin (mac dinh 0.01 = 1 diem mAP). In them do nhay theo margin.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import resolve  # noqa: E402
from pv2.common.boxes import Det, read_yolo_labels  # noqa: E402
from pv2.data.label_clean import label_finder  # noqa: E402
from pv2.tier1.eval_by_group import match  # noqa: E402


def ap_weighted(score, tp, img, ngt_img, w) -> float:
    """AP kieu VOC voi trong so anh w (bootstrap = so lan anh duoc rut)."""
    n_gt = float((ngt_img * w).sum())
    if n_gt <= 0:
        return float("nan")
    ww = w[img]
    tpc = np.cumsum(tp * ww)
    fpc = np.cumsum((~tp) * ww)
    rec = tpc / n_gt
    prec = tpc / np.maximum(tpc + fpc, 1e-9)
    mrec = np.concatenate([[0.0], rec, [1.0]])
    mpre = np.concatenate([[0.0], prec, [0.0]])
    mpre = np.maximum.accumulate(mpre[::-1])[::-1]
    idx = np.where(mrec[1:] != mrec[:-1])[0]
    return float(((mrec[idx + 1] - mrec[idx]) * mpre[idx + 1]).sum())


def predict_match(w: str, imgsz: int, imgs: list[str], gts: list, conf: float, name: str):
    """Du doan + ghep tung anh -> mang gon (diem float32, dung/sai bool, chi so anh int32) theo lop."""
    from ultralytics import RTDETR, YOLO
    model = RTDETR(w) if "rtdetr" in w.lower() else YOLO(w)
    sc_, tp_, im_ = {0: [], 1: []}, {0: [], 1: []}, {0: [], 1: []}
    ngt = {c: np.zeros(len(imgs), np.float64) for c in (0, 1)}
    for i in range(0, len(imgs), 32):
        for k, r in enumerate(model.predict(imgs[i:i + 32], imgsz=imgsz, conf=conf, max_det=100, verbose=False)):
            j = i + k
            preds = [Det(int(c), *xy, float(s)) for c, s, xy in zip(r.boxes.cls.tolist(), r.boxes.conf.tolist(),
                                                                   r.boxes.xyxyn.tolist())]
            for c in (0, 1):
                sc, used = match(preds, gts[j], c)
                ngt[c][j] = len(used)
                sc_[c].append(np.array([x[0] for x in sc], np.float32))
                tp_[c].append(np.array([x[1] for x in sc], bool))
                im_[c].append(np.full(len(sc), j, np.int32))
        if (i // 32) % 10 == 0:
            print(f"  [{name}] {min(i + 32, len(imgs))}/{len(imgs)} anh", flush=True)
    arrs = {}
    for c in (0, 1):
        s, t, im = np.concatenate(sc_[c]), np.concatenate(tp_[c]), np.concatenate(im_[c])
        o = np.argsort(-s, kind="stable")
        arrs[c] = (s[o], t[o], im[o])
    return arrs, ngt


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="../firesmoke_data/work/lists/clean/data.yaml")
    ap.add_argument("--weights", nargs="+", required=True, help="ten=duong_dan@imgsz")
    ap.add_argument("--ref", default="F1")
    ap.add_argument("--margin", type=float, default=0.01)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--conf", type=float, default=0.01)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    from pv2.tier1.custom_modules import register
    register()
    data = resolve(args.data)
    d = yaml.safe_load(data.read_text(encoding="utf-8"))
    imgs = [l for l in (Path(d["path"]) / d["val"]).read_text(encoding="utf-8").splitlines() if l]
    find = label_finder(data)
    gts = [read_yolo_labels(find(p)) for p in imgs]
    rng = np.random.default_rng(0)
    W = rng.multinomial(len(imgs), np.full(len(imgs), 1 / len(imgs)), size=args.boot).astype(np.float64)
    res, boot = {}, {}
    for item in args.weights:
        name, _, rest = item.partition("=")
        w, _, sz = rest.partition("@")
        w = str(resolve(w))
        cache = Path(args.out).parent / "val_ni_cache" / f"{name}.npz"
        if cache.exists():  # chay lai giua chung: dung lai ket qua da tinh
            z = np.load(cache)
            arrs = {c: (z[f"s{c}"], z[f"t{c}"], z[f"i{c}"]) for c in (0, 1)}
            ngt = {c: z[f"g{c}"] for c in (0, 1)}
        else:
            arrs, ngt = predict_match(w, int(sz or 960), imgs, gts, args.conf, name)
            cache.parent.mkdir(parents=True, exist_ok=True)
            np.savez(cache, **{f"s{c}": arrs[c][0] for c in (0, 1)}, **{f"t{c}": arrs[c][1] for c in (0, 1)},
                     **{f"i{c}": arrs[c][2] for c in (0, 1)}, **{f"g{c}": ngt[c] for c in (0, 1)})
        one = np.ones(len(imgs))
        m = {c: ap_weighted(*arrs[c], ngt[c], one) for c in (0, 1)}
        res[name] = {"map50": (m[0] + m[1]) / 2, "ap_lua": m[0], "ap_khoi": m[1], "imgsz": int(sz or 960)}
        boot[name] = np.array([(ap_weighted(*arrs[0], ngt[0], wb) + ap_weighted(*arrs[1], ngt[1], wb)) / 2 for wb in W])
        print(f"[{name}] valid mAP50 {res[name]['map50']:.4f} (lua {m[0]:.3f}, khoi {m[1]:.3f})", flush=True)
    ref = boot[args.ref]
    for name in res:
        dl = boot[name] - ref
        lo, hi = np.percentile(dl, [2.5, 97.5])
        res[name].update({"delta": res[name]["map50"] - res[args.ref]["map50"], "ci95": [float(lo), float(hi)],
                          "du_dieu_kien": bool(lo >= -args.margin),
                          "du_theo_margin": {str(mg): bool(lo >= -mg) for mg in (0.005, 0.01, 0.015, 0.02)}})
        print(f"  {name:10s} delta {res[name]['delta']:+.4f}  CI95 [{lo:+.4f}, {hi:+.4f}]  du dieu kien@{args.margin}: "
              f"{res[name]['du_dieu_kien']}  theo margin {res[name]['du_theo_margin']}")
    Path(args.out).write_text(json.dumps({"ref": args.ref, "margin": args.margin, "boot": args.boot, "models": res},
                                         indent=1), encoding="utf-8")
    print(f"[ok] {args.out}")


if __name__ == "__main__":
    main()
