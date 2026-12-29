"""Danh gia detector (+ bo bam) tren BO VIDEO MO RONG, tach theo loai video (docs/23 muc 1, 6, cau hoi 6).

    python scripts/tier2/23_eval_video_set.py --spec E:/firesmoke_tmp/videoset/team_spec.json \
        --model M26=../firesmoke_data/work/runs/M_26m_640/weights/best.pt@640,E:/firesmoke_tmp/exp6/M26_cfg.json,0.3 \
        --model F1=...@960,E:/firesmoke_tmp/exp6/pick_cfg.json,0.15 --out E:/firesmoke_tmp/videoset

spec: {"videos": [{"name", "video", "crop"|null, "label": "pos"|"neg", "category", "fire": [[a,b],...]|null}]}
--model ten=trong_so@imgsz,cfg_bo_bam.json,nguong_lam_viec_Tier1
Moi video: % khung co box lua >= nguong Tier 1; so giay bao dong (bo bam); giay bao dong dau tien.
Video duong chua co khoang lua (fire=null): tinh tren CA video, ghi ro "chua gan khoang" (can chu thich, docs/23 muc 5).
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import resolve  # noqa: E402
from pv2.tier1.video_recall import frame_hits  # noqa: E402
from pv2.tier2.fire_track import TrackCfg  # noqa: E402
from pv2.tier2.track_eval import detect_video, evaluate  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--model", action="append", required=True)
    ap.add_argument("--fps-sample", type=float, default=4.0, help="lay mau ~N khung/s (bo bam duoc chinh o 4 khung/s)")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    from pv2.tier1.custom_modules import register
    register()
    from ultralytics import RTDETR, YOLO
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    out = Path(args.out)
    allres = {}
    for m in args.model:
        name, _, rest = m.partition("=")
        wsz, cfgp, th = rest.rsplit(",", 2)  # dau phay: duong dan Windows co dau ':'
        w, _, sz = wsz.partition("@")
        w, imgsz, th = str(resolve(w)), int(sz or 960), float(th)
        over = json.loads(Path(cfgp).read_text(encoding="utf-8"))
        over["classes"] = tuple(over["classes"])
        cfg = TrackCfg(**over)
        model = None
        per_video, per_cat = {}, defaultdict(lambda: defaultdict(float))
        for v in spec["videos"]:
            cache = out / f"dets_{name}" / f"{v['name']}_dets.json"
            if model is None and not cache.exists():
                model = RTDETR(w) if "rtdetr" in w.lower() else YOLO(w)
            import cv2
            cap = cv2.VideoCapture(v["video"])
            stride = max(1, round((cap.get(cv2.CAP_PROP_FPS) or 24.0) / args.fps_sample))
            cap.release()
            d = detect_video(v["video"], w, imgsz, stride, v.get("crop"), 0.03, cache, model)
            if not d["frames"]:
                print(f"  [bo qua] {v['name']}: khong doc duoc khung", flush=True)
                continue
            dur = d["frames"][-1]["t"]
            spans = [tuple(s) for s in v["fire"]] if v.get("fire") else [(0.0, dur)]
            res, _ = evaluate(d, cfg, spans if v["label"] == "pos" else [], [] if v["label"] == "pos" else [(0, 1e9)])
            h, n = frame_hits(d["frames"], th, spans if v["label"] == "pos" else None)
            r = {"category": v["category"], "label": v["label"], "thoi_luong_s": dur, "khung_co_box_lua": h / max(1, n),
                 "bao_dau_s": res["bao_dau_s"], "co_khoang_lua": bool(v.get("fire"))}
            if v["label"] == "pos":
                r["lien_tuc"] = res["lua"][0]["ti_le"]
            else:
                r["giay_bao_nham"] = res["bao_nham_s"]
            per_video[v["name"]] = r
            c = per_cat[(v["label"], v["category"])]
            c["so_video"] += 1
            c["thoi_luong_s"] += dur
            c["khung_co_box"] += h
            c["tong_khung"] += n
            if v["label"] == "neg":
                c["giay_bao_nham"] += res["bao_nham_s"]
                c["video_co_bao_nham"] += int(res["bao_nham_s"] > 0)
            else:
                c["video_duoc_bao"] += int(res["bao_dau_s"] is not None)
                c["tong_lien_tuc"] += r["lien_tuc"]
            print(f"  [{name}] {v['label']} {v['category']:16s} {v['name']:34s} box {h / max(1, n):6.1%}  "
                  f"bao dau {res['bao_dau_s']}  {'nham %.1fs' % res['bao_nham_s'] if v['label'] == 'neg' else 'lien tuc %.1f%%' % (100 * r['lien_tuc'])}",
                  flush=True)
        summ = {}
        for (lab, cat), c in sorted(per_cat.items()):
            s = {"so_video": int(c["so_video"]), "phut": round(c["thoi_luong_s"] / 60, 1),
                 "khung_co_box_lua": round(c["khung_co_box"] / max(1, c["tong_khung"]), 4)}
            if lab == "neg":
                s.update({"video_co_bao_nham": int(c["video_co_bao_nham"]),
                          "ti_le_thoi_gian_bao_nham": round(c["giay_bao_nham"] / max(1e-9, c["thoi_luong_s"]), 5)})
            else:
                s.update({"video_duoc_bao": int(c["video_duoc_bao"]), "lien_tuc_TB": round(c["tong_lien_tuc"] / c["so_video"], 4)})
            summ[f"{lab}/{cat}"] = s
            print(f"[{name}] {lab}/{cat}: {s}", flush=True)
        allres[name] = {"nguong_tier1": th, "cfg": over, "theo_loai": summ, "theo_video": per_video}
    out.mkdir(parents=True, exist_ok=True)
    tag = Path(args.spec).stem
    (out / f"ketqua_{tag}.json").write_text(json.dumps(allres, indent=1, ensure_ascii=False, default=list), encoding="utf-8")
    print(f"[ok] {out / f'ketqua_{tag}.json'}")


if __name__ == "__main__":
    main()
