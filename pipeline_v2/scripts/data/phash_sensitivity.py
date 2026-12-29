"""Do do nhay cua nguong pHash khi loc anh train gan trung valid/test (phan hoi phan bien, docs/23 muc 3).

    python scripts/data/phash_sensitivity.py --out E:/firesmoke_tmp/phash_sens

- Ho anh train TRUOC khi loc = moi anh co nhan (work/labeled_index.csv, doc duoc, khong cut) khong nam trong
  valid/test cua lists/clean va thuoc split train goc (Home-fire tien to train_, D-Fire thu muc train).
- Voi moi anh train: khoang cach Hamming nho nhat toi anh valid/test bat ky (64-bit pHash).
- Bang: so/ti le anh bi loai theo nguon o nguong 0..14 bit; kiem chung nguong 6 phai khop so anh train hien tai.
- To anh kiem tra bang mat: cap (anh train, anh valid/test gan nhat) theo tung khoang khoang cach.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2

W = Path(__file__).resolve().parents[3] / "firesmoke_data" / "work"
POP8 = np.array([bin(i).count("1") for i in range(256)], np.uint8)
BINS = [(0, 2), (3, 4), (5, 6), (7, 8), (9, 10), (11, 14), (15, 20)]


def source(p: str) -> str:
    low = p.replace("\\", "/").lower()
    return "home_fire" if "/home_fire/" in low else ("D-fire" if "/d-fire/" in low else "khac")


def is_train_split(p: str) -> bool:
    low = p.replace("\\", "/").lower()
    return ("/home_fire/" in low and Path(p).name.startswith("train_")) or ("/d-fire/train/" in low)


def min_dist(a: np.ndarray, b: np.ndarray, chunk: int = 512) -> tuple[np.ndarray, np.ndarray]:
    """Khoang cach Hamming nho nhat tu moi hash a toi tap b (+ chi so). a, b: uint64."""
    bb = b.view(np.uint8).reshape(-1, 8)
    best = np.full(len(a), 65, np.int16)
    arg = np.zeros(len(a), np.int64)
    for i in range(0, len(a), chunk):
        x = (a[i:i + chunk, None] ^ b[None, :]).view(np.uint8).reshape(len(a[i:i + chunk]), len(b), 8)
        d = POP8[x].sum(-1, dtype=np.int16)
        j = d.argmin(1)
        best[i:i + chunk] = d[np.arange(len(j)), j]
        arg[i:i + chunk] = j
    del bb
    return best, arg


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--pairs-per-bin", type=int, default=12)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    norm = lambda p: str(Path(p)).lower()
    rows = [r for r in csv.DictReader(open(W / "labeled_index.csv", encoding="utf-8")) if r["ok"] == "1" and r["cut"] == "0"]
    lists = W / "lists" / "clean"
    ref = {norm(l) for k in ("valid", "test") for l in (lists / f"{k}.txt").read_text(encoding="utf-8").split() if l}
    kept = {norm(l) for l in (lists / "train.txt").read_text(encoding="utf-8").split() if l}
    ref_rows = [r for r in rows if norm(r["path"]) in ref]
    pool = [r for r in rows if norm(r["path"]) not in ref and is_train_split(r["path"])]
    h = lambda rs: np.array([int(r["phash"], 16) for r in rs], np.uint64)
    d, j = min_dist(h(pool), h(ref_rows))
    srcs = np.array([source(r["path"]) for r in pool])
    res = {"n_ref": len(ref_rows), "n_pool": len(pool), "theo_nguong": {}}
    for th in range(0, 15):
        res["theo_nguong"][th] = {s: {"loai": int(((d <= th) & (srcs == s)).sum()), "tong": int((srcs == s).sum())}
                                  for s in ("home_fire", "D-fire")}
    in_kept = np.array([norm(r["path"]) in kept for r in pool])
    res["kiem_chung_nguong_6"] = {"giu_theo_tinh": int((d > 6).sum()), "giu_thuc_te_trong_train": int(in_kept.sum()),
                                  "giu_thuc_te_ma_d<=6": int((in_kept & (d <= 6)).sum())}
    res["histogram_d"] = {int(k): int(v) for k, v in zip(*np.unique(np.minimum(d, 21), return_counts=True))}
    (out / "phash_sensitivity.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("[nguon] tong ho train:", {s: int((srcs == s).sum()) for s in ("home_fire", "D-fire")}, "| ref", len(ref_rows))
    for th in (2, 4, 6, 8, 10, 12, 14):
        r = res["theo_nguong"][th]
        print(f"  nguong {th:2d} bit: loai Home-fire {r['home_fire']['loai'] / max(1, r['home_fire']['tong']):.1%}"
              f"  D-Fire {r['D-fire']['loai'] / max(1, r['D-fire']['tong']):.1%}")
    print("[kiem chung 6 bit]", res["kiem_chung_nguong_6"])

    rng = random.Random(args.seed)
    audit = []
    for lo, hi in BINS:
        idx = [i for i in np.where((d >= lo) & (d <= hi))[0]]
        rng.shuffle(idx)
        tiles = []
        for k, i in enumerate(idx[:args.pairs_per_bin]):
            a, b = pool[i]["path"], ref_rows[j[i]]["path"]
            ia, ib = cv2.imread(a), cv2.imread(b)
            if ia is None or ib is None:
                continue
            pair = np.hstack([cv2.resize(ia, (200, 150)), np.full((150, 4, 3), 255, np.uint8), cv2.resize(ib, (200, 150))])
            cv2.putText(pair, f"#{k} d={int(d[i])}", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 2)
            tiles.append(pair)
            audit.append({"bin": f"{lo}-{hi}", "id": k, "d": int(d[i]), "train": a, "ref": b})
        if tiles:
            while len(tiles) % 3:
                tiles.append(np.zeros_like(tiles[0]))
            sheet = np.vstack([np.hstack([t for x in tiles[r:r + 3] for t in (x, np.full((150, 8, 3), 0, np.uint8))])
                               for r in range(0, len(tiles), 3)])
            cv2.imwrite(str(out / f"audit_d{lo}-{hi}.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 85])
    with open(out / "audit_pairs.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["bin", "id", "d", "train", "ref", "gan_trung"])
        w.writeheader()
        w.writerows(audit)
    print(f"[ok] {out}")


if __name__ == "__main__":
    main()
