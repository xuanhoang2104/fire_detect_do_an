"""Chay detector + bam dam chay (pv2/tier2/fire_track.py) tren 1 video, do do lien tuc va bao nham.

    python scripts/tier2/15_track_video.py --video ../du_lieu_tao_ra/video_thu_exp6/experiment6_cat_vung1.mp4 \
        --weights ../firesmoke_data/work/runs/F1_yolo26m/weights/best.pt@960 \
        --fire 2:450 --clear 0:1.2 --out E:/firesmoke_tmp/exp6 --save-video

--fire a:b,...  : doan CO lua nhin thay (giay) -> do ti le khung dang bao + doan mat bao dai nhat
--clear a:b,... : doan CHAC CHAN khong co lua -> do thoi gian bao nham
--crop x,y,w,h  : cat 1 o camera tu video ghep nhieu camera (ti le 0-1)
Box detector duoc cache (<out>/<ten>_dets.json) -> doi tham so bam khong phai chay lai GPU.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import resolve  # noqa: E402
from pv2.common.boxes import Det
from pv2.tier2.fire_track import TrackCfg
from pv2.tier2.track_eval import crop_frame, detect_video, evaluate


def parse_spans(s: str | None) -> list[tuple[float, float]]:
    return [tuple(map(float, x.split(":"))) for x in s.split(",")] if s else []


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--weights", required=True, help="duong_dan[@imgsz]")
    ap.add_argument("--stride", type=int, default=6, help="lay 1 khung moi N khung (24 fps / 6 = 4 khung/s)")
    ap.add_argument("--crop", help="x,y,w,h ti le 0-1")
    ap.add_argument("--conf", type=float, default=0.03)
    ap.add_argument("--fire")
    ap.add_argument("--clear")
    ap.add_argument("--cfg", default="{}", help='ghi de TrackCfg, vd \'{"hold_s": 8, "classes": [0, 1]}\' hoac duong dan file .json')
    ap.add_argument("--out", required=True)
    ap.add_argument("--name")
    ap.add_argument("--save-video", action="store_true")
    args = ap.parse_args()
    w, _, size = args.weights.partition("@")
    w, imgsz = str(resolve(w)), int(size or 960)
    crop = [float(x) for x in args.crop.split(",")] if args.crop else None
    name = args.name or Path(args.video).stem
    out = Path(args.out)
    d = detect_video(args.video, w, imgsz, args.stride, crop, args.conf, out / f"{name}_dets.json")
    over = json.loads(Path(args.cfg).read_text(encoding="utf-8") if args.cfg.endswith(".json") else args.cfg)
    if "classes" in over:
        over["classes"] = tuple(over["classes"])
    cfg = TrackCfg(**over)
    res, track_out = evaluate(d, cfg, parse_spans(args.fire), parse_spans(args.clear))
    res["cfg"] = cfg.__dict__
    print(json.dumps(res, indent=1, ensure_ascii=False))
    (out / f"{name}_track.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")

    if args.save_video:
        cap = cv2.VideoCapture(args.video)
        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        state = {round(t * fps): (on, boxes) for t, on, boxes in track_out}
        raw = {round(f["t"] * fps): f["dets"] for f in d["frames"]}
        wr, i, cur, cur_raw = None, 0, (False, []), []
        while True:
            ok, f = cap.read()
            if not ok:
                break
            f = crop_frame(f, crop)
            cur = state.get(i, cur)
            cur_raw = raw.get(i, cur_raw)
            h, ww = f.shape[:2]
            for c, s, x1, y1, x2, y2 in cur_raw:  # box tho cua detector (mong) de so sanh
                if s >= cfg.low:
                    cv2.rectangle(f, (int(x1 * ww), int(y1 * h)), (int(x2 * ww), int(y2 * h)), (200, 200, 200), 1)
            for b in cur[1]:  # box track xac nhan (day) = ket qua sau noi suy
                cv2.rectangle(f, (int(b.x1 * ww), int(b.y1 * h)), (int(b.x2 * ww), int(b.y2 * h)), (0, 0, 255), 2)
            label = "CHAY" if cur[0] else "binh thuong"
            cv2.putText(f, f"{i / fps:6.1f}s {label}", (5, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                        (0, 0, 255) if cur[0] else (0, 200, 0), 2)
            if wr is None:
                wr = cv2.VideoWriter(str(out / f"{name}_track.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), fps, (ww, h))
            wr.write(f)
            i += 1
        if wr:
            wr.release()
        print(f"[ok] {out / f'{name}_track.mp4'}")


if __name__ == "__main__":
    main()
