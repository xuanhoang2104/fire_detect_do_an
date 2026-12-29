"""C4 — self-training nhieu vong tren manifest khong nhan.

    python scripts/tier1/06_self_training.py --rounds 2
    python scripts/tier1/06_self_training.py --rounds 1 --teacher color --dry-run     # chay thu
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import P, get_config, resolve  # noqa: E402
from pv2.tier1.autolabel.build import build_teachers
from pv2.data.manifest import read_manifest
from pv2.tier1.self_training import run_rounds
from pv2.tier1.train_detector import train


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--exp", default="configs/experiments/C4_self_training.yaml")
    ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--teacher", choices=["config", "color"], default="config")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    cfg = get_config(args.config)
    records = [r for r in read_manifest(P(cfg, "manifest")) if r.split != "eval_holdout"]
    initial = str(resolve(cfg["autolabel"]["teacher_yolo"]["weights"]))

    def make_teacher(weights: str):
        return build_teachers(cfg, args.teacher, weights)[0][0]

    history = run_rounds(records, P(cfg, "labeled_dataset"), P(cfg, "work") / "self_training",
                         initial_teacher_weights=initial, exp_path=args.exp, rounds=args.rounds,
                         make_teacher=make_teacher, train_fn=train, label_cfg=cfg["autolabel"]["labels"],
                         dry_run=args.dry_run)
    print(f"[self-training] trong so moi vong: {history}")


if __name__ == "__main__":
    main()
