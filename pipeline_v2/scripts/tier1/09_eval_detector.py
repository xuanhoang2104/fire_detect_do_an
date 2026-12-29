"""Danh gia detector tach theo nguon, kich thuoc box, va ngay/IR tren khung da duoc nguoi duyet.

    python scripts/tier1/09_eval_detector.py --weights work/runs/C1_imgsz960/weights/best.pt
    python scripts/tier1/09_eval_detector.py --weights ... --reviewed work/review_done   # them bang ngay/IR that
    python scripts/tier1/09_eval_detector.py --teacher color                              # chay thu
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import P, get_config, resolve  # noqa: E402
from pv2.tier1.autolabel.teachers import ColorRuleTeacher, YoloTeacher
from pv2.common.boxes import read_yolo_labels
from pv2.data.label_clean import label_finder
from pv2.data.manifest import read_manifest
from pv2.data.regroup_split import source_of
from pv2.tier1.eval_by_group import evaluate, evaluate_by, recall_by_size


def label_of(img: str) -> str:
    p = Path(img)
    return str(p.parent.parent / "labels" / f"{p.stem}.txt")


def fmt(res: dict) -> str:
    return (f"mAP50={res['map50']:.3f}  fire: AP50={res[0]['ap50']:.3f} R={res[0]['recall']:.3f}  "
            f"smoke: AP50={res[1]['ap50']:.3f} R={res[1]['recall']:.3f}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--weights")
    ap.add_argument("--teacher", choices=["yolo", "color"], default="yolo")
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--list", help="file danh sach anh (mac dinh test.txt cua lists)")
    ap.add_argument("--reviewed", help="thu muc khung da duyet (images/labels) de tinh ngay vs IR")
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--out-name", help="ten file ket qua (mac dinh ten run); vd F2_occlusion_640 khi suy luan o anh khac")
    args = ap.parse_args()
    cfg = get_config(args.config)
    model = ColorRuleTeacher() if args.teacher == "color" else YoloTeacher(
        str(resolve(args.weights)), imgsz=args.imgsz, conf=0.001, tta=False)

    lst = Path(args.list) if args.list else P(cfg, "lists") / "test.txt"
    imgs = [l for l in lst.read_text(encoding="utf-8").splitlines() if l]
    preds = dict(zip(imgs, model.predict(imgs)))
    data_yaml = lst.parent / "data.yaml"
    gt_path = (label_finder(data_yaml) if data_yaml.exists() else None) or label_of  # nhan da xu ly neu co
    gts = {p: read_yolo_labels(gt_path(p)) for p in imgs}
    report = {"overall": evaluate(preds, gts, conf=args.conf),
              "by_source": evaluate_by(preds, gts, lambda k: source_of(Path(k)), conf=args.conf),
              "recall_by_size": recall_by_size(preds, gts, conf=args.conf)}
    print(f"[tong]  {fmt(report['overall'])}")
    for g, r in report["by_source"].items():
        print(f"[{g:18s}] {fmt(r)}")
    print("[recall theo kich thuoc]", {k: round(v, 3) for k, v in report["recall_by_size"].items()})

    if args.reviewed:
        man = {Path(r.frame_path).stem: r for r in read_manifest(P(cfg, "manifest"))}
        ir_of = {k: r.is_ir for k, r in man.items()}
        # Chi khung KHONG thuoc tap train: khung train da duyet duoc dua vao huan luyen (03 --reviewed)
        rimgs = sorted(str(p) for p in (Path(args.reviewed) / "images").glob("*.jpg")
                       if p.stem in man and man[p.stem].split != "train")
        rpreds = dict(zip(rimgs, model.predict(rimgs)))
        rgts = {p: read_yolo_labels(label_of(p)) for p in rimgs}
        report["reviewed_day_vs_ir"] = evaluate_by(
            rpreds, rgts, lambda k: "ir" if ir_of.get(Path(k).stem, 0) else "day", conf=args.conf)
        for g, r in report["reviewed_day_vs_ir"].items():
            print(f"[duyet-{g:4s}] {fmt(r)}")

    out = P(cfg, "results")
    out.mkdir(parents=True, exist_ok=True)
    name = args.out_name or (Path(args.weights).parent.parent.name if args.weights else args.teacher)
    (out / f"detector_{name}.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(f"[ok] {out / f'detector_{name}.json'}")


if __name__ == "__main__":
    main()
