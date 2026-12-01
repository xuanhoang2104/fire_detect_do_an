"""Chung minh lua chon logic mo (docs/20 T7): logic mo vs NGUONG CUNG (cung luat, ham thuoc dang bac thang)
vs GBT (Gradient Boosting hoc tu du lieu) - cung 4 dac trung, cung tach vet / chong nhieu 2 s / chot nhu app.

    .\\.venv\\Scripts\\python.exe scripts/benchmark_fuzzy_vs_gbt.py

Can cache dac trung: scripts/tier2_tune.py extract (lo tune) va extract --split eval (lo eval - chi so sanh SAU S8).
Danh gia:
  - lo tune: kiem tra cheo giau-tung-nhom (moi loai nhieu / moi video lua = 1 nhom) - GBT hoc lai moi luot;
    logic mo va nguong cung KHONG hoc gi them (dung cau hinh hien tai) -> so cua chung tren lo tune la so lac quan.
  - lo eval: GBT hoc tren toan bo lo tune.
GBT: diem rui ro = 100 x xac suat "video lua that"; cung nguong 35 / 70 nhu logic mo.
Ket qua: runs/eval/fuzzy_vs_gbt_<YYYYmmdd_HHMM>.json + bang in ra.
"""

from __future__ import annotations

import copy
import csv
import json
import logging
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from firesmoke.config import load_config  # noqa: E402
from firesmoke.decision.base import Decision, Level  # noqa: E402
from firesmoke.decision.latch import LatchingDecider  # noqa: E402
from firesmoke.decision.tier2 import Tier2Judge  # noqa: E402
from firesmoke.evaluation.system_eval import LevelTimeline, category_of, video_row  # noqa: E402
from firesmoke.fuzzy.inference import FuzzyInferenceEngine, InferenceResult, rule_set_for_track  # noqa: E402
from firesmoke.temporal.features import TrackFeatures  # noqa: E402
from tier2_tune import _Preset, cache_path, score  # noqa: E402

APP = load_config("app")
T2 = APP["decision"]["tier2"]
CORE = float(T2["ir_smoke_as_fire_core"])


# ------------------------------------------------------------------ 3 cach cham diem
def crisp_cfg(cfg: dict) -> dict:
    """Nguong cung: moi tap mo -> bac thang 0/1, cat tai diem do thuoc = 0,5 (giu nguyen luat va dau ra)."""
    cfg = copy.deepcopy(cfg)

    def step(t):
        p = t["params"]
        if t["type"] == "trimf":
            a, b, c = p
            lo, hi = (a + b) / 2, (b + c) / 2
        else:
            a, b, c, d = p
            lo, hi = (a + b) / 2, (c + d) / 2
        return {"type": "trapmf", "params": [lo, lo, hi, hi]}

    for var in cfg["variables"]["input"].values():
        groups = [v["terms"] for v in var["variants"].values()] if "variants" in var else [var["terms"]]
        for terms in groups:
            for k in terms:
                terms[k] = step(terms[k])
    return cfg


def vec(cls: str, f) -> list[float]:
    rs = rule_set_for_track(cls, f.mode, f.loi_sang, CORE)
    return [f.kich_thuoc, f.doi_hinh_dang, f.lon_len, f.dao_dong_canh, float(f.mode == "ir"), float(rs == "smoke")]


class GbtEngine:
    """Cung giao dien infer_detail voi FuzzyInferenceEngine de cam vao Tier2Judge."""

    def __init__(self, model):
        self.model = model

    def infer_detail(self, inputs, variant=None, rule_set=None):
        x = [inputs["kich_thuoc"], inputs["doi_hinh_dang"], inputs["lon_len"], inputs["dao_dong_canh"],
             float(variant == "ir"), float(rule_set == "smoke")]
        p = float(self.model.predict_proba(np.array([x]))[0, 1])
        s = 100 * p
        return InferenceResult(s, "safe" if s <= 35 else "suspicious" if s <= 70 else "danger")


def train_gbt(videos: list[dict]):
    from sklearn.ensemble import GradientBoostingClassifier

    X, y, w = [], [], []
    for v in videos:
        items = [it for tick in v["ticks"] for it in tick["items"]]
        for it in items:
            X.append(vec(it[1], TrackFeatures(*it[2:6], it[6], it[7], it[8])))
            y.append(int(v["expected"] == "danger"))
            w.append(1.0 / len(items))           # moi video co trong so nhu nhau
    m = GradientBoostingClassifier(n_estimators=100, max_depth=2, learning_rate=0.1, random_state=0)
    m.fit(np.array(X), np.array(y), sample_weight=np.array(w))
    return m


# ------------------------------------------------------------------ phat lai (giong tier2_tune.replay)
def replay(videos: list[dict], engine, name: str) -> list[dict]:
    latch_cfg = APP["decision"]["latch"]
    rows = []
    for v in videos:
        judge = Tier2Judge(engine, CORE, float(T2["danger_confirm_sec"]), T2["danger_confirm_scope"])
        inner = _Preset()
        latch = LatchingDecider(inner, latch_danger=bool(latch_cfg["danger"]),
                                suspicious_hold_sec=float(latch_cfg["suspicious_hold_sec"]))
        tl = LevelTimeline()
        for tick in v["ticks"]:
            items = [(it[0], it[1], TrackFeatures(*it[2:6], it[6], it[7], it[8])) for it in tick["items"]]
            judge.judge(tick["t"], items)
            worst = judge.worst()
            if worst is not None:
                inner.next = Decision(worst.level, 0.0, 0.0, 1, reason=str(worst.rule_id))
            elif tick["any_confirmed"]:
                inner.next = None
            else:
                inner.next = Decision(Level.SAFE, 0.0, 0.0, 1, reason="-")
            d = latch.update(tick["t"], [1] if tick["det"] else [], None)
            tl.update(tick["t"], d.level if d else None, d.reason if d else "")
        tl.finish(v["duration"])
        rows.append(video_row({"video": v["video"], "category": v["category"], "expected": v["expected"]}, name, tl))
    return rows


def load(split: str, man: dict) -> list[dict]:
    vids = json.loads(cache_path(split).read_text(encoding="utf-8"))
    for v in vids:                      # nhan hien tai trong manifest (vd den dau = safe)
        v["expected"] = man[v["video"]]["expected"]
        v["category"] = category_of(man[v["video"]])
    return vids


def fmt(name: str, s: dict) -> str:
    fd = s["first_danger"]
    med = f"{np.median(fd):.1f} s" if fd else "-"
    return (f"{name:34} lua Nguy hiem {s['det_danger']:>2}/{s['n_pos']:<2} | bao nham Nguy hiem {s['fp_danger']:>2}/{s['n_neg']:<2}"
            f" | bao nham Nghi ngo+ {s['fp_susp']:>2}/{s['n_neg']:<2} | Nguy hiem dau (trung vi) {med}")


class _Count(logging.Handler):
    """Dem so lan 'khong luat nao kich hoat' thay vi in tung dong (nguong cung de lai vung trong giua cac bac)."""

    def __init__(self):
        super().__init__()
        self.n = 0

    def emit(self, record):
        self.n += 1


def main() -> None:
    fz_log = logging.getLogger("firesmoke.fuzzy.inference")
    counter = _Count()
    fz_log.addHandler(counter)
    fz_log.propagate = False
    with (ROOT / "DATA" / "video_manifest.csv").open(encoding="utf-8-sig") as fh:
        man = {Path(r["path"]).name: r for r in csv.DictReader(fh) if r["usable"] == "1"}
    tune, ev = load("tune", man), load("eval", man)
    fz_cfg = load_config(T2["fuzzy_config"])
    fuzzy, crisp = FuzzyInferenceEngine(fz_cfg), FuzzyInferenceEngine(crisp_cfg(fz_cfg))
    out = {}

    # lo tune
    groups: dict[str, list[str]] = {}
    for v in tune:
        groups.setdefault(v["category"] if v["expected"] == "safe" else "lua:" + v["video"], []).append(v["video"])
    gbt_rows = []
    for g, names in groups.items():
        model = train_gbt([v for v in tune if v["video"] not in names])
        gbt_rows += replay([v for v in tune if v["video"] in names], GbtEngine(model), "gbt")
    counter.n = 0
    fz_rows = replay(tune, fuzzy, "logic_mo")
    n_fz = counter.n
    cr_rows = replay(tune, crisp, "nguong_cung")
    out["no_rule_fired_tune"] = {"logic_mo": n_fz, "nguong_cung": counter.n - n_fz}
    out["tune"] = {"logic_mo": score(fz_rows), "nguong_cung": score(cr_rows), "gbt_kiem_tra_cheo": score(gbt_rows)}
    # lo eval
    model = train_gbt(tune)
    out["eval"] = {"logic_mo": score(replay(ev, fuzzy, "logic_mo")),
                   "nguong_cung": score(replay(ev, crisp, "nguong_cung")),
                   "gbt": score(replay(ev, GbtEngine(model), "gbt"))}
    imp = dict(zip(["K", "H", "L", "C", "hong_ngoai", "vet_khoi"], np.round(model.feature_importances_, 3).tolist()))
    out["gbt_feature_importance"] = imp
    # theo loai nhieu (lo tune) - bao nham Nguy hiem
    per_cat = {}
    for name, rows in (("logic_mo", fz_rows), ("nguong_cung", cr_rows), ("gbt_kiem_tra_cheo", gbt_rows)):
        for r in rows:
            if r["expected"] == "safe":
                c = per_cat.setdefault(r["category"], {})
                c[name] = c.get(name, 0) + r["alarm_danger"]
                c["n"] = c.get("n", 0) + (name == "logic_mo")
    out["tune_fp_danger_by_category"] = per_cat

    for split in ("tune", "eval"):
        print(f"\n== lo {split} ==")
        for k, s in out[split].items():
            print(fmt(k, s))
    print("\nBao nham Nguy hiem theo loai (lo tune): " + "; ".join(
        f"{c} " + "/".join(str(d.get(k, 0)) for k in ("logic_mo", "nguong_cung", "gbt_kiem_tra_cheo")) + f" (n={d['n']})"
        for c, d in per_cat.items()))
    print("Do quan trong dac trung (GBT hoc tren lo tune):", imp)
    print("So lan khong luat nao kich hoat (lo tune):", out["no_rule_fired_tune"])
    out["eval_per_video"] = {name: {r["video"]: r["max_level"] for r in replay(ev, eng, name)}
                             for name, eng in (("logic_mo", fuzzy), ("nguong_cung", crisp), ("gbt", GbtEngine(model)))}
    f = ROOT / "runs" / "eval" / f"fuzzy_vs_gbt_{time.strftime('%Y%m%d_%H%M')}.json"
    f.write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
    print(f"-> {f}")


if __name__ == "__main__":
    main()
