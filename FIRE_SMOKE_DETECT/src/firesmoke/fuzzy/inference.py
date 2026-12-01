"""Bo suy dien mo Mamdani: mo hoa -> ap luat -> tong hop -> giai mo.

BUOC: Tier 2 - S4 (thiet ke: docs/21_thiet_ke_tier2.md muc 6)
CAU HINH: configs/tier2_fuzzy.yaml (Tier 2: 4 dac trung, 13 luat)
          configs/fuzzy_rules.yaml  (thiet ke ban dau: 3 dac trung - giu de so sanh)
TEST: tests/test_tier2_fuzzy.py, tests/test_fuzzy.py

BON BUOC (ve so do nay vao bao cao):
    1. MO HOA     moi dau vao -> do thuoc voi tung tap       (kich_thuoc 2% -> nho 0,33 / vua 0,2)
    2. AP LUAT    do kich hoat moi luat = min do thuoc; CAT NGON tap dau ra o muc do do
    3. TONG HOP   gop cac tap da cat bang MAX -> 1 hinh tren mien 0..100
    4. GIAI MO    trong tam (centroid) cua hinh -> diem rui ro -> so nguong -> nhan

MO RONG cho Tier 2:
    - Bien co NHANH theo che do camera ("variants": mau / ir): cung ten bien, ham thuoc khac nhau.
      Goi infer(..., variant="ir").
    - Nhieu BO LUAT ("rule_sets": fire / smoke): goi infer(..., rule_set="smoke").
    - Khong luat nao kich hoat -> KHONG tra "an toan" (nguy hiem: tinh huong chua co luat bi bo qua am tham)
      ma tra diem du phong (mac dinh 50 = Nghi ngo) va ghi log canh bao.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

import numpy as np

from firesmoke.fuzzy.membership import LinguisticVariable, build_variable
from firesmoke.fuzzy.rules import FuzzyRule, load_rules

logger = logging.getLogger(__name__)


def rule_set_for_track(cls: str, mode: str, loi_sang: float, ir_core_threshold: float = 0.3) -> str:
    """Chon bo luat cho 1 vet: "fire" hay "smoke".

    Che do mau: tin lop cua YOLO. Hong ngoai: YOLO goi NEN la 'smoke' (100% vet, do 13/10) -> vet 'smoke' co
    loi sang >= nguong (nen IR 0,62-0,88) la vung lua; khoi xam mo that thi loi sang thap -> giu bo luat khoi.
    Neu bo qua buoc nay, mot dam chay ban dem bi YOLO goi la khoi se KHONG BAO GIO len Nguy hiem.
    """
    if cls == "smoke" and mode == "ir" and loi_sang >= ir_core_threshold:
        return "fire"
    return "fire" if cls == "fire" else "smoke"


@dataclass
class FiredRule:
    rule: FuzzyRule
    strength: float


@dataclass
class InferenceResult:
    score: float
    label: str
    fired: list[FiredRule] = field(default_factory=list)       # giam dan theo do kich hoat
    memberships: dict[str, dict[str, float]] = field(default_factory=dict)
    fallback: bool = False                                       # khong luat nao kich hoat


class FuzzyInferenceEngine:
    def __init__(self, fuzzy_cfg: dict):
        vcfg = fuzzy_cfg["variables"]
        # bien dau vao: {ten: {variant: LinguisticVariable}}; bien khong nhanh -> variant None
        self.input_vars: dict[str, dict[str | None, LinguisticVariable]] = {}
        for name, spec in vcfg["input"].items():
            if "variants" in spec:
                self.input_vars[name] = {
                    vname: build_variable(name, {"range": vspec.get("range", spec.get("range")), "terms": vspec["terms"]})
                    for vname, vspec in spec["variants"].items()}
            else:
                self.input_vars[name] = {None: build_variable(name, spec)}
        (out_name, out_spec), = vcfg["output"].items()
        self.output_var = build_variable(out_name, out_spec)
        self._out_x = self.output_var.universe()
        self._out_mf = {t: mf.evaluate(self._out_x) for t, mf in self.output_var.terms.items()}

        check = {n: list(v.values()) for n, v in self.input_vars.items()}
        outputs = set(self.output_var.terms)
        sets = fuzzy_cfg.get("rule_sets") or {"default": fuzzy_cfg["rules"]}
        self.rule_sets: dict[str, list[FuzzyRule]] = {k: load_rules(v, check, outputs) for k, v in sets.items()}

        self.defuzz_method = fuzzy_cfg.get("defuzzification", "centroid")
        if self.defuzz_method != "centroid":
            raise ValueError(f"Chi ho tro giai mo 'centroid', nhan '{self.defuzz_method}'")
        th = fuzzy_cfg["decision_thresholds"]
        self.safe_max, self.suspicious_max = float(th["safe_max"]), float(th["suspicious_max"])
        self.fallback_score = float(fuzzy_cfg.get("no_rule_fallback", 50.0))

    def label_of(self, score: float) -> str:
        if score <= self.safe_max:
            return "safe"
        return "suspicious" if score <= self.suspicious_max else "danger"

    def _fuzzify(self, inputs: dict[str, float], variant: str | None) -> dict[str, dict[str, float]]:
        out = {}
        for name, value in inputs.items():
            if name not in self.input_vars:
                continue
            variants = self.input_vars[name]
            if None in variants:
                var = variants[None]
            elif variant in variants:
                var = variants[variant]
            else:
                raise ValueError(f"Bien '{name}' co nhanh {sorted(variants)} - phai truyen variant (vd 'ir')")
            out[name] = var.fuzzify(value)
        return out

    def infer_detail(self, inputs: dict[str, float], variant: str | None = None,
                     rule_set: str | None = None) -> InferenceResult:
        rules = self.rule_sets[rule_set or next(iter(self.rule_sets))]
        memberships = self._fuzzify(inputs, variant)                       # 1. mo hoa
        aggregated = np.zeros_like(self._out_x)
        fired = []
        for r in rules:                                                    # 2. ap luat
            s = r.firing_strength(memberships)
            if s <= 0:
                continue
            fired.append(FiredRule(r, s))
            aggregated = np.fmax(aggregated, np.fmin(s, self._out_mf[r.consequent]))   # 3. tong hop
        fired.sort(key=lambda f: -f.strength)
        if aggregated.sum() <= 0:
            logger.warning("Khong luat nao kich hoat (bo luat '%s', dau vao %s) -> diem du phong %.0f",
                           rule_set, inputs, self.fallback_score)
            return InferenceResult(self.fallback_score, self.label_of(self.fallback_score), [], memberships, True)
        score = float((self._out_x * aggregated).sum() / aggregated.sum())  # 4. giai mo trong tam
        return InferenceResult(score, self.label_of(score), fired, memberships)

    def infer(self, inputs: dict[str, float], variant: str | None = None, rule_set: str | None = None) -> tuple[float, str]:
        r = self.infer_detail(inputs, variant, rule_set)
        return r.score, r.label

    def explain(self, inputs: dict[str, float], variant: str | None = None,
                rule_set: str | None = None) -> list[tuple[str, float]]:
        """Cac luat da kich hoat (mo ta, do kich hoat), giam dan - bang chung "giai thich duoc"."""
        return [(f.rule.describe(), f.strength) for f in self.infer_detail(inputs, variant, rule_set).fired]

    def infer_from_features(self, features) -> tuple[float, str]:
        """Thiet ke ban dau: nhan TemporalFeatures (flicker / spread / persistence)."""
        return self.infer({"flicker_freq_hz": features.flicker_freq_hz, "spread_rate": features.spread_rate,
                           "persistence": features.persistence})
