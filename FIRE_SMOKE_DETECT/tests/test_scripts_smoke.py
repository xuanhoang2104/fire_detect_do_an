"""Kiem tra nhanh cac script Tier 2 / danh gia van import va tim duoc model sau khi run_pipeline.py thay doi.

Loi that da gap (13/10): run_pipeline.model_path() doi chu ky (them app_cfg) -> evaluate_system.py hong luc chay.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

from firesmoke.config import PROJECT_ROOT, load_config

SCRIPTS = PROJECT_ROOT / "scripts"


@pytest.fixture(autouse=True)
def _scripts_on_path(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))


@pytest.mark.parametrize("name", ["evaluate_system", "tier2_tune", "tier2_demo", "run_pipeline",
                                  "benchmark_tier0", "benchmark_fuzzy_vs_gbt"])
def test_script_imports(name):
    importlib.import_module(name)


def test_default_model_resolves_like_scripts_use_it():
    from run_pipeline import default_model_name, model_path
    from tier2_demo import demo_model

    cfg = load_config("app")
    name = default_model_name(cfg)
    expected = PROJECT_ROOT / "runs" / "detect" / name / "weights" / "best.pt"
    if not cfg["app"].get("model_path") and not expected.exists():
        pytest.skip("chua co file model tren may nay")
    path = model_path(name, cfg)
    assert Path(path).is_file()
    assert Path(demo_model(cfg)) == Path(path)
    assert "tier2_demo" in sys.modules


def test_crisp_cfg_turns_every_term_into_a_step():
    """Nguong cung (benchmark_fuzzy_vs_gbt): moi tap mo -> bac thang cat tai do thuoc 0,5."""
    from benchmark_fuzzy_vs_gbt import crisp_cfg

    cfg = crisp_cfg(load_config("tier2_fuzzy"))
    k = cfg["variables"]["input"]["kich_thuoc"]["terms"]
    assert k["nho"]["params"] == [0, 0, 1.75, 1.75]            # trapmf [0, 0, 1, 2.5]
    assert k["vua"]["params"] == [2.75, 2.75, 6.5, 6.5]        # trimf [1.5, 4, 9]
    h_ir = cfg["variables"]["input"]["doi_hinh_dang"]["variants"]["ir"]["terms"]
    assert all(t["params"][0] == t["params"][1] and t["params"][2] == t["params"][3] for t in h_ir.values())


def test_v2_components_pass_slider_threshold():
    from run_pipeline import build_components

    cfg = {"decision": {"backend": "tier2", "v2": {"url": "http://127.0.0.1:8001", "auto_start": False,
                                                   "default_conf": 0.03}}}
    gate, detector, decider = build_components(cfg, None, 0.07, "v2")
    assert detector is None and decider.tier1_conf == 0.07
