"""C3 — sinh anh gia-IR tu tap train co nhan, tao work/lists/pseudo_ir/data.yaml.

    python scripts/tier1/04_make_pseudo_ir.py
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import P, get_config  # noqa: E402
from pv2.data.regroup_split import build_lists
from pv2.tier1.pseudo_ir import make_pseudo_ir_split


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    args = ap.parse_args()
    cfg = get_config(args.config)
    train = [Path(l) for l in (P(cfg, "lists") / "train.txt").read_text(encoding="utf-8").splitlines() if l]
    written = make_pseudo_ir_split(train, P(cfg, "pseudo_ir"), cfg["pseudo_ir"]["fraction"], cfg["seed"])
    rc = cfg["regroup"]
    out = P(cfg, "lists").parent / "pseudo_ir"
    data_yaml = build_lists(P(cfg, "labeled_dataset"), out, carve_sources=rc["carve_sources"],
                            fraction=rc["fraction"], seed=cfg["seed"], max_dist=rc["max_dist"], extra_train=written)
    print(f"[pseudo-ir] {len(written)} anh gia-IR -> {P(cfg, 'pseudo_ir')}; data -> {data_yaml}")


if __name__ == "__main__":
    main()
