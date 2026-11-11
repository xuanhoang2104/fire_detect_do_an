"""BUOC 6c - Tach khung hinh tu video lua/khoi ban dem de bo sung du lieu train YOLO.

    python scripts/extract_frames.py --source DATA/positives/real_fire_night
    python scripts/extract_frames.py --source DATA/positives/real_fire_night --interval-sec 0.5 \\
        --draft-weights runs/detect/yolov8n_640_ep50_aug-default-2/weights/best.pt --draft-conf 0.1

VI SAO CAN FILE NAY: YOLO train tren ANH co bbox, khong train truc tiep tu video. Video ban dem
quay xong phai tach thanh anh roi gan nhan (class fire/smoke + toa do khung) truoc khi dua vao
DATA/processed/final. Script nay lam buoc tach + (tuy chon) ve san bbox nhap de do cong go tay.

QUAN TRONG - vi sao dung --draft-weights: model hien tai gan nhu MU o anh hong ngoai (xem
docs/12_camera_setup_report.md), nen phan lon frame ban dem se KHONG co bbox nhap (file .txt
rong) - ban se phai tu ve tay 100% cho nhung frame do. Day la dieu binh thuong, khong phai loi
script - chinh vi model chua thay du lieu nay nen moi can gan nhan tay de bo sung.

KET QUA: anh + nhan (dinh dang YOLO txt) duoc ghi vao thu muc TAM (DATA/interim/..), CHUA dua
thang vao DATA/processed/final/train. Phai tu kiem tra/sua nhan bang LabelImg (hoac tuong tu)
truoc khi copy thu cong sang train/valid - tranh nhan sai lot vao tap train ma khong ai kiem tra.

    Sau khi sua nhan xong, xem huong dan them vao dataset + fine-tune trong
    docs/09_realtime_deploy... (hoac hoi truc tiep) - khong tu dong copy o day.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from firesmoke.config import PROJECT_ROOT  # noqa: E402

VIDEO_EXTS = (".mp4", ".avi", ".mov", ".mkv")


def find_videos(source: Path) -> list[Path]:
    if source.is_file():
        return [source]
    return sorted(p for p in source.rglob("*") if p.suffix.lower() in VIDEO_EXTS)


def extract_video(video_path: Path, out_images_dir: Path, interval_sec: float) -> list[Path]:
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        print(f"  [bo qua] khong mo duoc: {video_path}")
        return []

    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    step = max(1, round(fps * interval_sec))
    stem = video_path.stem

    saved: list[Path] = []
    frame_idx = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if frame_idx % step == 0:
            out_path = out_images_dir / f"{stem}_f{frame_idx:06d}.jpg"
            cv2.imwrite(str(out_path), frame)
            saved.append(out_path)
        frame_idx += 1
    cap.release()
    return saved


def draft_labels(image_paths: list[Path], out_labels_dir: Path, weights: Path, conf: float) -> int:
    """Chay YOLO co san de ve truoc bbox (giam cong go tay). Tra ve so anh co it nhat 1 bbox."""
    from ultralytics import YOLO  # import cham: chi can khi co --draft-weights

    model = YOLO(str(weights))
    n_with_box = 0
    for img_path in image_paths:
        label_path = out_labels_dir / f"{img_path.stem}.txt"
        result = model.predict(str(img_path), conf=conf, verbose=False)[0]
        lines = []
        for box in result.boxes:
            cls_id = int(box.cls.item())
            cx, cy, w, h = box.xywhn[0].tolist()
            lines.append(f"{cls_id} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")
        label_path.write_text("\n".join(lines), encoding="utf-8")
        if lines:
            n_with_box += 1
    return n_with_box


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", required=True,
                        help="File video hoac thu muc chua nhieu video (vd DATA/positives/real_fire_night)")
    parser.add_argument("--out-dir", default="DATA/interim/night_draft",
                        help="Thu muc tam ghi images/ + labels/ (mac dinh DATA/interim/night_draft)")
    parser.add_argument("--interval-sec", type=float, default=1.0,
                        help="Cach nhau bao nhieu giay lay 1 frame (mac dinh 1.0s)")
    parser.add_argument("--draft-weights", default=None,
                        help="Duong dan .pt de ve san bbox nhap (tuy chon, co the bo trong)")
    parser.add_argument("--draft-conf", type=float, default=0.1,
                        help="Nguong conf khi ve bbox nhap - de THAP vi muc dich chi la goi y (mac dinh 0.1)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    source = Path(args.source)
    if not source.is_absolute():
        source = PROJECT_ROOT / source
    if not source.exists():
        raise SystemExit(f"Khong tim thay: {source}")

    out_dir = Path(args.out_dir)
    if not out_dir.is_absolute():
        out_dir = PROJECT_ROOT / out_dir
    out_images_dir = out_dir / "images"
    out_labels_dir = out_dir / "labels"
    out_images_dir.mkdir(parents=True, exist_ok=True)

    videos = find_videos(source)
    if not videos:
        raise SystemExit(f"Khong tim thay video (.mp4/.avi/.mov/.mkv) trong: {source}")

    print(f"Tim thay {len(videos)} video. Tach 1 frame moi {args.interval_sec}s ...")
    all_saved: list[Path] = []
    for video_path in videos:
        saved = extract_video(video_path, out_images_dir, args.interval_sec)
        print(f"  {video_path.name}: {len(saved)} frame")
        all_saved.extend(saved)

    print(f"\nTong: {len(all_saved)} anh -> {out_images_dir.relative_to(PROJECT_ROOT)}")

    if args.draft_weights:
        out_labels_dir.mkdir(parents=True, exist_ok=True)
        weights = Path(args.draft_weights)
        if not weights.is_absolute():
            weights = PROJECT_ROOT / weights
        print(f"\nDang ve bbox nhap bang {weights.name} (conf>={args.draft_conf}) ...")
        n_with_box = draft_labels(all_saved, out_labels_dir, weights, args.draft_conf)
        n_empty = len(all_saved) - n_with_box
        print(f"  {n_with_box} anh co bbox nhap (kiem tra/sua lai)")
        print(f"  {n_empty} anh KHONG co bbox nao (model chua nhan ra - ban PHAI tu ve tay)")
        print(f"\nMo LabelImg tro toi {out_dir.relative_to(PROJECT_ROOT)} de kiem tra/sua nhan,")
        print("format: YOLO (class cx cy w h, da chuan hoa 0-1), class 0=fire, 1=smoke.")
    else:
        print("\nChua co nhan (khong truyen --draft-weights). Gan nhan tay bang LabelImg:")
        print(f"  labelImg {out_images_dir.relative_to(PROJECT_ROOT)}")
        print("  luu format YOLO, class 0=fire, 1=smoke (xem DATA/processed/final/data.yaml)")


if __name__ == "__main__":
    main()
