"""So sanh nhieu model tren cac bo danh gia MUC ANH (config `image_eval_sets`, khong bao gio duoc train).

    python scripts/tier1/13_eval_image_sets.py --config configs/pipeline_real.yaml \
        --weights R1=../firesmoke_data/work/runs/R1_teacher_m960/weights/best.pt \
                  R1b=../firesmoke_data/work/runs/R1b_ft_nomosaic/weights/best.pt

Nhan theo ten thu muc chua anh: *NoFire* / *Neutral* -> am tinh; *Smoke* -> khoi; *Fire* -> lua.
Chi so tai tung nguong: anh duong co box dung lop (ti le phat hien), anh am co box bat ky (bao nham).
Du doan luu `<results>/image_sets_<ten>.json` -> chay lai chi tinh lai chi so.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import P, get_config, resolve  # noqa: E402
from pv2.data.ingest_videos import IMAGE_EXTS
from pv2.tier1.autolabel.teachers import YoloTeacher


def folder_label(p: Path) -> str | None:
    name = p.parent.name.lower()
    if "nofire" in name.replace(" ", "") or "neutral" in name:
        return "am"
    if "smoke" in name:
        return "khoi"
    if "fire" in name:
        return "lua"
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--weights", nargs="+", required=True, metavar="TEN=DUONG_DAN")
    ap.add_argument("--imgsz", type=int, default=960)
    ap.add_argument("--tta", action="store_true")
    ap.add_argument("--thresholds", type=float, nargs="+", default=[0.25, 0.35, 0.5, 0.6])
    ap.add_argument("--out-name", default="image_sets_compare", help="ten file ket qua trong <results>/")
    args = ap.parse_args()
    cfg = get_config(args.config)
    raw = resolve(cfg["paths"]["raw"])
    items = []  # (duong dan, nhom, nhan)
    for d in cfg["image_eval_sets"]:
        short = d.split("/")[0] + ("_test" if "test" in d.lower() else "_khac")
        for p in sorted((raw / d).rglob("*")):
            lab = folder_label(p) if p.suffix.lower() in IMAGE_EXTS else None
            if lab:
                items.append((p, f"{short}/{lab}", lab))
    groups = sorted({g for _, g, _ in items})
    print(f"[bo danh gia] {len(items)} anh:", {g: sum(1 for _, x, _ in items if x == g) for g in groups})

    out = P(cfg, "results")
    out.mkdir(parents=True, exist_ok=True)
    table = {}
    for spec in args.weights:
        name, w = spec.split("=", 1)
        w, _, size = w.partition("@")  # "ten=duong_dan@640": kich thuoc rieng tung model
        w, imgsz = str(resolve(w)), int(size) if size else args.imgsz
        cache = out / f"image_sets_{name}.json"
        key = {"weights": w, "imgsz": imgsz, "tta": args.tta, "n": len(items)}
        if cache.exists() and json.loads(cache.read_text(encoding="utf-8")).get("key") == key:
            preds = json.loads(cache.read_text(encoding="utf-8"))["preds"]
        else:
            t = YoloTeacher(w, imgsz=imgsz, conf=0.05, tta=args.tta, batch=16)
            dets = t.predict([p for p, _, _ in items])
            preds = {str(p): [[d.cls, d.score] for d in ds] for (p, _, _), ds in zip(items, dets)}
            cache.write_text(json.dumps({"key": key, "preds": preds}), encoding="utf-8")
        res = defaultdict(dict)
        for th in args.thresholds:
            for g in groups:
                rows = [(preds[str(p)], lab) for p, gg, lab in items if gg == g]
                if rows[0][1] == "am":
                    v = sum(any(s >= th for _, s in ds) for ds, _ in rows) / len(rows)
                else:
                    want = 0 if rows[0][1] == "lua" else 1
                    v = sum(any(c == want and s >= th for c, s in ds) for ds, _ in rows) / len(rows)
                res[th][g] = v
        table[name] = res
    for th in args.thresholds:
        print(f"\n== nguong {th}  (nhom */am = BAO NHAM, thap la tot; con lai = PHAT HIEN, cao la tot)")
        print(f"{'model':8s} " + " ".join(f"{g:>22s}" for g in groups))
        for name, res in table.items():
            print(f"{name:8s} " + " ".join(f"{res[th][g]:22.1%}" for g in groups))
    (out / f"{args.out_name}.json").write_text(json.dumps(table, indent=2), encoding="utf-8")
    print(f"\n[ok] {out / f'{args.out_name}.json'}")


if __name__ == "__main__":
    main()
