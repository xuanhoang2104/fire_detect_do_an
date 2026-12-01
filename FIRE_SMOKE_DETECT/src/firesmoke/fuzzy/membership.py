"""Ham thanh vien va bien ngon ngu - dung tu file cau hinh logic mo.

BUOC: Tier 2 - S4 (thiet ke: docs/21_thiet_ke_tier2.md muc 6)

KHAI NIEM:
    Logic thong thuong: kich thuoc 2% thi "nho" hoac "khong nho".
    Logic mo: 2% co the thuoc "nho" voi do thuoc 0,33 VA "vua" voi do thuoc 0,2 cung luc (0..1).
    Ham thanh vien mo ta do thuoc thay doi the nao theo gia tri.

HAI DANG HAM:
    trapmf (hinh thang) [a, b, c, d]: 0 tai a, len 1 tu b den c, ve 0 tai d   (tap o 2 dau: nho / lon)
    trimf  (tam giac)   [a, b, c]   : 0 tai a, 1 tai b, ve 0 tai c            (tap o giua: vua)
    a == b (hoac c == d) = canh thang dung: vd [0, 0, 1, 2] -> do thuoc 1 ngay tai 0.

Tu viet bang numpy (khong can scikit-fuzzy).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def trapmf(x: np.ndarray, a: float, b: float, c: float, d: float) -> np.ndarray:
    x = np.asarray(x, float)
    y = np.zeros_like(x)
    y[(x >= b) & (x <= c)] = 1.0
    if b > a:
        m = (x > a) & (x < b)
        y[m] = (x[m] - a) / (b - a)
    if d > c:
        m = (x > c) & (x < d)
        y[m] = (d - x[m]) / (d - c)
    return y


@dataclass
class MembershipFunction:
    """Mot tap mo, vi du "kich thuoc nho"."""

    name: str
    kind: str            # "trimf" | "trapmf"
    params: list[float]

    def evaluate(self, x: np.ndarray) -> np.ndarray:
        p = [float(v) for v in self.params]
        if self.kind == "trapmf" and len(p) == 4:
            a, b, c, d = p
        elif self.kind == "trimf" and len(p) == 3:
            a, b, d = p
            c = b
        else:
            raise ValueError(f"Tap '{self.name}': ham '{self.kind}' voi {len(p)} tham so khong hop le "
                             "(trapmf can 4, trimf can 3)")
        if not a <= b <= c <= d:
            raise ValueError(f"Tap '{self.name}': tham so phai tang dan, nhan {p}")
        return trapmf(x, a, b, c, d)


@dataclass
class LinguisticVariable:
    """Mot bien ngon ngu: vd "kich_thuoc" gom cac tap nho / vua / lon."""

    name: str
    range: tuple[float, float]
    terms: dict[str, MembershipFunction]
    num_points: int = 1001

    def universe(self) -> np.ndarray:
        return np.linspace(self.range[0], self.range[1], self.num_points)

    def fuzzify(self, crisp_value: float) -> dict[str, float]:
        """MO HOA: 1 con so -> do thuoc voi tung tap. Gia tri ngoai mien bi cat ve bien (khong bao loi)."""
        x = np.array([np.clip(float(crisp_value), *self.range)])
        return {name: float(mf.evaluate(x)[0]) for name, mf in self.terms.items()}


def build_variable(name: str, cfg: dict) -> LinguisticVariable:
    """{"range": [0, 20], "terms": {"low": {"type": "trapmf", "params": [0, 0, 1, 3]}, ...}} -> bien."""
    lo, hi = cfg["range"]
    terms = {t: MembershipFunction(t, spec["type"], list(spec["params"])) for t, spec in cfg["terms"].items()}
    var = LinguisticVariable(name, (float(lo), float(hi)), terms)
    for mf in terms.values():                     # bao loi cau hinh ngay khi nap, khong doi luc chay
        mf.evaluate(np.array([lo]))
    return var
