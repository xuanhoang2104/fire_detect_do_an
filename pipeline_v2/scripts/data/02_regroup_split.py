"""Chia lai tap co nhan: them valid D-Fire theo cum pHash, sinh work/lists/base/data.yaml (cho C0).

    python scripts/data/02_regroup_split.py
    python scripts/data/02_regroup_split.py --check-leak     # dem anh test gan trung anh train (cham)
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import P, get_config  # noqa: E402
from pv2.data.regroup_split import build_lists, cross_split_near_dups, list_images, source_of


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--check-leak", action="store_true")
    args = ap.parse_args()
    cfg = get_config(args.config)
    rc = cfg["regroup"]
    root = P(cfg, "labeled_dataset")
    data_yaml = build_lists(root, P(cfg, "lists"), carve_sources=rc["carve_sources"], fraction=rc["fraction"],
                            seed=cfg["seed"], max_dist=rc["max_dist"])
    for split in ("train", "valid", "test"):
        paths = [l for l in (P(cfg, "lists") / f"{split}.txt").read_text(encoding="utf-8").splitlines() if l]
        print(f"  {split:5s} {len(paths):6d} anh  ", dict(Counter(source_of(Path(p)) for p in paths)))
    print(f"[ok] {data_yaml}")
    if args.check_leak:
        n = cross_split_near_dups(list_images(root / "train"), list_images(root / "test"))
        print(f"[ro ri] {n} anh test co anh gan trung (pHash <= 4 bit) trong train goc")


if __name__ == "__main__":
    main()
