"""Loai khung khong nhan trung (gan) anh valid/test cua cac bo co bbox.

Video nguon Home-fire (dataPath.md) chinh la noi tac gia cat ra anh train/val/test cua Home-fire.
Neu dua khung cua cac video do vao train (qua nhan gia), mo hinh se "da thay" anh test -> diem test
ao. Bo loc nay so pHash cua moi khung khong nhan voi pHash moi anh valid/test, bo khung cach
<= max_dist bit. Ap dung cho moi nguon khong nhan (video cong khai cung co the trung anh D-Fire).
"""
from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path
from typing import Sequence

from .manifest import FrameRecord
from .phash import hamming, phash_file


def load_or_hash(images: Sequence[Path], cache_csv: Path) -> list[int]:
    cache: dict[str, int] = {}
    if cache_csv.exists():
        with open(cache_csv, encoding="utf-8") as f:
            cache = {r["path"]: int(r["phash"], 16) for r in csv.DictReader(f)}
    out, new = [], 0
    for p in images:
        key = str(p)
        if key not in cache:
            h = phash_file(p)
            if h is None:
                continue
            cache[key] = h
            new += 1
        out.append(cache[key])
    if new:
        cache_csv.parent.mkdir(parents=True, exist_ok=True)
        with open(cache_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["path", "phash"])
            w.writerows((k, f"{v:016x}") for k, v in cache.items())
    return out


def near_dup_mask(hashes: Sequence[int], ref_hashes: Sequence[int], max_dist: int = 6) -> list[bool]:
    """True neu hash cach <= max_dist bit voi IT NHAT 1 hash tham chieu (so khop truc tiep, khong bac cau).

    Bam theo 8 dai 8 bit (nhu `group_near_duplicates`): tim du moi cap lech <= 7 bit.
    """
    bands = 8
    width = 64 // bands
    mask = (1 << width) - 1
    index: list[dict[int, list[int]]] = [{} for _ in range(bands)]
    for h in ref_hashes:
        for b in range(bands):
            index[b].setdefault((h >> (b * width)) & mask, []).append(h)
    return [any(hamming(h, ref) <= max_dist
                for b in range(bands) for ref in index[b].get((h >> (b * width)) & mask, ()))
            for h in hashes]


def filter_leaks(records: list[FrameRecord], ref_hashes: Sequence[int], max_dist: int = 6
                 ) -> tuple[list[FrameRecord], Counter]:
    """Tra ve (khung giu lai, so khung bi loai theo nguon).

    Chi loai khung khop TRUC TIEP voi 1 anh tham chieu (khong bac cau qua khung khac nhu
    `group_near_duplicates`, neu khong ca video se bi loai chi vi 1 khung trung).
    """
    hits = near_dup_mask([int(r.phash, 16) for r in records], ref_hashes, max_dist)
    kept, dropped = [], Counter()
    for r, hit in zip(records, hits):
        if hit:
            dropped[r.source] += 1
        else:
            kept.append(r)
    return kept, dropped
