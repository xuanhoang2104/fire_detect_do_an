"""BUOC 1 - Ve bounding box len anh de kiem tra nhan bang mat.

BA CHE DO:

    # 1. Xem mau (mac dinh) - tach rieng anh chi co lop 0 / chi lop 1 / ca hai
    python scripts/inspect_dataset.py --dataset indoor_fire_smoke

    # 2. Ve TOAN BO anh trong dataset (giu nguyen cau truc split)
    python scripts/inspect_dataset.py --dataset indoor_fire_smoke --all

    # 3. Ghep luoi anh mau -> 1 file duy nhat, dan thang vao bao cao
    python scripts/inspect_dataset.py --dataset indoor_fire_smoke --grid 12

MUC DICH CHINH: xac dinh lop `0` va lop `1` la fire hay smoke.
File data.yaml cua nhieu dataset chi ghi names: ['0','1'] - khong noi lop nao la gi.
Map nguoc thi model hoc sai nhan va moi ket qua ve sau deu vo nghia.

DINH DANG NHAN YOLO (toa do da chuan hoa 0-1, goc la TAM hop):
    <class_id> <x_tam> <y_tam> <chieu_rong> <chieu_cao>
Doi sang pixel de ve:
    x1 = (x_tam - rong/2) * anh_rong
    y1 = (y_tam - cao/2)  * anh_cao
"""

from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from firesmoke.config import load_config  # noqa: E402

# Mau ve theo TEN LOP chu khong theo ma so (BGR).
# Vi sao: moi dataset danh so mot kieu - Zenodo/Home-fire dung 0=fire, con D-Fire dung 0=smoke.
# Neu to mau theo ma so thi cung mot mau lai mang y nghia khac nhau giua cac bo,
# rat de nham khi doi chieu anh. To theo ten lop thi lua luon do, khoi luon xanh.
COLORS_BY_NAME = {"fire": (27, 27, 224), "smoke": (214, 166, 0)}
FALLBACK_COLOR = (0, 200, 0)


def find_pairs(dataset_root: Path, layout: str, split: str | None) -> list[tuple[Path, Path, str]]:
    """Tim cac cap (anh, nhan, ten_split). Xu ly 2 kieu to chuc thu muc khac nhau.

    split_folders          : <root>/<split>/images + <root>/<split>/labels   (Zenodo)
    flat_split_in_filename : <root>/images + <root>/labels, split nam trong ten file (Home-fire)
    """
    pairs: list[tuple[Path, Path, str]] = []

    if layout == "flat_split_in_filename":
        images_dir, labels_dir = dataset_root / "images", dataset_root / "labels"
        for img in sorted(images_dir.glob("*")):
            s = img.name.split("_")[0]
            if split and s != split:
                continue
            lbl = labels_dir / f"{img.stem}.txt"
            if lbl.exists():
                pairs.append((img, lbl, s))
    else:
        splits = [split] if split else ["train", "valid", "val", "test"]
        for s in splits:
            images_dir, labels_dir = dataset_root / s / "images", dataset_root / s / "labels"
            if not images_dir.exists():
                continue
            for img in sorted(images_dir.glob("*")):
                lbl = labels_dir / f"{img.stem}.txt"
                if lbl.exists():
                    pairs.append((img, lbl, s))

    return pairs


def read_label(label_path: Path) -> list[tuple[int, float, float, float, float]]:
    """Doc file nhan YOLO -> [(class_id, x_tam, y_tam, rong, cao), ...]"""
    boxes = []
    for line in label_path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) < 5:
            continue
        boxes.append((int(parts[0]), *(float(v) for v in parts[1:5])))
    return boxes


def draw_boxes(image_path: Path, boxes, class_names: dict[int, str]):
    """Ve bbox + ten lop len anh, tra ve anh da ve (None neu khong doc duoc anh)."""
    img = cv2.imread(str(image_path))
    if img is None:
        return None
    h, w = img.shape[:2]

    # Do day net ve theo kich thuoc anh, neu khong anh lon se thay net rat manh
    thickness = max(2, int(round(min(h, w) / 300)))
    font_scale = max(0.5, min(h, w) / 900)

    for cls_id, xc, yc, bw, bh in boxes:
        # Doi tu (tam, kich thuoc) chuan hoa -> (goc trai tren, goc phai duoi) tinh bang pixel
        x1 = int((xc - bw / 2) * w)
        y1 = int((yc - bh / 2) * h)
        x2 = int((xc + bw / 2) * w)
        y2 = int((yc + bh / 2) * h)

        cls_name = class_names.get(cls_id, "?")
        color = COLORS_BY_NAME.get(cls_name, FALLBACK_COLOR)
        cv2.rectangle(img, (x1, y1), (x2, y2), color, thickness)

        label = f"{cls_id}: {cls_name}"
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, thickness)
        cv2.rectangle(img, (x1, max(0, y1 - th - 8)), (x1 + tw + 6, y1), color, -1)
        cv2.putText(img, label, (x1 + 3, max(th, y1 - 5)),
                    cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 255, 255), thickness)

    return img


def render_all(pairs, class_names, out_dir: Path) -> dict[str, int]:
    """Ve box len TOAN BO anh, luu theo cau truc <out_dir>/<split>/<ten anh>.

    Tra ve so anh da ve theo tung split.
    """
    counts: dict[str, int] = {}
    total = len(pairs)

    for i, (img_path, lbl_path, split) in enumerate(pairs, 1):
        drawn = draw_boxes(img_path, read_label(lbl_path), class_names)
        if drawn is None:
            continue
        split_dir = out_dir / split
        split_dir.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(split_dir / f"{img_path.stem}.jpg"), drawn,
                    [cv2.IMWRITE_JPEG_QUALITY, 90])
        counts[split] = counts.get(split, 0) + 1

        if i % 500 == 0 or i == total:
            print(f"   ... {i}/{total} anh", flush=True)

    return counts


def make_grid(pairs, class_names, out_path: Path, n: int, cell: int = 320, cols: int = 4,
              seed: int = 42) -> Path:
    """Ghep n anh (da ve box) thanh 1 luoi duy nhat - tien dan vao bao cao.

    Moi o duoc thu nho ve `cell` pixel va dem cho vua khung, giu nguyen ti le anh goc.
    """
    rng = random.Random(seed)
    chosen = rng.sample(pairs, min(n, len(pairs)))

    cells = []
    for img_path, lbl_path, _ in chosen:
        drawn = draw_boxes(img_path, read_label(lbl_path), class_names)
        if drawn is None:
            continue
        h, w = drawn.shape[:2]
        scale = cell / max(h, w)
        resized = cv2.resize(drawn, (int(w * scale), int(h * scale)))

        # Dem vien den cho moi o thanh hinh vuong cell x cell
        canvas = np.zeros((cell, cell, 3), dtype=np.uint8)
        rh, rw = resized.shape[:2]
        y0, x0 = (cell - rh) // 2, (cell - rw) // 2
        canvas[y0:y0 + rh, x0:x0 + rw] = resized
        cells.append(canvas)

    if not cells:
        raise SystemExit("Khong ghep duoc luoi: khong doc duoc anh nao")

    rows = []
    for i in range(0, len(cells), cols):
        row = cells[i:i + cols]
        while len(row) < cols:  # hang cuoi thieu o -> chen o den cho du
            row.append(np.zeros((cell, cell, 3), dtype=np.uint8))
        rows.append(np.hstack(row))

    grid = np.vstack(rows)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_path), grid, [cv2.IMWRITE_JPEG_QUALITY, 95])
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Ve bbox len anh de kiem tra nhan bang mat")
    parser.add_argument("--dataset", default="indoor_fire_smoke",
                        help="Ten nguon trong configs/datasets.yaml")
    parser.add_argument("--split", default=None, help="train / valid / test (mac dinh: tat ca)")
    parser.add_argument("--n", type=int, default=8, help="So anh moi nhom o che do xem mau")
    parser.add_argument("--all", action="store_true",
                        help="Ve TOAN BO anh trong dataset (luu theo cau truc split)")
    parser.add_argument("--grid", type=int, default=0,
                        help="Ghep N anh thanh 1 luoi de dan vao bao cao (vd --grid 12)")
    parser.add_argument("--out", default=None, help="Thu muc luu (mac dinh: logs/inspect/<dataset>)")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    cfg = load_config("datasets")
    src = cfg["sources"].get(args.dataset)
    if src is None:
        raise SystemExit(f"Khong co dataset '{args.dataset}' trong configs/datasets.yaml")

    root = Path(src["local_path"])
    if not root.is_absolute():
        root = Path(__file__).resolve().parents[1] / root
    if not root.exists():
        raise SystemExit(f"Khong tim thay du lieu: {root}\nXem data/raw/README_TAI_DATA.md")

    class_names = {int(k): v for k, v in (src.get("class_map") or {}).items()}
    layout = src.get("layout", "split_folders")

    pairs = find_pairs(root, layout, args.split)
    if not pairs:
        raise SystemExit(f"Khong tim thay cap anh-nhan nao trong {root}")

    out_dir = Path(args.out) if args.out else (
        Path(__file__).resolve().parents[1] / "logs" / "inspect" / args.dataset
    )

    print(f"Dataset   : {args.dataset}  ({len(pairs)} cap anh-nhan)")
    print(f"class_map : {class_names}\n")

    # --- Che do 1: ve toan bo ---
    if args.all:
        print("Ve box len TOAN BO anh ...")
        counts = render_all(pairs, class_names, out_dir / "all")
        print(f"\n[ok] Da ve xong: {dict(counts)}")
        print(f"     Luu tai: {out_dir / 'all'}")

    # --- Che do 2: ghep luoi cho bao cao ---
    if args.grid:
        grid_path = make_grid(pairs, class_names, out_dir / f"grid_{args.dataset}.jpg",
                              n=args.grid, seed=args.seed)
        print(f"[ok] Luoi {args.grid} anh -> {grid_path}")

    # --- Che do 3 (mac dinh): xem mau theo nhom lop ---
    if not args.all and not args.grid:
        only_0, only_1, mixed = [], [], []
        for img_path, lbl_path, split in pairs:
            ids = {b[0] for b in read_label(lbl_path)}
            if ids == {0}:
                only_0.append((img_path, lbl_path, split))
            elif ids == {1}:
                only_1.append((img_path, lbl_path, split))
            elif len(ids) > 1:
                mixed.append((img_path, lbl_path, split))

        print(f"Chi lop 0  : {len(only_0)}")
        print(f"Chi lop 1  : {len(only_1)}")
        print(f"Ca hai lop : {len(mixed)}\n")

        rng = random.Random(args.seed)
        for name, group in [("chi_lop_0", only_0), ("chi_lop_1", only_1), ("ca_hai_lop", mixed)]:
            if not group:
                continue
            group_dir = out_dir / name
            group_dir.mkdir(parents=True, exist_ok=True)
            for img_path, lbl_path, _ in rng.sample(group, min(args.n, len(group))):
                drawn = draw_boxes(img_path, read_label(lbl_path), class_names)
                if drawn is not None:
                    cv2.imwrite(str(group_dir / img_path.name), drawn)
            print(f"[ok] {name}: {min(args.n, len(group))} anh -> {group_dir}")

        print("\nMo thu muc tren va NHIN BANG MAT: box lop 0 trum LUA hay KHOI?")
        print("Neu nguoc voi class_map -> sua configs/datasets.yaml TRUOC khi train.")


if __name__ == "__main__":
    main()
