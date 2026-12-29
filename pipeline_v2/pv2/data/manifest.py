"""Manifest khung hinh trich tu video / anh khong nhan.

Moi dong 1 khung. `video_label` la **nhan yeu muc video** — thu duy nhat biet chac ve du lieu
khong co bbox, va la "tin hieu giam sat" de dung du lieu nay:

| video_label      | Y nghia                                        | Dung cho YOLO           |
|------------------|------------------------------------------------|-------------------------|
| pos              | Co lua/khoi that o mot thoi diem nao do        | Nhan gia (auto-label)   |
| neg_clean        | Khong co khoi/lua vat ly (LED, nang rem...)    | Anh nen (xoa moi box)   |
| neg_smoke_like   | Co khoi/hoi vat ly nhung khong nguy hiem       | **Loai** (docs/02 §4b)  |
| unknown          | Anh crawl, video cong khai chua phan loai      | Nhan gia nguong cao     |

`neg_smoke_like` bi loai khoi tap train YOLO vi cac bo cong khai gan nhan khoi nhang/hoi nuoc
la `smoke`; dua chung vao lam anh nen se tao mau thuan nhan (da phan tich o docs/02 §4b).
"""
from __future__ import annotations

import csv
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Iterable

VIDEO_LABELS = ("pos", "neg_clean", "neg_smoke_like", "unknown")


@dataclass
class FrameRecord:
    frame_path: str
    source: str          # vd "self_recorded", "mivia", "crawl"
    video_id: str        # anh don le: video_id = ten anh (moi anh 1 nhom)
    video_label: str
    category: str        # vd "incense_altar", "real_fire_night"
    t_sec: float
    is_ir: int
    phash: str           # hex 16 ky tu
    split: str = ""      # train / valid / test / eval_holdout


def write_manifest(path: str | Path, records: Iterable[FrameRecord]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    names = [f.name for f in fields(FrameRecord)]
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=names)
        w.writeheader()
        for r in records:
            w.writerow(asdict(r))


def read_manifest(path: str | Path) -> list[FrameRecord]:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out = []
    for r in rows:
        out.append(FrameRecord(
            frame_path=r["frame_path"], source=r["source"], video_id=r["video_id"],
            video_label=r["video_label"], category=r["category"], t_sec=float(r["t_sec"]),
            is_ir=int(r["is_ir"]), phash=r["phash"], split=r.get("split", ""),
        ))
    return out


def yolo_policy(video_label: str) -> str:
    """Chinh sach dung khung trong tap train YOLO: 'pseudo' | 'background' | 'exclude'."""
    if video_label not in VIDEO_LABELS:
        raise ValueError(f"video_label khong hop le: {video_label}")
    return {"pos": "pseudo", "unknown": "pseudo", "neg_clean": "background",
            "neg_smoke_like": "exclude"}[video_label]
