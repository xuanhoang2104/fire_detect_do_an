"""Do Tier 0 tiet kiem bao nhieu: ti le khung danh thuc YOLO, do tre, fps, CPU - bat / tat Tier 0.

    .\\.venv\\Scripts\\python.exe scripts/benchmark_tier0.py                      # GPU (neu co)
    $env:CUDA_VISIBLE_DEVICES="-1"; .\\.venv\\Scripts\\python.exe scripts/benchmark_tier0.py --tag cpu   # chi CPU

Moi khung (15 khung/giay, rong 640 px nhu app): do thoi gian Tier 0 VA thoi gian YOLO (YOLO chay MOI khung de
co so do cho ca 2 che do tren cung du lieu):
    bat Tier 0  = gate_ms + yolo_ms neu Tier 0 danh thuc
    tat Tier 0  = yolo_ms moi khung
Them: nhanh nao cua Tier 0 kich hoat (chuyen dong / mau / nhap nhay / CNN), CPU tieu thu (% cua 1 nhan).

Ket qua: runs/eval/tier0_benchmark[_tag]_<YYYYmmdd_HHMM>.json + bang in ra man hinh.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import psutil

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from firesmoke.config import load_config  # noqa: E402
from run_pipeline import build_components, default_model_name, model_path  # noqa: E402
from tier2_demo import frames  # noqa: E402

# 1 video dai dien cho moi loai canh (DATA/video_manifest.csv)
VIDEOS = {
    "nen_ban_tho_IR": "DATA/hard_negatives/altar_night/16_nen_hong-ngoai_khach_dem_canh.mp4",
    "nen_canh_den_mau": "DATA/hard_negatives/altar_night/07_nen_trang_khach_dem_cao.mp4",
    "led_IR": "DATA/hard_negatives/altar_night/10_led-mau_hong-ngoai_khach_dem_cao.mp4",
    "nhang_ngay": "DATA/hard_negatives/incense_altar/05_incense_altar.mp4",
    "led_do_ngay": "DATA/hard_negatives/red_led_light/red.mp4",
    "nang_rem": "DATA/hard_negatives/sunlight_curtain/nang_rem_cua.mp4",
    "khoi_bep": "DATA/hard_negatives/cooking_smoke/01_cooking_smoke.mp4",
    "hoi_nuoc": "DATA/hard_negatives/water_vapor/03_water_vapor.mp4",
    "den_dau": "DATA/hard_negatives/Den_cay.mp4",
    "lua_ngay_giay": "DATA/positives/real_fire/05_giay_hat_bep_ngay_canh.mp4",
    "lua_dem_IR_giay": "DATA/positives/real_fire_night/12_giay_hong-ngoai_khach_toi_canh.mp4",
}
WARMUP = 10   # bo qua N khung dau khi tinh thoi gian (nap model, cache)


def run_video(path: Path, gate, detector, cfg0: dict, fps: float, seconds: float) -> dict:
    gate.reset()
    proc = psutil.Process()
    g_ms, y_ms, trig, branches = [], [], [], {"chuyen_dong": 0, "mau": 0, "nhap_nhay": 0, "cnn": 0}
    cpu0, wall0, n = proc.cpu_times(), time.perf_counter(), 0
    for fr, t in frames(path, fps, 640):
        if t >= seconds:
            break
        t0 = time.perf_counter()
        r = gate.process(fr)
        t1 = time.perf_counter()
        detector.detect(fr)
        t2 = time.perf_counter()
        n += 1
        if n <= WARMUP:
            continue
        g_ms.append((t1 - t0) * 1000)
        y_ms.append((t2 - t1) * 1000)
        trig.append(r.triggered)
        branches["chuyen_dong"] += r.motion_ratio >= cfg0["frame_diff"]["min_changed_area_ratio"]
        branches["mau"] += (r.fire_color_ratio >= cfg0["color_mask"]["fire_area_ratio_threshold"]
                            or r.smoke_color_ratio >= cfg0["color_mask"]["smoke_area_ratio_threshold"])
        branches["nhap_nhay"] += cfg0["coarse_flicker"]["min_freq_hz"] <= r.flicker_hz <= cfg0["coarse_flicker"]["max_freq_hz"]
        branches["cnn"] += r.cnn_score >= cfg0["tiny_cnn"]["decision_threshold"]
    wall, cpu1 = time.perf_counter() - wall0, proc.cpu_times()
    g, y, tr = np.array(g_ms), np.array(y_ms), np.array(trig, dtype=bool)
    on = g + y * tr                      # bat Tier 0: YOLO chi chay khi duoc danh thuc
    m = len(tr)
    return {
        "frames": m, "yolo_ratio": round(float(tr.mean()), 4),
        "gate_ms": round(float(g.mean()), 2), "yolo_ms": round(float(y.mean()), 2),
        "on_ms": round(float(on.mean()), 2), "off_ms": round(float(y.mean()), 2),
        "saving_pct": round(100 * (1 - on.mean() / y.mean()), 1),
        "fps_cap_on": round(1000 / on.mean(), 1), "fps_cap_off": round(1000 / y.mean(), 1),
        "cpu_pct_1core": round(100 * ((cpu1.user - cpu0.user) + (cpu1.system - cpu0.system)) / wall, 1),
        "branch_pct": {k: round(100 * v / max(m, 1), 1) for k, v in branches.items()},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seconds", type=float, default=30.0, help="chi do N giay dau moi video")
    parser.add_argument("--fps", type=float, default=15.0)
    parser.add_argument("--tag", default="", help="them vao ten file ket qua (vd cpu)")
    args = parser.parse_args()

    import torch

    device = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU"
    app_cfg = load_config("app")
    name = default_model_name(app_cfg)
    gate, detector, _ = build_components(app_cfg, model_path(name, app_cfg), 0.25, "simple")
    cfg0 = load_config("cascade")["tier0_edge_gate"]
    print(f"Thiet bi YOLO: {device} | model {name} | {args.fps:g} khung/giay, {args.seconds:g} s dau moi video")

    results = {}
    for cat, rel in VIDEOS.items():
        results[cat] = run_video(ROOT / rel, gate, detector, cfg0, args.fps, args.seconds)
        r = results[cat]
        print(f"{cat:18} YOLO {100 * r['yolo_ratio']:5.1f}% khung | Tier0 {r['gate_ms']:5.1f} ms, YOLO {r['yolo_ms']:6.1f} ms"
              f" | bat {r['on_ms']:6.1f} ms / tat {r['off_ms']:6.1f} ms -> tiet kiem {r['saving_pct']:5.1f}% | CPU {r['cpu_pct_1core']:5.0f}%"
              f" | nhanh: " + " ".join(f"{k} {v:.0f}%" for k, v in r["branch_pct"].items()), flush=True)

    tot = sum(r["frames"] for r in results.values())
    agg = {k: round(sum(r[k] * r["frames"] for r in results.values()) / tot, 2)
           for k in ("yolo_ratio", "gate_ms", "yolo_ms", "on_ms", "off_ms")}
    agg["saving_pct"] = round(100 * (1 - agg["on_ms"] / agg["off_ms"]), 1)
    print(f"\nTONG ({tot} khung): YOLO {100 * agg['yolo_ratio']:.1f}% khung | bat Tier 0 {agg['on_ms']} ms/khung, "
          f"tat {agg['off_ms']} ms/khung -> tiet kiem {agg['saving_pct']}%")
    tag = f"_{args.tag}" if args.tag else ""
    out = ROOT / "runs" / "eval" / f"tier0_benchmark{tag}_{time.strftime('%Y%m%d_%H%M')}.json"
    out.write_text(json.dumps({"device": device, "model": name, "fps": args.fps, "seconds": args.seconds,
                               "videos": VIDEOS, "per_video": results, "total": agg}, indent=1), encoding="utf-8")
    print(f"-> {out}")


if __name__ == "__main__":
    main()
