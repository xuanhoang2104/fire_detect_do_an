"""Chinh nguong Tier 2 tren LO TUNE (S7) - trich dac trung 1 lan, phat lai nhieu cau hinh trong vai giay.

    .\\.venv\\Scripts\\python.exe scripts/tier2_tune.py extract          # ~10 ph: Tier 0 + YOLO + dac trung -> cache
    .\\.venv\\Scripts\\python.exe scripts/tier2_tune.py grid             # thu luoi tham so, xep hang theo tieu chi
    .\\.venv\\Scripts\\python.exe scripts/tier2_tune.py show --hm 1.5 --hi 2 --scope frame   # chi tiet 1 cau hinh

CHI DUNG LO TUNE (cot split trong DATA/video_manifest.csv). Lo eval KHONG duoc dung o day (S8 chay 1 lan).

Phat lai dung CHUNG code voi app: Tier2Judge (logic mo + chong nhieu) + LatchingDecider (chot Nguy hiem, giu Nghi ngo).
Khac biet duy nhat: dac trung lay tu cache (moi 0,5 s nhu app) thay vi tinh lai tu khung hinh.

Tham so thu (docs/04, Nhan dinh 19):
    --hm  he so nhan diem gay ham thuoc doi_hinh_dang che do MAU  (on_dinh / bien_dong)
    --hi  he so nhan diem gay ham thuoc doi_hinh_dang che do HONG NGOAI
    --scope track | frame : xac nhan Nguy hiem 2 s tren cung vet hay tren ca khung
Tieu chi chon (dat TRUOC khi chay): (1) giu phat hien Nguy hiem >= muc hien tai (12/14);
(2) bao nham Nguy hiem = 0; (3) it video nhieu bi Nghi ngo nhat; (4) it % thoi gian Nghi ngo; (5) thay doi it nhat.
"""

from __future__ import annotations

import argparse
import copy
import csv
import itertools
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from firesmoke.config import load_config  # noqa: E402
from firesmoke.decision.base import Decision, Level, make_decider  # noqa: E402
from firesmoke.decision.latch import LatchingDecider  # noqa: E402
from firesmoke.decision.tier2 import Tier2Judge  # noqa: E402
from firesmoke.evaluation.system_eval import LevelTimeline, category_of, summarize, video_row  # noqa: E402
from firesmoke.fuzzy.inference import FuzzyInferenceEngine  # noqa: E402
from firesmoke.temporal.features import TrackFeatures  # noqa: E402

def cache_path(split: str = "tune") -> Path:
    return ROOT / "runs" / "eval" / "tier2_tune" / f"features_{split}.json"


CACHE = cache_path()


# ------------------------------------------------------------------ 1. trich dac trung
def extract(args) -> None:
    from run_pipeline import build_components, default_model_name, model_path
    from tier2_demo import frames

    app_cfg = load_config("app")
    with (ROOT / "DATA" / "video_manifest.csv").open(encoding="utf-8-sig") as fh:
        videos = [r for r in csv.DictReader(fh) if r["usable"] == "1" and r["split"] == args.split]
    cache = cache_path(args.split)
    gate, detector, _ = build_components(app_cfg, model_path(default_model_name(app_cfg), app_cfg), 0.25, "simple")
    cache.parent.mkdir(parents=True, exist_ok=True)
    out, t0 = [], time.time()
    for k, v in enumerate(videos, 1):
        dec = make_decider({**app_cfg["decision"], "backend": "tier2"}).inner   # Tier2Decider (khong chot)
        dec.feature_log = []
        gate.reset()
        ticks, det_since_tick, t = [], False, 0.0
        for fr, t in frames(ROOT / v["path"], 15.0, 640):
            dets = detector.detect(fr) if gate.process(fr).triggered else []
            det_since_tick |= bool(dets)
            n_before = len(dec.feature_log)
            dec.update(t, dets, fr)
            if len(dec.feature_log) > n_before:
                tt, items, any_conf = dec.feature_log[-1]
                ticks.append({"t": round(tt, 3), "det": det_since_tick, "any_confirmed": any_conf,
                              "items": [[tid, cls, f.kich_thuoc, f.doi_hinh_dang, f.lon_len, f.dao_dong_canh,
                                         f.mode, f.n_detected, f.loi_sang] for tid, cls, f in items]})
                det_since_tick = False
        out.append({"video": Path(v["path"]).name, "category": category_of(v), "expected": v["expected"],
                    "duration": round(t + 1 / 15, 3), "ticks": ticks})
        print(f"[{k}/{len(videos)}] {out[-1]['video'][:45]:45} {len(ticks)} lan danh gia | "
              f"{(time.time() - t0) / 60:.1f} ph", flush=True)
        cache.write_text(json.dumps(out), encoding="utf-8")
    print(f"XONG -> {cache}")


# ------------------------------------------------------------------ 2. phat lai
class _Preset:
    """Bo quyet dinh 'ben trong' tra ve ket luan da tinh san (de LatchingDecider boc nhu app)."""

    def __init__(self):
        self.next: Decision | None = None

    def update(self, t, dets, frame=None):
        return self.next

    def reset(self):
        pass


def fuzzy_cfg_with(hm: float, hi: float, k4: bool = False) -> dict:
    """Cau hinh logic mo voi H nhan he so hm (mau) / hi (hong ngoai); k4: them luat K4 (ung vien S7):
    khoi lon + ca phong sang toi RAT manh -> Nguy hiem (neu file cau hinh chua co)."""
    cfg = copy.deepcopy(load_config(load_config("app")["decision"]["tier2"]["fuzzy_config"]))
    if k4 and not any(r.get("id") == "K4" for r in cfg["rule_sets"]["smoke"]):
        cfg["variables"]["input"]["dao_dong_canh"]["terms"]["rat_cao"] = {"type": "trapmf", "params": [3, 5, 100, 100]}
        cfg["rule_sets"]["smoke"].append({"id": "K4", "if": {"kich_thuoc": "lon", "dao_dong_canh": "rat_cao"},
                                          "then": "danger", "note": "khoi lon + ca phong sang toi rat manh"})
    for mode, k in (("mau", hm), ("ir", hi)):
        terms = cfg["variables"]["input"]["doi_hinh_dang"]["variants"][mode]["terms"]
        terms["on_dinh"]["params"] = [0, 0] + [min(0.95, p * k) for p in terms["on_dinh"]["params"][2:]]
        b = terms["bien_dong"]["params"]
        terms["bien_dong"]["params"] = [min(0.95, b[0] * k), min(0.96, b[1] * k), 1, 1]
    return cfg


def replay(cache: list[dict], hm: float, hi: float, scope: str, danger_confirm: float = 2.0,
           k4: bool = False) -> list[dict]:
    app_cfg = load_config("app")
    t2, latch_cfg = app_cfg["decision"]["tier2"], app_cfg["decision"]["latch"]
    engine = FuzzyInferenceEngine(fuzzy_cfg_with(hm, hi, k4))
    rows = []
    for v in cache:
        judge = Tier2Judge(engine, float(t2["ir_smoke_as_fire_core"]), danger_confirm, scope)
        inner = _Preset()
        latch = LatchingDecider(inner, latch_danger=bool(latch_cfg["danger"]),
                                suspicious_hold_sec=float(latch_cfg["suspicious_hold_sec"]))
        tl = LevelTimeline()
        for tick in v["ticks"]:
            items = [(it[0], it[1], TrackFeatures(*it[2:6], it[6], it[7], it[8])) for it in tick["items"]]
            judge.judge(tick["t"], items)
            worst = judge.worst()
            if worst is not None:
                inner.next = Decision(worst.level, 0.0, 0.0, 1, reason=f"{worst.rule_id}")
            elif tick["any_confirmed"]:
                inner.next = None
            else:
                inner.next = Decision(Level.SAFE, 0.0, 0.0, 1, reason="-")
            d = latch.update(tick["t"], [1] if tick["det"] else [], None)
            tl.update(tick["t"], d.level if d else None, d.reason if d else "")
        tl.finish(v["duration"])
        rows.append(video_row({"video": v["video"], "category": v["category"], "expected": v["expected"]},
                              f"tier2 hm{hm:g} hi{hi:g} {scope}{' K4' if k4 else ''}", tl))
    return rows


def score(rows: list[dict]) -> dict:
    pos = [r for r in rows if r["expected"] == "danger"]
    neg = [r for r in rows if r["expected"] == "safe"]
    return {"det_danger": sum(r["alarm_danger"] for r in pos), "det_any": sum(r["alarm_susp"] for r in pos),
            "n_pos": len(pos), "fp_danger": sum(r["alarm_danger"] for r in neg),
            "fp_susp": sum(r["alarm_susp"] for r in neg), "n_neg": len(neg),
            "pct_susp_neg": sum(r["pct_susp"] + r["pct_danger"] for r in neg) / max(len(neg), 1),
            "first_danger": sorted(r["first_danger_s"] for r in pos if r["first_danger_s"] is not None)}


def grid(args) -> None:
    cache = json.loads(CACHE.read_text(encoding="utf-8"))
    base = score(replay(cache, 1.0, 1.0, "track"))
    print(f"Cache: {len(cache)} video lo tune. MOC (cau hinh hien tai hm1 hi1 track): phat hien Nguy hiem "
          f"{base['det_danger']}/{base['n_pos']}, bao nham Nguy hiem {base['fp_danger']}/{base['n_neg']}, "
          f"bao nham Nghi ngo+ {base['fp_susp']}/{base['n_neg']}")
    results = []
    for hm, hi, scope, k4 in itertools.product(args.hm_values, args.hi_values, ("track", "frame"), (False, True)):
        s = score(replay(cache, hm, hi, scope, k4=k4))
        change = abs(hm - 1) + abs(hi - 1) + (0.25 if scope == "frame" else 0) + (0.5 if k4 else 0)
        results.append((hm, hi, f"{scope}{'+K4' if k4 else ''}", s, change))
    ok = [r for r in results if r[3]["det_danger"] >= base["det_danger"] and r[3]["fp_danger"] == 0]
    ok.sort(key=lambda r: (-r[3]["det_danger"], r[3]["fp_susp"], round(r[3]["pct_susp_neg"], 1), r[4]))
    print(f"\n{len(ok)}/{len(results)} cau hinh dat (1) giu phat hien >= {base['det_danger']} va (2) 0 bao nham Nguy hiem."
          " Xep theo (3) Nghi ngo nham, (4) % thoi gian, (5) muc thay doi:\n")
    print(f"{'hm':>5} {'hi':>5} {'scope':>9} | {'Nguy hiem lua':>13} {'Nghi ngo+ nham':>15} {'% tg bi bao (nhieu)':>20} "
          f"{'Nguy hiem dau (trung vi)':>25}")
    for hm, hi, scope, s, _ in ok[:15]:
        fd = s["first_danger"]
        med = f"{fd[len(fd) // 2]:.1f} s" if fd else "-"
        print(f"{hm:5g} {hi:5g} {scope:>9} | {s['det_danger']:>6}/{s['n_pos']:<6} {s['fp_susp']:>7}/{s['n_neg']:<7} "
              f"{s['pct_susp_neg']:19.1f}% {med:>25}")
    if not ok:
        print("Khong cau hinh nao dat tieu chi (1)+(2).")


def show(args) -> None:
    cache = json.loads(CACHE.read_text(encoding="utf-8"))
    rows = replay(cache, args.hm, args.hi, args.scope, k4=args.k4)
    print(summarize(rows).encode("ascii", "replace").decode())
    print("\nTung video (muc cao nhat):")
    for r in rows:
        mark = "" if (r["expected"] == "danger") == (r["max_level"] == "danger") and \
            (r["expected"] == "danger" or r["max_level"] == "safe") else "  <--"
        print(f"  {r['video'][:46]:46} {r['category']:16} {r['expected']:7} -> {r['max_level']:10} "
              f"Nghi ngo {r['pct_susp']:5.1f}%{mark}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("extract")
    e.add_argument("--split", default="tune", help="eval: CHI dung cho so sanh SAU danh gia (S8 da dong)")
    g = sub.add_parser("grid")
    g.add_argument("--hm-values", type=float, nargs="+", default=[1.0, 1.25, 1.5, 2.0, 2.5])
    g.add_argument("--hi-values", type=float, nargs="+", default=[1.0, 1.5, 2.0, 2.5])
    s = sub.add_parser("show")
    s.add_argument("--hm", type=float, default=1.0)
    s.add_argument("--hi", type=float, default=1.0)
    s.add_argument("--scope", choices=["track", "frame"], default="track")
    s.add_argument("--k4", action="store_true", help="them luat K4 (khoi lon + ca phong sang toi rat manh)")
    args = parser.parse_args()
    {"extract": extract, "grid": grid, "show": show}[args.cmd](args)


if __name__ == "__main__":
    main()
