"""Danh gia he thong theo VIDEO (muc su kien) - dung cho scripts/evaluate_system.py.

BUOC: Tier 2 - S6 (va Buoc 10). Thiet ke: docs/21_thiet_ke_tier2.md muc 9-10.

Moi video x moi bo quyet dinh -> 1 dong: muc cao nhat, thoi diem bao dau tien, % thoi gian o tung muc.
Tong hop -> bang markdown theo 2 QUY UOC (metrics.py yeu cau bao cao ca hai):
    A. Nghi ngo TINH LA BAO   (bao = muc cao nhat >= Nghi ngo)
    B. CHI Nguy hiem la bao   (bao = muc cao nhat == Nguy hiem)
Video lua that (expected=danger): bao = phat hien dung. Video nhieu (expected=safe): bao = bao nham.
"""

from __future__ import annotations

import numpy as np

from firesmoke.decision.base import Level
from firesmoke.evaluation.metrics import compute_binary_metrics


class LevelTimeline:
    """Gom muc bao theo thoi gian cua 1 video. None (chua du thong tin) = giu muc truoc."""

    def __init__(self):
        self.level = Level.SAFE
        self._t: float | None = None
        self._time = {lv: 0.0 for lv in Level}
        self._first: dict[Level, float] = {}
        self.changes: list[tuple[float, Level, str]] = []

    def update(self, t: float, level: Level | None, reason: str = "") -> None:
        if self._t is not None:
            self._time[self.level] += max(0.0, t - self._t)
        self._t = t
        if level is not None and level != self.level:
            self.level = level
            self.changes.append((t, level, reason))
        for lv in Level:
            if lv > Level.SAFE and self.level >= lv and lv not in self._first:
                self._first[lv] = t

    def finish(self, t_end: float) -> None:
        if self._t is not None and t_end > self._t:
            self._time[self.level] += t_end - self._t
            self._t = t_end

    def first(self, level: Level) -> float | None:
        """Lan dau dat muc >= level."""
        return self._first.get(level)

    @property
    def max_level(self) -> Level:
        return max([lv for _, lv, _ in self.changes] or [Level.SAFE])

    @property
    def total(self) -> float:
        return sum(self._time.values())

    def fraction(self, level: Level) -> float:
        return self._time[level] / self.total if self.total else 0.0


def video_row(meta: dict, decider: str, tl: LevelTimeline) -> dict:
    """1 dong ket qua: meta = {"video", "category", "expected", ...}."""
    def r(x):
        return None if x is None else round(x, 2)

    first_reason = next((why for _, lv, why in tl.changes if lv >= Level.SUSPICIOUS), "")
    return {
        "video": meta["video"], "category": meta["category"], "expected": meta["expected"], "decider": decider,
        "max_level": tl.max_level.label, "first_alert_s": r(tl.first(Level.SUSPICIOUS)),
        "first_danger_s": r(tl.first(Level.DANGER)), "duration_s": round(tl.total, 1),
        "pct_safe": round(100 * tl.fraction(Level.SAFE), 1), "pct_susp": round(100 * tl.fraction(Level.SUSPICIOUS), 1),
        "pct_danger": round(100 * tl.fraction(Level.DANGER), 1),
        "alarm_susp": int(tl.max_level >= Level.SUSPICIOUS), "alarm_danger": int(tl.max_level is Level.DANGER),
        "n_changes": len(tl.changes), "first_reason": first_reason,
    }


def _frac(rows, key) -> str:
    return f"{sum(r[key] for r in rows)}/{len(rows)}"


def _median(values) -> str:
    v = [x for x in values if x is not None]
    return f"{np.median(v):.1f} s" if v else "-"


def summarize(rows: list[dict]) -> str:
    """Bang markdown: (1) lua that, (2) bao nham theo loai nhieu, (3) chi so nhi phan 2 quy uoc."""
    deciders = list(dict.fromkeys(r["decider"] for r in rows))
    by_dec = {d: [r for r in rows if r["decider"] == d] for d in deciders}
    L = []
    pos_n = len({r["video"] for r in rows if r["expected"] == "danger"})
    neg_n = len({r["video"] for r in rows if r["expected"] == "safe"})
    L += [f"## 1. Lửa thật — phát hiện ({pos_n} video)", "",
          "| bộ quyết định | phát hiện (Nghi ngờ tính là báo) | phát hiện (chỉ Nguy hiểm tính là báo) | "
          "báo đầu tiên (trung vị) | Nguy hiểm đầu tiên (trung vị) | % thời gian Nguy hiểm (TB) |",
          "|---|---|---|---|---|---|"]
    for d in deciders:
        pos = [r for r in by_dec[d] if r["expected"] == "danger"]
        if pos:
            L.append(f"| {d} | {_frac(pos, 'alarm_susp')} | {_frac(pos, 'alarm_danger')} | "
                     f"{_median(r['first_alert_s'] for r in pos)} | {_median(r['first_danger_s'] for r in pos)} | "
                     f"{np.mean([r['pct_danger'] for r in pos]):.0f}% |")
    L += ["", "Thời điểm tính từ **đầu video** (chưa có mốc lúc lửa xuất hiện → chưa phải độ trễ thật).", ""]

    cats = list(dict.fromkeys(r["category"] for r in rows if r["expected"] == "safe"))
    head = " | ".join(f"{d} (Nghi ngờ tính là báo) | {d} (chỉ Nguy hiểm)" for d in deciders)
    L += [f"## 2. Báo nhầm theo từng loại nhiễu ({neg_n} video) — số video bị báo / tổng", "",
          f"| loại | số video | {head} |", "|---|---|" + "---|---|" * len(deciders)]
    for c in cats:
        cells = []
        n = 0
        for d in deciders:
            neg = [r for r in by_dec[d] if r["expected"] == "safe" and r["category"] == c]
            n = len(neg)
            cells += [_frac(neg, "alarm_susp"), _frac(neg, "alarm_danger")]
        L.append(f"| {c} | {n} | " + " | ".join(cells) + " |")
    L += ["", "### % thời gian bị báo trên video nhiễu (trung bình)", "",
          "| loại | " + " | ".join(f"{d}: Nghi ngờ / Nguy hiểm" for d in deciders) + " |",
          "|---|" + "---|" * len(deciders)]
    for c in cats:
        cells = []
        for d in deciders:
            neg = [r for r in by_dec[d] if r["expected"] == "safe" and r["category"] == c]
            cells.append(f"{np.mean([r['pct_susp'] for r in neg]):.0f}% / {np.mean([r['pct_danger'] for r in neg]):.0f}%")
        L.append(f"| {c} | " + " | ".join(cells) + " |")

    L += ["", "## 3. Chỉ số nhị phân theo video", "",
          "| bộ quyết định | quy ước | recall | tỉ lệ báo nhầm (FPR) | precision | F1 |", "|---|---|---|---|---|---|"]
    for d in deciders:
        y_true = [1 if r["expected"] == "danger" else 0 for r in by_dec[d]]
        for key, name in (("alarm_susp", "Nghi ngờ tính là báo"), ("alarm_danger", "chỉ Nguy hiểm tính là báo")):
            m = compute_binary_metrics(y_true, [r[key] for r in by_dec[d]])
            L.append(f"| {d} | {name} | {m.recall:.2f} | {m.false_positive_rate:.2f} | {m.precision:.2f} | {m.f1:.2f} |")
    return "\n".join(L)


def category_of(row: dict) -> str:
    """Nhom de bao cao tu 1 dong video_manifest.csv."""
    g, name = row["group"], row["path"].rsplit("/", 1)[-1]
    if row["expected"] == "danger":
        if g == "real_fire":
            return "lua_ngay"
        return "lua_vuon" if "vuon" in name else "lua_dem"
    if g == "altar_night":
        ir = row.get("light") == "hong_ngoai"
        if row.get("candle") == "1":
            return "nen_ban_tho_IR" if ir else "nen_ban_tho_mau"
        if row.get("led") == "1":
            return "led_IR" if ir else "led_mau"
        return "nhang_dem"
    return {"incense_altar": "nhang_ngay", "red_led_light": "led_do_ngay", "sunlight_curtain": "nang_rem",
            "cooking_smoke": "khoi_bep", "water_vapor": "hoi_nuoc", "oil_lamp": "den_dau"}.get(g, g)
