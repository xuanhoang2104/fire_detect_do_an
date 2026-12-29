"""Self-training offline nhieu vong (thi nghiem C4).

Vong r:
  1. Teacher (vong 0: model lon train tren du lieu co nhan) gan nhan gia cho manifest khong nhan.
  2. Gop nhan that + nhan gia -> danh sach train moi (`regroup_split.build_lists(extra_train=...)`).
  3. Train student voi augmentation manh hon (noise cho student — Xie et al., CVPR 2020).
  4. Student vong r lam teacher vong r+1.

Ba luu y co can cu:
- Noisy Student khuyen student **bang hoac lon hon** teacher. Model trien khai cua nhom la ban
  nho (n); vi vay chay self-training voi student cung co voi teacher (vd m), roi chung cat sang
  ban n o vong cuoi bang chinh nhan gia do. Ghi ro dieu nay khi bao cao.
- Ultralytics khong ho tro trong so loss theo tung box, nen nhan gia duoc loc bang nguong diem
  (`fuse.apply_video_label`) thay vi gan trong so mem nhu Unbiased Teacher.
- Tap valid/test chi gom anh co nhan that (hoac khung da duoc nguoi duyet) — khong bao gio danh
  gia tren nhan gia.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Sequence

from .autolabel.run import autolabel, write_pseudo_dataset
from ..data.manifest import FrameRecord
from ..data.regroup_split import build_lists


def run_rounds(records: Sequence[FrameRecord], labeled_root: str | Path, work_dir: str | Path, *,
               initial_teacher_weights: str, exp_path: str | Path, rounds: int = 2,
               make_teacher: Callable[[str], object], train_fn: Callable[..., Path | None],
               label_cfg: dict | None = None, dry_run: bool = False) -> list[Path | None]:
    work = Path(work_dir)
    weights = initial_teacher_weights
    history: list[Path | None] = []
    for r in range(1, rounds + 1):
        rdir = work / f"round{r}"
        print(f"\n=== Self-training vong {r}: teacher = {weights} ===")
        teacher = make_teacher(weights)
        labels, _ = autolabel(records, [teacher], label_cfg=label_cfg)
        written = write_pseudo_dataset(records, labels, rdir / "pseudo", splits=("train",))
        n_pseudo = len(written.get("train", []))
        n_boxes = sum(len(v) for v in labels.values() if v)
        print(f"[vong {r}] {n_pseudo} khung nhan gia, {n_boxes} box")
        data_yaml = build_lists(labeled_root, rdir / "lists", extra_train=written.get("train", []))
        best = train_fn(exp_path, data_override=str(data_yaml), dry_run=dry_run)
        history.append(best)
        if best is None:  # dry-run: khong co trong so moi, dung lai teacher cu
            continue
        weights = str(best)
    return history
