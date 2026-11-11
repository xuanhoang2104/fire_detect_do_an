"""BUOC 6 (ban dem) - Gop anh mau + anh xam + anh hong ngoai that thanh du lieu train ban dem.

    python scripts/build_night_dataset.py --roboflow-zip DATA/interim/roboflow_export.zip
    python scripts/build_night_dataset.py                   # nhan da nhap roi, chi dung lai danh sach
    python scripts/build_night_dataset.py --ir-repeat 10 \\
        --test-video record_20260917_234450 --valid-video record_20260917_234645

Chay SAU KHI: (1) scripts/make_gray_dataset.py xong, (2) da gan nhan 365 khung hong ngoai.
--roboflow-zip: nhap nhan tu file export YOLOv8 cua Roboflow, GHI DE nhan nhap trong
DATA/interim/night_draft/labels. Neu export sai (thieu anh, bi resize, sai lop) thi dung truoc
khi ghi bat ky file nao. Ban sao nhan nhap cu: DATA/interim/night_draft_roboflow_upload.zip.

Ghi ra DATA/processed/night_v1/:
    train.txt / valid.txt       mau + xam + hong ngoai that (train lap --ir-repeat lan)
    test_ir.txt                 anh hong ngoai cua video giu rieng lam test
    data.yaml                   dung de TRAIN (test = tap test mau goc, so sanh duoc voi baseline)
    test_color.yaml             danh gia tren test mau goc
    test_gray.yaml              danh gia tren test xam
    test_ir.yaml                danh gia tren video hong ngoai that giu rieng lam test

Spec: docs/superpowers/specs/2026-09-29-night-ir-pipeline-design.md
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from firesmoke.config import PROJECT_ROOT  # noqa: E402
from firesmoke.data.night import (  # noqa: E402
    build_list,
    count_unreviewed,
    import_roboflow_export,
    label_path_for,
    label_stats,
    list_images,
    split_by_video,
    validate_label_file,
    video_id_of,
    write_data_yaml,
    write_image_list,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--roboflow-zip", default=None,
                        help="File export YOLOv8 cua Roboflow - nhap nhan truoc khi dung danh sach")
    parser.add_argument("--final", default="DATA/processed/final")
    parser.add_argument("--gray", default="DATA/processed/final_gray")
    parser.add_argument("--ir-dir", default="DATA/interim/night_draft")
    parser.add_argument("--out", default="DATA/processed/night_v1")
    parser.add_argument("--test-video", nargs="+", default=["record_20260917_234450"],
                        help="Video giu rieng lam test (mac dinh: video 100%% khung hong ngoai)")
    parser.add_argument("--valid-video", nargs="+", default=["record_20260917_234645"])
    parser.add_argument("--ir-repeat", type=int, default=10,
                        help="So lan lap anh hong ngoai train (khong lap: ~0.4%% tap train)")
    args = parser.parse_args()
    if args.ir_repeat < 1:
        parser.error("--ir-repeat phai >= 1 (0 = bo het anh hong ngoai train)")

    final, gray = PROJECT_ROOT / args.final, PROJECT_ROOT / args.gray
    ir_images_dir = PROJECT_ROOT / args.ir_dir / "images"
    ir_labels_dir = PROJECT_ROOT / args.ir_dir / "labels"
    out = PROJECT_ROOT / args.out

    for split in ("train", "valid", "test"):
        if not (gray / split / "images").is_dir():
            raise SystemExit(f"Chua co {gray / split / 'images'} - chay scripts/make_gray_dataset.py truoc.")
    if not ir_images_dir.is_dir() or not list_images(ir_images_dir):
        raise SystemExit(f"Khong co anh hong ngoai nao trong {ir_images_dir} - chay scripts/extract_frames.py truoc.")

    # 0. Nhap nhan tu Roboflow (neu co)
    if args.roboflow_zip:
        zip_path = PROJECT_ROOT / args.roboflow_zip
        try:
            result = import_roboflow_export(zip_path, ir_images_dir, ir_labels_dir)
        except ValueError as exc:
            raise SystemExit(f"[LOI] Khong nhap duoc {zip_path.name} - chua ghi de nhan nao.\n  {exc}")
        print(f"Da nhap {result['written']} nhan tu {zip_path.name} ({result['empty']} anh rong/Mark Null)")

    # 1. Kiem tra nhan hong ngoai
    ir_images = list_images(ir_images_dir)
    errors = [e for img in ir_images if label_path_for(img).exists()
              for e in validate_label_file(label_path_for(img))]
    no_label = [img.name for img in ir_images if not label_path_for(img).exists()]
    if errors:
        print(f"[LOI] {len(errors)} dong nhan sai dinh dang (10 dong dau):")
        for e in errors[:10]:
            print(f"  {e}")
        raise SystemExit(1)
    if no_label:
        print(f"[CANH BAO] {len(no_label)} anh khong co file nhan -> Ultralytics coi la anh nen. Vd: {no_label[0]}")
    unreviewed = count_unreviewed(ir_images_dir, ir_labels_dir)
    if unreviewed:
        print(f"[CANH BAO] {unreviewed}/{len(ir_images)} file nhan co ve CHUA duoc duyet "
              "(ngay sua trung luc trich khung). Nhan nhap o conf 0.10 chac chan co box sai.")

    # 2. Chia theo video + thong ke
    splits = split_by_video(ir_images, set(args.test_video), set(args.valid_video))
    print(f"\n{'tap':<6} {'video':<26} {'anh':>5} {'fire':>5} {'smoke':>6} {'rong':>5}")
    for split_name, images in splits.items():
        for vid in sorted({video_id_of(p) for p in images}):
            frames = [p for p in images if video_id_of(p) == vid]
            s = label_stats([label_path_for(p) for p in frames if label_path_for(p).exists()])
            print(f"{split_name:<6} {vid:<26} {len(frames):>5} {s['fire']:>5} {s['smoke']:>6} {s['empty']:>5}")

    # 3. Danh sach anh
    train = build_list(final / "train" / "images", gray / "train" / "images", splits["train"], args.ir_repeat)
    valid = build_list(final / "valid" / "images", gray / "valid" / "images", splits["valid"], 1)
    write_image_list(out / "train.txt", train)
    write_image_list(out / "valid.txt", valid)
    write_image_list(out / "test_ir.txt", splits["test"])

    # 4. File yaml
    color_test = (final / "test" / "images").resolve().as_posix()
    gray_test = (gray / "test" / "images").resolve().as_posix()
    write_data_yaml(out / "data.yaml", out, train="train.txt", val="valid.txt", test=color_test)
    write_data_yaml(out / "test_color.yaml", out, train=color_test, val=color_test, test=color_test)
    write_data_yaml(out / "test_gray.yaml", out, train=gray_test, val=gray_test, test=gray_test)
    write_data_yaml(out / "test_ir.yaml", out, train="test_ir.txt", val="test_ir.txt", test="test_ir.txt")

    ir_share = len(splits["train"]) * args.ir_repeat / len(train)
    print(f"\ntrain.txt : {len(train):>6} dong (hong ngoai that {len(splits['train'])} x {args.ir_repeat}"
          f" = {ir_share:.1%})")
    print(f"valid.txt : {len(valid):>6} dong")
    print(f"test_ir   : {len(splits['test']):>6} anh")
    print(f"-> {out}")
    # Ten run theo thu muc --out (night_v1 -> yolov8n_night_v1) de lan dung du lieu moi khong de ten cu
    print("\nTrain tiep:")
    print(r"  .\.venv\Scripts\python.exe scripts/train_yolo.py"
          " --model runs/detect/yolov8n_640_ep50_aug-default-2/weights/best.pt"
          f" --data {args.out}/data.yaml --epochs 30 --patience 10 --aug default"
          f" --name yolov8n_{Path(args.out).name} --workers 2")


if __name__ == "__main__":
    main()
