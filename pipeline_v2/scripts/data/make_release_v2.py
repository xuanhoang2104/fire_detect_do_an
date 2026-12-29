"""Goi PHAT HANH v2 (phan bien 09/10/2026: tai lap day du quy trinh chon model).

    python scripts/data/make_release_v2.py --out ../firesmoke_data/release/v2

Giu nguyen noi dung v1 (splits, phash_index.csv voi khoang cach Hamming -> ap lai duoc moi nguong, labels_clean.zip,
video_eval_spec.json) va them:
  lists/<ten>/train.txt        : danh sach train cua F2/F5/ablation, duong dan TUONG DOI tu firesmoke_data/
                                 (raw/..., work/aug/..., work/frames/...); anh sinh ra (aug) tao lai bang script ben duoi
  configs/                     : moi config train (F1..F5, ablation, M_*) + pipeline_real.yaml
  scripts/                     : chon model (22_val_noninferiority, 20_tier1_video_recall, pick_valid), bo bam
                                 (16_tune_tracker, fire_track), tang cuong (make_occlusion_aug, make_nir_aug), phash
  results/                     : JSON ket qua dung de chon (valid khong-kem-hon, recall video, bo bam, video nhom)
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

PV = Path(__file__).resolve().parents[2]
FD = PV.parent / "firesmoke_data"
TMP = Path("E:/firesmoke_tmp")


def rel(p: str) -> str:
    q = p.strip().replace("\\", "/")
    i = q.lower().find("/firesmoke_data/")
    return q[i + len("/firesmoke_data/"):] if i >= 0 else q


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(FD / "release" / "v2"))
    out = Path(ap.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    v1 = FD / "release" / "v1"
    for f in ("phash_index.csv", "labels_clean.zip", "video_eval_spec.json"):
        shutil.copy2(v1 / f, out / f)
    shutil.copytree(v1 / "splits", out / "splits", dirs_exist_ok=True, ignore=shutil.ignore_patterns("desktop.ini"))
    for name in ("clean", "clean_neg", "f2", "f5", "abl_full", "abl_no_occ", "abl_no_cam", "abl_no_fsri", "abl_no_nir",
                 "leak10", "nofilter_n", "nofilter"):
        src = FD / "work" / "lists" / name / "train.txt"
        if src.exists():
            d = out / "lists" / name
            d.mkdir(parents=True, exist_ok=True)
            (d / "train.txt").write_text("".join(f"{rel(l)}\n" for l in src.read_text(encoding="utf-8").splitlines() if l.strip()),
                                         encoding="utf-8")
    cfg = out / "configs"
    cfg.mkdir(exist_ok=True)
    for p in list((PV / "configs" / "experiments").glob("*.yaml")) + [PV / "configs" / "pipeline_real.yaml"] + \
            list(TMP.glob("F[345]_*.yaml")) + list(TMP.glob("AB_*.yaml")) + list(TMP.glob("M_v9m_640.yaml")):
        shutil.copy2(p, cfg / p.name)
    sc = out / "scripts"
    sc.mkdir(exist_ok=True)
    for p in ("scripts/tier1/22_val_noninferiority.py", "scripts/tier1/20_tier1_video_recall.py", "scripts/tier2/16_tune_tracker.py",
              "scripts/tier2/23_eval_video_set.py", "scripts/data/make_occlusion_aug.py", "scripts/data/make_nir_aug.py",
              "scripts/data/phash_sensitivity.py", "scripts/data/build_train_lists.py", "pv2/tier2/fire_track.py",
              "pv2/tier1/video_recall.py", "pv2/data/phash.py", "pv2/data/leak_filter.py"):
        if (PV / p).exists():
            shutil.copy2(PV / p, sc / Path(p).name)
    for p in (TMP / "pick_valid.py", TMP / "build_ablation_lists.py"):
        shutil.copy2(p, sc / p.name)
    res = out / "results"
    res.mkdir(exist_ok=True)
    for p in list(TMP.glob("val_noninferiority*.json")) + list(TMP.glob("val_ni_*.json")) + \
            list((TMP / "exp6").glob("tier1_video_recall_*.json")) + list((TMP / "exp6").glob("tier1_pick_valid*.json")) + \
            list((TMP / "exp6").glob("*_cfg.json")) + [TMP / "exp6" / "val_spec.json", TMP / "exp6" / "reviewer_analyses.json"]:
        if p.exists():
            shutil.copy2(p, res / p.name)
    for d in (TMP / "exp6").glob("tier1_*"):
        if d.is_dir() and (d / "tune.json").exists():
            shutil.copy2(d / "tune.json", res / f"tune_{d.name}.json")
    (out / "README.md").write_text(README, encoding="utf-8")
    print("[ok]", out, sum(1 for _ in out.rglob("*") if _.is_file()), "file")


README = """# FireSmoke release v2 (leakage-aware split + pre-registered selection)

Images and videos are NOT redistributed (licences of D-Fire, Home-fire, FSRI, ...). Paths are relative to each
dataset root (`raw/<source>/...`) or to generated data (`work/aug/...`, `work/frames/...`).

* `splits/` – train/valid/test of the clean split (pHash filter d <= 6 bits).
* `phash_index.csv` – 64-bit pHash of every labelled image and its Hamming distance to the nearest valid/test image:
  re-apply any threshold d (we report d = 2, 6, 10, 14).
* `labels_clean.zip` – cleaned labels (class 0 = fire, 1 = smoke; D-Fire classes swapped back).
* `lists/` – training lists of every fine-tuning recipe (F2, F5) and of the ablations (`abl_no_*`) and leakage
  variants (`leak10`, `nofilter_n`, `nofilter`).
* `configs/` – Ultralytics training configs (YOLO26m: optimizer=auto -> MuSGD lr 0.01 momentum 0.9 for F1;
  fine-tuning: SGD lr0 0.002, lrf 0.1, 20 epochs, close_mosaic 5, batch 16, 640 px).
* `scripts/` – synthetic occlusion / camera-defect / pseudo-NIR generation, validation non-inferiority
  (`22_val_noninferiority.py`, paired bootstrap 1000x, VOC all-point AP50, margin 0.01 vs F1@960), per-frame video
  recall at a 1% false-alarm budget (`20_tier1_video_recall.py`), the selection rule (`pick_valid.py`) and the
  association tuning (`16_tune_tracker.py`, rule: <= 0.5% alarm time on fire-free videos, then max continuity).
* `results/` – every JSON used for selection and reported in the paper.
"""

if __name__ == "__main__":
    main()
