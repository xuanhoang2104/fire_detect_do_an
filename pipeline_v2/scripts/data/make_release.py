"""Goi PHAT HANH de nguoi khac dung lai dung cach chia tap + danh gia video (phan hoi phan bien Q7, docs/23).

    python scripts/data/make_release.py --out ../firesmoke_data/release/v1

Khong phat hanh lai anh/video goc (giay phep cua tung bo); phat hanh:
  splits/{train,valid,test}.txt  : duong dan TUONG DOI tinh tu thu muc goc cua tung bo (vd D-fire/train/images/x.jpg)
  phash_index.csv                : moi anh co nhan: duong dan, pHash 64-bit, tap, khoang cach toi anh valid/test gan nhat,
                                   trang thai (giu / loai_ro_ri<=6bit / loai_jpeg_cut)
  labels_clean.zip               : nhan da lam sach (lop 0 = lua, 1 = khoi; D-Fire da doi 0<->1) cho anh trong splits
  video_eval_spec.json           : video danh gia (nguon, ID thi nghiem, o camera da cat, khoang thoi gian)
  README.md                      : cach dung lai
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import zipfile
from pathlib import Path

import numpy as np
import yaml

_spec = importlib.util.spec_from_file_location("ps", Path(__file__).with_name("phash_sensitivity.py"))
ps = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ps)
import sys  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pv2.data.label_clean import clean_label_path  # noqa: E402

README = """# Fire/smoke detection split — release v1

Images are NOT redistributed. Download the original datasets and place them so that the paths in `splits/` resolve:
- `home_fire/` : Home-fire dataset (Peng & Kim, IEEE Access 2025), github.com/PengBo0/Home-fire-dataset
- `D-fire/`    : D-Fire (de Venancio et al., NCAA 2022), github.com/gaiasd/DFireDataset (official train/test folders)

`labels_clean.zip` holds cleaned YOLO labels (class 0 = fire, 1 = smoke) keyed by the same relative path.
`phash_index.csv` lists every labelled image with its 64-bit perceptual hash (DCT pHash), its minimum Hamming distance
to any validation/test image, and why it was kept or removed (near-duplicate threshold: 6 bits; see the paper for the
sensitivity analysis 0-14 bits). Validation = Home-fire `val_*` + 15% of D-Fire train grouped by pHash cluster.
`video_eval_spec.json` lists the evaluation videos (UL FSRI Fire Investigation experiment IDs with the camera tile used,
public clips, and the authors' own recordings) with time intervals.
Code: scripts in pipeline_v2 (`scripts/data/clean_labeled.py`, `scripts/tier1/20_tier1_video_recall.py`,
`scripts/tier2/16_tune_tracker.py`, `scripts/tier2/23_eval_video_set.py`).
"""


def rel(p: str) -> str:
    s = p.replace("\\", "/")
    return s.split("/raw/", 1)[1] if "/raw/" in s else s


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    W = ps.W
    out = Path(args.out) if Path(args.out).is_absolute() else (Path(__file__).resolve().parents[2] / args.out).resolve()
    (out / "splits").mkdir(parents=True, exist_ok=True)
    clean = W / "lists" / "clean"
    d0 = yaml.safe_load((clean / "data.yaml").read_text(encoding="utf-8"))
    sets = {k: [l for l in (clean / f"{k}.txt").read_text(encoding="utf-8").split() if l] for k in ("train", "valid", "test")}
    for k, v in sets.items():
        (out / "splits" / f"{k}.txt").write_text("".join(f"{rel(p)}\n" for p in v if "/raw/" in p.replace("\\", "/")),
                                                 encoding="utf-8")
    norm = lambda p: str(Path(p)).lower()
    split_of = {norm(p): k for k, v in sets.items() for p in v}
    rows = list(csv.DictReader(open(W / "labeled_index.csv", encoding="utf-8")))
    ok_rows = [r for r in rows if r["ok"] == "1" and r["cut"] == "0"]
    ref_rows = [r for r in ok_rows if split_of.get(norm(r["path"])) in ("valid", "test")]
    h = lambda rs: np.array([int(r["phash"], 16) for r in rs], np.uint64)
    dist, _ = ps.min_dist(h(ok_rows), h(ref_rows))
    with open(out / "phash_index.csv", "w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["path", "phash", "split", "min_dist_to_eval", "status"])
        dmap = {norm(r["path"]): int(x) for r, x in zip(ok_rows, dist)}
        for r in rows:
            k = norm(r["path"])
            sp = split_of.get(k, "")
            if r["cut"] == "1" or r["ok"] != "1":
                st = "excluded_truncated_or_unreadable"
            elif sp:
                st = "kept"
            elif ps.is_train_split(r["path"]):
                st = "removed_near_duplicate" if dmap.get(k, 99) <= 6 else "not_in_split"
            elif any(x in k for x in ("deepquest", "firenet")):
                st = "image_level_eval_or_background"  # bo danh gia muc anh / anh nen, khong co bbox
            else:
                st = "not_in_split"
            wr.writerow([rel(r["path"]), r["phash"], sp or "-", dmap.get(k, "") if sp != "valid" and sp != "test" else 0, st])
    with zipfile.ZipFile(out / "labels_clean.zip", "w", zipfile.ZIP_DEFLATED) as z:
        n = 0
        for k, v in sets.items():
            for p in v:
                if "/raw/" not in p.replace("\\", "/"):
                    continue
                lp = clean_label_path(p, d0["labels_clean"], k)
                if lp.exists():
                    z.write(lp, f"{k}/{Path(rel(p)).with_suffix('.txt').as_posix()}")
                    n += 1
    vs = {}
    for name, path in (("fsri_validation", "E:/firesmoke_tmp/exp6/val_spec.json"),
                       ("smoke_tuning", "E:/firesmoke_tmp/videoset/smoke_spec.json"),
                       ("team_recordings", "E:/firesmoke_tmp/videoset/team_spec.json")):
        if Path(path).exists():
            s = json.loads(Path(path).read_text(encoding="utf-8"))
            for grp in s.values():
                for v in grp:
                    v["video"] = rel(v["video"]) if "/raw/" in v["video"].replace("\\", "/") else Path(v["video"]).name
            vs[name] = s
    vs["test_video"] = {"video": "UL FSRI Ranch experiment 6, kitchen tile (Vimeo RKit_Exp_06)", "flames_visible": [2, 475],
                        "smoke_only": [480, 650], "clear": [0, 1.2]}
    (out / "video_eval_spec.json").write_text(json.dumps(vs, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "README.md").write_text(README, encoding="utf-8")
    print(f"[ok] {out}: splits {[len(v) for v in sets.values()]}, {n} file nhan, phash_index {len(rows)} dong")


if __name__ == "__main__":
    main()
