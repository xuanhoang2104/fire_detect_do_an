"""Doc cac bo co bbox tai cho (khong copy anh) va chuan hoa ma lop.

Moi bo khai bao trong `configs/pipeline_real.yaml: labeled_sources`, ho tro 2 kieu bo cuc:

- `layout: dirs`   -> <root>/<thu muc split>/images/*.jpg va <root>/<thu muc split>/labels/*.txt
- `layout: prefix` -> mot thu muc images/ phang, split nhan biet bang tien to ten file
                      (Home-fire: train_*.jpg, val_*.jpg, test_*.jpg)

Ultralytics tu suy duong dan nhan bang cach doi `/images/` -> `/labels/`, nen ca 2 bo cuc deu
dung truc tiep duoc tu file danh sach, khong ton them quota Drive.
"""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from .ingest_videos import IMAGE_EXTS

MARKER = ".classmap_applied"


def label_path(img: Path) -> Path:
    parts = list(img.parts)
    idx = len(parts) - 1 - parts[::-1].index("images")
    parts[idx] = "labels"
    return Path(*parts).with_suffix(".txt")


def _images(d: Path) -> list[Path]:
    return sorted(p for p in d.iterdir() if p.suffix.lower() in IMAGE_EXTS) if d.exists() else []


def collect(src: dict[str, Any], base: Path) -> dict[str, list[Path]]:
    """Tra ve {train|valid|test: [anh]} cho 1 bo."""
    root = (base / src["root"]) if not Path(src["root"]).is_absolute() else Path(src["root"])
    out: dict[str, list[Path]] = {}
    if src.get("layout", "dirs") == "prefix":
        imgs = _images(root / "images")
        for split, prefix in src["splits"].items():
            out[split] = [p for p in imgs if p.name.startswith(prefix)]
    else:
        for split, sub in src["splits"].items():
            out[split] = _images(root / sub / "images")
    return out


def apply_class_map(label_dirs: list[Path], mapping: dict[int, int]) -> int:
    """Doi ma lop TAI CHO, an toan khi chay lai.

    - Ban sao nhan goc luu o `labels_orig/` canh `labels/`.
    - File danh dau `.classmap_applied` chong viec doi 2 lan (doi 2 lan voi D-Fire = dao nguoc lai!).
    Tra ve so file da sua.
    """
    if all(int(k) == int(v) for k, v in mapping.items()):
        return 0
    m = {int(k): int(v) for k, v in mapping.items()}
    changed = 0
    for d in label_dirs:
        if (d / MARKER).exists() or not d.exists():
            continue
        backup = d.parent / "labels_orig"
        if not backup.exists():
            shutil.copytree(d, backup)
        for f in d.glob("*.txt"):
            lines = []
            for line in f.read_text(encoding="utf-8").splitlines():
                parts = line.split()
                if len(parts) >= 5:
                    parts[0] = str(m.get(int(float(parts[0])), int(float(parts[0]))))
                    lines.append(" ".join(parts))
            f.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
            changed += 1
        (d / MARKER).write_text(str(m), encoding="utf-8")
    return changed


def label_stats(images: list[Path]) -> dict[str, int]:
    """So anh, so anh thieu file nhan, so anh nen, so box theo ma lop."""
    s = {"images": len(images), "missing_label": 0, "background": 0}
    for img in images:
        lp = label_path(img)
        if not lp.exists():
            s["missing_label"] += 1
            continue
        rows = [l.split() for l in lp.read_text(encoding="utf-8").splitlines() if l.strip()]
        if not rows:
            s["background"] += 1
        for r in rows:
            key = f"box_cls{int(float(r[0]))}"
            s[key] = s.get(key, 0) + 1
    return s
