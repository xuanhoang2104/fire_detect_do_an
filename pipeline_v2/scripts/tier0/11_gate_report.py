"""Bao cao Tier 0 v2 tu log video: ti le khung thuc, so lan danh thuc/gio, theo loai video.

    python scripts/tier0/11_gate_report.py

So voi moc Buoc 5 (docs/04): gate cu thuc 100% khung, ~90 lan/gio; muc tieu <= 12 lan/gio
voi recall khung lua ~0.99.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import P, get_config  # noqa: E402
from pv2.tier2.features import load_log


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    args = ap.parse_args()
    cfg = get_config(args.config)
    with open(P(cfg, "manifest").parent / "videos.csv", encoding="utf-8") as f:
        meta = {v["video_id"]: v for v in csv.DictReader(f)}
    rows = []
    for p in sorted(P(cfg, "logs").glob("*.csv")):
        lg = load_log(p)
        v = meta.get(lg.video_id, {})
        hours = len(lg.df) / lg.fps / 3600
        rows.append({"video_id": lg.video_id, "category": v.get("category", "?"), "label": v.get("video_label", "?"),
                     "awake_frac": lg.df["awake"].mean(), "wakeups_per_hour": lg.df["woke_up"].sum() / hours,
                     "ir_frac": lg.df["is_ir"].mean()})
    df = pd.DataFrame(rows)
    by_cat = df.groupby(["label", "category"])[["awake_frac", "wakeups_per_hour", "ir_frac"]].mean()
    print(by_cat.to_string(float_format=lambda x: f"{x:.3f}"))
    pos = df[df["label"] == "pos"]
    neg = df[df["label"] != "pos"]
    print(f"\nRecall khung (video duong, ti le khung Tier 0 thuc): {pos['awake_frac'].mean():.3f}")
    print(f"Ti le khung thuc tren video am (= ti le khung phai chay YOLO): {neg['awake_frac'].mean():.3f}")
    out = P(cfg, "results")
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "gate_report.csv", index=False)
    print(f"[ok] {out / 'gate_report.csv'}")


if __name__ == "__main__":
    main()
