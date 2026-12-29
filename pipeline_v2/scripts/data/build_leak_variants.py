"""Tao cac cach chia train khac nhau theo nguong loc anh gan trung (do muc "thoi phong" do ro ri, docs/23 muc 3).

    python scripts/data/build_leak_variants.py --variants leak10:10 nofilter_n:-1:10042 nofilter:-1

Moi bien the `ten:nguong[:so_anh]`: train = anh trong ho train goc co khoang cach pHash nho nhat toi valid/test
> nguong (-1 = khong loc); `so_anh` = lay ngau nhien dung bay nhieu anh (giu co dinh luong du lieu khi so sanh).
Valid/test GIU NGUYEN nhu lists/clean. Nhan sach cho anh train truoc day bi loai duoc sinh THEM vao
labels_clean/train (cung cach lam sach, khong dong vao file da co, khong sua raw).
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import random
import shutil
import sys
from pathlib import Path

import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.data.label_clean import clean_label_path, clean_rows, write_rows  # noqa: E402
from pv2.data.sources import label_path  # noqa: E402

_spec = importlib.util.spec_from_file_location("ps", Path(__file__).with_name("phash_sensitivity.py"))
ps = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ps)
CLASS_MAP = {"D-fire": {0: 1, 1: 0}, "home_fire": {0: 0, 1: 1}}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", nargs="+", required=True, help="ten:nguong[:so_anh]")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    W = ps.W
    clean = W / "lists" / "clean"
    d0 = yaml.safe_load((clean / "data.yaml").read_text(encoding="utf-8"))
    root = d0["labels_clean"]
    norm = lambda p: str(Path(p)).lower()
    rows = [r for r in csv.DictReader(open(W / "labeled_index.csv", encoding="utf-8")) if r["ok"] == "1" and r["cut"] == "0"]
    ref = {norm(l) for k in ("valid", "test") for l in (clean / f"{k}.txt").read_text(encoding="utf-8").split() if l}
    ref_rows = [r for r in rows if norm(r["path"]) in ref]
    pool = [r for r in rows if norm(r["path"]) not in ref and ps.is_train_split(r["path"])]
    h = lambda rs: np.array([int(r["phash"], 16) for r in rs], np.uint64)
    dist, _ = ps.min_dist(h(pool), h(ref_rows))

    made = 0
    for r in pool:  # nhan sach cho anh train truoc day bi loai (bo sung, khong ghi de)
        lp = clean_label_path(r["path"], root, "train")
        if lp.exists():
            continue
        raw = label_path(Path(r["path"]))
        lines = raw.read_text(encoding="utf-8", errors="replace").splitlines() if raw.exists() else []
        rows_, _ = clean_rows(lines, CLASS_MAP[ps.source(r["path"])], int(r["w"]), int(r["h"]))
        write_rows(lp, rows_)
        made += 1
    print(f"[nhan] sinh them {made} file nhan sach cho anh train truoc day bi loai")

    for v in args.variants:
        parts = v.split(":")
        name, th = parts[0], int(parts[1])
        train = [r["path"] for r, dd in zip(pool, dist) if th < 0 or dd > th]
        if len(parts) > 2:
            random.Random(args.seed).shuffle(train)
            train = sorted(train[:int(parts[2])])
        out = W / "lists" / name
        out.mkdir(parents=True, exist_ok=True)
        (out / "train.txt").write_text("".join(f"{p}\n" for p in train), encoding="utf-8")
        for k in ("valid", "test"):
            shutil.copyfile(clean / f"{k}.txt", out / f"{k}.txt")
        (out / "data.yaml").write_text(yaml.safe_dump({**d0, "path": str(out)}, sort_keys=False), encoding="utf-8")
        d_of = {norm(r["path"]): int(dd) for r, dd in zip(pool, dist)}
        n_leak = sum(1 for p in train if d_of[norm(p)] <= 6)
        print(f"[{name}] train {len(train)} anh (trong do gan trung <=6 bit: {n_leak}) -> {out / 'data.yaml'}")


if __name__ == "__main__":
    main()
