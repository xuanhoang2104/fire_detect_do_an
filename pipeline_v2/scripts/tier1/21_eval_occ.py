"""Danh gia Tier 1 tren tap kiem dinh "lua bi che" CO BBOX THAT (nhan da duoc nguoi duyet, scripts/data/make_review_occ.py).

    python scripts/tier1/21_eval_occ.py --reviewed ../firesmoke_data/work/review_occ_done \
        --meta ../firesmoke_data/work/review_occ/meta.csv \
        --weights F1=../firesmoke_data/work/runs/F1_yolo26m/weights/best.pt@960 F2=...@960

--reviewed: thu muc CVAT xuat "YOLO 1.1" da giai nen (co obj_train_data/*.jpg + *.txt), hoac co images/ + labels/.
Chi so: AP50 + recall/precision @--conf cho lua va khoi, tach theo tang (kho / de / khong_thay) va kich thuoc box.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import resolve  # noqa: E402
from pv2.common.boxes import Det, read_yolo_labels  # noqa: E402
from pv2.tier1.eval_by_group import evaluate, evaluate_by, recall_by_size  # noqa: E402

RESULTS = Path(__file__).resolve().parents[3] / "firesmoke_data" / "work" / "results"


def load_reviewed(root: Path) -> dict[str, tuple[Path, Path]]:
    imgs = list((root / "obj_train_data").glob("*.jpg")) or list((root / "images").glob("*.jpg"))
    out = {}
    for p in imgs:
        lab = p.with_suffix(".txt") if p.parent.name == "obj_train_data" else root / "labels" / f"{p.stem}.txt"
        out[p.name] = (p, lab)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reviewed", required=True)
    ap.add_argument("--meta", required=True)
    ap.add_argument("--weights", nargs="+", required=True, help="ten=duong_dan@imgsz")
    ap.add_argument("--conf", type=float, default=0.25)
    args = ap.parse_args()
    from pv2.tier1.custom_modules import register
    register()
    from ultralytics import RTDETR, YOLO
    items = load_reviewed(resolve(args.reviewed))
    meta = {r["file"]: r for r in csv.DictReader(open(resolve(args.meta), encoding="utf-8"))}
    gts = {k: read_yolo_labels(lab) if lab.exists() else [] for k, (_, lab) in items.items()}
    print(f"[du lieu] {len(gts)} khung, {sum(len(g) for g in gts.values())} box that "
          f"(lua {sum(d.cls == 0 for g in gts.values() for d in g)})")
    allres = {}
    for item in args.weights:
        name, _, rest = item.partition("=")
        w, _, sz = rest.partition("@")
        w = str(resolve(w))
        model = RTDETR(w) if "rtdetr" in w.lower() else YOLO(w)
        keys = list(items)
        preds = {}
        for i in range(0, len(keys), 32):
            ks = keys[i:i + 32]
            for k, r in zip(ks, model.predict([str(items[k][0]) for k in ks], imgsz=int(sz or 960), conf=0.001, verbose=False)):
                preds[k] = [Det(int(c), *xy, float(s)) for c, s, xy in zip(r.boxes.cls.tolist(), r.boxes.conf.tolist(),
                                                                         r.boxes.xyxyn.tolist())]
        res = {"tong": evaluate(preds, gts, conf=args.conf),
               "theo_tang": evaluate_by(preds, gts, lambda k: meta.get(k, {}).get("tang", "?"), conf=args.conf),
               "recall_lua_theo_kich_thuoc": recall_by_size(preds, gts, classes=(0,), conf=args.conf)}
        allres[name] = res
        t = res["tong"]
        print(f"[{name}] lua AP50 {t[0]['ap50']:.3f} R {t[0]['recall']:.3f} P {t[0]['precision']:.3f} | "
              f"khoi AP50 {t[1]['ap50']:.3f} R {t[1]['recall']:.3f}")
        for g, v in res["theo_tang"].items():
            print(f"    tang {g:10s}: lua AP50 {v[0]['ap50']:.3f} R {v[0]['recall']:.3f} (n_gt {v[0]['n_gt']})")
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "occ_eval.json").write_text(json.dumps(allres, indent=1, default=str), encoding="utf-8")
    print(f"[ok] {RESULTS / 'occ_eval.json'}")


if __name__ == "__main__":
    main()
