"""Train 1 thi nghiem Tier 1.

    python scripts/tier1/05_train.py --exp configs/experiments/C1_imgsz960.yaml
    python scripts/tier1/05_train.py --exp configs/experiments/C0_baseline.yaml --dry-run
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
import pv2.cli  # noqa: F401,E402  (ep UTF-8 cho console)
from pv2.tier1.train_detector import resume, train


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", help="bat buoc tru khi --resume")
    ap.add_argument("--resume", help="train tiep tu weights/last.pt cua run bi dung")
    ap.add_argument("--workers", type=int, help="so worker DataLoader (giam khi may thieu tai nguyen)")
    ap.add_argument("--data", help="ghi de duong dan data.yaml")
    ap.add_argument("--project", help="ghi de thu muc luu ket qua")
    ap.add_argument("--device", help="vd 0 (GPU) hoac cpu")
    ap.add_argument("--batch", type=float, help="-1 = AutoBatch (~60%% VRAM)")
    ap.add_argument("--epochs", type=int)
    ap.add_argument("--cache", help="ram | disk")
    ap.add_argument("--fraction", type=float, help="chi dung ti le nay cua tap train (chay thu)")
    ap.add_argument("--name", help="ghi de ten thu muc run (vd tach run chay thu)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    batch = None if args.batch is None else (int(args.batch) if args.batch >= 1 or args.batch == -1 else args.batch)
    if args.resume:
        resume(args.resume, device=args.device, batch=batch, workers=args.workers)
        return
    if not args.exp:
        ap.error("can --exp hoac --resume")
    train(args.exp, args.data, args.dry_run, project=args.project, device=args.device, batch=batch,
          epochs=args.epochs, cache=args.cache, fraction=args.fraction, name=args.name)


if __name__ == "__main__":
    main()
