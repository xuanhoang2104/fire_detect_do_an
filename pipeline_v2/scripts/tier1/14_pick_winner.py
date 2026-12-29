"""Chon kien truc thang sau sang loc — quy tac CHOT TRUOC khi co ket qua (04/10/2026):

1. Chinh: mAP50 tren tap test sach (09_eval_detector.py, detector_<ten>.json).
2. Cac ung vien kem nguoi dan dau < `--tie` (0.01) coi nhu ngang -> chon ti le bao nham trung binh thap nhat
   tren cac nhom am tinh cua bo muc anh (13_eval_image_sets.py) tai nguong `--fp-th` (0.35).
3. Van ngang (bao nham lech < 0.5 diem %) -> recall box nho cao hon.

In ten thang o dong cuoi; ghi <results>/<out>.json kem bang so lieu.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import P, get_config  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--names", nargs="+", required=True)
    ap.add_argument("--image-sets", default="image_sets_screen")
    ap.add_argument("--tie", type=float, default=0.01)
    ap.add_argument("--fp-th", default="0.35")
    ap.add_argument("--out", default="screen_winner")
    args = ap.parse_args()
    cfg = get_config(args.config)
    res = P(cfg, "results")
    img = json.loads((res / f"{args.image_sets}.json").read_text(encoding="utf-8"))
    rows = []
    for n in args.names:
        f = res / f"detector_{n}.json"
        if not f.exists():
            print(f"[bo qua] {n}: chua co {f.name}")
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        neg = {g: v for g, v in img.get(n, {}).get(args.fp_th, {}).items() if g.endswith("/am")}
        rows.append({"name": n, "map50": d["overall"]["map50"],
                     "map50_by_source": {k: v["map50"] for k, v in d["by_source"].items()},
                     "recall_small": d["recall_by_size"].get("small", 0.0),
                     "fp_mean": sum(neg.values()) / len(neg) if neg else 1.0, "fp": neg})
    if not rows:
        raise SystemExit("khong co ung vien nao co ket qua")
    top = max(r["map50"] for r in rows)
    tied = [r for r in rows if top - r["map50"] < args.tie]
    best_fp = min(r["fp_mean"] for r in tied)
    tied = [r for r in tied if r["fp_mean"] - best_fp < 0.005]
    winner = max(tied, key=lambda r: r["recall_small"])
    print(f"{'ten':16s} {'mAP50':>6s} {'bao nham TB':>11s} {'R nho':>6s}")
    for r in sorted(rows, key=lambda r: -r["map50"]):
        print(f"{r['name']:16s} {r['map50']:6.3f} {r['fp_mean']:11.1%} {r['recall_small']:6.3f}")
    (res / f"{args.out}.json").write_text(json.dumps({"rule": __doc__, "rows": rows, "winner": winner["name"]},
                                                     indent=2, ensure_ascii=False), encoding="utf-8")
    print(winner["name"])


if __name__ == "__main__":
    main()
