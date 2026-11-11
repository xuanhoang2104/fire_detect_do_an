"""Luat mo NEU-THI va do kich hoat.

BUOC: Tier 2 - S4 (thiet ke: docs/21_thiet_ke_tier2.md muc 6.3)

MOT LUAT: NEU kich_thuoc la "vua" VA doi_hinh_dang la "bien_dong" THI danger
Do kich hoat (0..1) = MIN cac do thuoc lien quan (phep VA Mamdani: "chuoi chi manh bang mat xich
yeu nhat") x trong so cua luat. Phep HOAC: viet thanh nhieu luat cung ket luan.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class FuzzyRule:
    antecedent: dict[str, str]     # phan NEU: {bien: tap}
    consequent: str                # phan THI: ten tap dau ra
    weight: float = 1.0
    id: str = ""                   # vd "R5" - dung khi giai thich
    note: str = ""                 # mo ta tinh huong, vd "Dam chay co vua"

    def firing_strength(self, fuzzified: dict[str, dict[str, float]]) -> float:
        if not self.antecedent:
            return 0.0  # luat rong khong duoc kich hoat vo dieu kien
        degrees = []
        for var, term in self.antecedent.items():
            if var not in fuzzified:
                logger.debug("Luat %s: thieu bien '%s' -> do thuoc 0", self.id, var)
                return 0.0
            degrees.append(fuzzified[var].get(term, 0.0))
        return min(degrees) * self.weight

    def describe(self) -> str:
        """ASCII (de in ra console Windows): 'R5: kich_thuoc=vua & doi_hinh_dang=bien_dong -> danger (...)'."""
        cond = " & ".join(f"{v}={t}" for v, t in self.antecedent.items())
        return f"{self.id + ': ' if self.id else ''}{cond} -> {self.consequent}" + (f" ({self.note})" if self.note else "")


def load_rules(rules_cfg: list[dict], variables: dict | None = None, outputs: set[str] | None = None) -> list[FuzzyRule]:
    """Doc luat tu cau hinh: [{"id", "if": {...}, "then", "weight", "note"}, ...].

    variables: {ten_bien: LinguisticVariable hoac list cac bien (bien co nhanh mau/ir)} - de kiem tra ten
    bien / ten tap (go sai chinh ta -> luat im lang khong bao gio kich hoat -> bao loi ngay khi nap).
    """
    rules = []
    for i, spec in enumerate(rules_cfg):
        rid = str(spec.get("id", f"#{i + 1}"))
        antecedent = dict(spec.get("if", {}))
        consequent = spec["then"]
        if outputs is not None and consequent not in outputs:
            raise ValueError(f"Luat {rid}: ket luan '{consequent}' khong co trong dau ra {sorted(outputs)}")
        if variables is not None:
            for var, term in antecedent.items():
                if var not in variables:
                    raise ValueError(f"Luat {rid}: bien '{var}' khong ton tai")
                variants = variables[var] if isinstance(variables[var], list) else [variables[var]]
                for v in variants:
                    if term not in v.terms:
                        raise ValueError(f"Luat {rid}: bien '{var}' khong co tap '{term}' (co: {sorted(v.terms)})")
        rules.append(FuzzyRule(antecedent, consequent, float(spec.get("weight", 1.0)), rid, spec.get("note", "")))
    return rules
