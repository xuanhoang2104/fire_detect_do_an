"""Do dong thuan 2 nguoi chu thich khoang thoi gian + gop nhan that (docs/23 muc 5).

    python scripts/data/interval_agreement.py --a annot_A.csv --b annot_B.csv [--c annot_C.csv] --out E:/firesmoke_tmp/annot/p1

CSV: video,bat_dau_s,ket_thuc_s,nhan,ghi_chu  (nhan: L lua thay / K lua khuat / S chi khoi / N khong).
Ra: Cohen's kappa theo giay (4 lop va 2 lop "co lua" = L+K vs khong), lech moc lua dau tien |A-B| (giay),
danh sach giay bat dong (cho nguoi thu 3), va nhan gop `gt_intervals.json` (A=B, hoac theo C khi bat dong)
-> dung lam "fire"/"clear" cho spec cua 20_tier1_video_recall.py / 23_eval_video_set.py.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

LABELS = "LKSN"


def per_second(path: str | Path) -> dict[str, dict[int, str]]:
    out: dict[str, dict[int, str]] = defaultdict(dict)
    for r in csv.DictReader(open(path, encoding="utf-8-sig")):
        if not r.get("video"):
            continue
        a, b, lab = int(float(r["bat_dau_s"])), int(float(r["ket_thuc_s"])), r["nhan"].strip().upper()
        if lab not in LABELS:
            raise ValueError(f"{path}: nhan la '{lab}' ({r})")
        for s in range(a, b):
            out[r["video"]][s] = lab
    return out


def kappa(pairs: list[tuple[str, str]]) -> float:
    n = len(pairs)
    if n == 0:
        return float("nan")
    po = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / n / n
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def to_spans(sec: dict[int, str], keep: str) -> list[list[int]]:
    secs = sorted(s for s, l in sec.items() if l in keep)
    out = []
    for s in secs:
        if out and s == out[-1][1]:
            out[-1][1] = s + 1
        else:
            out.append([s, s + 1])
    return out


def first(sec: dict[int, str], keep: str) -> int | None:
    return min((s for s, l in sec.items() if l in keep), default=None)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--c", help="phan xu cua nguoi thu 3 cho cac giay bat dong")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    A, B = per_second(args.a), per_second(args.b)
    C = per_second(args.c) if args.c else {}
    out = Path(args.out)
    rep, all4, all2, dis, gt = {}, [], [], [], {}
    for v in sorted(set(A) | set(B)):
        a, b = A.get(v, {}), B.get(v, {})
        secs = sorted(set(a) & set(b))
        p4 = [(a[s], b[s]) for s in secs]
        p2 = [(a[s] in "LK", b[s] in "LK") for s in secs]
        all4 += p4
        all2 += p2
        fa, fb = first(a, "L"), first(b, "L")
        rep[v] = {"so_giay": len(secs), "thieu_A": len(set(b) - set(a)), "thieu_B": len(set(a) - set(b)),
                  "kappa_4lop": round(kappa(p4), 3), "kappa_co_lua": round(kappa([(str(x), str(y)) for x, y in p2]), 3),
                  "moc_lua_A": fa, "moc_lua_B": fb, "lech_moc_s": None if fa is None or fb is None else abs(fa - fb)}
        merged = {}
        for s in secs:
            if a[s] == b[s]:
                merged[s] = a[s]
            elif s in C.get(v, {}):
                merged[s] = C[v][s]
            else:
                dis.append({"video": v, "giay": s, "A": a[s], "B": b[s]})
        gt[v] = {"fire": to_spans(merged, "LK"), "flame_visible": to_spans(merged, "L"), "smoke_only": to_spans(merged, "S"),
                 "clear": to_spans(merged, "N"), "chua_phan_xu_s": sum(1 for s in secs if s not in merged)}
    lech = [r["lech_moc_s"] for r in rep.values() if r["lech_moc_s"] is not None]
    summary = {"so_video": len(rep), "kappa_4lop": round(kappa(all4), 3),
               "kappa_co_lua": round(kappa([(str(x), str(y)) for x, y in all2]), 3),
               "lech_moc_lua_TB_s": round(sum(lech) / len(lech), 2) if lech else None,
               "lech_moc_lua_max_s": max(lech) if lech else None, "giay_bat_dong": len(dis)}
    out.mkdir(parents=True, exist_ok=True)
    (out / "agreement.json").write_text(json.dumps({"tong": summary, "theo_video": rep}, indent=1, ensure_ascii=False), encoding="utf-8")
    with open(out / "bat_dong.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["video", "giay", "A", "B"])
        w.writeheader()
        w.writerows(dis)
    (out / "gt_intervals.json").write_text(json.dumps(gt, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
