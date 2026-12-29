"""Sinh anh "lua bi che + loi camera" tu tap TRAIN co bbox (pv2/data/occlusion_aug.py).

    python scripts/data/make_occlusion_aug.py --config configs/pipeline_real.yaml --n-occ 4000 --n-cam 2000

Anh ghi vao <work>/aug/occ/ (anh moi sinh, khong phai ban sao raw), nhan vao labels_clean/train/aug_occ/.
Vat che lay tu anh nen trong nha DeepQuest Train/Neutral (khong dung bo danh gia). Chi dung anh TRAIN.
In danh sach anh sinh ra: <work>/aug/occ_train.txt
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import P, get_config, resolve  # noqa: E402
from pv2.common.boxes import read_yolo_labels, write_yolo_labels
from pv2.data.ingest_videos import IMAGE_EXTS
from pv2.data.label_clean import clean_label_path, label_finder
from pv2.data.occlusion_aug import camera_artifacts, occlude


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--base-lists", default="../firesmoke_data/work/lists/clean/data.yaml")
    ap.add_argument("--occluders", default="deepquest_fire_smoke/FIRE-SMOKE-DATASET/Train/Neutral")
    ap.add_argument("--n-occ", type=int, default=4000, help="so anh che khuat (+ loi camera ngau nhien)")
    ap.add_argument("--n-cam", type=int, default=2000, help="so anh chi co loi camera")
    args = ap.parse_args()
    cfg = get_config(args.config)
    rng = random.Random(cfg["seed"])
    base_yaml = resolve(args.base_lists)
    find = label_finder(base_yaml)
    train = [l for l in (base_yaml.parent / "train.txt").read_text(encoding="utf-8").splitlines() if l]
    labeled = [(p, read_yolo_labels(find(p))) for p in train]
    with_fire = [(p, d) for p, d in labeled if any(x.cls == 0 for x in d)]
    any_box = [(p, d) for p, d in labeled if d]
    occ_dir = resolve(cfg["paths"]["raw"]) / args.occluders
    occluders = [cv2.imread(str(p)) for p in sorted(occ_dir.iterdir()) if p.suffix.lower() in IMAGE_EXTS]
    occluders = [o for o in occluders if o is not None]
    print(f"[aug] train {len(train)} anh, co lua {len(with_fire)}, vat che {len(occluders)}", flush=True)
    out_dir = P(cfg, "work") / "aug" / "occ"
    out_dir.mkdir(parents=True, exist_ok=True)
    root = P(cfg, "labels_clean")
    written, dropped = [], 0
    jobs = [("occ", x) for x in rng.sample(with_fire, min(args.n_occ, len(with_fire)))] + \
           [("cam", x) for x in rng.sample(any_box, min(args.n_cam, len(any_box)))]
    for i, (kind, (p, dets)) in enumerate(jobs):
        img = cv2.imread(p)
        if img is None:
            continue
        if kind == "occ":
            img, dets = occlude(img, dets, occluders, rng)
            if rng.random() < 0.6:
                img = camera_artifacts(img, rng)
        else:
            img = camera_artifacts(img, rng)
        if not dets:
            dropped += 1
            continue
        dst = out_dir / f"{kind}_{i:05d}_{Path(p).stem}.jpg"
        cv2.imwrite(str(dst), img, [cv2.IMWRITE_JPEG_QUALITY, 90])
        write_yolo_labels(clean_label_path(dst, root, "train"), dets)
        written.append(dst)
        if (i + 1) % 1000 == 0:
            print(f"  {i + 1}/{len(jobs)}", flush=True)
    lst = P(cfg, "work") / "aug" / "occ_train.txt"
    lst.write_text("".join(f"{p}\n" for p in written), encoding="utf-8")
    print(f"[aug] ghi {len(written)} anh (bo {dropped} anh bi che het lua) -> {lst}")


if __name__ == "__main__":
    main()
