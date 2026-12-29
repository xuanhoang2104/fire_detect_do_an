"""Chay detector tren MOI khung video va ve bounding box + trang thai bao chay (de xem bang mat).

    python scripts/tier2/19_render_boxes.py --video ../du_lieu_tao_ra/video_thu_exp6/experiment6_cat_vung1.mp4 \
        --weights ../firesmoke_data/work/runs/F1_yolo26m/weights/best.pt@960 \
        --track-dets E:/firesmoke_tmp/exp6/test_F1/experiment6_cat_vung1_dets.json \
        --cfg E:/firesmoke_tmp/exp6/pick_cfg.json --gt "lua:2-475,khoi:480-650" --out E:/firesmoke_tmp/exp6/test_F1/xem.mp4

- Box detector moi khung: lua (cam/do) diem >= 0.25 net dam, 0.05-0.25 net manh; khoi (xanh) >= 0.25.
- Trang thai BAO CHAY lay tu bo bam (pv2/tier2/fire_track.py) tren box da cache o 4 khung/s (--track-dets),
  dung y cau hinh da danh gia, khung vien do day = track da xac nhan.
- Xuat H.264 qua ffmpeg cua imageio_ffmpeg (OpenCV tren may nay khong co encoder H.264).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import resolve  # noqa: E402
from pv2.tier2.fire_track import TrackCfg
from pv2.tier2.track_eval import evaluate

FIRE, FIRE_LOW, SMOKE, TRACK = (0, 90, 255), (0, 200, 255), (255, 160, 0), (0, 0, 255)


def parse_gt(s: str | None) -> list[tuple[str, float, float]]:
    out = []
    for part in (s or "").split(","):
        if part:
            name, span = part.split(":")
            a, b = map(float, span.split("-"))
            out.append((name, a, b))
    return out


def label(img, text, x, y, color, scale=0.45):
    (w, h), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, 1)
    y = max(y, h + 2)
    cv2.rectangle(img, (x, y - h - 3), (x + w + 2, y + 1), color, -1)
    cv2.putText(img, text, (x + 1, y - 1), cv2.FONT_HERSHEY_SIMPLEX, scale, (255, 255, 255), 1, cv2.LINE_AA)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--weights", required=True, help="duong_dan[@imgsz]")
    ap.add_argument("--track-dets", help="box da cache cua 15_track_video (de tinh trang thai bao chay)")
    ap.add_argument("--cfg", default="{}", help="TrackCfg dang JSON hoac file .json")
    ap.add_argument("--gt", help="nhan thoi gian de hien len khung, vd 'lua:2-475,khoi:480-650'")
    ap.add_argument("--scale", type=int, default=2, help="phong to khung de chu/box de nhin")
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    from imageio_ffmpeg import get_ffmpeg_exe
    from ultralytics import YOLO

    w, _, sz = args.weights.partition("@")
    model, imgsz = YOLO(str(resolve(w))), int(sz or 960)
    states = []
    if args.track_dets:
        over = json.loads(Path(args.cfg).read_text(encoding="utf-8") if args.cfg.endswith(".json") else args.cfg)
        if "classes" in over:
            over["classes"] = tuple(over["classes"])
        d = json.loads(Path(args.track_dets).read_text(encoding="utf-8"))
        _, track_out = evaluate(d, TrackCfg(**over), [], [])
        states = sorted(track_out, key=lambda x: x[0])
    gt = parse_gt(args.gt)

    cap = cv2.VideoCapture(str(resolve(args.video)))
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    n_all = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    W, H = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) * args.scale, int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) * args.scale
    W, H = W + W % 2, H + H % 2
    ff = subprocess.Popen([get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
                           "-s", f"{W}x{H}", "-r", f"{fps}", "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                           "-crf", "23", "-preset", "veryfast", "-movflags", "+faststart", str(args.out)],
                          stdin=subprocess.PIPE)
    si, cur, i, done = 0, (False, []), 0, False
    while not done:
        frames = []
        for _ in range(args.batch):
            ok, f = cap.read()
            if not ok:
                done = True
                break
            frames.append(f)
        if not frames:
            break
        res = model.predict(frames, imgsz=imgsz, conf=0.05, verbose=False, half=True)
        for f, r in zip(frames, res):
            t = i / fps
            while si < len(states) and states[si][0] <= t:
                cur = (states[si][1], states[si][2])
                si += 1
            img = cv2.resize(f, (W, H), interpolation=cv2.INTER_LINEAR)
            b = r.boxes
            for (x1, y1, x2, y2), c, s in zip(b.xyxyn.cpu().numpy(), b.cls.cpu().numpy().astype(int), b.conf.cpu().numpy()):
                p1, p2 = (int(x1 * W), int(y1 * H)), (int(x2 * W), int(y2 * H))
                if c == 0:
                    strong = s >= 0.25
                    cv2.rectangle(img, p1, p2, FIRE if strong else FIRE_LOW, 2 if strong else 1)
                    if s >= 0.1:
                        label(img, f"lua {s:.2f}", p1[0], p1[1] - 2, FIRE if strong else FIRE_LOW)
                elif s >= 0.25:
                    cv2.rectangle(img, p1, p2, SMOKE, 1)
                    label(img, f"khoi {s:.2f}", p1[0], p2[1] + 14, SMOKE)
            for tb in cur[1]:  # track da xac nhan (sau noi suy theo thoi gian)
                cv2.rectangle(img, (int(tb.x1 * W), int(tb.y1 * H)), (int(tb.x2 * W), int(tb.y2 * H)), TRACK, 3)
            on = cur[0]
            cv2.rectangle(img, (0, 0), (W, 26), (0, 0, 180) if on else (0, 120, 0), -1)
            cv2.putText(img, f"{t:6.2f}s  {'BAO CHAY' if on else 'binh thuong'}", (6, 19), cv2.FONT_HERSHEY_SIMPLEX,
                        0.6, (255, 255, 255), 2, cv2.LINE_AA)
            g = next((nm for nm, a, bb in gt if a <= t <= bb), None)
            if gt:
                txt = f"nhan that: {g}" if g else "nhan that: khong lua"
                (tw, _), _ = cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
                cv2.putText(img, txt, (W - tw - 6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
            ff.stdin.write(np.ascontiguousarray(img).tobytes())
            i += 1
        if i % (args.batch * 150) < args.batch:
            print(f"  {i}/{n_all} khung", flush=True)
    ff.stdin.close()
    ff.wait()
    print(f"[ok] {args.out} ({i} khung)")


if __name__ == "__main__":
    main()
