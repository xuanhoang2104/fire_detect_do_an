"""Thu bo tung nhanh Tier 0 (ablation): phuong an nao bot khung chay YOLO ma KHONG lam mat box lua/khoi?

    .\\.venv\\Scripts\\python.exe scripts/ablate_tier0.py --extract   # ~15 ph: Tier 0 + YOLO moi khung, 55 video -> CSV
    .\\.venv\\Scripts\\python.exe scripts/ablate_tier0.py              # mo phong cac phuong an tren CSV (vai giay)

Moi khung (15 khung/giay, rong 640 px nhu app) cua moi video usable trong DATA/video_manifest.csv: gia tri THO
4 nhanh Tier 0 (chuyen dong, mau lua, mau khoi, nhap nhay, diem CNN), che do hong ngoai, va YOLO co box khong
(YOLO chay MOI khung de biet Tier 0 da bo lo box nao).

Chi so cho moi phuong an:
  - danh thuc: % khung chay YOLO (thap = tiet kiem)
  - giu box:   % khung CO box YOLO duoc Tier 0 danh thuc (phai ~100% tren video lua that - khong duoc bo sot)
Ket qua: runs/eval/tier0_ablation/raw.csv + summary.md
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from firesmoke.camera.rtsp_client import looks_infrared  # noqa: E402
from firesmoke.config import load_config  # noqa: E402
from firesmoke.evaluation.system_eval import category_of  # noqa: E402

OUT = ROOT / "runs" / "eval" / "tier0_ablation"


def extract() -> None:
    from run_pipeline import build_components, default_model_name, model_path
    from tier2_demo import frames

    app_cfg = load_config("app")
    gate, detector, _ = build_components(app_cfg, model_path(default_model_name(app_cfg), app_cfg), 0.25, "simple")
    with (ROOT / "DATA" / "video_manifest.csv").open(encoding="utf-8-sig") as fh:
        videos = [r for r in csv.DictReader(fh) if r["usable"] == "1"]
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for k, v in enumerate(videos, 1):
        gate.reset()
        for fr, t in frames(ROOT / v["path"], 15.0, 640):
            r = gate.process(fr)
            dets = detector.detect(fr)
            rows.append({"video": Path(v["path"]).name, "category": category_of(v), "expected": v["expected"],
                         "split": v["split"], "t": round(t, 3), "ir": int(looks_infrared(fr)),
                         "motion": r.motion_ratio, "fire_color": r.fire_color_ratio, "smoke_color": r.smoke_color_ratio,
                         "flicker_hz": r.flicker_hz, "cnn": r.cnn_score,
                         "yolo_fire": int(any(d.cls_name == "fire" for d in dets)), "yolo_any": int(bool(dets))})
        print(f"[{k}/{len(videos)}] {Path(v['path']).name[:50]}", flush=True)
    pd.DataFrame(rows).to_csv(OUT / "raw.csv", index=False)
    print(f"XONG -> {OUT / 'raw.csv'}")


def branches(df: pd.DataFrame, cfg0: dict) -> dict[str, pd.Series]:
    """Ket qua True/False tung nhanh theo dung nguong trong configs/cascade.yaml."""
    cm = cfg0["color_mask"]
    return {
        "motion": df["motion"] >= cfg0["frame_diff"]["min_changed_area_ratio"],
        "fire_color": df["fire_color"] >= cm["fire_area_ratio_threshold"],
        "smoke_color": df["smoke_color"] >= cm["smoke_area_ratio_threshold"],
        "flicker": df["flicker_hz"].between(cfg0["coarse_flicker"]["min_freq_hz"], cfg0["coarse_flicker"]["max_freq_hz"]),
        "cnn": df["cnn"] >= cfg0["tiny_cnn"]["decision_threshold"],
    }


def variants(b: dict[str, pd.Series], ir: pd.Series) -> dict[str, pd.Series]:
    return {
        "V0 hien tai: chuyen dong | mau lua | mau khoi | nhap nhay | CNN": b["motion"] | b["fire_color"] | b["smoke_color"] | b["flicker"] | b["cnn"],
        "V1 bo mau khoi": b["motion"] | b["fire_color"] | b["flicker"] | b["cnn"],
        "V2 bo mau khoi + nhap nhay": b["motion"] | b["fire_color"] | b["cnn"],
        "V3 chi mau lua | CNN": b["fire_color"] | b["cnn"],
        "V4 theo che do: mau -> mau lua | CNN ; hong ngoai -> chuyen dong | nhap nhay | CNN":
            (~ir & (b["fire_color"] | b["cnn"])) | (ir & (b["motion"] | b["flicker"] | b["cnn"])),
        "V5 theo che do: mau -> mau lua | CNN | chuyen dong ; hong ngoai -> chuyen dong | CNN":
            (~ir & (b["fire_color"] | b["cnn"] | b["motion"])) | (ir & (b["motion"] | b["cnn"])),
    }


def summarize() -> None:
    df = pd.read_csv(OUT / "raw.csv")
    cfg0 = load_config("cascade")["tier0_edge_gate"]
    b = branches(df, cfg0)
    ir = df["ir"].astype(bool)
    L = [f"# Ablation Tier 0 — {len(df)} khung, {df['video'].nunique()} video", "",
         "Nhánh kích hoạt (% khung): " + ", ".join(f"{k} {100 * v.mean():.0f}%" for k, v in b.items()), ""]
    fire = df["expected"] == "danger"
    L += ["| Phương án | Đánh thức YOLO (mọi video) | Đánh thức (video nhiễu) | Giữ box — video lửa thật | Giữ box lửa (`fire`) — video lửa | Giữ box — video nhiễu |",
          "|---|---|---|---|---|---|"]
    res = {}
    for name, w in variants(b, ir).items():
        keep = lambda m: 100 * (w & m).sum() / max(m.sum(), 1)   # noqa: E731
        any_box, fire_box = df["yolo_any"] == 1, df["yolo_fire"] == 1
        res[name] = w
        L.append(f"| {name} | {100 * w.mean():.1f}% | {100 * w[~fire].mean():.1f}% | {keep(any_box & fire):.2f}% | "
                 f"{keep(fire_box & fire):.2f}% | {keep(any_box & ~fire):.1f}% |")
    L += ["", "## Đánh thức YOLO theo loại cảnh (%)", "",
          "| Loại | khung | " + " | ".join(n.split(" ")[0] for n in res) + " |", "|---|---|" + "---|" * len(res)]
    for cat, g in df.groupby("category"):
        L.append(f"| {cat} | {len(g)} | " + " | ".join(f"{100 * w[g.index].mean():.0f}" for w in res.values()) + " |")
    L += ["", "## Box bị bỏ lỡ trên video lửa thật (số khung có box nhưng không được đánh thức)", "",
          "| Video | khung có box | " + " | ".join(n.split(" ")[0] for n in res) + " |", "|---|---|" + "---|" * len(res)]
    for vid, g in df[fire].groupby("video"):
        m = g["yolo_any"] == 1
        L.append(f"| {vid} | {int(m.sum())} | " + " | ".join(str(int((m & ~w[g.index]).sum())) for w in res.values()) + " |")
    (OUT / "summary.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L[:12]).encode("ascii", "replace").decode())
    print(f"-> {OUT / 'summary.md'}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--extract", action="store_true")
    a = p.parse_args()
    if a.extract:
        extract()
    summarize()


if __name__ == "__main__":
    main()
