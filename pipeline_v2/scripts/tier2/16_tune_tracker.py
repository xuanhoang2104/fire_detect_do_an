"""Chinh tham so bo bam dam chay tren VIDEO KIEM DINH (khong bao gio tren video thu).

    python scripts/tier2/16_tune_tracker.py --spec E:/firesmoke_tmp/exp6/val_spec.json \
        --weights ../firesmoke_data/work/runs/F1_yolo26m/weights/best.pt@960 --out E:/firesmoke_tmp/exp6/tune_F1

spec.json: {"pos": [{"name", "video", "crop": [x,y,w,h] | null, "fire": [[a,b],...], "clear": [[a,b],...]}],
            "neg": [{"name", "video"}]}
Quy tac chon (CHOT TRUOC khi chay, 06/10/2026):
  1. Rang buoc: tong thoi gian bao nham tren video am <= --fp-budget (ti le thoi luong am) VA 0 giay bao
     nham trong cac doan `clear` cua video duong.
  2. Trong cac cau hinh dat rang buoc: ti le khung dang bao trung binh tren cac doan `fire` CAO NHAT.
  3. Ngang (< 0.5 diem %): doan mat bao dai nhat ngan hon, roi hold_s nho hon (it "noi suy" hon).
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import resolve  # noqa: E402
from pv2.tier2.fire_track import TrackCfg
from pv2.tier2.track_eval import detect_video, evaluate, to_seq

GRID = {"high": [0.15, 0.2, 0.25, 0.35], "low": [0.03, 0.05, 0.1], "confirm_n": [2, 3],
        "hold_s": [3.0, 5.0, 10.0, 20.0], "classes": [(0,), (0, 1)]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--weights", required=True, help="duong_dan[@imgsz]")
    ap.add_argument("--stride", type=int, default=6)
    ap.add_argument("--fp-budget", type=float, default=0.005, help="ti le thoi gian bao nham cho phep tren video am")
    ap.add_argument("--high", type=float, nargs="+", help="ghi de luoi nguong mo track (model diem cao hon F1, vd M26: 0.4 0.5 0.6)")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    w, _, size = args.weights.partition("@")
    w, imgsz = str(resolve(w)), int(size or 960)
    out = Path(args.out)
    from ultralytics import YOLO
    model = YOLO(w)
    data = {}
    for kind in ("pos", "neg"):
        for v in spec.get(kind, []):
            d = detect_video(v["video"], w, imgsz, args.stride, v.get("crop"), 0.03, out / f"{v['name']}_dets.json", model)
            data[v["name"]] = (kind, v, d, to_seq(d))
            print(f"[dets] {kind} {v['name']}: {len(d['frames'])} khung", flush=True)
    neg_total = sum(d["frames"][-1]["t"] for k, v, d, _ in data.values() if k == "neg" and d["frames"])
    rows = []
    if args.high:
        GRID["high"] = sorted(set(GRID["high"]) | set(args.high))
    keys = list(GRID)
    for combo in itertools.product(*(GRID[k] for k in keys)):
        c = dict(zip(keys, combo))
        if c["low"] > c["high"]:
            continue
        cfg = TrackCfg(**c)
        cont, longest, fp_neg, fp_clear = [], 0.0, 0.0, 0.0
        for name, (kind, v, d, seq) in data.items():
            res, _ = evaluate(d, cfg, v.get("fire", []), v.get("clear", []), seq)
            if kind == "pos":
                cont += [x["ti_le"] for x in res["lua"]]
                longest = max([longest] + [x["mat_dai_nhat_s"] for x in res["lua"]])
                fp_clear += res["bao_nham_s"]
            else:  # video am: moi giay dang bao deu la bao nham
                fp_neg += _alarm_seconds(d, cfg, seq)
        rows.append({**{k: (list(x) if isinstance(x, tuple) else x) for k, x in c.items()},
                     "lien_tuc_TB": sum(cont) / max(1, len(cont)), "mat_dai_nhat_s": longest,
                     "bao_nham_am_ti_le": fp_neg / max(1e-9, neg_total), "bao_nham_clear_s": fp_clear})
    ok = [r for r in rows if r["bao_nham_am_ti_le"] <= args.fp_budget and r["bao_nham_clear_s"] == 0]
    pool = ok or sorted(rows, key=lambda r: r["bao_nham_am_ti_le"])[:20]
    top = max(r["lien_tuc_TB"] for r in pool)
    tied = [r for r in pool if top - r["lien_tuc_TB"] < 0.005]
    best = min(tied, key=lambda r: (r["mat_dai_nhat_s"], r["hold_s"]))
    out.mkdir(parents=True, exist_ok=True)
    (out / "tune.json").write_text(json.dumps({"rule": __doc__, "n_dat_rang_buoc": len(ok), "best": best,
                                               "rows": rows}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"[tune] {len(ok)}/{len(rows)} cau hinh dat rang buoc bao nham")
    for r in sorted(pool, key=lambda r: -r["lien_tuc_TB"])[:8]:
        print("  ", json.dumps(r, ensure_ascii=False))
    print("[best]", json.dumps(best, ensure_ascii=False))


def _alarm_seconds(d, cfg, seq) -> float:
    from pv2.tier2.fire_track import run_tracker
    out = run_tracker(seq, cfg)
    dt = (out[1][0] - out[0][0]) if len(out) > 1 else 0.0
    return sum(dt for _, on, _ in out if on)


if __name__ == "__main__":
    main()
