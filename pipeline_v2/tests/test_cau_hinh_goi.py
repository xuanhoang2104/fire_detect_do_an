"""docs/47 F4 (07/12): cau hinh he thong da giao (GScV8b) phai doc duoc trong pipeline_v2 va khong lech goi.

Goi duoc ghep luc build: cau hinh nguon + ban va trong scripts/deploy/build_deploy.py (patch_configs). Truoc 07/12 chi goi
co cau hinh nay, nen lenh chay tu pipeline_v2 ra mot he thong khac (khong co bo xac minh A, thieu R12/R13/K5-K8/N7).
"""
import importlib.util
from pathlib import Path

from pv2.tier2.hybrid import FuzzyEngine, load_cfg
from pv2.tier3.context import load_cfg as load_ctx_cfg

PV = Path(__file__).resolve().parents[1]
GOI = PV.parent / "firesmoke_deploy"
SINH = {"configs/tier2_hybrid.yaml": "configs/tier2_hybrid_GScV8b.yaml",
        "configs/tier3_context.yaml": "configs/tier3_context_GScV8b.yaml"}


def _bd():
    spec = importlib.util.spec_from_file_location("build_deploy", PV / "scripts/deploy/build_deploy.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _ghep():
    bd = _bd()
    src = {k: (PV / ("deploy/config.yaml" if k == "config.yaml" else k)).read_text(encoding="utf-8") for k in bd.PATCHED}
    return bd.patch_configs("GScV8b", src)


def _bo_dau(txt: str) -> str:
    """Bo cac dong chu thich '# [SINH TU ...' o dau file sinh."""
    lines = txt.splitlines(keepends=True)
    while lines and lines[0].startswith("#") and not lines[0].startswith("# ---"):
        if "SINH TU build_deploy" in lines[0] or lines[0].startswith("# (goi") or lines[0].startswith("# tests/test_cau_hinh_goi"):
            lines.pop(0)
        else:
            break
    return "".join(lines)


def test_file_GScV8b_khop_nguon_cong_ban_va():
    """Sua nguon hoac build_deploy ma quen sinh lai *_GScV8b.yaml -> loi o day."""
    ghep = _ghep()
    for k, dst in SINH.items():
        assert _bo_dau((PV / dst).read_text(encoding="utf-8")) == ghep[k], f"{dst} lech {k} + ban va GScV8b: sinh lai"


def test_goi_giao_khop_nguon_cong_ban_va():
    """Goi Cuong/firesmoke_deploy (neu co tren may) = dung cau hinh ghep tu nguon hien tai."""
    if not (GOI / "BUILD_INFO.json").exists():
        return
    for k, txt in _ghep().items():
        assert (GOI / k).read_text(encoding="utf-8") == txt, f"goi {k} lech nguon + ban va: build lai hoac kiem nguon"


def test_cau_hinh_GScV8b_co_du_luat_va_bo_xac_minh():
    cfg = load_cfg(PV / SINH["configs/tier2_hybrid.yaml"])
    fz = cfg["fuzzy"]
    ids = {r["id"] for grp in ("rules_fire", "rules_smoke", "rules_noise") for r in fz.get(grp, [])}
    assert {"R12", "R13", "K5", "K6", "K7", "K8", "N7", "N8", "C2b", "C3b"} <= ids, sorted(ids)
    assert fz["inputs"]["chop_canh"]["co"] == [0.08, 0.13, 1, 1] and cfg["features"]["chop_window_s"] == 10.0  # 1.2: N8 (HD1)
    xm = fz["inputs"]["xac_minh"]
    assert xm["mau"]["co_vua"] == [0.8, 0.9, 1, 1] and xm["ir"]["co_vua"] == [0.5, 0.6, 1, 1]
    FuzzyEngine(fz, cfg["decision"]["fallback_risk"])  # nap duoc
    ctx = load_ctx_cfg(PV / SINH["configs/tier3_context.yaml"])
    assert ctx["track_verify"]["enabled"] is True
    assert ctx["track_verify"]["probe"].endswith("xac_minh_probe_V6.npz") and (PV / ctx["track_verify"]["probe"]).exists()
