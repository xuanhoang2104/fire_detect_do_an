"""Thu auto-bbox bang teacher tren DeepQuestAI va do do chinh xac.

    python scripts/tier1/12_autolabel_trial.py --config configs/pipeline_real.yaml \
        --weights ../firesmoke_data/work/runs/R1_teacher_m960/weights/best.pt

DeepQuestAI chi co nhan muc anh (thu muc Fire / Smoke / Neutral), khong co bbox, nen do 2 tang:
1. Tu dong tren toan bo anh, theo tung nguong diem: ti le anh Fire co box fire, anh Smoke co box
   smoke, anh Neutral co box (= bao dong gia / nhan gia sai neu coi la anh nen), nham lop.
   Tach rieng anh gan trung (pHash) voi tap train co bbox: diem tren nhom do bi thoi phong.
2. Chat luong box: luoi anh co ve box (mau phan tang) de nguoi xem cham dung/sai -> `vis/`.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import P, get_config, resolve  # noqa: E402
from pv2.common.boxes import Det
from pv2.data.ingest_videos import IMAGE_EXTS
from pv2.data.leak_filter import near_dup_mask
from pv2.data.phash import phash_file
from pv2.tier1.autolabel.teachers import YoloTeacher

CLASSES = ("Fire", "Smoke", "Neutral")
COLORS = {0: (0, 0, 255), 1: (255, 160, 0)}
NAMES = {0: "fire", 1: "smoke"}


def list_images(root: Path) -> list[tuple[Path, str]]:
    out = []
    for split in sorted(d for d in root.iterdir() if d.is_dir()):
        for c in CLASSES:
            d = split / c
            if d.is_dir():
                out += [(p, c) for p in sorted(d.iterdir()) if p.suffix.lower() in IMAGE_EXTS]
    return out


def image_metrics(rows: list[dict], t: float) -> dict:
    """Chi so muc anh tai nguong t, tach theo thu muc nhan."""
    res = {}
    for c in CLASSES:
        rs = [r for r in rows if r["label"] == c]
        if not rs:
            continue
        fire = [any(d.cls == 0 and d.score >= t for d in r["dets"]) for r in rs]
        smoke = [any(d.cls == 1 and d.score >= t for d in r["dets"]) for r in rs]
        anyb = [f or s for f, s in zip(fire, smoke)]
        n = len(rs)
        res[c] = {"n": n, "co_box": sum(anyb) / n, "co_fire": sum(fire) / n, "co_smoke": sum(smoke) / n,
                  "box_moi_anh": float(np.mean([sum(d.score >= t for d in r["dets"]) for r in rs]))}
    return res


def draw(p: Path, dets: list[Det], t: float, caption: str) -> np.ndarray:
    img = cv2.imread(str(p))
    h, w = img.shape[:2]
    lw = max(2, w // 250)
    for d in dets:
        if d.score < t:
            continue
        c = COLORS[d.cls]
        cv2.rectangle(img, (int(d.x1 * w), int(d.y1 * h)), (int(d.x2 * w), int(d.y2 * h)), c, lw)
        cv2.putText(img, f"{NAMES[d.cls]} {d.score:.2f}", (int(d.x1 * w), max(14, int(d.y1 * h) - 4)),
                    cv2.FONT_HERSHEY_SIMPLEX, max(0.5, w / 900), c, 2)
    tile = cv2.resize(img, (320, 240))
    cv2.putText(tile, caption[:44], (4, 234), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
    return tile


def grid(tiles: list[np.ndarray], cols: int = 4) -> np.ndarray:
    while len(tiles) % cols:
        tiles.append(np.zeros_like(tiles[0]))
    return np.vstack([np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--weights", required=True)
    ap.add_argument("--root", default="../firesmoke_data/raw/deepquest_fire_smoke/FIRE-SMOKE-DATASET")
    ap.add_argument("--imgsz", type=int, default=960)
    ap.add_argument("--no-tta", action="store_true")
    ap.add_argument("--policy-t", type=float, help="nguong ve box (mac dinh autolabel.labels.pos_min_score)")
    ap.add_argument("--thresholds", type=float, nargs="+", default=[0.25, 0.35, 0.5, 0.6])
    ap.add_argument("--n-vis", type=int, default=16, help="so anh moi lop trong luoi kiem bang mat")
    ap.add_argument("--out", help="mac dinh <work>/autolabel_trial")
    args = ap.parse_args()
    cfg = get_config(args.config)
    out = resolve(args.out) if args.out else P(cfg, "work") / "autolabel_trial"
    (out / "vis").mkdir(parents=True, exist_ok=True)
    policy_t = args.policy_t or cfg["autolabel"]["labels"]["pos_min_score"]
    items = list_images(resolve(args.root))
    print(f"[deepquest] {len(items)} anh", {c: sum(1 for _, l in items if l == c) for c in CLASSES}, flush=True)

    # ---- du doan (luu lai de chay lai phan danh gia khong phai suy luan lai)
    cache = out / "preds.json"
    weights = str(resolve(args.weights))
    if cache.exists() and json.loads(cache.read_text(encoding="utf-8")).get("weights") == weights:
        raw = json.loads(cache.read_text(encoding="utf-8"))["preds"]
        print("[du doan] dung lai preds.json")
    else:
        teacher = YoloTeacher(weights, imgsz=args.imgsz, conf=0.05, tta=not args.no_tta, batch=16)
        preds = teacher.predict([p for p, _ in items])
        raw = {str(p): [[d.cls, d.x1, d.y1, d.x2, d.y2, d.score] for d in ds] for (p, _), ds in zip(items, preds)}
        cache.write_text(json.dumps({"weights": weights, "imgsz": args.imgsz, "tta": not args.no_tta,
                                     "preds": raw}), encoding="utf-8")
    rows = [{"path": p, "label": l, "dets": [Det(int(c), x1, y1, x2, y2, s) for c, x1, y1, x2, y2, s in raw[str(p)]]}
            for p, l in items]

    # ---- anh gan trung tap train co bbox (chi so tren nhom nay bi thoi phong)
    idx = P(cfg, "work") / "labeled_index.csv"
    train_list = P(cfg, "work") / "lists" / "clean" / "train.txt"
    train_set = set(train_list.read_text(encoding="utf-8").splitlines()) if train_list.exists() else set()
    ref = []
    if idx.exists():
        with open(idx, encoding="utf-8") as f:
            ref = [int(r["phash"], 16) for r in csv.DictReader(f) if r["ok"] == "1" and r["path"] in train_set]
    hashes = [phash_file(r["path"]) or 0 for r in rows]
    for r, hit in zip(rows, near_dup_mask(hashes, ref, cfg["ingest"].get("leak_max_dist", 6))):
        r["trung_train"] = bool(hit)
    n_dup = sum(r["trung_train"] for r in rows)
    print(f"[trung train] {n_dup}/{len(rows)} anh DeepQuest gan trung anh train co bbox")

    # ---- chi so muc anh
    clean_rows_ = [r for r in rows if not r["trung_train"]]
    report = {"weights": weights, "imgsz": args.imgsz, "tta": not args.no_tta, "n": len(rows),
              "trung_train": n_dup, "policy_t": policy_t, "tat_ca": {}, "khong_trung_train": {}}
    for t in args.thresholds:
        report["tat_ca"][t] = image_metrics(rows, t)
        report["khong_trung_train"][t] = image_metrics(clean_rows_, t)
    print(f"\n{'nguong':>6} | {'Fire: co fire':>14} {'co box':>7} | {'Smoke: co smoke':>15} {'co box':>7} | "
          f"{'Neutral: co box (bao dong gia)':>30}")
    for t in args.thresholds:
        m = report["khong_trung_train"][t]
        print(f"{t:6.2f} | {m['Fire']['co_fire']:14.1%} {m['Fire']['co_box']:7.1%} | "
              f"{m['Smoke']['co_smoke']:15.1%} {m['Smoke']['co_box']:7.1%} | {m['Neutral']['co_box']:30.1%}")
    print("(tren anh KHONG gan trung tap train)")

    # ---- tung anh + luoi kiem bang mat (mau phan tang: co box / khong box)
    with open(out / "per_image.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["path", "label", "trung_train", f"n_fire@{policy_t}", f"n_smoke@{policy_t}", "max_fire", "max_smoke"])
        for r in rows:
            mf = max((d.score for d in r["dets"] if d.cls == 0), default=0.0)
            ms = max((d.score for d in r["dets"] if d.cls == 1), default=0.0)
            w.writerow([r["path"], r["label"], int(r["trung_train"]),
                        sum(d.cls == 0 and d.score >= policy_t for d in r["dets"]),
                        sum(d.cls == 1 and d.score >= policy_t for d in r["dets"]), f"{mf:.3f}", f"{ms:.3f}"])
    rng = random.Random(cfg["seed"])
    by = defaultdict(lambda: defaultdict(list))
    for r in clean_rows_:
        has = any(d.score >= policy_t for d in r["dets"])
        by[r["label"]][has].append(r)
    for c in CLASSES:
        pick_has = by[c][True][:]
        pick_no = by[c][False][:]
        rng.shuffle(pick_has)
        rng.shuffle(pick_no)
        k = args.n_vis * 3 // 4 if c != "Neutral" else args.n_vis // 2
        chosen = pick_has[:k] + pick_no[:args.n_vis - k]
        if chosen:
            tiles = [draw(r["path"], r["dets"], policy_t, f"{c} {Path(r['path']).name}") for r in chosen]
            cv2.imwrite(str(out / "vis" / f"{c}.jpg"), grid(tiles))
    (out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[ok] {out / 'report.json'}\n[ok] {out / 'vis'} (do = fire, xanh = smoke, nguong {policy_t})")


if __name__ == "__main__":
    main()
