"""BUOC 2 - Chuan bi dataset: chuyen doi ma lop -> gop -> sinh data.yaml.

    python scripts/prepare_data.py
    python scripts/prepare_data.py --sources indoor_fire_smoke dfire home_fire
    python scripts/prepare_data.py --only convert   # chi chay buoc 1, debug rieng
    python scripts/prepare_data.py --only merge      # chi chay buoc 2 (can convert xong truoc)

HAI GIAI DOAN (khong co giai doan "chia lai tu dau" - xem ly do trong src/firesmoke/data/split.py):

    convert : data/raw/<nguon>/...        -> data/interim/<nguon>/<split_goc>/...   (doi ma lop)
    merge   : data/interim/<nguon>/...    -> data/processed/final/<split_chuan>/... (gop + doi ten split)
              + sinh data/processed/final/data.yaml cho Ultralytics

⚠️ Split cuoi cung (train/valid/test) la GIU NGUYEN tu tung nguon goc, khong xao tron lai
tu dau - vi khong co metadata dang tin cay de gom nhom anh theo video (chi tiet day du o
src/firesmoke/data/split.py). Day la mot HAN CHE CAN NEU trong bao cao, khong phai bo sot.

⚠️ SAU KHI CHAY XONG PHAI TU KIEM TRA (dung bo qua):
    1. Tong anh moi split in ra co khop voi tong da dem o Buoc 1 khong?
       (5.000 + 6.500 + 21.527 = 33.027 anh dau vao)
    2. check_split_leakage(...) tra ve rong? (chi phat hien trung TEN FILE, xem han che
       da ghi trong src/firesmoke/data/stats.py)
    3. Mo thu vai file nhan trong data/processed/final/: class id chi con 0 va 1?
    4. Mo data.yaml: duong dan `path` co dung tuyet doi va ton tai that khong?
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from firesmoke.config import PROJECT_ROOT, load_config  # noqa: E402
from firesmoke.data.convert import convert_source  # noqa: E402
from firesmoke.data.merge import merge_sources  # noqa: E402
from firesmoke.data.split import write_data_yaml  # noqa: E402
from firesmoke.data.stats import check_split_leakage  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sources", nargs="+", default=None,
                        help="Ten nguon can dung (mac dinh: tat ca nguon co status khac LOAI_BO)")
    parser.add_argument("--only", choices=["convert", "merge"], default=None,
                        help="Chi chay 1 giai doan (debug rieng), mac dinh chay ca 2")
    parser.add_argument("--interim-dir", default="data/interim")
    parser.add_argument("--final-dir", default="data/processed/final")
    args = parser.parse_args()

    cfg = load_config("datasets")
    unified_classes: list[str] = cfg["classes"]

    if args.sources:
        source_names = args.sources
    else:
        source_names = [
            name for name, src in cfg["sources"].items()
            if src.get("status") != "LOAI_BO"
        ]

    interim_root = PROJECT_ROOT / args.interim_dir
    final_root = PROJECT_ROOT / args.final_dir

    if args.only in (None, "convert"):
        print("=== Buoc 1/2: chuyen doi ma lop ===")
        for name in source_names:
            src_cfg = cfg["sources"][name]
            counts = convert_source(name, src_cfg, unified_classes, interim_root)
            total = sum(counts.values())
            detail = ", ".join(f"{split}={n}" for split, n in sorted(counts.items()))
            print(f"  {name:20} {total:6} anh  ({detail})")

    if args.only in (None, "merge"):
        print("\n=== Buoc 2/2: gop nguon + chuan hoa ten split ===")
        counts = merge_sources(source_names, interim_root, final_root)
        for key, n in sorted(counts.items()):
            print(f"  {key:32} {n:6} anh")

        # ⚠️ KHONG duyet data/hard_negatives/<category> o day. Video nhang/den LED/nang
        # rem/khoi bep/hoi nuoc CHI dung cho danh gia toan pipeline (data/eval/manifest.csv
        # + scripts/evaluate.py), khong dua vao train YOLO - xem canh bao chi tiet trong
        # docstring cua add_background_images() (src/firesmoke/data/merge.py) va
        # docs/02_dataset_protocol.md muc 4b. Ham add_background_images() van con day du
        # chuc nang, chi goi thu cong khi ban co ANH NEN THAT SU (phong trong, khong doi
        # tuong gi) - khac voi video hard_negative.

        total_final = sum(
            len(list((final_root / s / "images").glob("*")))
            for s in ("train", "valid", "test")
            if (final_root / s / "images").exists()
        )
        print(f"\nTong so anh sau khi gop: {total_final}")

        data_yaml_path = write_data_yaml(final_root / "data.yaml", final_root, unified_classes)
        print(f"[ok] Da sinh {data_yaml_path}")

        print("\n=== Kiem tra ro ri du lieu (trung ten file giua cac split) ===")
        split_dirs = {
            s: final_root / s / "images"
            for s in ("train", "valid", "test")
            if (final_root / s / "images").exists()
        }
        leaks = check_split_leakage(split_dirs)
        if leaks:
            print("[CANH BAO] Phat hien trung ten file giua cac split:")
            for pair, files in leaks.items():
                print(f"  {pair}: {len(files)} file, vi du {files[:3]}")
        else:
            print("[ok] Khong trung ten file giua cac split (nhung xem han che trong "
                  "src/firesmoke/data/stats.py - khong bat duoc anh gan giong nhau khac ten)")


if __name__ == "__main__":
    main()
