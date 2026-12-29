"""So sanh E1 (TPT/AVT) · E2 (fuzzy) · E3 (GBT) · E4 (MIL) tren log video, chi so ONFIRE.

    python scripts/tier2/08_tier2_compare.py
    python scripts/tier2/08_tier2_compare.py --respect-gate      # chi tinh canh bao khi Tier 0 dang thuc
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import P, get_config  # noqa: E402
from pv2.tier2.onfire_metrics import VideoGT
from pv2.tier2.compare import compare
from pv2.tier2.features import load_log


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--respect-gate", action="store_true")
    args = ap.parse_args()
    cfg = get_config(args.config)
    gts = {}
    with open(P(cfg, "manifest").parent / "videos.csv", encoding="utf-8") as f:
        for v in csv.DictReader(f):
            if v["video_label"] == "unknown":
                continue  # khong biet dap an -> khong danh gia duoc
            start = float(v["fire_start_sec"]) if v["video_label"] == "pos" and v["fire_start_sec"] != "" else None
            gts[v["video_id"]] = VideoGT(v["video_id"], start, v["category"])
    logs = [load_log(p) for p in sorted(P(cfg, "logs").glob("*.csv"))]
    table, per_video = compare(logs, gts, cfg, respect_gate=args.respect_gate, seed=cfg["seed"])
    out = P(cfg, "results")
    out.mkdir(parents=True, exist_ok=True)
    table.to_csv(out / "tier2_methods.csv", index=False)
    per_video.to_csv(out / "tier2_alarms_per_video.csv")
    cols = ["method", "recall", "precision", "f1", "fpr_videos", "mean_delay_s", "TP", "FP", "FN"]
    cols += [c for c in table.columns if c.startswith("fpr_") and c != "fpr_videos"]
    print(table[cols].to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    print(f"\n[ok] {out / 'tier2_methods.csv'}")


if __name__ == "__main__":
    main()
