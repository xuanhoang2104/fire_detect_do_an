"""E2 — Suy dien mo Mamdani (cai bang numpy, khong can scikit-fuzzy).

Ham thanh vien va luat doc tu `configs/pipeline_v2.yaml: tier2.fuzzy` de nhom tu thiet ke
(dung tinh than docs/00 Buoc 8). Moi ket qua tra kem cac luat da kich hoat -> giai thich duoc.

Mamdani: AND = min, gop luat = max, giai mo = trong tam (centroid) tren mien dau ra 0–100.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np


def membership(x: float | np.ndarray, params: list[float]) -> float | np.ndarray:
    """3 diem -> tam giac; 4 diem -> hinh thang. Cho phep canh dung (a == b hoac c == d)."""
    x = np.asarray(x, dtype=np.float64)
    if len(params) == 3:
        a, b, c = params
        params = [a, b, b, c]
    a, b, c, d = params
    # Canh dung (a == b) -> buoc nhay; chia cho 1 o nhanh khong dung de tranh chia 0
    left = np.where(b > a, (x - a) / (b - a if b > a else 1.0), (x >= a).astype(float))
    right = np.where(d > c, (d - x) / (d - c if d > c else 1.0), (x <= d).astype(float))
    y = np.clip(np.minimum(np.minimum(left, 1.0), right), 0.0, 1.0)
    return float(y) if y.ndim == 0 else y


@dataclass
class FuzzyResult:
    risk: float
    level: str
    fired: list[tuple[str, float]]  # (mo ta luat, do kich hoat)


class MamdaniSystem:
    def __init__(self, cfg: dict[str, Any]):
        self.inputs: dict[str, dict[str, list[float]]] = cfg["inputs"]
        self.output: dict[str, list[float]] = cfg["output"]
        self.rules: list[dict[str, Any]] = cfg["rules"]
        self.levels: dict[str, float] = cfg.get("levels", {"suspicious": 35.0, "danger": 65.0})
        self.universe = np.linspace(0, 100, 501)
        for r in self.rules:
            for var, term in r["if"].items():
                if var not in self.inputs or term not in self.inputs[var]:
                    raise ValueError(f"Luat tham chieu bien/tap mo khong ton tai: {var}={term}")
            if r["then"] not in self.output:
                raise ValueError(f"Tap dau ra khong ton tai: {r['then']}")

    def infer(self, x: dict[str, float]) -> FuzzyResult:
        agg = np.zeros_like(self.universe)
        fired = []
        for r in self.rules:
            strength = min(membership(np.clip(x[var], *self._range(var)), self.inputs[var][term])
                           for var, term in r["if"].items())
            if strength <= 0:
                continue
            fired.append((" & ".join(f"{v}={t}" for v, t in r["if"].items()) + f" -> {r['then']}", float(strength)))
            agg = np.maximum(agg, np.minimum(strength, membership(self.universe, self.output[r["then"]])))
        risk = float((agg * self.universe).sum() / agg.sum()) if agg.sum() > 0 else 0.0
        level = "danger" if risk >= self.levels["danger"] else "suspicious" if risk >= self.levels["suspicious"] else "safe"
        return FuzzyResult(risk, level, sorted(fired, key=lambda f: -f[1]))

    def _range(self, var: str) -> tuple[float, float]:
        pts = [p for term in self.inputs[var].values() for p in term]
        return min(pts), max(pts)
