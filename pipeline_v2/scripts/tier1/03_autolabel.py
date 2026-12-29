"""Giai doan B — gan nhan gia cho khung khong nhan + xuat khung cho nguoi duyet.

    python scripts/tier1/03_autolabel.py --gate-gdino          # (1 lan) do AP50 cua Grounding DINO tren test
    python scripts/tier1/03_autolabel.py                       # teacher theo config
    python scripts/tier1/03_autolabel.py --reviewed work/review_done   # dung lai sau khi nguoi da sua nhan
    python scripts/tier1/03_autolabel.py --teacher color       # chay thu khong can model

Ket qua: work/pseudo/train/{images,labels} (dua vao self-training) va work/review/ (mo bang CVAT
hoac Label Studio, dinh dang YOLO).
"""
from __future__ import annotations

import argparse
import json
import random
import shutil
import sys
from collections import Counter
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import P, get_config, resolve  # noqa: E402
from pv2.data.label_clean import label_finder
from pv2.tier1.autolabel.build import build_sam2, build_teachers
from pv2.tier1.autolabel.calibrate import calibrate
from pv2.tier1.autolabel.fuse import weighted_boxes_fusion
from pv2.tier1.autolabel.run import autolabel, write_pseudo_dataset, write_pseudo_labels
from pv2.tier1.autolabel.select_active import export_for_review, import_reviewed
from pv2.common.boxes import read_yolo_labels
from pv2.data.manifest import read_manifest
from pv2.tier1.eval_by_group import evaluate


def gate_gdino(cfg: dict, n: int) -> None:
    from pv2.tier1.autolabel.teachers import GroundingDinoTeacher
    tg = cfg["autolabel"]["teacher_gdino"]
    test = [l for l in (P(cfg, "lists") / "test.txt").read_text(encoding="utf-8").splitlines() if l]
    random.Random(cfg["seed"]).shuffle(test)
    test = test[:n]
    teacher = GroundingDinoTeacher(tg["model_id"], tg["box_threshold"], tg["text_threshold"])
    preds = dict(zip(test, teacher.predict(test)))
    gts = {p: read_yolo_labels(p.replace("images", "labels").rsplit(".", 1)[0] + ".txt") for p in test}
    res = evaluate(preds, gts, conf=tg["box_threshold"])
    print(f"[gdino] tren {len(test)} anh test: AP50 fire={res[0]['ap50']:.3f} smoke={res[1]['ap50']:.3f} "
          f"mAP50={res['map50']:.3f}")
    verdict = "BAT" if res["map50"] >= tg["min_ap50"] else "GIU TAT"
    print(f"[gdino] nguong min_ap50={tg['min_ap50']} -> {verdict} teacher_gdino.enabled trong config")


def calibrate_on_valid(cfg: dict, args, teachers, weights, wbf_iou: float) -> dict:
    """Nguong rieng tung lop dat precision muc tieu tren anh valid co nhan that (cung teacher + WBF)."""
    base_yaml = resolve(args.base_lists) if args.base_lists else P(cfg, "lists") / "data.yaml"
    d = yaml.safe_load(base_yaml.read_text(encoding="utf-8"))
    imgs = [l for l in (Path(d.get("path", base_yaml.parent)) / d["val"]).read_text(encoding="utf-8").splitlines() if l]
    random.Random(cfg["seed"]).shuffle(imgs)
    imgs = imgs[:args.calib_n]
    find = label_finder(base_yaml)
    gts = {p: read_yolo_labels(find(p)) for p in imgs}
    per_teacher = [t.predict(imgs) for t in teachers]
    preds = {p: weighted_boxes_fusion([pt[i] for pt in per_teacher], weights, iou_thr=wbf_iou)
             for i, p in enumerate(imgs)}
    out, report = {}, {}
    for key, target in (("pos_min_score", args.calibrate), ("unknown_min_score", args.calibrate_unknown)):
        if target:
            cal = calibrate(preds, gts, target)
            out[key] = {c: v["threshold"] for c, v in cal.items()}
            report[key] = {"target_precision": target, **{str(c): v for c, v in cal.items()}}
            print(f"[hieu chinh] {key} @precision {target} tren {len(imgs)} anh valid: "
                  + ", ".join(f"{'fire' if c == 0 else 'smoke'} nguong={v['threshold']:.3f} P={v['precision']:.3f} "
                              f"giu {v['recall_of_tp']:.0%} box dung" for c, v in cal.items()), flush=True)
    P(cfg, "results").mkdir(parents=True, exist_ok=True)
    (P(cfg, "results") / "autolabel_calibration.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--teacher", choices=["config", "color"], default="config")
    ap.add_argument("--weights", nargs="+", help="trong so teacher, 1 hoac nhieu 'duong_dan[@imgsz]' (gop WBF)")
    ap.add_argument("--reviewed", help="thu muc nhan da duoc nguoi sua (labels/*.txt)")
    ap.add_argument("--gate-gdino", type=int, nargs="?", const=300, metavar="N_ANH")
    ap.add_argument("--base-lists", help="danh sach co nhan sach (data.yaml cua clean_labeled.py): KHONG copy anh, "
                                         "ghi nhan gia vao labels_clean va sinh danh sach student o --out-lists")
    ap.add_argument("--out-lists", help="thu muc danh sach student (train = base train + khung nhan gia)")
    ap.add_argument("--calibrate", type=float, metavar="PRECISION",
                    help="nguong rieng tung lop cho video pos: precision muc tieu tren valid (vd 0.85)")
    ap.add_argument("--calibrate-unknown", type=float, metavar="PRECISION",
                    help="nhu --calibrate cho nguon chua ro nhan (unknown), nen cao hon (vd 0.95)")
    ap.add_argument("--calib-n", type=int, default=1500, help="so anh valid dung de hieu chinh")
    ap.add_argument("--empty-pos", choices=["background", "exclude"], help="khung pos/unknown khong con box")
    ap.add_argument("--exclude-sources", nargs="*", default=None, help="nguon khong gan nhan gia (vd ucf)")
    args = ap.parse_args()
    cfg = get_config(args.config)
    if args.gate_gdino:
        gate_gdino(cfg, args.gate_gdino)
        return

    ac = cfg["autolabel"]
    label_cfg = dict(ac["labels"])
    if args.empty_pos:
        label_cfg["empty_pos"] = args.empty_pos
    if args.exclude_sources is not None:
        label_cfg["exclude_sources"] = args.exclude_sources
    # Gom ca valid/eval_holdout: nhan gia chi duoc GHI cho tap train (write_pseudo_dataset), con khung
    # valid/holdout chi duoc xuat cho nguoi duyet -> thanh tap test co nhan that (vd khung IR).
    records = read_manifest(P(cfg, "manifest"))
    teachers, weights = build_teachers(cfg, args.teacher, args.weights)
    if args.calibrate or args.calibrate_unknown:
        label_cfg.update(calibrate_on_valid(cfg, args, teachers, weights, ac["wbf_iou"]))
    print(f"[autolabel] chinh sach: { {k: v for k, v in label_cfg.items()} }", flush=True)
    reviewed = import_reviewed(args.reviewed) if args.reviewed else None
    labels, candidates = autolabel(records, teachers, weights=weights, sam2=build_sam2(cfg, args.teacher),
                                   wbf_iou=ac["wbf_iou"], label_cfg=label_cfg, reviewed=reviewed)
    if args.base_lists:
        base_yaml = resolve(args.base_lists)
        written = write_pseudo_labels(records, labels, P(cfg, "labels_clean"), splits=("train",))
        out = resolve(args.out_lists)
        out.mkdir(parents=True, exist_ok=True)
        d = yaml.safe_load(base_yaml.read_text(encoding="utf-8"))
        bdir = Path(d.get("path", base_yaml.parent))
        base_train = [l for l in (bdir / d["train"]).read_text(encoding="utf-8").splitlines() if l]
        pseudo = [str(p) for p in written.get("train", [])]
        (out / "train.txt").write_text("".join(f"{p}\n" for p in base_train + pseudo), encoding="utf-8")
        for k in ("val", "test"):  # valid/test chi gom nhan that
            shutil.copyfile(bdir / d[k], out / Path(d[k]).name)
        (out / "pseudo_train.txt").write_text("".join(f"{p}\n" for p in pseudo), encoding="utf-8")
        (out / "data.yaml").write_text(yaml.safe_dump({**d, "path": str(out), "train": "train.txt"},
                                                      sort_keys=False), encoding="utf-8")
        dest = f"{P(cfg, 'labels_clean')} (khong copy anh); danh sach -> {out / 'data.yaml'}"
    else:
        written = write_pseudo_dataset(records, labels, P(cfg, "pseudo"), splits=("train",))
        dest = str(P(cfg, "pseudo"))

    kept = [v for v in labels.values() if v is not None]
    boxes = Counter(d.cls for v in kept for d in v)
    print(f"[autolabel] {len(labels)} khung: {len(kept)} dung duoc, {len(labels) - len(kept)} bi loai "
          f"(neg_smoke_like); {sum(1 for v in kept if not v)} anh nen")
    tr = [r for r in records if r.split == "train" and labels.get(r.frame_path) is not None]
    by_src = Counter((r.source, "box" if labels[r.frame_path] else "nen") for r in tr)
    print(f"[autolabel] box: fire={boxes.get(0, 0)} smoke={boxes.get(1, 0)}; ghi {len(written.get('train', []))} "
          f"khung train -> {dest}")
    print("[autolabel] khung train theo nguon:", dict(sorted(by_src.items())))
    if candidates:
        chosen = export_for_review(candidates, P(cfg, "review"), ac["review_top_n"])
        print(f"[review] {len(chosen)} khung uu tien -> {P(cfg, 'review')} "
              f"(IR: {sum(c.record.is_ir for c in chosen)})")


if __name__ == "__main__":
    main()
