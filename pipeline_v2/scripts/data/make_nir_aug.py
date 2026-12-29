"""Sinh anh "gia NIR ban dem" (camera CCTV chuyen che do hong ngoai: anh xam, den chieu IR) tu tap TRAIN co bbox.

    python scripts/data/make_nir_aug.py --config configs/pipeline_real.yaml --n-pos 3000 --n-neg 1000

Ly do (09/10/2026, docs/25): tap train KHONG co anh NIR nao; F2/F4 (tinh chinh tren du lieu mau) mat kha nang bat lua
dem IR ma F1 tinh co co (video nhom: F1@800 4/4 video dem, F4@800 1/4). Bai RGB-NIR (arXiv 2512.23594) va khung
anh sang yeu (Sensors 2026) chi ra: o che do IR anh mat mau -> can du lieu/tang cuong rieng.
Bien doi (pv2/data/occlusion_aug.py khong doi): xam thien kenh do (cam bien NIR nhay do/hong ngoai), gamma, CLAHE,
vung sang giua anh (den chieu IR), nhieu, nen JPEG. Anh am (khong box) giup giam bao nham den/vat phan xa IR.
Anh ghi vao <work>/aug/nir/ (anh MOI sinh, khong sua raw), nhan vao labels_clean/train/aug_nir/. Danh sach:
<work>/aug/nir_train.txt.
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import P, get_config, resolve  # noqa: E402
from pv2.common.boxes import read_yolo_labels, write_yolo_labels  # noqa: E402
from pv2.data.label_clean import clean_label_path, label_finder  # noqa: E402


def to_nir(img: np.ndarray, rng: random.Random) -> np.ndarray:
    """Anh BGR -> anh "gia NIR" 3 kenh giong nhau."""
    b, g, r = cv2.split(img.astype(np.float32))
    wr = rng.uniform(0.5, 0.75)
    gray = wr * r + (1 - wr) * 0.8 * g + (1 - wr) * 0.2 * b
    gray = 255.0 * (np.clip(gray, 0, 255) / 255.0) ** rng.uniform(0.7, 1.4)
    if rng.random() < 0.6:  # den chieu IR: sang o giua, toi dan ra mep
        h, w = gray.shape
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        cx, cy = w * rng.uniform(0.35, 0.65), h * rng.uniform(0.35, 0.65)
        d = np.sqrt(((xx - cx) / w) ** 2 + ((yy - cy) / h) ** 2)
        gray = gray * (1.0 - rng.uniform(0.3, 0.6) * np.clip(d / 0.7, 0, 1))
    gray = np.clip(gray, 0, 255).astype(np.uint8)
    if rng.random() < 0.5:
        gray = cv2.createCLAHE(clipLimit=rng.uniform(1.5, 3.0), tileGridSize=(8, 8)).apply(gray)
    noisy = gray.astype(np.float32) + np.random.default_rng(rng.randrange(1 << 30)).normal(0, rng.uniform(2, 8), gray.shape)
    gray = np.clip(noisy, 0, 255).astype(np.uint8)
    q = rng.randint(45, 90)
    gray = cv2.imdecode(cv2.imencode(".jpg", gray, [cv2.IMWRITE_JPEG_QUALITY, q])[1], cv2.IMREAD_GRAYSCALE)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--base-lists", default="../firesmoke_data/work/lists/clean_neg/data.yaml")
    ap.add_argument("--n-pos", type=int, default=3000, help="so anh co box lua/khoi")
    ap.add_argument("--n-neg", type=int, default=1000, help="so anh am (khong box)")
    args = ap.parse_args()
    cfg = get_config(args.config)
    rng = random.Random(cfg["seed"] + 7)
    base_yaml = resolve(args.base_lists)
    find = label_finder(base_yaml)
    train = [l for l in (base_yaml.parent / "train.txt").read_text(encoding="utf-8").splitlines() if l]
    labeled = [(p, read_yolo_labels(find(p))) for p in train]
    pos = [(p, d) for p, d in labeled if d]
    neg = [(p, d) for p, d in labeled if not d]
    print(f"[nir] train {len(train)} anh: co box {len(pos)}, am {len(neg)}", flush=True)
    out_dir = P(cfg, "work") / "aug" / "nir"
    out_dir.mkdir(parents=True, exist_ok=True)
    root = P(cfg, "labels_clean")
    jobs = [("pos", x) for x in rng.sample(pos, min(args.n_pos, len(pos)))] + \
           [("neg", x) for x in rng.sample(neg, min(args.n_neg, len(neg)))]
    written = []
    for i, (kind, (p, dets)) in enumerate(jobs):
        img = cv2.imread(p)
        if img is None:
            continue
        dst = out_dir / f"nir_{kind}_{i:05d}_{Path(p).stem}.jpg"
        cv2.imwrite(str(dst), to_nir(img, rng), [cv2.IMWRITE_JPEG_QUALITY, 95])
        write_yolo_labels(clean_label_path(dst, root, "train"), dets)
        written.append(dst)
        if (i + 1) % 500 == 0:
            print(f"  {i + 1}/{len(jobs)}", flush=True)
    lst = P(cfg, "work") / "aug" / "nir_train.txt"
    lst.write_text("".join(f"{p}\n" for p in written), encoding="utf-8")
    print(f"[nir] ghi {len(written)} anh -> {lst}")


if __name__ == "__main__":
    main()
