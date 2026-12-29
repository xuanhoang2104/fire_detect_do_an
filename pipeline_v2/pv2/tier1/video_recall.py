"""Thuoc do Tier 1 tren video (07/10/2026): Tier 1 phai TIM lua (ke ca bi che) — do tung khung, KHONG qua bo bam.

Box detector cua 1 video: {"frames": [{"t": giay, "dets": [[cls, score, x1, y1, x2, y2], ...]}, ...]}
(dinh dang cua pv2/tier2/track_eval.detect_video).
- recall khung   : ti le khung trong doan co lua co >= 1 box lua >= nguong
- bao nham khung : ti le khung tren video am co >= 1 box lua >= nguong
- diem lam viec  : nguong NHO NHAT co bao nham khung <= ngan sach -> recall tai do (recall@ngan_sach)
"""
from __future__ import annotations

from typing import Sequence

THRESHOLDS = (0.03, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5, 0.6)


def _hit(f: dict, th: float, cls: int) -> bool:
    return any(d[0] == cls and d[1] >= th for d in f["dets"])


def frame_hits(frames: Sequence[dict], th: float, spans: Sequence[tuple[float, float]] | None = None,
               cls: int = 0) -> tuple[int, int]:
    sel = [f for f in frames if spans is None or any(a <= f["t"] <= b for a, b in spans)]
    return sum(_hit(f, th, cls) for f in sel), len(sel)


def first_detect(frames: Sequence[dict], th: float, start: float, cls: int = 0) -> float | None:
    """So giay tu mốc lua bat dau den khung dau tien co box >= nguong (None neu khong bao gio)."""
    return next((round(f["t"] - start, 3) for f in frames if f["t"] >= start and _hit(f, th, cls)), None)


def operating_point(neg_rate: dict[float, float], budget: float) -> float | None:
    ok = [th for th, r in neg_rate.items() if r <= budget]
    return min(ok) if ok else None


def summarize(pos: dict[str, tuple[list, list]], neg: dict[str, list], budget: float,
              thresholds: Sequence[float] = THRESHOLDS, cls: int = 0) -> dict:
    """pos: ten -> (frames, spans lua); neg: ten -> frames."""
    rows = {}
    for th in thresholds:
        per = {}
        for name, (frames, spans) in pos.items():
            h, n = frame_hits(frames, th, spans, cls)
            per[name] = {"recall": h / max(1, n), "tre_s": first_detect(frames, th, spans[0][0], cls) if spans else None}
        hn = [frame_hits(fr, th, None, cls) for fr in neg.values()]
        rows[th] = {"recall_TB": sum(v["recall"] for v in per.values()) / max(1, len(per)),
                    "bao_nham": sum(h for h, _ in hn) / max(1, sum(n for _, n in hn)), "video": per}
    op = operating_point({th: r["bao_nham"] for th, r in rows.items()}, budget)
    return {"ngan_sach": budget, "nguong_lam_viec": op, "recall_at_budget": rows[op]["recall_TB"] if op is not None else 0.0,
            "bao_nham_at_budget": rows[op]["bao_nham"] if op is not None else None, "theo_nguong": rows}


def pick(cands: list[dict], map_min: float, tie: float = 0.01) -> dict | None:
    """cands: {"name", "map50", "recall_at_budget", "bao_nham_at_budget", "ms"}. Quy tac chot truoc:
    1) map50 >= map_min; 2) recall@ngan_sach cao nhat; 3) ngang (< tie): bao nham thap hon, roi nhanh hon."""
    ok = [c for c in cands if c.get("map50") is not None and c["map50"] >= map_min]
    if not ok:
        return None
    top = max(c["recall_at_budget"] for c in ok)
    tied = [c for c in ok if top - c["recall_at_budget"] < tie]
    return min(tied, key=lambda c: (c["bao_nham_at_budget"] if c["bao_nham_at_budget"] is not None else 1.0,
                                    c.get("ms") or 0.0))
