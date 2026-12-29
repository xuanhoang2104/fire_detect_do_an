"""Gop danh sach train: tap sach + anh bo sung (che khuat nhan tao, nhan gia video), valid/test giu nguyen.

    python scripts/data/build_train_lists.py --base ../firesmoke_data/work/lists/clean_neg/data.yaml \
        --extra ../firesmoke_data/work/aug/occ_train.txt \
        --pseudo ../firesmoke_data/work/lists/fsri_pseudo_train.txt \
        --out ../firesmoke_data/work/lists/f2

Loc nhan gia (--pseudo, sua file nhan gia DO PIPELINE SINH RA, khong dung raw) — do kiem tra bang mat
06/10/2026 tren khung UL FSRI:
- bo box khoi > --max-smoke-area khung (phong day khoi phu ca khung: day mo hinh "khung xam = khoi")
- bo box lua < --min-fire-area khung (nhieu trong khung toi)
- khung khong con box -> bo; khung chi co khoi -> toi da --max-smoke-only (can bang voi du lieu lua)
"""
from __future__ import annotations

import argparse
import random
import shutil
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import resolve  # noqa: E402
from pv2.common.boxes import read_yolo_labels, write_yolo_labels
from pv2.data.label_clean import clean_label_path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True, help="data.yaml cua tap sach (giu valid/test)")
    ap.add_argument("--extra", nargs="*", default=[], help="danh sach anh bo sung, nhan da o labels_clean/train")
    ap.add_argument("--pseudo", nargs="*", default=[], help="danh sach khung nhan gia can LOC")
    ap.add_argument("--max-smoke-area", type=float, default=0.6)
    ap.add_argument("--min-fire-area", type=float, default=0.001)
    ap.add_argument("--max-smoke-only", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    base = resolve(args.base)
    d = yaml.safe_load(base.read_text(encoding="utf-8"))
    bdir, root = Path(d.get("path", base.parent)), d["labels_clean"]
    train = [l for l in (bdir / d["train"]).read_text(encoding="utf-8").splitlines() if l]
    n_base = len(train)
    for e in args.extra:
        train += [l for l in resolve(e).read_text(encoding="utf-8").splitlines() if l]
    n_extra = len(train) - n_base
    kept, smoke_only, stats = [], [], {"bo_khoi_to": 0, "bo_lua_nho": 0, "bo_khung_rong": 0}
    for e in args.pseudo:
        for p in [l for l in resolve(e).read_text(encoding="utf-8").splitlines() if l]:
            lp = clean_label_path(p, root, "train")
            dets = read_yolo_labels(lp)
            good = []
            for x in dets:
                if x.cls == 1 and x.area > args.max_smoke_area:
                    stats["bo_khoi_to"] += 1
                elif x.cls == 0 and x.area < args.min_fire_area:
                    stats["bo_lua_nho"] += 1
                else:
                    good.append(x)
            if not good:
                stats["bo_khung_rong"] += 1
                continue
            if len(good) != len(dets):
                write_yolo_labels(lp, good)
            (kept if any(x.cls == 0 for x in good) else smoke_only).append(p)
    random.Random(args.seed).shuffle(smoke_only)
    stats["bo_bot_khung_chi_khoi"] = max(0, len(smoke_only) - args.max_smoke_only)
    pseudo = kept + smoke_only[:args.max_smoke_only]
    out = resolve(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "train.txt").write_text("".join(f"{p}\n" for p in train + pseudo), encoding="utf-8")
    for k in ("val", "test"):
        shutil.copyfile(bdir / d[k], out / Path(d[k]).name)
    (out / "data.yaml").write_text(yaml.safe_dump({**d, "path": str(out), "train": "train.txt"}, sort_keys=False),
                                   encoding="utf-8")
    print(f"[train] goc {n_base} + bo sung {n_extra} + nhan gia {len(pseudo)} "
          f"(co lua {len(kept)}, chi khoi {min(len(smoke_only), args.max_smoke_only)}) = {len(train) + len(pseudo)}")
    print(f"[loc nhan gia] {stats}\n[ok] {out / 'data.yaml'}")


if __name__ == "__main__":
    main()
