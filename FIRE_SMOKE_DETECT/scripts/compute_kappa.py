"""Cohen's kappa (tieu chi thanh cong so 5, docs/01): giua cac nguoi gan nhan 3 muc, va giua he thong voi nguoi.

    .\\.venv\\Scripts\\python.exe scripts/compute_kappa.py
    .\\.venv\\Scripts\\python.exe scripts/compute_kappa.py --dir DATA/eval/nhan_kappa/nhan_kappa --fix Hoàng:V06=safe

Thu muc nhan (--dir): moi file <ten nguoi>.csv (cot ma, muc, ghi_chu) + _KHOA_khong_mo.csv (ma -> video goc).
File con trong bi bo qua (bao ra). --fix <nguoi>:<ma>=<muc> sua 1 o ghi sai (vd ghi 'den LED' vao cot muc) - phai bao cao.
He thong: muc cao nhat moi video (videos.csv cua evaluate_system.py) cho tung bo quyet dinh.
Ngoai kappa 3 muc con tinh kappa 2 muc (safe / co bao = suspicious hoac danger).
"""

from __future__ import annotations

import argparse
import csv
import itertools
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from firesmoke.evaluation.metrics import compute_cohens_kappa  # noqa: E402

LEVELS = ("safe", "suspicious", "danger")
KIT = ROOT / "DATA" / "eval" / "nhan_kappa"
# Video doi ten SAU lan danh gia 16/10 (17/10, nguoi dung sua ten nham): ten moi -> ten trong ket qua he thong cu
RENAMED = {"den_cay_hong_ngoai_3.mp4": "den_cay_mau_20261016_002327.mp4",
           "den_cay_mau.mp4": "den_cay_hong_ngoai3.mp4"}


def read_labels(path: Path, fixes: dict[str, str]) -> tuple[dict[str, str], list[str]]:
    """(nhan hop le, cac loi). Nhan trong toan bo -> {} (chua gan)."""
    out, errors = {}, []
    with path.open(encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            muc = fixes.get(r["ma"], (r.get("muc") or "").strip().lower())
            if muc in LEVELS:
                out[r["ma"]] = muc
            elif muc:
                errors.append(f"{r['ma']}: '{muc}'")
    return out, errors


def verdict(k: float) -> str:
    return ("rat kem" if k < 0.2 else "kem" if k <= 0.4 else "trung binh" if k <= 0.6 else
            "tot" if k <= 0.8 else "rat tot")


def two(x: str) -> str:
    return "safe" if x == "safe" else "bao"


def kappa_line(name: str, a: list[str], b: list[str]) -> str:
    k3, k2 = compute_cohens_kappa(a, b), compute_cohens_kappa([two(x) for x in a], [two(x) for x in b])
    same = sum(x == y for x, y in zip(a, b))
    return (f"{name:28} 3 muc: kappa {k3:5.2f} ({verdict(k3)}), trung {same}/{len(a)} | "
            f"2 muc (co bao?): kappa {k2:5.2f} ({verdict(k2)})")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dir", default=str(KIT), help="thu muc chua file nhan cua tung nguoi + _KHOA_khong_mo.csv")
    p.add_argument("--fix", action="append", default=[], help="<nguoi>:<ma>=<muc>, vd Hoàng:V06=safe")
    p.add_argument("--system", default=None, help="thu muc ket qua evaluate_system.py (mac dinh: system_eval_v2_* 16/10)")
    a = p.parse_args()

    kit = Path(a.dir) if Path(a.dir).is_absolute() else ROOT / a.dir
    fixes: dict[str, dict[str, str]] = {}
    for f in a.fix:
        who, rest = f.split(":", 1)
        code, muc = rest.split("=", 1)
        fixes.setdefault(who, {})[code] = muc
    people = {}
    for f in sorted(kit.glob("*.csv")):
        if f.name.startswith("_KHOA"):
            continue
        labels, errors = read_labels(f, fixes.get(f.stem, {}))
        if not labels:
            print(f"[bo qua] {f.name}: chua gan nhan")
            continue
        if errors:
            raise SystemExit(f"[loi] {f.name}: muc khong hop le {errors} - sua file hoac dung --fix {f.stem}:<ma>=<muc>")
        people[f.stem] = labels
        for code, muc in fixes.get(f.stem, {}).items():
            print(f"[sua tay] {f.stem} {code} = {muc}")
    if len(people) < 2:
        raise SystemExit(f"[loi] can >= 2 nguoi da gan nhan, moi co: {list(people)}")
    codes = sorted(set.intersection(*(set(v) for v in people.values())))
    print(f"{len(people)} nguoi ({', '.join(people)}), {len(codes)} video chung\n")
    for (n1, l1), (n2, l2) in itertools.combinations(people.items(), 2):
        print(kappa_line(f"{n1} - {n2}", [l1[c] for c in codes], [l2[c] for c in codes]))
        for c in codes:
            if l1[c] != l2[c]:
                print(f"      khac: {c} {n1}={l1[c]} {n2}={l2[c]}")
    for n, lab in people.items():
        print(f"   phan bo {n}: " + ", ".join(f"{lv} {sum(lab[c] == lv for c in codes)}" for lv in LEVELS))

    with (kit / "_KHOA_khong_mo.csv").open(encoding="utf-8-sig") as fh:
        key = {r["ma"]: Path(r["video_goc"]).name for r in csv.DictReader(fh)}
    sysdir = Path(a.system) if a.system else max((ROOT / "runs" / "eval").glob("system_eval_v2_2*"), key=lambda d: d.stat().st_mtime)
    with (sysdir / "videos.csv").open(encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    have = {r["video"] for r in rows}
    key = {c: (v if v in have else RENAMED.get(v, v)) for c, v in key.items()}
    print(f"\nHe thong vs nguoi ({sysdir.name}):")
    for dec in dict.fromkeys(r["decider"] for r in rows):
        lv = {r["video"]: r["max_level"] for r in rows if r["decider"] == dec}
        common = [c for c in codes if key[c] in lv]
        if len(common) < len(codes):
            print(f"   [luu y] {dec}: chi {len(common)}/{len(codes)} video co ket qua he thong")
        for n, lab in people.items():
            print("   " + kappa_line(f"{dec} - {n}", [lab[c] for c in common], [lv[key[c]] for c in common]))


if __name__ == "__main__":
    main()
