"""Chon detector + tham so bam cho video thu, CHI dua tren ket qua chinh tren VIDEO KIEM DINH (16_tune_tracker).

    python scripts/tier2/17_pick_detector.py \
        --cand F1=E:/firesmoke_tmp/exp6/tune_F1@../firesmoke_data/work/runs/F1_yolo26m/weights/best.pt \
               F2=E:/firesmoke_tmp/exp6/tune_F2@../firesmoke_data/work/runs/F2_occlusion/weights/best.pt \
        --out E:/firesmoke_tmp/exp6/pick.json

Quy tac (CHOT TRUOC khi co ket qua F2, 06/10/2026 — docs/20_ban_giao_phien_2026-10-06.md muc 6):
  1. Chi xet ung vien co cau hinh dat rang buoc bao nham (tune.json "best" khac null).
  2. Do lien tuc trung binh tren doan co lua CAO HON thang.
  3. Ngang (< 0.5 diem %): bao nham tren video am IT HON thang; van ngang -> giu ung vien dung truoc (F1, mo hinh dang dung).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import resolve  # noqa: E402

TIE = 0.005


def pick(cands: list[dict]) -> dict | None:
    ok = [c for c in cands if c["best"]]
    if not ok:
        return None
    top = max(c["best"]["lien_tuc_TB"] for c in ok)
    tied = [c for c in ok if top - c["best"]["lien_tuc_TB"] < TIE]
    low_fp = min(c["best"]["bao_nham_am_ti_le"] for c in tied)
    return next(c for c in tied if c["best"]["bao_nham_am_ti_le"] == low_fp)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cand", nargs="+", required=True, help="ten=thu_muc_tune@weights (thu tu = uu tien khi ngang)")
    ap.add_argument("--imgsz", type=int, default=960)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    cands = []
    for s in args.cand:
        name, _, rest = s.partition("=")
        tdir, _, w = rest.partition("@")
        t = json.loads((Path(tdir) / "tune.json").read_text(encoding="utf-8"))
        cands.append({"name": name, "weights": str(resolve(w)), "best": t.get("best")})
        print(f"[{name}] {json.dumps(t.get('best'), ensure_ascii=False)}")
    win = pick(cands)
    if win is None:
        sys.exit("[loi] khong ung vien nao dat rang buoc bao nham")
    cfg = {k: win["best"][k] for k in ("high", "low", "confirm_n", "hold_s", "classes")}
    res = {"rule": __doc__, "winner": win["name"], "weights": f"{win['weights']}@{args.imgsz}", "cfg": cfg,
           "candidates": cands}
    out = Path(args.out)
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    out.with_name(out.stem + "_cfg.json").write_text(json.dumps(cfg), encoding="utf-8")  # cho 15_track_video --cfg
    print(f"[chon] {win['name']}  cfg={json.dumps(cfg)}")


if __name__ == "__main__":
    main()
