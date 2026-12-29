"""Chinh LUAT KHOI cua Tier 2 (bao dong khi chi co khoi, chua thay lua) — docs/23 muc 2.

    python scripts/tier2/24_tune_smoke.py --spec E:/firesmoke_tmp/videoset/smoke_spec.json \
        --weights ../firesmoke_data/work/runs/M_26m_640/weights/best.pt@640 --out E:/firesmoke_tmp/videoset/smoke_M26

Bo bam thu hai (pv2/tier2/fire_track.FireTracker, classes=(1,)) chi tren box KHOI: khoi phai BEN (confirm_n box
>= high trong confirm_s giay) va DU LON (min_area); he thong bao dong khi bo bam lua HOAC bo bam khoi xac nhan.
Quy tac chon (CHOT TRUOC 08/10/2026): (1) bao nham khoi tren video am <= --fp-budget thoi gian;
(2) lien tuc trung binh tren doan khoi cao nhat; (3) ngang (< 0.5 diem): bao dau trung binh som hon, roi min_area lon hon.
Chinh tren video KHOI CONG KHAI (VisiFire, KMU); video tu quay cua nhom va FSRI chi dung de DANH GIA.
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import resolve  # noqa: E402
from pv2.tier2.fire_track import TrackCfg  # noqa: E402
from pv2.tier2.track_eval import detect_video, evaluate, to_seq  # noqa: E402

GRID = {"high": [0.25, 0.35, 0.5], "low": [0.1, 0.2], "confirm_n": [4, 8], "confirm_s": [2.0, 4.0],
        "hold_s": [3.0, 5.0], "min_area": [0.0, 0.01, 0.03]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--weights", required=True, help="duong_dan@imgsz")
    ap.add_argument("--fps-sample", type=float, default=4.0)
    ap.add_argument("--fp-budget", type=float, default=0.005)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    from pv2.tier1.custom_modules import register
    register()
    from ultralytics import YOLO
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    w, _, sz = args.weights.partition("@")
    w, imgsz = str(resolve(w)), int(sz or 640)
    out = Path(args.out)
    model, data = None, {}
    for kind in ("pos", "neg"):
        for v in spec[kind]:
            cache = out / f"{v['name']}_dets.json"
            if model is None and not cache.exists():
                model = YOLO(w)
            cap = cv2.VideoCapture(v["video"])
            stride = max(1, round((cap.get(cv2.CAP_PROP_FPS) or 24.0) / args.fps_sample))
            cap.release()
            d = detect_video(v["video"], w, imgsz, stride, v.get("crop"), 0.03, cache, model)
            data[v["name"]] = (kind, v, d, to_seq(d))
            print(f"[dets] {kind} {v['name']}: {len(d['frames'])} khung", flush=True)
    neg_total = sum(d["frames"][-1]["t"] for k, _, d, _ in data.values() if k == "neg" and d["frames"])
    rows, keys = [], list(GRID)
    for combo in itertools.product(*(GRID[k] for k in keys)):
        c = dict(zip(keys, combo))
        if c["low"] > c["high"] or c["confirm_n"] > c["confirm_s"] * args.fps_sample:
            continue
        cfg = TrackCfg(**c, classes=(1,))
        cont, delays, fp = [], [], 0.0
        for name, (kind, v, d, seq) in data.items():
            if kind == "pos":
                res, _ = evaluate(d, cfg, v["smoke"], [], seq)
                cont += [x["ti_le"] for x in res["lua"]]
                b = res["bao_dau_s"]
                delays.append((b - v["smoke"][0][0]) if b is not None else 60.0)
            else:
                res, _ = evaluate(d, cfg, [], [(0, 1e9)], seq)
                fp += res["bao_nham_s"]
        rows.append({**c, "lien_tuc_TB": sum(cont) / max(1, len(cont)), "tre_TB_s": sum(delays) / max(1, len(delays)),
                     "bao_nham_am_ti_le": fp / max(1e-9, neg_total)})
    ok = [r for r in rows if r["bao_nham_am_ti_le"] <= args.fp_budget]
    pool = ok or sorted(rows, key=lambda r: r["bao_nham_am_ti_le"])[:20]
    top = max(r["lien_tuc_TB"] for r in pool)
    best = min([r for r in pool if top - r["lien_tuc_TB"] < 0.005], key=lambda r: (r["tre_TB_s"], -r["min_area"]))
    cfg = {k: best[k] for k in GRID} | {"classes": [1]}
    out.mkdir(parents=True, exist_ok=True)
    (out / "tune_smoke.json").write_text(json.dumps({"rule": __doc__, "n_dat": len(ok), "best": best, "rows": rows},
                                                    indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "smoke_cfg.json").write_text(json.dumps(cfg), encoding="utf-8")
    print(f"[dat rang buoc] {len(ok)}/{len(rows)}  [best] {json.dumps(best)}")


if __name__ == "__main__":
    main()
