"""BUOC 6 (ban dem) - Yeu cau 1: chuyen 3 bo du lieu mau da gan nhan sang anh xam, giu nguyen nhan.

    python scripts/make_gray_dataset.py
    python scripts/make_gray_dataset.py --splits test          # chi lam tap test
    python scripts/make_gray_dataset.py --overwrite             # lam lai tu dau

Doc   : DATA/processed/final/{train,valid,test}/{images,labels}   (KHONG sua gi o day)
Ghi ra: DATA/processed/final_gray/{cung tap}/{images,labels}      (tien to gray__)

Anh xam cua anh test nam o tap test, cua anh train o tap train - tron lan la ro ri du lieu.
Chay lai duoc: anh da co o dich thi bo qua (tru khi --overwrite).
Spec: docs/superpowers/specs/2026-09-29-night-ir-pipeline-design.md
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from firesmoke.config import PROJECT_ROOT  # noqa: E402
from firesmoke.data.gray import convert_split_to_gray  # noqa: E402
from firesmoke.data.irsim import convert_split_to_irsim  # noqa: E402

# --mode irsim: gia lap anh hong ngoai (lua chay trang, nhieu, toi ria) - spec 2026-10-01-irsim-design
MODES = {
    "gray": (convert_split_to_gray, "DATA/processed/final_gray"),
    "irsim": (convert_split_to_irsim, "DATA/processed/final_irsim"),
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=sorted(MODES), default="gray",
                        help="gray = xam thuong; irsim = gia lap anh hong ngoai")
    parser.add_argument("--src", default="DATA/processed/final")
    parser.add_argument("--dst", default=None, help="Mac dinh theo --mode: final_gray / final_irsim")
    parser.add_argument("--splits", nargs="+", default=["train", "valid", "test"])
    parser.add_argument("--overwrite", action="store_true", help="Ghi lai ca anh da co o dich")
    args = parser.parse_args()

    convert, default_dst = MODES[args.mode]
    src_root, dst_root = PROJECT_ROOT / args.src, PROJECT_ROOT / (args.dst or default_dst)
    total_failed = 0
    for split in args.splits:
        src_split = src_root / split
        if not (src_split / "images").is_dir():
            raise SystemExit(f"Khong thay {src_split / 'images'}")
        print(f"Dang chuyen {split} ...", flush=True)
        start = time.monotonic()

        def show(done: int, total: int, split=split, start=start) -> None:
            elapsed = time.monotonic() - start
            remain = elapsed / done * (total - done) if done else 0
            print(f"  {split:<6} {done:>6}/{total} ({done / total:5.1%})  da chay {elapsed / 60:5.1f} phut"
                  f"  con lai ~{remain / 60:5.1f} phut", flush=True)

        counts = convert(src_split, dst_root / split, overwrite=args.overwrite, progress=show)
        total_failed += counts["failed"]
        print(f"  {split:<6} chuyen {counts['converted']:>6}  bo qua {counts['skipped']:>6}  "
              f"loi {counts['failed']:>3}  nhan {counts['labels']:>6}  "
              f"({time.monotonic() - start:.0f}s)")

    print(f"\nXong -> {dst_root}")
    if total_failed:
        print(f"[CANH BAO] {total_failed} anh khong doc duoc (hong hoac duong dan co ky tu dac biet)"
              " - da bo qua, khong co ban xam.")


if __name__ == "__main__":
    main()
