"""Do va chon Tier 1 tren VIDEO KIEM DINH theo dung vai tro: tim lua (ke ca bi che), do tung khung, khong qua bo bam.

    python scripts/tier1/20_tier1_video_recall.py --spec E:/firesmoke_tmp/exp6/val_spec.json \
        --weights F1=../firesmoke_data/work/runs/F1_yolo26m/weights/best.pt@960 \
                  F2=../firesmoke_data/work/runs/F2_occlusion/weights/best.pt@960 ... \
        --out E:/firesmoke_tmp/exp6

Quy tac chon (CHOT TRUOC 07/10/2026, truoc khi chay cac model moi; pv2/tier1/video_recall.pick):
  1. Dieu kien: test sach mAP50 >= --map-min (0.723 = F1 0.728 - 0.005; work/results/detector_<run>.json).
  2. Cao nhat recall khung lua @ bao nham khung <= --fp-budget (1%/khung tren 29 video am), TB 3 video Ranch.
  3. Ngang (< 1 diem %): bao nham khung thap hon, roi model nhanh hon.
Box detector cache o <out>/tier1_<ten>/; dung lai <out>/tune_<ten>/ neu cung stride/conf/crop/imgsz/trong so.
Video thu (experiment6) KHONG nam trong spec — khong dung de chon.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import resolve  # noqa: E402
from pv2.tier1.video_recall import THRESHOLDS, pick, summarize  # noqa: E402
from pv2.tier2.track_eval import detect_video  # noqa: E402

RESULTS = Path(__file__).resolve().parents[3] / "firesmoke_data" / "work" / "results"  # uploads/Cuong/firesmoke_data


def _same_key(cache: Path, video: str, weights: str, imgsz: int, stride: int, crop, conf: float) -> dict | None:
    if not cache.exists():
        return None
    d = json.loads(cache.read_text(encoding="utf-8"))
    k = d.get("key", {})
    norm = lambda p: os.path.normcase(os.path.abspath(str(p)))
    if (norm(k.get("video", "")) == norm(video) and norm(k.get("weights", "")) == norm(weights)
            and k.get("imgsz") == imgsz and k.get("stride") == stride and k.get("crop") == crop and k.get("conf") == conf):
        return d
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--weights", nargs="+", required=True, help="ten=duong_dan@imgsz")
    ap.add_argument("--stride", type=int, default=6)
    ap.add_argument("--conf", type=float, default=0.03)
    ap.add_argument("--fp-budget", type=float, default=0.01)
    ap.add_argument("--map-min", type=float, default=0.723)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    from pv2.tier1.custom_modules import register
    register()
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    out = Path(args.out)
    cands, full = [], {}
    for item in args.weights:
        name, _, rest = item.partition("=")
        w, _, sz = rest.partition("@")
        w, imgsz = str(resolve(w)), int(sz or 960)
        run = Path(w).parents[1].name
        model = None
        pos, neg = {}, {}
        for kind in ("pos", "neg"):
            for v in spec.get(kind, []):
                vid, crop = v["video"], v.get("crop")
                d = _same_key(out / f"tune_{name}" / f"{v['name']}_dets.json", vid, w, imgsz, args.stride, crop, args.conf)
                if d is None:
                    if model is None:
                        from ultralytics import RTDETR, YOLO
                        model = RTDETR(w) if "rtdetr" in w.lower() else YOLO(w)
                    d = detect_video(vid, w, imgsz, args.stride, crop, args.conf,
                                     out / f"tier1_{name}" / f"{v['name']}_dets.json", model)
                if kind == "pos":
                    pos[v["name"]] = (d["frames"], [tuple(s) for s in v["fire"]])
                else:
                    neg[v["name"]] = d["frames"]
        s = summarize(pos, neg, args.fp_budget)
        det = RESULTS / f"detector_{run}_{imgsz}.json"  # da danh gia o dung kich thuoc anh suy luan
        if not det.exists():
            det = RESULTS / f"detector_{run}.json"
        map50 = json.loads(det.read_text(encoding="utf-8"))["overall"]["map50"] if det.exists() else None
        cands.append({"name": name, "run": run, "weights": f"{w}@{imgsz}", "map50": map50,
                      "recall_at_budget": s["recall_at_budget"], "bao_nham_at_budget": s["bao_nham_at_budget"],
                      "nguong_lam_viec": s["nguong_lam_viec"]})
        full[name] = s
        op = s["nguong_lam_viec"]
        tre = {k: v["tre_s"] for k, v in s["theo_nguong"][op]["video"].items()} if op is not None else {}
        print(f"[{name}] mAP50 test {map50}  nguong@{args.fp_budget:.0%} = {op}  recall {s['recall_at_budget']:.1%}"
              f"  bao nham {s['bao_nham_at_budget']}  tre {tre}", flush=True)

    print("\nrecall khung lua / bao nham khung theo nguong:")
    print("model".ljust(16) + "".join(f"{th:>14}" for th in THRESHOLDS))
    for name, s in full.items():
        print(name.ljust(16) + "".join(f"{s['theo_nguong'][th]['recall_TB']:>7.0%}/{s['theo_nguong'][th]['bao_nham']:<6.1%}"
                                       for th in THRESHOLDS))
    win = pick(cands, args.map_min)
    res = {"rule": __doc__, "fp_budget": args.fp_budget, "map_min": args.map_min, "winner": win, "candidates": cands}
    (out / "tier1_pick.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "tier1_video_recall.json").write_text(
        json.dumps({k: {**v, "theo_nguong": {str(t): r for t, r in v["theo_nguong"].items()}} for k, v in full.items()},
                   indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"\n[chon Tier 1] {win['name'] if win else 'KHONG model nao dat dieu kien mAP'}")


if __name__ == "__main__":
    main()
