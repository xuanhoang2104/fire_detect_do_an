"""BUOC 6 (ban dem) - Danh gia nhieu model tren nhieu tap test, in 1 bang so sanh truoc/sau.

    python scripts/eval_test_sets.py \\
        --weights runs/detect/yolov8n_640_ep50_aug-default-2/weights/best.pt \\
                  runs/detect/yolov8n_night_v1/weights/best.pt \\
        --data DATA/processed/night_v1/test_color.yaml \\
               DATA/processed/night_v1/test_gray.yaml \\
               DATA/processed/night_v1/test_ir.yaml

Recall o day la recall cua Ultralytics (tai nguong conf cho F1 cao nhat) - cung cach tinh voi so
baseline recall(fire)=0.690 trong docs/04_experiment_log.md nen so sanh truc tiep duoc.
Ket qua luu them vao runs/eval/summary.json.
Spec: docs/superpowers/specs/2026-09-29-night-ir-pipeline-design.md
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from train_yolo import PROJECT_ROOT, summarize_metrics
from ultralytics import YOLO


def model_label(weights: Path) -> str:
    """runs/detect/<ten_run>/weights/best.pt -> <ten_run>; <thu_muc>/best.pt (vd F(C)/F1/best.pt) -> <thu_muc>."""
    if weights.parent.name == "weights":
        return weights.parent.parent.name
    return weights.parent.name if weights.stem == "best" else weights.stem


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--weights", nargs="+", required=True)
    parser.add_argument("--data", nargs="+", required=True)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--out", default="runs/eval/summary.json",
                        help="file JSON ket qua (mac dinh summary.json - app doc file nay de hien so do model; "
                             "danh gia model ngoai thi dat file khac de khong ghi de)")
    args = parser.parse_args()

    weights_list = [PROJECT_ROOT / w for w in args.weights]
    data_list = [PROJECT_ROOT / d for d in args.data]
    for path in weights_list + data_list:
        if not path.exists():
            raise SystemExit(f"Khong thay: {path}")

    out_dir = PROJECT_ROOT / "runs" / "eval"
    rows: list[dict] = []
    for weights in weights_list:
        model = YOLO(str(weights))
        class_names = list(model.names.values())
        for data in data_list:
            print(f"Danh gia {model_label(weights)} tren {data.stem} ...", flush=True)
            metrics = model.val(data=str(data), split="test", imgsz=args.imgsz, batch=args.batch,
                                workers=args.workers, verbose=False, plots=False,
                                project=str(out_dir), name=f"{model_label(weights)}__{data.stem}",
                                exist_ok=True)
            s = summarize_metrics(metrics, class_names)
            rows.append({
                "model": model_label(weights),
                "test_set": data.stem,
                "mAP50": s["mAP50"],
                "recall_fire": s["per_class"].get("fire", {}).get("recall"),
                "recall_smoke": s["per_class"].get("smoke", {}).get("recall"),
            })

    # Ghi file TRUOC khi in bang: loi in an khong duoc lam mat ket qua cua ca loat danh gia
    out_file = PROJECT_ROOT / args.out
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(rows, indent=2), encoding="utf-8")

    def fmt(value: float | None, width: int) -> str:
        # Lop khong co box nao trong tap test -> Ultralytics khong tra recall cho lop do
        return f"{'-':>{width}}" if value is None else f"{value:>{width}.3f}"

    print(f"\n{'model':<34} {'tap test':<12} {'mAP50':>7} {'R(fire)':>8} {'R(smoke)':>9}")
    print("-" * 74)
    for r in rows:
        print(f"{r['model'][:34]:<34} {r['test_set']:<12} {fmt(r['mAP50'], 7)} "
              f"{fmt(r['recall_fire'], 8)} {fmt(r['recall_smoke'], 9)}")
    print(f"\n-> {out_file}")


if __name__ == "__main__":
    main()
