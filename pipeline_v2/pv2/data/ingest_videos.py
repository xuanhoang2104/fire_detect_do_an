"""Giai doan A — nap video / anh khong nhan vao pipeline.

Video -> khung hinh (lay mau deu `sample_fps` + them khung khi doi canh) -> khu khung gan trung
bang pHash -> gan co IR tung khung -> FrameRecord. Khong can bbox o bat ky dau.
"""
from __future__ import annotations

import fnmatch
import random
from collections import defaultdict
from pathlib import Path
from typing import Iterable, Sequence

import cv2
import numpy as np

from .ir_utils import is_ir_frame
from .manifest import VIDEO_LABELS, FrameRecord
from .phash import hamming, phash

VIDEO_EXTS = {".mp4", ".avi", ".mov", ".mkv", ".m4v"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def _scene_signature(frame: np.ndarray) -> np.ndarray:
    return cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (64, 36),
                      interpolation=cv2.INTER_AREA).astype(np.float32)


def ingest_video(video_path: str | Path, out_dir: str | Path, *, source: str, video_label: str,
                 category: str, sample_fps: float = 1.0, scene_change: float = 18.0,
                 dedup_dist: int = 4, max_ir_colorfulness: float = 4.0,
                 jpeg_quality: int = 92, min_gap_sec: float = 0.5) -> list[FrameRecord]:
    """Trich khung tu 1 video.

    - Lay 1 khung moi `1/sample_fps` giay.
    - Them khung ngoai lich neu trung binh |chenh lech xam| so voi khung da lay gan nhat
      vuot `scene_change` (bat duoc luc lua bung len giua 2 moc lay mau).
    - Bo khung neu pHash cach khung da giu gan nhat <= `dedup_dist` bit (dat 0 de giu het,
      vd khi can khung lien tuc cho SAM 2 lan truyen).
    - Khung doi canh cach khung da lay it nhat `min_gap_sec` giay: video camera cam tay/YouTube
      doi canh lien tuc, khong co gioi han nay se lay gan nhu moi khung (do tren video nguon Home-fire).
    """
    if video_label not in VIDEO_LABELS:
        raise ValueError(f"video_label khong hop le: {video_label}")
    video_path = Path(video_path)
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise IOError(f"Khong mo duoc video: {video_path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 15.0
    step = max(1, int(round(fps / sample_fps)))
    video_id = f"{source}__{video_path.stem}"
    frame_dir = Path(out_dir) / video_id
    frame_dir.mkdir(parents=True, exist_ok=True)

    records: list[FrameRecord] = []
    last_sig: np.ndarray | None = None
    last_hash: int | None = None
    last_taken = -1e9
    idx = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        sig = _scene_signature(frame)
        scheduled = idx % step == 0
        changed = (last_sig is not None and idx / fps - last_taken >= min_gap_sec
                   and float(np.abs(sig - last_sig).mean()) > scene_change)
        if scheduled or changed:
            h = phash(frame)
            if dedup_dist > 0 and last_hash is not None and hamming(h, last_hash) <= dedup_dist:
                idx += 1
                continue
            t = idx / fps
            name = f"{video_id}__t{t:08.2f}.jpg"
            out_path = frame_dir / name
            cv2.imwrite(str(out_path), frame, [cv2.IMWRITE_JPEG_QUALITY, jpeg_quality])
            records.append(FrameRecord(
                frame_path=str(out_path), source=source, video_id=video_id,
                video_label=video_label, category=category, t_sec=round(t, 3),
                is_ir=int(is_ir_frame(frame, max_ir_colorfulness)), phash=f"{h:016x}",
            ))
            last_sig, last_hash, last_taken = sig, h, t
        idx += 1
    cap.release()
    return records


def ingest_images(image_dir: str | Path, *, source: str, video_label: str = "unknown",
                  category: str = "crawl", max_ir_colorfulness: float = 4.0,
                  label_fn=None) -> list[FrameRecord]:
    """Anh don le (crawl web): moi anh la 1 'video' rieng; khong copy, giu duong dan goc.

    `label_fn(path) -> (video_label, category) | None` ghi de nhan theo tung anh (None = bo qua).
    """
    records = []
    root = Path(image_dir)
    for p in sorted(root.rglob("*")):
        if p.suffix.lower() not in IMAGE_EXTS:
            continue
        label, cat = (video_label, category)
        if label_fn is not None:
            res = label_fn(p)
            if res is None:
                continue
            label, cat = res
        img = cv2.imread(str(p))
        if img is None:
            continue
        rel = p.relative_to(root).with_suffix("").as_posix().replace("/", "_")
        records.append(FrameRecord(
            frame_path=str(p), source=source, video_id=f"{source}__{rel}",
            video_label=label, category=cat, t_sec=0.0,
            is_ir=int(is_ir_frame(img, max_ir_colorfulness)), phash=f"{phash(img):016x}",
        ))
    return records


def resolve_label(path: Path, root: Path, src: dict, category_labels: dict[str, str]) -> tuple[str, str] | None:
    """Nhan muc video/anh cho 1 file, theo thu tu uu tien:

    1. `file_labels`  : mau glob tren ten file      (vd {"CarLights*": neg_clean})
    2. `folder_labels`: mau glob tren duong dan tuong doi (vd {"FireClips/*": pos})
    3. `category_labels` toan cuc theo thu muc con cap 1 (video tu quay cua nhom)
    4. `default_label` cua nguon
    Category tra ve: thu muc con cap 1 (giu nguyen ten de bao cao FPR theo loai).
    """
    rel = path.relative_to(root).as_posix()
    # `category_from: parent` -> ten thu muc chua file (bo cong khai long nhieu cap, vd Train/Fire/x.jpg)
    cat = path.parent.name if src.get("category_from") == "parent" else category_of(path, root)
    for pat, label in (src.get("file_labels") or {}).items():
        if fnmatch.fnmatch(path.name, pat):
            return label, src.get("category_prefix", "") + cat
    for pat, label in (src.get("folder_labels") or {}).items():
        if fnmatch.fnmatch(rel, pat):
            return label, src.get("category_prefix", "") + cat
    if cat in category_labels:
        return category_labels[cat], cat
    if src.get("default_label"):
        return src["default_label"], src.get("category_prefix", "") + cat
    return None


def find_media(root: str | Path, exts: set[str]) -> list[Path]:
    return sorted(p for p in Path(root).rglob("*") if p.suffix.lower() in exts)


def category_of(path: Path, root: Path) -> str:
    """Thu muc con cap 1 duoi root, vd data/hard_negatives/incense_altar/x.mp4 -> incense_altar."""
    rel = path.relative_to(root)
    return rel.parts[0] if len(rel.parts) > 1 else root.name


def assign_splits(records: list[FrameRecord], fractions: dict[str, float], seed: int = 42,
                  holdout_patterns: Sequence[str] = ()) -> None:
    """Chia theo video_id (khong bao gio de khung cua 1 video nam o 2 tap).

    Video khop `holdout_patterns` (glob tren video_id) -> `eval_holdout`, khong vao train/valid —
    dung cho bo video danh gia cuoi o Buoc 10, phai la buoi quay khac (docs/13).
    Chia phan tang theo `video_label` de tap nho van co du ca video duong lan am.
    """
    by_label: dict[str, list[str]] = defaultdict(list)
    seen = set()
    holdout = set()
    for r in records:
        if r.video_id in seen:
            continue
        seen.add(r.video_id)
        if any(fnmatch.fnmatch(r.video_id, pat) for pat in holdout_patterns):
            holdout.add(r.video_id)
        else:
            by_label[r.video_label].append(r.video_id)

    rng = random.Random(seed)
    split_of: dict[str, str] = {vid: "eval_holdout" for vid in holdout}
    names = list(fractions)
    for vids in by_label.values():
        vids = sorted(vids)
        rng.shuffle(vids)
        n = len(vids)
        start = 0
        for i, name in enumerate(names):
            count = n - start if i == len(names) - 1 else int(round(fractions[name] * n))
            for vid in vids[start:start + count]:
                split_of[vid] = name
            start += count
    for r in records:
        r.split = split_of[r.video_id]


def check_no_video_leak(records: Iterable[FrameRecord]) -> None:
    splits_per_video: dict[str, set[str]] = defaultdict(set)
    for r in records:
        splits_per_video[r.video_id].add(r.split)
    leaked = [v for v, s in splits_per_video.items() if len(s) > 1]
    if leaked:
        raise AssertionError(f"Ro ri: {len(leaked)} video nam o >1 tap, vd {leaked[:3]}")
