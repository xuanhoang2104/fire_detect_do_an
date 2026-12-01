"""BUOC 5 - Tuning nguong Tier 0 de dat recall ~0.99.

    python scripts/tune_gate.py --extract      # buoc 1: chay Tier 0 tren TAT CA video, ghi gia tri THO ra CSV
    python scripts/tune_gate.py --search        # buoc 2: quet bo nguong tren CSV da co, in bang ket qua
    python scripts/tune_gate.py --extract --search   # lam ca 2 buoc lien tiep

NGUON VIDEO (tu dong quet, khong can truyen tay):
    DATA/hard_negatives/<loai>/*.mp4   -> label "negative" (nhieu: nhang, den do, nang, khoi bep, hoi nuoc)
    DATA/positives/<loai>/*.mp4        -> label "positive" (lua that: real_fire, real_fire_night)

BAI TOAN: Tier 0 co nhieu nguong (dien tich chuyen dong, dien tich mau lua/khoi, tan so
nhap nhay, so nhanh toi thieu). Can tim bo nguong sao cho:

    recall (tren video positive) >= 0.99   VA   danh thuc/gio (tren video negative) thap nhat

Do la bai toan toi uu co rang buoc: khong phai tim "tot nhat" chung chung, ma la
"it danh thuc nhat trong so nhung bo dat duoc recall muc tieu".

CACH LAM (dung dung meo trong docstring cu - khong chay lai video cho tung bo nguong):
    1. --extract: voi MOI khung hinh cua MOI video, tinh gia tri THO cua 3 nhanh
       (motion_ratio, fire_color_ratio, smoke_color_ratio, flicker_hz) - CHUA ap dung
       nguong quyet dinh nao ca - ghi ra logs/gate_tuning/raw_values.csv.
       Nhanh CNN KHONG duoc tinh o day vi run_edge_gate.py (chay that) cung chua wire
       tiny_cnn vao (xem scripts/run_edge_gate.py) - dam bao CSV phan anh dung he thong
       dang chay, khong phai he thong ly thuyet co CNN.
    2. --search: doc CSV, quet luoi cac bo nguong (fire/smoke area, flicker range,
       so nhanh toi thieu), voi MOI bo tinh lai True/False tu cot THO (khong doc lai video
       -> nhanh gap hang tram lan). Loc ra cac bo dat recall muc tieu, chon bo it danh
       thuc/gio nhat.

⚠️ Tap video dung de tuning o day (DATA/hard_negatives, DATA/positives) SE duoc dung lai
o Buoc 10 chi khi no la tap rieng voi tap tuning that su (xem docs/13 phan "Ghi chu ky
thuat": 12 video dau = tuning, 30 video sau = eval cuoi). Neu ban chi co 1 dot video,
ket qua o day la SO BO, phai tuning lai khi co tap eval rieng.

⚠️ Neu KHONG bo nguong nao dat recall 0.99: DUNG ha muc tieu xuong cho de. Xem cot
"infrared" trong CSV - neu video positive ban dem co infrared=True chiem da so va
fire_color_ratio~0 xuyen suot, nguyen nhan la Tier 0 MU mau trong che do hong ngoai
(da biet, xem docs/12_camera_setup_report.md) - phai sua nhanh mau (vi du: bo qua nhanh
mau, dua vao motion+flicker khi anh la hong ngoai) chu khong phai ha nguong.
"""

from __future__ import annotations

import argparse
import sys
from itertools import product
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from firesmoke.camera.rtsp_client import looks_infrared  # noqa: E402
from firesmoke.config import PROJECT_ROOT, load_config  # noqa: E402
from firesmoke.edge_gate.coarse_flicker import CoarseFlickerDetector  # noqa: E402
from firesmoke.edge_gate.color_mask import fire_mask_ycbcr, mask_area_ratio, smoke_mask_hsv  # noqa: E402
from firesmoke.edge_gate.frame_diff import compute_motion_ratio, to_gray  # noqa: E402

RAW_CSV_PATH = PROJECT_ROOT / "logs" / "gate_tuning" / "raw_values.csv"
VIDEO_EXTS = (".mp4", ".avi", ".mov", ".mkv")
TARGET_RECALL = 0.99


def find_labeled_videos() -> list[tuple[Path, str, str]]:
    """(duong dan, category, label). label: 'positive'=co lua that, 'negative'=nhieu."""
    items: list[tuple[Path, str, str]] = []
    neg_root = PROJECT_ROOT / "DATA" / "hard_negatives"
    for p in sorted(neg_root.rglob("*")):
        if p.suffix.lower() in VIDEO_EXTS:
            category = p.parent.name if p.parent != neg_root else "misc_loose"
            items.append((p, category, "negative"))
    pos_root = PROJECT_ROOT / "DATA" / "positives"
    for p in sorted(pos_root.rglob("*")):
        if p.suffix.lower() in VIDEO_EXTS:
            items.append((p, p.parent.name, "positive"))
    return items


def extract_raw_values_one_video(path: Path, cascade_cfg: dict, target_fps: float,
                                  frame_size: tuple[int, int] | None) -> list[dict]:
    """Tinh gia tri THO (chua so sanh nguong) cua 3 nhanh tren tung khung hinh giu lai.

    Dung lai chinh cac ham nhanh cua EdgeGate (khong goi EdgeGate truc tiep vi no da
    "dong cung" nguong quyet dinh vao gia tri True/False - o day can gia tri THO).
    """
    flicker_cfg = cascade_cfg["coarse_flicker"]
    flicker = CoarseFlickerDetector(window_frames=flicker_cfg["window_frames"], fps=target_fps)

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        print(f"  [bo qua] khong mo duoc: {path}")
        return []
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    step = max(1, round(src_fps / target_fps))

    rows = []
    prev_gray = None
    frame_idx = 0
    kept_idx = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if frame_idx % step == 0:
            if frame_size:
                frame = cv2.resize(frame, frame_size)
            gray = to_gray(frame)
            motion_ratio = 0.0 if prev_gray is None else compute_motion_ratio(
                prev_gray, gray, threshold=cascade_cfg["frame_diff"]["threshold"]
            )
            prev_gray = gray

            fire_mask = fire_mask_ycbcr(frame, **cascade_cfg["color_mask"]["fire"])
            smoke_mask = smoke_mask_hsv(frame, **cascade_cfg["color_mask"]["smoke"])

            rows.append(dict(
                frame_idx=kept_idx,
                motion_ratio=motion_ratio,
                fire_color_ratio=mask_area_ratio(fire_mask),
                smoke_color_ratio=mask_area_ratio(smoke_mask),
                flicker_hz=flicker.update(gray),
                infrared=looks_infrared(frame),
            ))
            kept_idx += 1
        frame_idx += 1
    cap.release()
    return rows


def cmd_extract() -> pd.DataFrame:
    cam_cfg = load_config("camera")["camera"]
    cascade_cfg = load_config("cascade")["tier0_edge_gate"]
    target_fps = float(cam_cfg.get("target_fps", 10.0))
    frame_size = tuple(cam_cfg["frame_size"]) if cam_cfg.get("frame_size") else None

    items = find_labeled_videos()
    if not items:
        raise SystemExit("Khong tim thay video nao trong DATA/hard_negatives hoac DATA/positives.")

    print(f"Tim thay {len(items)} video. Chay Tier 0 (fps={target_fps:g}, resize={frame_size}) ...\n")
    all_rows = []
    for path, category, label in items:
        rows = extract_raw_values_one_video(path, cascade_cfg, target_fps, frame_size)
        n_ir = sum(r["infrared"] for r in rows)
        ir_tag = "  [HONG NGOAI]" if rows and n_ir > len(rows) / 2 else ""
        print(f"  [{label:8}] {category:18} {path.name:28} {len(rows):4} khung{ir_tag}")
        for r in rows:
            r.update(video=path.name, category=category, label=label)
        all_rows.extend(rows)

    df = pd.DataFrame(all_rows)
    RAW_CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(RAW_CSV_PATH, index=False)
    print(f"\nDa ghi {len(df)} dong ({df['video'].nunique()} video) vao "
          f"{RAW_CSV_PATH.relative_to(PROJECT_ROOT)}")
    return df


def _quantile_candidates(series: pd.Series, baseline: float,
                          qs=(0.5, 0.75, 0.9, 0.95, 0.99)) -> list[float]:
    """Sinh nguong ung vien CHI tu gia tri > 0.

    Ratio khong am (>=0): nguong = 0 la VO NGHIA vi lam nhanh do LUON kich hoat (moi khung
    deu >= 0). Da tung bi bug nay: da so khung tinh -> quantile thap = 0.0 -> nhanh "luon bat"
    -> ket qua danh_thuc/gio giong het nhau bat ke fire_thr/smoke_thr la gi. Fix: bo qua cac
    khung =0 truoc khi tinh quantile.
    """
    nonzero = series[series > 0]
    if nonzero.empty:
        return [baseline]
    vals = sorted({round(float(nonzero.quantile(q)), 5) for q in qs} | {baseline})
    return [v for v in vals if v > 0]


def evaluate_combo(df: pd.DataFrame, motion_thr: float, fire_thr: float, smoke_thr: float,
                    flicker_min: float, flicker_max: float, min_branches: int) -> dict:
    motion_trig = df["motion_ratio"] >= motion_thr
    color_trig = (df["fire_color_ratio"] >= fire_thr) | (df["smoke_color_ratio"] >= smoke_thr)
    flicker_trig = df["flicker_hz"].between(flicker_min, flicker_max)
    branches = motion_trig.astype(int) + color_trig.astype(int) + flicker_trig.astype(int)
    triggered = branches >= min_branches

    tmp = df[["video", "label"]].copy()
    tmp["triggered"] = triggered.values

    pos_mask = tmp["label"] == "positive"
    recall = tmp.loc[pos_mask, "triggered"].mean() if pos_mask.any() else float("nan")

    neg = tmp[tmp["label"] == "negative"]
    if neg.empty:
        wakeups_per_hour = float("nan")
    else:
        rising = neg.groupby("video")["triggered"].apply(
            lambda s: (s.astype(int).diff().fillna(s.iloc[0]).astype(int) == 1).sum()
        )
        n_frames = neg.groupby("video")["triggered"].size()
        hours = (n_frames / 10.0 / 3600.0).sum()  # gia dinh 10fps (target_fps mac dinh)
        wakeups_per_hour = rising.sum() / hours if hours > 0 else float("nan")

    return dict(motion_thr=motion_thr, fire_thr=fire_thr, smoke_thr=smoke_thr,
                flicker_min=flicker_min, flicker_max=flicker_max, min_branches=min_branches,
                recall=recall, wakeups_per_hour=wakeups_per_hour)


def cmd_search() -> None:
    if not RAW_CSV_PATH.exists():
        raise SystemExit(f"Chua co {RAW_CSV_PATH.relative_to(PROJECT_ROOT)}. Chay --extract truoc.")
    df = pd.read_csv(RAW_CSV_PATH)
    print(f"Doc {len(df)} dong tu {RAW_CSV_PATH.relative_to(PROJECT_ROOT)} "
          f"({df['video'].nunique()} video, {(df['label'] == 'positive').sum()} khung positive, "
          f"{(df['label'] == 'negative').sum()} khung negative)\n")

    cascade_cfg = load_config("cascade")["tier0_edge_gate"]
    baseline = evaluate_combo(
        df,
        motion_thr=cascade_cfg["frame_diff"]["min_changed_area_ratio"],
        fire_thr=cascade_cfg["color_mask"]["fire_area_ratio_threshold"],
        smoke_thr=cascade_cfg["color_mask"]["smoke_area_ratio_threshold"],
        flicker_min=cascade_cfg["coarse_flicker"]["min_freq_hz"],
        flicker_max=cascade_cfg["coarse_flicker"]["max_freq_hz"],
        min_branches=cascade_cfg["gate_decision"]["min_branches_triggered"],
    )
    print(f"BASELINE (configs/cascade.yaml hien tai): recall={baseline['recall']:.3f}  "
          f"danh_thuc/gio={baseline['wakeups_per_hour']:.1f}\n")

    motion_cands = _quantile_candidates(df["motion_ratio"],
                                        cascade_cfg["frame_diff"]["min_changed_area_ratio"])
    fire_cands = _quantile_candidates(df["fire_color_ratio"],
                                      cascade_cfg["color_mask"]["fire_area_ratio_threshold"])
    smoke_cands = _quantile_candidates(df["smoke_color_ratio"],
                                       cascade_cfg["color_mask"]["smoke_area_ratio_threshold"])
    flicker_min_cands = [1.0, 2.0, 3.0]
    branch_cands = [1, 2, 3]

    combos = list(product(motion_cands, fire_cands, smoke_cands, flicker_min_cands, branch_cands))
    print(f"Quet {len(combos)} bo nguong ...")
    results = [
        evaluate_combo(df, m, f, s, fmin, cascade_cfg["coarse_flicker"]["max_freq_hz"], k)
        for m, f, s, fmin, k in combos
    ]
    res_df = pd.DataFrame(results)

    ok = res_df[res_df["recall"] >= TARGET_RECALL].sort_values("wakeups_per_hour")
    print(f"\nSo bo dat recall >= {TARGET_RECALL}: {len(ok)}/{len(res_df)}\n")

    if ok.empty:
        best = res_df.sort_values("recall", ascending=False).head(5)
        print(f"⚠️ KHONG co bo nguong nao dat recall {TARGET_RECALL}. 5 bo recall cao nhat tim duoc:")
        print(best.to_string(index=False, float_format=lambda x: f"{x:.4f}"))
        ir_rate = df.loc[df["label"] == "positive", "infrared"].mean()
        if ir_rate > 0.3:
            print(f"\n[nguyen nhan nghi ngo] {ir_rate:.0%} khung positive la hong ngoai - "
                  "nhanh mau se khong bao gio kich hoat duoc o che do nay (xem docs/12 muc 5.1).")
            print("KHONG ha muc tieu recall xuong - can sua nhanh mau/gate cho truong hop hong ngoai truoc.")
    else:
        print("Top 10 bo nguong dat muc tieu, sap xep theo danh_thuc/gio thap nhat:")
        print(ok.head(10).to_string(index=False, float_format=lambda x: f"{x:.4f}"))
        best = ok.iloc[0]
        print(f"\n>>> DE XUAT ghi vao configs/cascade.yaml:")
        print(f"    frame_diff.min_changed_area_ratio: {best['motion_thr']:.4f}")
        print(f"    color_mask.fire_area_ratio_threshold: {best['fire_thr']:.4f}")
        print(f"    color_mask.smoke_area_ratio_threshold: {best['smoke_thr']:.4f}")
        print(f"    coarse_flicker.min_freq_hz: {best['flicker_min']:.1f}")
        print(f"    gate_decision.min_branches_triggered: {int(best['min_branches'])}")
        print(f"    -> recall={best['recall']:.3f}  danh_thuc/gio={best['wakeups_per_hour']:.1f}"
              f"  (rang buoc cau hinh: max_wakeups_per_hour="
              f"{cascade_cfg['gate_decision']['max_wakeups_per_hour']})")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--extract", action="store_true", help="Chay Tier 0 tren video, ghi CSV")
    parser.add_argument("--search", action="store_true", help="Quet nguong tren CSV da co")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not args.extract and not args.search:
        raise SystemExit("Can it nhat 1 trong 2 co: --extract hoac --search (xem --help)")
    if args.extract:
        cmd_extract()
        print()
    if args.search:
        cmd_search()


if __name__ == "__main__":
    main()
