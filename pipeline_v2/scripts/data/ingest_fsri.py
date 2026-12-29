"""Nap video thi nghiem chay nha that UL FSRI (raw/fsri, nhieu camera ghep luoi) + gan nhan gia QUA BAM THOI GIAN.

    python scripts/data/ingest_fsri.py --config configs/pipeline_real.yaml --weights <F1 best.pt>

- Tu tim luoi camera (nen toi giua cac o) va bo o CAMERA NHIET (chu nhiet do mau xanh la).
- Vai tro theo raw/fsri/sources.csv: `train` -> gan nhan gia; `val` -> chi luu bo cuc o (de cat khi do);
  KHONG BAO GIO nap Ranch exp 6 (= video thu experiment6_cat_vung1).
- Nhan gia: F1 du doan 1 khung/giay moi o (conf rat thap) -> FireTracker (pv2/tier2/fire_track.py) voi
  tieu chi CHAT hon luc bao chay: track can >= 3 box >= 0.5 trong 10 s. Box diem THAP nam tren track da xac
  nhan duoc NANG thanh nhan -> day chinh la nhan cho lua bi che / mo ma teacher chi thay lo mo.
  Khung khong co track xac nhan -> LOAI (khong gan nen). Khung gan trung khung truoc cung o -> bo bot.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import P, get_config, resolve  # noqa: E402
from pv2.common.boxes import Det, write_yolo_labels
from pv2.data.label_clean import clean_label_path
from pv2.data.phash import hamming, phash
from pv2.tier2.fire_track import FireTracker, TrackCfg

LABEL_CFG = dict(high=0.5, low=0.05, confirm_n=3, confirm_s=10.0, hold_s=15.0, tent_hold_s=5.0)


def _runs(v: np.ndarray, min_len: int) -> list[tuple[int, int]]:
    out, s = [], None
    for i, x in enumerate(list(v) + [False]):
        if x and s is None:
            s = i
        elif not x and s is not None:
            if i - s >= min_len:
                out.append((s, i))
            s = None
    return out


def find_tiles(video: str, n_samples: int = 6) -> list[tuple[float, float, float, float]]:
    """O camera = vung KHONG toi lien tuc (nen giua cac o gan den). Tra ve [(x,y,w,h) ti le]."""
    cap = cv2.VideoCapture(video)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    acc = None
    for k in range(n_samples):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(n * (0.1 + 0.8 * k / n_samples)))
        ok, f = cap.read()
        if not ok:
            continue
        m = (cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) > 45).astype(np.float32)
        acc = m if acc is None else acc + m
    acc /= n_samples
    h, w = acc.shape
    # Vung lien thong hinh chu nhat dac co kich co 1 o camera (~0.21w x 0.26h). Loai logo (hinh tron:
    # do dac thap), chu tieu de (det, thap). Bo cuc khac nhau giua 2 nha (Ranch hang 3 chi co 2 camera).
    m = (acc > 0.3).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    n, _, stats, _ = cv2.connectedComponentsWithStats(m)
    tiles = []
    for x, y, bw, bh, area in stats[1:]:
        if 0.15 * w <= bw <= 0.26 * w and 0.17 * h <= bh <= 0.32 * h and area / (bw * bh) > 0.9:
            tiles.append((x / w, y / h, bw / w, bh / h))
    return sorted(tiles, key=lambda t: (round(t[1], 1), t[0]))


def crop(f: np.ndarray, t) -> np.ndarray:
    h, w = f.shape[:2]
    x, y, cw, ch = t
    m = 3  # bo vien
    # .copy(): lat cat numpy giu song CA khung 1080p goc -> ro bo nho (do 06/10/2026: 23 GB)
    return f[int(y * h) + m:int((y + ch) * h) - m, int(x * w) + m:int((x + cw) * w) - m].copy()


def is_thermal(video: str, tile, n_samples: int = 6) -> bool:
    cap = cv2.VideoCapture(video)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    frac = []
    for k in range(n_samples):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(n * (0.1 + 0.8 * k / n_samples)))
        ok, f = cap.read()
        if ok:
            c = crop(f, tile).astype(np.int16)
            b, g, r = c[..., 0], c[..., 1], c[..., 2]
            frac.append(np.mean((g > 170) & (r < 110) & (b < 110)))  # chu nhiet do xanh la
    return float(np.mean(frac)) > 0.002


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--weights", required=True)
    ap.add_argument("--imgsz", type=int, default=960)
    ap.add_argument("--fps", type=float, default=1.0)
    ap.add_argument("--dedup", type=int, default=4)
    ap.add_argument("--max-per-tile", type=int, default=300)
    ap.add_argument("--only", nargs="*", help="chi xu ly cac file nay (moi video 1 tien trinh -> giai phong bo nho)")
    ap.add_argument("--merge", action="store_true", help="chi gop danh sach tu cac khung da ghi + bo cuc")
    args = ap.parse_args()
    cfg = get_config(args.config)
    raw = resolve(cfg["paths"]["raw"]) / "fsri"
    frames_dir, root = P(cfg, "frames"), P(cfg, "labels_clean")
    rows = list(csv.DictReader(open(raw / "sources.csv", encoding="utf-8")))
    if args.merge:
        merge(cfg, raw, rows, frames_dir, root)
        return
    if args.only:
        rows = [r for r in rows if r["file"] in args.only]
    layout, written = {}, []
    from ultralytics import YOLO
    model = YOLO(str(resolve(args.weights)))
    for r in rows:
        v = raw / r["file"]
        if not v.exists():
            print(f"[bo qua] chua co {v.name}")
            continue
        assert not (r["house"] == "ranch" and r["experiment"] == "6"), "Ranch exp 6 la video THU"
        tiles = find_tiles(str(v))
        info = [{"tile": i, "box": t, "thermal": is_thermal(str(v), t)} for i, t in enumerate(tiles)]
        layout[r["file"]] = {"role": r["role"], "tiles": info}
        print(f"[{r['file']}] {len(tiles)} o, nhiet: {[x['tile'] for x in info if x['thermal']]}", flush=True)
        if r["role"] != "train":
            continue
        rgb = [x for x in info if not x["thermal"]]
        cap = cv2.VideoCapture(str(v))
        fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
        step = max(1, int(round(fps / args.fps)))
        dets = defaultdict(list)   # o -> [(t, [Det])]
        hashes = defaultdict(dict)
        i, buf = 0, []

        def flush():
            imgs = [b[2] for b in buf]
            for (tid, t, _), res in zip(buf, model.predict(imgs, imgsz=args.imgsz, conf=0.03, verbose=False,
                                                           stream=True)):
                b = res.boxes
                dets[tid].append((t, [Det(int(c), *xy, s) for c, s, xy in
                                      zip(b.cls.tolist(), b.conf.tolist(), b.xyxyn.tolist())]))
            buf.clear()

        while True:  # luot 1: du doan + pHash (khong ghi anh)
            ok, f = cap.read()
            if not ok:
                break
            if i % step == 0:
                t = round(i / fps, 2)
                for x in rgb:
                    c = crop(f, x["box"])
                    hashes[x["tile"]][t] = phash(c)
                    buf.append((x["tile"], t, c))
                if len(buf) >= 16:
                    flush()
            i += 1
        if buf:
            flush()
        chosen = defaultdict(dict)  # o -> {t: [box nhan gia]}
        for tid, seq in dets.items():
            trackers = {c: FireTracker(TrackCfg(**LABEL_CFG, classes=(c,))) for c in (0, 1)}
            last_h = None
            for t, ds in sorted(seq, key=lambda x: x[0]):
                boxes = []
                for trk in trackers.values():
                    _, alive = trk.update(t, ds)
                    boxes += [tr.box for tr in alive if tr.last == t]  # chi box co bang chung tai khung nay
                if not boxes:
                    continue
                h = hashes[tid][t]
                if last_h is not None and hamming(h, last_h) <= args.dedup:
                    continue
                last_h = h
                chosen[tid][t] = boxes
            if len(chosen[tid]) > args.max_per_tile:  # lay deu theo thoi gian
                ks = sorted(chosen[tid])
                keep = set(ks[j] for j in np.linspace(0, len(ks) - 1, args.max_per_tile).astype(int))
                chosen[tid] = {k: chosen[tid][k] for k in keep}
        # luot 2: ghi khung da chon
        want = {(tid, t) for tid, d in chosen.items() for t in d}
        cap = cv2.VideoCapture(str(v))
        i = 0
        stem = Path(r["file"]).stem
        while True:
            ok, f = cap.read()
            if not ok:
                break
            if i % step == 0:
                t = round(i / fps, 2)
                for x in rgb:
                    if (x["tile"], t) in want:
                        vid = f"fsri__{stem}__cam{x['tile']:02d}"
                        dst = frames_dir / vid / f"{vid}__t{t:08.2f}.jpg"
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        cv2.imwrite(str(dst), crop(f, x["box"]), [cv2.IMWRITE_JPEG_QUALITY, 92])
                        write_yolo_labels(clean_label_path(dst, root, "train"), chosen[x["tile"]][t])
                        written.append(dst)
            i += 1
        n_fire = sum(1 for d in chosen.values() for bs in d.values() for b in bs if b.cls == 0)
        n_smoke = sum(1 for d in chosen.values() for bs in d.values() for b in bs if b.cls == 1)
        print(f"  -> {sum(len(d) for d in chosen.values())} khung nhan gia (box lua {n_fire}, khoi {n_smoke})", flush=True)
    for name, lay in layout.items():
        (raw / f"layout_{Path(name).stem}.json").write_text(json.dumps(lay, indent=1), encoding="utf-8")
    print(f"[ok] {len(written)} khung ghi", flush=True)


def merge(cfg, raw, rows, frames_dir, root) -> None:
    """Gop: moi khung da ghi cua video `train` co file nhan sach -> lists/fsri_pseudo_train.txt."""
    out = []
    for r in rows:
        if r["role"] != "train":
            continue
        for d in sorted(frames_dir.glob(f"fsri__{Path(r['file']).stem}__cam*")):
            out += [p for p in sorted(d.glob("*.jpg")) if clean_label_path(p, root, "train").exists()]
    lst = P(cfg, "work") / "lists" / "fsri_pseudo_train.txt"
    lst.write_text("".join(f"{p}\n" for p in out), encoding="utf-8")
    print(f"[gop] {len(out)} khung -> {lst}")


if __name__ == "__main__":
    main()
