"""Perceptual hash (pHash, DCT 32x32 -> 8x8) va tim anh gan trung.

Tu cai bang OpenCV de khong phu thuoc thu vien `imagehash`. Dung cho 2 viec:
1. Khu khung gan trung khi trich video (khung 1 giay sau thuong giong het khung truoc).
2. Gom cum anh gan trung de chia train/valid **khong ro ri** — dung han che ma docs/07 muc 6b
   da neu: `check_split_leakage()` cu chi bat duoc trung ten file.
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Sequence

import cv2
import numpy as np


def phash(img: np.ndarray) -> int:
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    small = cv2.resize(gray, (32, 32), interpolation=cv2.INTER_AREA).astype(np.float32)
    low = cv2.dct(small)[:8, :8].flatten()
    med = np.median(low[1:])  # bo he so DC khi lay trung vi
    bits = low > med
    return int("".join("1" if b else "0" for b in bits), 2)


def phash_file(path: str | Path) -> int | None:
    img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    return None if img is None else phash(img)


def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


class _UnionFind:
    def __init__(self, n: int):
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def group_near_duplicates(hashes: Sequence[int], max_dist: int = 6, bands: int = 8) -> list[int]:
    """Tra ve ma nhom cho tung hash; 2 anh cach nhau <= max_dist bit vao cung nhom (bac cau).

    So sanh tung cap voi 17k anh D-Fire la ~145 trieu phep — qua cham bang Python. Dung bam
    theo dai (multi-index hashing): chia 64 bit thanh `bands` dai; theo nguyen ly chuong bo
    cau, 2 hash lech <= bands-1 bit chac chan trung khop it nhat 1 dai, nen chi can so sanh
    cac cap cung dai. Voi bands=8 dam bao tim du moi cap lech <= 7 bit.
    """
    if max_dist >= bands:
        raise ValueError("max_dist phai < bands de dam bao khong bo sot cap gan trung")
    n = len(hashes)
    uf = _UnionFind(n)
    width = 64 // bands
    mask = (1 << width) - 1
    for band in range(bands):
        buckets: dict[int, list[int]] = defaultdict(list)
        for i, h in enumerate(hashes):
            buckets[(h >> (band * width)) & mask].append(i)
        for members in buckets.values():
            if len(members) < 2:
                continue
            for a_idx in range(len(members)):
                for b_idx in range(a_idx + 1, len(members)):
                    a, b = members[a_idx], members[b_idx]
                    if uf.find(a) != uf.find(b) and hamming(hashes[a], hashes[b]) <= max_dist:
                        uf.union(a, b)
    return [uf.find(i) for i in range(n)]
