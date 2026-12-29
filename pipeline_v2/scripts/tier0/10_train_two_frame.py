"""D — train CNN 2 khung cho Tier 0 tu manifest + nhan gia (khong can bbox nguoi ve).

    python scripts/tier0/10_train_two_frame.py --epochs 20
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import P, get_config  # noqa: E402
from pv2.tier1.autolabel.run import group_by_video
from pv2.common.boxes import read_yolo_labels
from pv2.data.manifest import read_manifest
from pv2.tier0.two_frame_cnn import train_two_frame


def build_pairs(cfg: dict, split: str) -> list[tuple[str, str | None, int]]:
    lbl_dir = P(cfg, "pseudo") / "train" / "labels"
    recs = [r for r in read_manifest(P(cfg, "manifest")) if r.split == split]
    pairs = []
    for vid, frames in group_by_video(recs).items():
        label = frames[0].video_label
        if label == "neg_smoke_like":
            continue
        for i, r in enumerate(frames):
            prev = frames[i - 1].frame_path if i > 0 else None
            if label == "neg_clean":
                y = 0
            else:
                lbl = lbl_dir / f"{Path(r.frame_path).stem}.txt"
                if not lbl.exists():
                    continue  # khung khong co nhan gia (vd tap valid) -> bo qua
                y = int(bool(read_yolo_labels(lbl)))
            pairs.append((r.frame_path, prev, y))
    return pairs


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--epochs", type=int, default=20)
    args = ap.parse_args()
    cfg = get_config(args.config)
    train_pairs = build_pairs(cfg, "train")
    # Tap valid: khung valid khong co nhan gia -> dung nhan muc video (pos=1, neg_clean=0)
    val = []
    for vid, frames in group_by_video([r for r in read_manifest(P(cfg, "manifest")) if r.split == "valid"]).items():
        if frames[0].video_label in ("pos", "neg_clean"):
            y = int(frames[0].video_label == "pos")
            val += [(r.frame_path, frames[i - 1].frame_path if i else None, y) for i, r in enumerate(frames)]
    print(f"[two_frame] train={len(train_pairs)} cap (duong={sum(p[2] for p in train_pairs)}), valid={len(val)}")
    if not train_pairs or not val:
        raise SystemExit("Thieu du lieu — chay 01_ingest va 03_autolabel truoc")
    best = train_two_frame(train_pairs, val, P(cfg, "work") / "models" / "two_frame.pt", epochs=args.epochs)
    print(f"[two_frame] tot nhat: {best}")


if __name__ == "__main__":
    main()
