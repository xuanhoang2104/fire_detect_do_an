"""Tao bo khung de NGUOI DUYET gan bbox cho tap kiem dinh "lua bi che" cua Tier 1 (chua co bbox that nao).

    python scripts/data/make_review_occ.py --spec E:/firesmoke_tmp/exp6/val_spec.json \
        --weights ../firesmoke_data/work/runs/F2_occlusion/weights/best.pt@960 \
        --dets-dir E:/firesmoke_tmp/exp6/tune_F2 --out ../firesmoke_data/work/review_occ

- Khung lay tu o bep cac video KIEM DINH (Ranch 8/10/11, dung `crop` trong spec), trong doan co lua.
- Phan tang theo diem lua cao nhat cua detector (box da cache o `--dets-dir`): ~60% "kho" (0.03-0.3: bi che/nho),
  ~25% "de" (>= 0.3), ~15% "khong_thay" (khong co box lua >= 0.03). Cach nhau >= --gap giay trong cung video.
- Ghi anh trich tu video (khong copy raw) + nhan GOI Y (box detector >= --label-th) dinh dang CVAT "YOLO 1.1":
  obj.names, obj.data, train.txt, obj_train_data/*.jpg|*.txt, va review_occ_cvat.zip de import thang vao CVAT.
  meta.csv (file, video, giay, tang, diem) dung cho scripts/tier1/21_eval_occ.py. preview.jpg de kiem tra nhanh.
- Nhom duyet: sua/xoa/them box (lop fire=0, smoke=1), xuat lai YOLO 1.1 -> giai nen vao work/review_occ_done/.
  Cac video nay van la KIEM DINH: khong bao gio dua vao train.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
import zipfile
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import resolve  # noqa: E402
from pv2.tier2.track_eval import crop_frame  # noqa: E402

QUOTA = {"kho": 0.60, "de": 0.25, "khong_thay": 0.15}


def stratum(score: float) -> str:
    return "khong_thay" if score < 0.03 else ("kho" if score < 0.3 else "de")


def select(pool: dict[str, list[tuple[str, float, float]]], n: int, gap: float, seed: int) -> list[tuple]:
    """pool: tang -> [(video, giay, diem)]. Chon theo chi tieu tung tang, cach >= gap giay trong cung video;
    tang thieu thi bu bang tang 'kho' roi cac tang con lai."""
    rng = random.Random(seed)
    taken: dict[str, list[float]] = {}
    out = []

    def ok(v, t):
        return all(abs(t - u) >= gap for u in taken.get(v, []))

    def take(s, k):
        items = pool.get(s, [])[:]
        rng.shuffle(items)
        got = 0
        for v, t, sc in items:
            if got >= k:
                break
            if ok(v, t):
                taken.setdefault(v, []).append(t)
                out.append((v, t, sc, s))
                got += 1
        return got

    want = {s: round(q * n) for s, q in QUOTA.items()}
    short = sum(k - take(s, k) for s, k in want.items())
    for s in ("kho", "de", "khong_thay"):
        if short <= 0:
            break
        short -= take(s, short)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--weights", required=True, help="duong_dan@imgsz (de sinh nhan goi y)")
    ap.add_argument("--dets-dir", required=True, help="box detector da cache cua chinh model nay (de phan tang)")
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--gap", type=float, default=2.0)
    ap.add_argument("--label-th", type=float, default=0.1)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    pos = {v["name"]: v for v in spec["pos"]}
    pool: dict[str, list] = {}
    for name, v in pos.items():
        d = json.loads((Path(args.dets_dir) / f"{name}_dets.json").read_text(encoding="utf-8"))
        for f in d["frames"]:
            if any(a <= f["t"] <= b for a, b in v["fire"]):
                sc = max([x[1] for x in f["dets"] if x[0] == 0], default=0.0)
                pool.setdefault(stratum(sc), []).append((name, f["t"], sc))
    chosen = select(pool, args.n, args.gap, args.seed)
    print("[chon]", {s: sum(1 for c in chosen if c[3] == s) for s in QUOTA}, "/ co san", {s: len(p) for s, p in pool.items()})

    out = resolve(args.out)
    img_dir = out / "obj_train_data"
    img_dir.mkdir(parents=True, exist_ok=True)
    rows, files = [], []
    for name in pos:
        items = sorted((c for c in chosen if c[0] == name), key=lambda c: c[1])
        if not items:
            continue
        cap = cv2.VideoCapture(pos[name]["video"])
        for _, t, sc, s in items:
            cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
            ok, f = cap.read()
            if not ok:
                continue
            fn = f"{name.replace('val__', '')}__t{t:07.2f}.jpg"
            cv2.imwrite(str(img_dir / fn), crop_frame(f, pos[name].get("crop")), [cv2.IMWRITE_JPEG_QUALITY, 95])
            rows.append({"file": fn, "video": name, "giay": t, "tang": s, "diem_lua_max": round(sc, 3)})
            files.append(img_dir / fn)

    from ultralytics import YOLO
    w, _, sz = args.weights.partition("@")
    model = YOLO(str(resolve(w)))
    for i in range(0, len(files), 32):
        batch = files[i:i + 32]
        for p, r in zip(batch, model.predict([str(x) for x in batch], imgsz=int(sz or 960), conf=args.label_th, verbose=False)):
            lines = [f"{int(c)} {x:.6f} {y:.6f} {bw:.6f} {bh:.6f}"
                     for c, (x, y, bw, bh) in zip(r.boxes.cls.tolist(), r.boxes.xywhn.tolist())]
            p.with_suffix(".txt").write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")

    (out / "obj.names").write_text("fire\nsmoke\n", encoding="utf-8")
    (out / "obj.data").write_text("classes = 2\ntrain = data/train.txt\nnames = data/obj.names\nbackup = backup/\n",
                                  encoding="utf-8")
    (out / "train.txt").write_text("".join(f"data/obj_train_data/{p.name}\n" for p in files), encoding="utf-8")
    with open(out / "meta.csv", "w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)
    with zipfile.ZipFile(out / "review_occ_cvat.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for f in ("obj.names", "obj.data", "train.txt"):
            z.write(out / f, f)
        for p in files:
            z.write(p, f"obj_train_data/{p.name}")
            z.write(p.with_suffix(".txt"), f"obj_train_data/{p.stem}.txt")

    tiles = []  # xem nhanh 12 khung + nhan goi y
    for p in random.Random(args.seed).sample(files, min(12, len(files))):
        im = cv2.resize(cv2.imread(str(p)), (320, 240))
        for ln in p.with_suffix(".txt").read_text(encoding="utf-8").split("\n"):
            if ln:
                c, x, y, bw, bh = map(float, ln.split())
                cv2.rectangle(im, (int((x - bw / 2) * 320), int((y - bh / 2) * 240)),
                              (int((x + bw / 2) * 320), int((y + bh / 2) * 240)), (0, 0, 255) if c == 0 else (255, 160, 0), 2)
        tiles.append(im)
    while len(tiles) % 4:
        tiles.append(np.zeros_like(tiles[0]))
    cv2.imwrite(str(out / "preview.jpg"), np.vstack([np.hstack(tiles[i:i + 4]) for i in range(0, len(tiles), 4)]))
    print(f"[ok] {len(files)} khung -> {out} (CVAT: {out / 'review_occ_cvat.zip'})")


if __name__ == "__main__":
    main()
