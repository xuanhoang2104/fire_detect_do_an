"""Xu ly lai cac bo co bbox, doc TRUC TIEP tu raw va KHONG sua raw.

    python scripts/data/clean_labeled.py --config configs/pipeline_real.yaml
    python scripts/data/clean_labeled.py --config ... --limit 200 --out ../firesmoke_data/work/lists/clean_trial

1. Chi muc anh (doc song song, cache `<work>/labeled_index.csv`): doc duoc khong, kich thuoc, pHash,
   JPEG bi cut (loai: Ultralytics se luu de len file goc trong raw).
2. Lam sach nhan (`pv2/data/label_clean.py`), doi ma lop theo `class_map` -> `<paths.labels_clean>/<tap>/<nguon>/`.
3. Bo khong co valid (D-Fire) -> tach `carve_valid` ti le train theo cum pHash.
4. Loc ro ri: bo khoi train anh gan trung (<= `leak_max_dist` bit) voi BAT KY anh valid/test nao, ke ca cheo bo.
5. Ghi danh sach + data.yaml (khoa `labels_clean` -> `train()` tro Ultralytics toi nhan sach) + report.json.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import P, get_config, resolve  # noqa: E402
from pv2.data.ingest_videos import IMAGE_EXTS
from pv2.data.label_clean import clean_label_path, clean_rows, jpeg_truncated, write_rows
from pv2.data.leak_filter import near_dup_mask
from pv2.data.phash import phash
from pv2.data.regroup_split import carve_grouped_valid
from pv2.data.sources import collect, label_path

SPLITS = ("train", "valid", "test")


Info = tuple[int, int, int, bool]  # w, h, phash, jpeg bi cut


def _probe(p: Path) -> Info | None:
    img = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
    return None if img is None else (img.shape[1], img.shape[0], phash(img), jpeg_truncated(p))


def index_images(paths: list[Path], cache_csv: Path, workers: int) -> dict[Path, Info | None]:
    """{anh: (w, h, phash, cut) | None neu doc loi}. Cache theo duong dan -> chay lai khong doc lai Drive."""
    cache: dict[str, Info | None] = {}
    if cache_csv.exists():
        with open(cache_csv, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                cache[r["path"]] = None if r["ok"] == "0" else (
                    int(r["w"]), int(r["h"]), int(r["phash"], 16), r["cut"] == "1")
    todo = [p for p in paths if str(p) not in cache]
    print(f"[chi muc] {len(paths)} anh, {len(paths) - len(todo)} co trong cache, doc moi {len(todo)}", flush=True)
    t0 = time.time()

    def flush() -> None:
        cache_csv.parent.mkdir(parents=True, exist_ok=True)
        with open(cache_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["path", "ok", "w", "h", "phash", "cut"])
            for k, v in cache.items():
                w.writerow([k, 0, "", "", "", ""] if v is None else [k, 1, v[0], v[1], f"{v[2]:016x}", int(v[3])])

    with ThreadPoolExecutor(workers) as ex:
        for i, (p, res) in enumerate(zip(todo, ex.map(_probe, todo)), 1):
            cache[str(p)] = res
            if i % 1000 == 0 or i == len(todo):
                print(f"  {i}/{len(todo)}  {i / (time.time() - t0):.0f} anh/s", flush=True)
                flush()
    return {p: cache[str(p)] for p in paths}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--out", help="thu muc danh sach (mac dinh <work>/lists/clean)")
    ap.add_argument("--limit", type=int, help="chi lay N anh moi (nguon, tap) — de chay thu")
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--min-px", type=float, default=2.0)
    ap.add_argument("--background", action="append", default=[], metavar="DIR",
                    help="thu muc anh nen (tuong doi raw), chi them vao train; lap lai duoc")
    ap.add_argument("--keep-existing", action="store_true",
                    help="khong ghi lai file nhan sach da co (chi dung khi quy tac lam sach khong doi)")
    args = ap.parse_args()
    cfg = get_config(args.config)
    base = resolve(cfg["paths"]["raw"])
    clean_root = P(cfg, "labels_clean")
    out = resolve(args.out) if args.out else P(cfg, "work") / "lists" / "clean"
    leak_dist = cfg["ingest"].get("leak_max_dist", 6)
    rng = random.Random(cfg["seed"])

    # ---- 1. liet ke anh theo nguon/tap
    per: dict[str, dict[str, list[Path]]] = {}
    srcs = {}
    for src in cfg["labeled_sources"]:
        splits = {s: v for s, v in collect(src, base).items() if v}
        if not splits:
            print(f"[{src['name']}] KHONG tim thay anh o {base / src['root']} -> bo qua")
            continue
        if args.limit:
            splits = {s: rng.sample(v, min(args.limit, len(v))) for s, v in splits.items()}
        per[src["name"]], srcs[src["name"]] = splits, src
        print(f"[{src['name']}] " + ", ".join(f"{s}={len(v)}" for s, v in splits.items()))
    # Anh nen (khong co lua/khoi) chi them vao train; bo danh gia bao nham giu rieng, khong bao gio train
    bg = {d: sorted(p for p in (base / d).rglob("*") if p.suffix.lower() in IMAGE_EXTS) for d in args.background}
    fp_eval = [p for d in cfg.get("image_eval_sets", []) for p in sorted((base / d).rglob("*"))
               if p.suffix.lower() in IMAGE_EXTS]
    for d, v in bg.items():
        print(f"[nen] {d}: {len(v)} anh")
    index = index_images([p for sp in per.values() for v in sp.values() for p in v]
                         + [p for v in bg.values() for p in v] + fp_eval,
                         P(cfg, "work") / "labeled_index.csv", args.workers)

    # ---- 2. lam sach nhan (giu trong bo nho, ghi sau khi chot tap)
    report: dict = {"sources": {}, "leak_max_dist": leak_dist}
    rows_of: dict[Path, list] = {}
    for name, splits in per.items():
        cmap = {int(k): int(v) for k, v in srcs[name].get("class_map", {0: 0, 1: 1}).items()}
        rs: dict = {"ly_do": Counter()}
        for s, imgs in splits.items():
            st = Counter()
            good = []
            for p in imgs:
                info = index[p]
                if info is None:
                    st["anh_hong"] += 1
                    continue
                if info[3]:  # Ultralytics se luu de len file goc trong raw -> loai
                    st["jpeg_bi_cut"] += 1
                    continue
                lp = label_path(p)
                if not lp.exists():
                    rs["ly_do"]["thieu_file_nhan"] += 1
                lines = lp.read_text(encoding="utf-8", errors="replace").splitlines() if lp.exists() else []
                rows, why = clean_rows(lines, cmap, info[0], info[1], min_px=args.min_px)
                rs["ly_do"].update(why)
                rows_of[p] = rows
                st["anh"] += 1
                st["nen"] += not rows
                for r in rows:
                    st[f"box_{'fire' if r[0] == 0 else 'smoke'}"] += 1
                good.append(p)
            splits[s] = good
            rs[s] = dict(st)
            print(f"  {name:12s} {s:5s} {dict(st)}", flush=True)
        rs["ly_do"] = dict(rs["ly_do"])
        print(f"  {name:12s} sua/bo dong nhan: {rs['ly_do']}")
        report["sources"][name] = rs

    # ---- 3. tach valid theo cum pHash cho bo khong co valid
    known = {p: v[2] for p, v in index.items() if v is not None}
    for name, splits in per.items():
        frac = srcs[name].get("carve_valid")
        if frac and not splits.get("valid") and splits.get("train"):
            splits["train"], splits["valid"] = carve_grouped_valid(splits["train"], frac, cfg["seed"], known=known)
            print(f"[{name}] tach {len(splits['valid'])} anh train -> valid theo cum pHash")

    # ---- 4. loc ro ri train <-> valid/test (ke ca cheo bo)
    refs = [known[p] for sp in per.values() for s in ("valid", "test") for p in sp.get(s, [])]
    report["ro_ri_bo_khoi_train"] = {}
    for name, splits in per.items():
        tr = splits.get("train", [])
        hit = near_dup_mask([known[p] for p in tr], refs, leak_dist)
        splits["train"] = [p for p, h in zip(tr, hit) if not h]
        report["ro_ri_bo_khoi_train"][name] = int(sum(hit))
        print(f"[ro ri] {name}: bo {sum(hit)}/{len(tr)} anh train gan trung (<= {leak_dist} bit) voi valid/test")
    fp_refs = [known[p] for p in fp_eval if p in known]
    if fp_refs:  # chi bao cao: khong doi tap co nhan de giu so sanh voi R1/R1b
        n = sum(near_dup_mask([known[p] for sp in per.values() for p in sp.get("train", [])], fp_refs, leak_dist))
        report["train_trung_bo_danh_gia_bao_nham"] = int(n)
        print(f"[ro ri] {n} anh train co bbox gan trung bo danh gia muc anh (image_eval_sets) — chi bao cao")

    # ---- 4b. anh nen: loc anh hong + ro ri voi valid/test VA bo danh gia bao nham
    for d, imgs in bg.items():
        ok = [p for p in imgs if index[p] is not None and not index[p][3]]
        hit = near_dup_mask([known[p] for p in ok], refs + fp_refs, leak_dist)
        keep = [p for p, h in zip(ok, hit) if not h]
        for p in keep:
            rows_of[p] = []
        per[f"nen:{d}"] = {"train": keep}
        report.setdefault("nen", {})[d] = {"anh": len(imgs), "hong_hoac_cut": len(imgs) - len(ok),
                                           "ro_ri": int(sum(hit)), "giu": len(keep)}
        print(f"[nen] {d}: giu {len(keep)}/{len(imgs)} (ro ri {sum(hit)}, hong/cut {len(imgs) - len(ok)})")

    # ---- 5. danh sach + data.yaml
    out.mkdir(parents=True, exist_ok=True)
    final = {s: sorted(p for sp in per.values() for p in sp.get(s, [])) for s in SPLITS}
    a, b, c = (set(final[s]) for s in SPLITS)
    assert not (a & b or a & c or b & c), "Ro ri: cung 1 anh nam o 2 tap"
    keys = Counter(clean_label_path(p, clean_root, s) for s in SPLITS for p in final[s])
    assert all(n == 1 for n in keys.values()), "2 anh trung duong dan nhan sach"
    by_src = defaultdict(dict)
    for s in SPLITS:
        for p in final[s]:
            lp = clean_label_path(p, clean_root, s)
            if not (args.keep_existing and lp.exists()):  # ghi ~20k file nho len Drive mat hang chuc phut
                write_rows(lp, rows_of[p])
        (out / f"{s}.txt").write_text("".join(f"{p}\n" for p in final[s]), encoding="utf-8")
        for name, sp in per.items():
            by_src[s][name] = len(sp.get(s, []))
        print(f"[{s}] {len(final[s])} anh {dict(by_src[s])}")
    report["final"] = by_src
    (out / "data.yaml").write_text(yaml.safe_dump({
        "path": str(out), "train": "train.txt", "val": "valid.txt", "test": "test.txt",
        "names": {0: "fire", 1: "smoke"}, "labels_clean": str(clean_root)}, sort_keys=False), encoding="utf-8")
    (out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=dict), encoding="utf-8")
    print(f"[ok] {out / 'data.yaml'}\n[ok] {out / 'report.json'}")


if __name__ == "__main__":
    main()
