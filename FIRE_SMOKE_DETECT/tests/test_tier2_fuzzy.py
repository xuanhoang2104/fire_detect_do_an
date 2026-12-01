"""Test S4 - he logic mo Tier 2 (configs/tier2_fuzzy.yaml + fuzzy/*.py).

Moi kich ban dung GIA TRI DO THAT (T1/T1b, docs/04 Nhan dinh 16-18) cua tung loai nguon.
Khi chinh ham thuoc o buoc S7, cac test nay la 'hang rao': kich ban ro rang khong duoc sai.
"""

from __future__ import annotations

import numpy as np
import pytest

from firesmoke.config import load_config
from firesmoke.fuzzy.inference import FuzzyInferenceEngine
from firesmoke.fuzzy.membership import MembershipFunction, build_variable
from firesmoke.fuzzy.rules import FuzzyRule, load_rules


@pytest.fixture(scope="module")
def eng() -> FuzzyInferenceEngine:
    return FuzzyInferenceEngine(load_config("tier2_fuzzy"))


def x(k, h, l, c):
    return {"kich_thuoc": k, "doi_hinh_dang": h, "lon_len": l, "dao_dong_canh": c}


# ---------------- ham thuoc ----------------

def test_trapmf_and_trimf_shapes():
    tr = MembershipFunction("t", "trapmf", [0, 1, 2, 4])
    assert list(tr.evaluate(np.array([-1, 0, 0.5, 1, 1.5, 2, 3, 4, 5]))) == [0, 0, 0.5, 1, 1, 1, 0.5, 0, 0]
    sh = MembershipFunction("s", "trapmf", [0, 0, 1, 2])           # vai trai thang dung (a == b)
    assert sh.evaluate(np.array([0.0]))[0] == 1.0
    tri = MembershipFunction("m", "trimf", [0, 5, 10])
    assert tri.evaluate(np.array([2.5]))[0] == pytest.approx(0.5)
    with pytest.raises(ValueError):
        MembershipFunction("x", "gaussmf", [1, 2]).evaluate(np.array([0.0]))


def test_fuzzify_clips_out_of_range():
    v = build_variable("k", {"range": [0, 10], "terms": {"lon": {"type": "trapmf", "params": [5, 8, 10, 10]}}})
    assert v.fuzzify(50.0)["lon"] == 1.0                           # ngoai mien -> ve bien, khong loi


def test_rule_strength_min_weight_and_missing_var():
    r = FuzzyRule({"a": "cao", "b": "cao"}, "danger", weight=0.5)
    assert r.firing_strength({"a": {"cao": 0.8}, "b": {"cao": 0.4}}) == pytest.approx(0.2)
    assert r.firing_strength({"a": {"cao": 0.8}}) == 0.0           # thieu bien -> 0
    assert FuzzyRule({}, "safe").firing_strength({}) == 0.0


def test_load_rules_rejects_typo():
    variables = {"a": build_variable("a", {"range": [0, 1], "terms": {"cao": {"type": "trimf", "params": [0, 1, 1]}}})}
    with pytest.raises(ValueError, match="hight"):
        load_rules([{"if": {"a": "hight"}, "then": "danger"}], variables, {"danger"})
    with pytest.raises(ValueError, match="nguy"):
        load_rules([{"if": {"a": "cao"}, "then": "nguy"}], variables, {"danger"})


# ---------------- kich ban vet LUA (R1-R10) ----------------

@pytest.mark.parametrize("name,inp,mode,expected", [
    ("nen hong ngoai", x(0.3, 0.03, 0.05, 0.2), "ir", "safe"),
    ("nen che do mau", x(0.34, 0.10, 0.2, 0.25), "mau", "safe"),
    # LED do red.mp4: H do that ~0.30 vi box ti hon (vai diem anh doi la ti le nhay) -> hien ra Nghi ngo.
    # Han che da biet - xem lai o S7 (vd bo qua H khi vung sang qua it diem anh).
    ("LED do (box ti hon, H nhieu)", x(0.09, 0.30, 0.0, 0.6), "mau", "suspicious"),
    ("lua moi ben: nho + chap chon", x(0.8, 0.35, 0.2, 0.3), "mau", "suspicious"),
    ("lua moi ben: nho + dang lon", x(0.8, 0.05, 1.5, 0.3), "mau", "suspicious"),
    ("den ban sat nen (video 07)", x(8.0, 0.08, 0.0, 0.3), "mau", "suspicious"),
    ("chay vua dang lan", x(3.0, 0.05, 1.5, 0.3), "mau", "danger"),
    ("chay vua chap chon", x(4.0, 0.40, 0.2, 0.5), "mau", "danger"),
    ("chay lon che do mau", x(8.0, 0.40, 0.2, 1.5), "mau", "danger"),
    ("chay lon hong ngoai bao hoa", x(10.0, 0.03, 0.3, 2.1), "ir", "danger"),
])
def test_fire_track_scenarios(eng, name, inp, mode, expected):
    score, label = eng.infer(inp, variant=mode, rule_set="fire")
    assert label == expected, f"{name}: {score:.1f}"


# ---------------- kich ban vet KHOI (K1-K3): toi da Nghi ngo ----------------

@pytest.mark.parametrize("inp,mode,expected", [
    (x(0.5, 0.03, 0.05, 0.2), "ir", "safe"),            # quang nen hong ngoai, nhang
    (x(5.0, 0.30, 0.0, 0.3), "mau", "suspicious"),      # khoi cuon
    (x(2.0, 0.02, 1.5, 0.3), "ir", "suspicious"),       # khoi lan rong
])
def test_smoke_track_scenarios(eng, inp, mode, expected):
    assert eng.infer(inp, variant=mode, rule_set="smoke")[1] == expected


def test_smoke_danger_only_via_k4(eng):
    """S7: vet khoi chi len Nguy hiem khi LON + ca phong sang toi RAT manh (K4, do 'dot_lua_ban_ngay')."""
    assert eng.infer(x(8.8, 0.9, 5, 0.3), variant="mau", rule_set="smoke")[1] != "danger"   # khoi nhang (C thap)
    assert eng.infer(x(3.0, 0.9, 5, 9.0), variant="mau", rule_set="smoke")[1] != "danger"   # khoi nho
    assert eng.infer(x(60, 0.9, 0, 8.0), variant="mau", rule_set="smoke")[1] == "danger"    # khoi dam chay


# ---------------- giai thich, truong hop dac biet ----------------

def test_explain_names_rule_and_note(eng):
    expl = eng.explain(x(10.0, 0.03, 0.3, 2.1), variant="ir", rule_set="fire")
    assert expl[0][0].startswith("R8") and expl[0][1] == pytest.approx(1.0)
    assert all(a[1] >= b[1] for a, b in zip(expl, expl[1:]))      # giam dan


def test_detail_has_memberships(eng):
    d = eng.infer_detail(x(0.3, 0.03, 0.05, 0.2), variant="ir", rule_set="fire")
    assert d.label == "safe" and d.memberships["kich_thuoc"]["nho"] == 1.0
    assert d.fired[0].rule.id == "R1"


def test_variant_required_for_mode_dependent_variable(eng):
    with pytest.raises(ValueError, match="doi_hinh_dang"):
        eng.infer(x(1, 0.1, 0, 0), rule_set="fire")


def test_no_rule_fired_returns_fallback_not_safe(eng, caplog):
    score, label = eng.infer({"kich_thuoc": 1.0}, variant="mau", rule_set="fire")  # thieu 3 bien
    assert label == "suspicious" and 0 <= score <= 100
    assert "khong luat nao" in caplog.text.lower()


# ---------------- chon bo luat (YOLO goi nen la 'smoke' o hong ngoai) ----------------

@pytest.mark.parametrize("cls,mode,core,expected", [
    ("fire", "mau", 0.0, "fire"),
    ("smoke", "mau", 0.9, "smoke"),     # che do mau: tin lop YOLO
    ("smoke", "ir", 0.66, "fire"),      # nen hong ngoai (loi sang 0,62-0,88)
    ("smoke", "ir", 0.10, "smoke"),     # khoi xam mo
])
def test_rule_set_for_track(cls, mode, core, expected):
    from firesmoke.fuzzy.inference import rule_set_for_track
    assert rule_set_for_track(cls, mode, core, 0.3) == expected


# ---------------- do phu bo luat: moi to hop tap phai co luat ----------------

PEAK = {"kich_thuoc": {"nho": 0.5, "vua": 4.0, "lon": 20.0}, "doi_hinh_dang": {"on_dinh": 0.0, "bien_dong": 1.0},
        "lon_len": {"khong": 0.0, "dang_lon": 5.0}, "dao_dong_canh": {"thap": 0.0, "cao": 10.0}}


@pytest.mark.parametrize("rule_set", ["fire", "smoke"])
@pytest.mark.parametrize("mode", ["mau", "ir"])
def test_every_term_combination_is_covered(eng, rule_set, mode):
    """Kiem tra LOGIC (khong dua vao du lieu): 3 x 2 x 2 x 2 = 24 to hop tap - to hop nao khong co luat
    -> roi vao diem du phong (lo hong bo luat)."""
    import itertools
    missing = []
    for combo in itertools.product(*[list(v.items()) for v in PEAK.values()]):
        inputs = {var: val for var, (_, val) in zip(PEAK, combo)}
        if eng.infer_detail(inputs, variant=mode, rule_set=rule_set).fallback:
            missing.append(" & ".join(f"{var}={term}" for var, (term, _) in zip(PEAK, combo)))
    assert not missing, "To hop khong co luat:\n" + "\n".join(missing)
