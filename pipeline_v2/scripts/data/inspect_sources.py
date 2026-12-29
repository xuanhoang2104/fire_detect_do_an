"""Kiem tra bang mat: ve bbox (theo TEN lop, sau khi da doi ma lop) + ghep luoi anh tung nguon.

    python scripts/data/inspect_sources.py --config configs/pipeline_real.yaml

Lua luon do, khoi luon xanh o moi bo (cung quy uoc docs/02 §3). Xuat ra `<work>/../inspect/`:
- `<bo>_bbox.jpg`      : luoi 3x3 anh co ve box, uu tien anh co CA 2 lop (bang chung chac nhat)
- `<nguon>_<nhan>.jpg` : luoi anh/khung khong nhan theo tung nhan muc video (vd deepquest neg_clean)
"""
from __future__ import annotations

import argparse
import random
import sys
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import P, get_config, resolve  # noqa: E402
from pv2.common.boxes import read_yolo_labels
from pv2.data.label_clean import label_finder, norm_key, split_map
from pv2.data.manifest import read_manifest
from pv2.data.sources import collect, label_path

COLORS = {0: (0, 0, 255), 1: (255, 160, 0)}
NAMES = {0: "fire", 1: "smoke"}
TILE = (320, 240)


def tile(img: np.ndarray, caption: str) -> np.ndarray:
    t = cv2.resize(img, TILE)
    cv2.putText(t, caption[:40], (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
    return t


def grid(tiles: list[np.ndarray], cols: int = 3) -> np.ndarray:
    while len(tiles) % cols:
        tiles.append(np.zeros((TILE[1], TILE[0], 3), np.uint8))
    rows = [np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)]
    return np.vstack(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--n", type=int, default=9)
    ap.add_argument("--clean", metavar="DATA_YAML",
                    help="ve nhan da xu ly theo data.yaml cua clean_labeled.py (da doi ma lop) thay vi nhan goc")
    args = ap.parse_args()
    cfg = get_config(args.config)
    out = P(cfg, "work").parent / "inspect"
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(cfg["seed"])
    base = resolve(cfg["paths"]["raw"])
    suffix = "_clean" if args.clean else ""
    if args.clean:
        dy = resolve(args.clean)
        listed = set(split_map(dy))
        find = label_finder(dy)

    for src in cfg.get("labeled_sources", []):
        imgs = [p for ps in collect(src, base).values() for p in ps]
        if args.clean:
            imgs = [p for p in imgs if norm_key(p) in listed]
        lab = find if args.clean else label_path
        if not imgs:
            continue
        rng.shuffle(imgs)
        both, other = [], []
        for p in imgs[:600]:
            cls = {d.cls for d in read_yolo_labels(lab(p))}
            (both if cls == {0, 1} else other).append(p)
        chosen = (both[: args.n // 2 + 1] + [p for p in other if read_yolo_labels(lab(p))])[: args.n]
        tiles = []
        for p in chosen:
            img = cv2.imread(str(p))
            h, w = img.shape[:2]
            for d in read_yolo_labels(lab(p)):
                c = COLORS.get(d.cls, (0, 255, 0))
                cv2.rectangle(img, (int(d.x1 * w), int(d.y1 * h)), (int(d.x2 * w), int(d.y2 * h)), c, max(2, w // 200))
                cv2.putText(img, NAMES.get(d.cls, str(d.cls)), (int(d.x1 * w), max(12, int(d.y1 * h) - 4)),
                            cv2.FONT_HERSHEY_SIMPLEX, max(0.5, w / 800), c, 2)
            tiles.append(tile(img, p.name))
        cv2.imwrite(str(out / f"{src['name']}_bbox{suffix}.jpg"), grid(tiles))
        print(f"[ok] {out / (src['name'] + f'_bbox{suffix}.jpg')}  (do = fire, xanh = smoke)")

    man = P(cfg, "manifest")
    if man.exists():
        groups = defaultdict(list)
        for r in read_manifest(man):
            groups[(r.source, r.video_label)].append(r)
        for (source, label), recs in sorted(groups.items()):
            rng.shuffle(recs)
            tiles = [tile(cv2.imread(r.frame_path), f"{r.category} {Path(r.frame_path).name}") for r in recs[: args.n]]
            cv2.imwrite(str(out / f"{source}_{label}.jpg"), grid(tiles))
            print(f"[ok] {out / f'{source}_{label}.jpg'} ({len(recs)} khung)")


if __name__ == "__main__":
    main()
