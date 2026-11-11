"""BUOC 6/10 - Do ti le PHAT HIEN cua YOLO tren video tu quay (khong can nhan bbox).

    python scripts/eval_on_videos.py --videos DATA/positives/real_fire_night DATA/positives/real_fire
    python scripts/eval_on_videos.py --videos DATA/hard_negatives          # dem bao nham

VI SAO CAN FILE NAY: video tu quay CHUA co nhan bbox, nen khong tinh duoc recall/mAP theo
dung nghia. Nhung voi video ma lua chay xuyen suot (real_fire), "ti le khung hinh model bat
duoc it nhat 1 box" chinh la mot uoc luong recall du dung de SO SANH truoc/sau khi train lai.
Voi video nhieu (hard_negatives) thi cung con so do lai la ti le BAO NHAM.

⚠️ Gia dinh phai noi ro khi dua vao bao cao: coi nhu lua/khoi hien dien o MOI khung hinh cua
video real_fire. Neu video co doan dau chua chay thi con so nay hoi thap hon recall that.

DO O NHIEU NGUONG CONF CUNG LUC - day moi la phan chan doan quan trong:
    Neu conf=0.25 bat duoc 10% nhung conf=0.05 bat duoc 80%  -> model CO thay, chi thieu tu tin
                                                                 -> ha nguong la cai thien duoc nhieu
    Neu ca conf=0.05 cung gan 0%                              -> model MU that su
                                                                 -> bat buoc phai train lai voi du lieu moi
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from firesmoke.camera.rtsp_client import looks_infrared  # noqa: E402
from firesmoke.config import PROJECT_ROOT  # noqa: E402

VIDEO_EXTS = (".mp4", ".avi", ".mov", ".mkv")
CLASS_NAMES = {0: "fire", 1: "smoke"}
REPORT_CONFS = (0.05, 0.10, 0.25, 0.50)
SCAN_CONF = 0.01  # chay 1 lan o nguong that thap, loc lai sau -> khong phai chay nhieu lan


def find_videos(paths: list[str]) -> list[Path]:
    found: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if not p.is_absolute():
            p = PROJECT_ROOT / p
        if p.is_file() and p.suffix.lower() in VIDEO_EXTS:
            found.append(p)
        elif p.is_dir():
            found.extend(sorted(q for q in p.rglob("*") if q.suffix.lower() in VIDEO_EXTS))
    return found


def scan_video(model, path: Path, interval_sec: float) -> dict:
    """Tra ve, cho moi khung hinh lay mau: conf cao nhat cua tung lop (0 neu khong co box)."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        print(f"  [bo qua] khong mo duoc: {path.name}")
        return {}

    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    step = max(1, round(fps * interval_sec))

    best_fire: list[float] = []
    best_smoke: list[float] = []
    infrared_flags: list[bool] = []

    frame_idx = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if frame_idx % step == 0:
            result = model.predict(frame, conf=SCAN_CONF, verbose=False)[0]
            f_conf = s_conf = 0.0
            for box in result.boxes:
                conf = float(box.conf.item())
                if int(box.cls.item()) == 0:
                    f_conf = max(f_conf, conf)
                else:
                    s_conf = max(s_conf, conf)
            best_fire.append(f_conf)
            best_smoke.append(s_conf)
            infrared_flags.append(looks_infrared(frame))
        frame_idx += 1
    cap.release()

    return {
        "fire": np.array(best_fire),
        "smoke": np.array(best_smoke),
        "infrared_rate": float(np.mean(infrared_flags)) if infrared_flags else 0.0,
        "n_frames": len(best_fire),
    }


def print_table(title: str, rows: list[tuple[str, dict]]) -> None:
    print(f"\n{title}")
    header = f"{'video':34} {'khung':>6} {'IR':>5} " + " ".join(f"{f'c>{c:.2f}':>8}" for c in REPORT_CONFS)
    print(header)
    print("-" * len(header))
    for name, stats in rows:
        if not stats:
            continue
        # "bat duoc" = co box fire HOAC smoke vuot nguong
        cells = []
        for c in REPORT_CONFS:
            hit = ((stats["fire"] >= c) | (stats["smoke"] >= c)).mean()
            cells.append(f"{hit:8.3f}")
        ir = f"{stats['infrared_rate']:5.2f}"
        print(f"{name[:34]:34} {stats['n_frames']:6d} {ir} " + " ".join(cells))


def print_group_summary(groups: dict[str, list[dict]]) -> None:
    print("\n\n=== TONG HOP THEO NHOM (gop tat ca khung hinh trong nhom) ===")
    header = f"{'nhom':24} {'khung':>6} {'IR':>5} " + " ".join(f"{f'c>{c:.2f}':>8}" for c in REPORT_CONFS)
    print(header)
    print("-" * len(header))
    for group, stats_list in groups.items():
        fire = np.concatenate([s["fire"] for s in stats_list if s])
        smoke = np.concatenate([s["smoke"] for s in stats_list if s])
        ir = np.mean([s["infrared_rate"] for s in stats_list if s])
        cells = [f"{((fire >= c) | (smoke >= c)).mean():8.3f}" for c in REPORT_CONFS]
        print(f"{group[:24]:24} {len(fire):6d} {ir:5.2f} " + " ".join(cells))

    print("\nTach rieng theo lop, o nguong conf=0.25 (nguong dang dung trong cascade.yaml):")
    print(f"{'nhom':24} {'fire':>8} {'smoke':>8} {'conf TB khi bat duoc':>22}")
    print("-" * 66)
    for group, stats_list in groups.items():
        fire = np.concatenate([s["fire"] for s in stats_list if s])
        smoke = np.concatenate([s["smoke"] for s in stats_list if s])
        both = np.maximum(fire, smoke)
        hit = both >= 0.25
        mean_conf = both[hit].mean() if hit.any() else 0.0
        print(f"{group[:24]:24} {(fire >= 0.25).mean():8.3f} {(smoke >= 0.25).mean():8.3f} "
              f"{mean_conf:22.3f}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--weights",
                        default="runs/detect/yolov8n_640_ep50_aug-default-2/weights/best.pt",
                        help="Duong dan model .pt")
    parser.add_argument("--videos", nargs="+", required=True,
                        help="File video hoac thu muc (co the truyen nhieu)")
    parser.add_argument("--interval-sec", type=float, default=1.0,
                        help="Cach nhau bao nhieu giay lay 1 khung hinh de do (mac dinh 1.0)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    from ultralytics import YOLO

    weights = Path(args.weights)
    if not weights.is_absolute():
        weights = PROJECT_ROOT / weights
    if not weights.exists():
        raise SystemExit(f"Khong tim thay model: {weights}")

    videos = find_videos(args.videos)
    if not videos:
        raise SystemExit(f"Khong tim thay video nao trong: {args.videos}")

    print(f"Model : {weights.relative_to(PROJECT_ROOT)}")
    print(f"Video : {len(videos)} file, lay 1 khung moi {args.interval_sec}s\n")
    model = YOLO(str(weights))

    groups: dict[str, list[dict]] = defaultdict(list)
    rows: list[tuple[str, dict]] = []
    for path in videos:
        stats = scan_video(model, path, args.interval_sec)
        if stats:
            group = path.parent.name
            groups[group].append(stats)
            rows.append((f"{group}/{path.name}", stats))
            print(f"  xong: {path.name} ({stats['n_frames']} khung)")

    print_table("=== TI LE KHUNG HINH BAT DUOC IT NHAT 1 BOX (fire hoac smoke) ===", rows)
    print_group_summary(groups)


if __name__ == "__main__":
    main()
