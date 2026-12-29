"""Chay Tier 0 v2 + Tier 1 tren moi video trong videos.csv, ghi log tung khung cho Tier 2.

    python scripts/cascade/07_log_videos.py --weights work/runs/C1_imgsz960/weights/best.pt
    python scripts/cascade/07_log_videos.py --detector color          # chay thu
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import P, get_config, resolve  # noqa: E402
from pv2.tier1.autolabel.teachers import ColorRuleTeacher
from pv2.cascade.log_video import YoloFrameDetector, log_video
from pv2.tier0.mog2_gate import GateConfig


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--weights")
    ap.add_argument("--detector", choices=["yolo", "color"], default="yolo")
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--splits", nargs="*", help="chi log video thuoc cac tap nay (mac dinh: tat ca)")
    args = ap.parse_args()
    cfg = get_config(args.config)
    if args.detector == "color":
        detector = ColorRuleTeacher().predict_array
    else:
        if not args.weights:
            raise SystemExit("Can --weights cho detector YOLO")
        detector = YoloFrameDetector(str(resolve(args.weights)), args.imgsz, cfg["tier2"]["det_conf"])
    gate_cfg = GateConfig(**cfg["gate"])
    with open(P(cfg, "manifest").parent / "videos.csv", encoding="utf-8") as f:
        videos = list(csv.DictReader(f))
    for v in videos:
        if args.splits and v["split"] not in args.splits:
            continue
        n = log_video(v["path"], detector, P(cfg, "logs") / f"{v['video_id']}.csv", video_id=v["video_id"],
                      target_fps=cfg["tier2"]["target_fps"], gate_cfg=gate_cfg)
        print(f"  {v['video_id']:50s} {n:5d} khung")
    print(f"[ok] log -> {P(cfg, 'logs')}")


if __name__ == "__main__":
    main()
