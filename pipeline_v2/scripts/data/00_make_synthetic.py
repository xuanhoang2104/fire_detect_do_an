"""Sinh du lieu TONG HOP nho de chay thu toan bo pipeline (khong phai du lieu that).

    python scripts/data/00_make_synthetic.py            # -> work_synth/ + work_synth/pipeline_synth.yaml
    python scripts/data/01_ingest.py --config work_synth/pipeline_synth.yaml
    ...

Video gia lap dung cac dac tinh docs/01 mo ta: lua = dom cam nhap nhay ngau nhien va lon dan;
LED = dom do dung yen; nang rem = vung sang doi cham; nhang = dau do nho + soi khoi xam troi cham.
Chi de kiem tra code chay dung va dung dinh dang — KHONG dung so lieu tu day cho bao cao.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

import cv2
import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import ROOT, load_config  # noqa: E402

OUT = ROOT / "work_synth"
W, H, FPS, SEC = 320, 180, 10, 12


def background(rng: np.random.Generator, w: int = W, h: int = H) -> np.ndarray:
    base = np.full((h, w, 3), rng.integers(40, 90), np.uint8)
    cv2.rectangle(base, (int(w * 0.6), int(h * 0.2)), (int(w * 0.9), int(h * 0.9)), (70, 60, 50), -1)  # tu
    cv2.rectangle(base, (0, int(h * 0.8)), (w, h), (60, 70, 80), -1)                                     # san
    return base


def noisy(img: np.ndarray, rng: np.random.Generator, sigma: float = 4.0) -> np.ndarray:
    return np.clip(img.astype(np.float32) + rng.normal(0, sigma, img.shape), 0, 255).astype(np.uint8)


def draw_fire(img: np.ndarray, cx: float, cy: float, r: float, flick: float) -> tuple[float, float, float, float]:
    h, w = img.shape[:2]
    rx, ry = max(2, int(r * (0.8 + 0.4 * flick))), max(3, int(r * 1.6 * (0.8 + 0.4 * flick)))
    cv2.ellipse(img, (int(cx), int(cy)), (rx, ry), 0, 0, 360, (0, 90 + int(60 * flick), 255), -1)
    cv2.ellipse(img, (int(cx), int(cy + ry * 0.3)), (max(1, rx // 2), max(1, ry // 2)), 0, 0, 360, (120, 230, 255), -1)
    return (cx - rx) / w, (cy - ry) / h, (cx + rx) / w, (cy + ry) / h


def draw_smoke(img: np.ndarray, cx: float, cy: float, r: float, alpha: float = 0.5) -> tuple[float, float, float, float]:
    h, w = img.shape[:2]
    over = img.copy()
    cv2.ellipse(over, (int(cx), int(cy)), (int(r * 1.5), int(r)), 0, 0, 360, (170, 170, 170), -1)
    cv2.addWeighted(over, alpha, img, 1 - alpha, 0, img)
    return (cx - 1.5 * r) / w, (cy - r) / h, (cx + 1.5 * r) / w, (cy + r) / h


def yolo_line(cls: int, box) -> str:
    x1, y1, x2, y2 = [float(np.clip(v, 0, 1)) for v in box]
    return f"{cls} {(x1 + x2) / 2:.6f} {(y1 + y2) / 2:.6f} {x2 - x1:.6f} {y2 - y1:.6f}"


def make_labeled(rng: np.random.Generator) -> Path:
    root = OUT / "data" / "processed" / "final"
    plan = {"dfire": {"train": 40, "test": 12}, "home_fire": {"train": 16, "valid": 6, "test": 6},
            "indoor_fire_smoke": {"train": 16, "valid": 6, "test": 6}}
    for src, splits in plan.items():
        for split, n in splits.items():
            (root / split / "images").mkdir(parents=True, exist_ok=True)
            (root / split / "labels").mkdir(parents=True, exist_ok=True)
            for i in range(n):
                img = background(rng, 320, 240)
                lines = []
                kind = rng.integers(0, 4)  # 0 nen, 1 lua, 2 khoi, 3 ca hai
                if kind in (1, 3):
                    r = rng.uniform(4, 30) if src != "dfire" else rng.uniform(3, 10)  # D-Fire: lua nho/xa
                    lines.append(yolo_line(0, draw_fire(img, rng.uniform(40, 280), rng.uniform(60, 200), r, rng.random())))
                if kind in (2, 3):
                    lines.append(yolo_line(1, draw_smoke(img, rng.uniform(60, 260), rng.uniform(40, 120), rng.uniform(12, 35))))
                name = f"{src}__{split}_{i:04d}"
                cv2.imwrite(str(root / split / "images" / f"{name}.jpg"), noisy(img, rng))
                (root / split / "labels" / f"{name}.txt").write_text("\n".join(lines) + ("\n" if lines else ""))
    return root


def write_video(path: Path, frames: list[np.ndarray]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    vw = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    for f in frames:
        vw.write(f)
    vw.release()


def fire_video(rng, night: bool = False, grow: float = 1.2) -> list[np.ndarray]:
    bg = background(rng)
    cx, cy = rng.uniform(60, 200), rng.uniform(110, 140)
    frames = []
    for k in range(FPS * SEC):
        t = k / FPS
        img = bg.copy()
        flick = 0.5 + 0.35 * np.sin(2 * np.pi * 4.0 * t + rng.uniform(-0.6, 0.6)) + 0.15 * rng.standard_normal()
        draw_fire(img, cx, cy, 6 + grow * t, float(np.clip(flick, 0, 1)))
        if t > 4:
            draw_smoke(img, cx, cy - 25 - 2 * t, 8 + t, 0.35)
        img = noisy(img, rng)
        if night:
            img = cv2.cvtColor(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
        frames.append(img)
    return frames


def led_video(rng) -> list[np.ndarray]:
    bg = background(rng)
    cv2.circle(bg, (int(rng.uniform(40, 280)), int(rng.uniform(40, 140))), 5, (20, 20, 250), -1)
    return [noisy(bg, rng, 3.0) for _ in range(FPS * SEC)]


def sun_video(rng) -> list[np.ndarray]:
    bg = background(rng)
    frames = []
    for k in range(FPS * SEC):
        img = bg.copy()
        level = 0.6 + 0.2 * np.sin(2 * np.pi * 0.05 * k / FPS)
        over = img.copy()
        cv2.rectangle(over, (20, 10), (140, 150), (150, 220, 255), -1)
        cv2.addWeighted(over, level, img, 1 - level, 0, img)
        frames.append(noisy(img, rng, 3.0))
    return frames


def incense_video(rng) -> list[np.ndarray]:
    bg = background(rng)
    x, y = rng.uniform(80, 240), 130
    cv2.circle(bg, (int(x), int(y)), 2, (40, 120, 255), -1)
    frames = []
    for k in range(FPS * SEC):
        img = bg.copy()
        for j in range(4):
            yy = y - 10 - ((k * 1.5 + j * 15) % 60)
            draw_smoke(img, x + 4 * np.sin(0.3 * k / FPS + j), yy, 4, 0.25)
        frames.append(noisy(img, rng, 3.0))
    return frames


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    rng = np.random.default_rng(0)
    labeled = make_labeled(rng)
    data = OUT / "data"
    for i in range(3):
        write_video(data / "positives" / "real_fire" / f"lua_ngay_{i}.mp4", fire_video(rng))
    write_video(data / "positives" / "real_fire_night" / "lua_dem_0.mp4", fire_video(rng, night=True))
    for i in range(2):
        write_video(data / "hard_negatives" / "red_led_light" / f"led_{i}.mp4", led_video(rng))
        write_video(data / "hard_negatives" / "sunlight_curtain" / f"nang_{i}.mp4", sun_video(rng))
        write_video(data / "hard_negatives" / "incense_altar" / f"nhang_{i}.mp4", incense_video(rng))

    cfg = load_config("pipeline_v2")
    w = OUT / "work"
    cfg["paths"] = {"repo_data": str(data), "labeled_dataset": str(labeled), "work": str(w),
                    "frames": str(w / "frames"), "manifest": str(w / "manifest.csv"), "lists": str(w / "lists" / "base"),
                    "pseudo": str(w / "pseudo"), "review": str(w / "review"), "pseudo_ir": str(w / "pseudo_ir"),
                    "logs": str(w / "video_logs"), "results": str(w / "results")}
    cfg["ingest"]["video_sources"] = [{"root": str(data / "hard_negatives"), "source": "self_recorded"},
                                      {"root": str(data / "positives"), "source": "self_recorded"}]
    cfg["ingest"]["image_sources"] = []
    cfg["ingest"]["holdout_patterns"] = []
    cfg["ingest"]["split_fractions"] = {"train": 0.6, "valid": 0.4}
    cfg["autolabel"]["review_top_n"] = 20
    cfg["tier2"]["cv_folds"] = 3
    cfg["tier2"]["mil"]["epochs"] = 60
    (OUT / "pipeline_synth.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"[synth] du lieu tong hop -> {OUT}")
    print(f"[synth] config -> {OUT / 'pipeline_synth.yaml'}")


if __name__ == "__main__":
    main()
