"""Chuyen trong so F1 (yolo26m) sang kien truc chinh cho bai toan chay (configs/models/yolo26m-firep2.yaml).

    python scripts/tier1/18_transplant.py --src ../firesmoke_data/work/runs/F1_yolo26m/weights/best.pt \
        --cfg configs/models/yolo26m-firep2.yaml --out ../firesmoke_data/work/weights/firep2_from_F1.pt

Chep THEO VAI TRO (nhanh P2 chen them lam lech so thu tu lop o neck). Duong chinh P3/P4/P5 giu nguyen yolo26m
nen moi lop cua F1 deu co cho; chi nhanh P2 (lop 17-19 + tang cuoi cua Detect) va SimAM (khong tham so) la moi.
Ghi chu 07/10/2026: da thu thay Conv 3x3 s2 bang SCDown (YOLOv10) va chung cat tung lop -> sai so tuong doi
1.17-1.48 (SCDown dung 1 phep tron kenh cho ca 9 vi tri, Conv da hoc dung 9 phep rieng) -> bo phuong an do.
"""
from __future__ import annotations

import argparse
import re
import sys
from copy import deepcopy
from datetime import datetime
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import resolve  # noqa: E402
from pv2.tier1.custom_modules import register  # noqa: E402

# lop F1 -> lop moi cung vai tro (0-16 giu nguyen; 17..22 -> 20..25)
LAYER_MAP = {**{i: i for i in range(17)}, **{i: i + 3 for i in range(17, 23)}}
SRC_DETECT, DST_DETECT, LEVEL_SHIFT = 23, 26, 0  # Detect F1 (P3,P4,P5) -> tang 0..2 cua Detect moi (3 = P2)


def map_key(k: str) -> str | None:
    m = re.match(r"model\.(\d+)\.(.*)", k)
    li, rest = int(m.group(1)), m.group(2)
    if li == SRC_DETECT:
        rest = re.sub(r"^((?:one2one_)?cv[23])\.(\d+)\.",
                      lambda g: f"{g.group(1)}.{int(g.group(2)) + LEVEL_SHIFT}.", rest)
        return f"model.{DST_DETECT}.{rest}"
    return f"model.{LAYER_MAP[li]}.{rest}" if li in LAYER_MAP else None


def transplant(src_sd: dict, dst_sd: dict) -> tuple[dict, list[str]]:
    out, dropped = {}, []
    for k, v in src_sd.items():
        k2 = map_key(k)
        if k2 in dst_sd and dst_sd[k2].shape == v.shape:
            out[k2] = v
        else:
            dropped.append(k)
    return out, dropped


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--cfg", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    register()
    from ultralytics import YOLO
    src = YOLO(str(resolve(args.src))).model
    dst = YOLO(str(resolve(args.cfg))).model
    dst.names = src.names
    sd = dst.state_dict()
    moved, dropped = transplant(src.state_dict(), sd)
    dst.load_state_dict({**sd, **moved})
    n_all, n_mv = sum(v.numel() for v in sd.values()), sum(v.numel() for v in moved.values())
    n_drop = sum(src.state_dict()[k].numel() for k in dropped)
    print(f"[chep] {len(moved)}/{len(sd)} tensor, {n_mv / 1e6:.2f}M / {n_all / 1e6:.2f}M tham so moi ({100 * n_mv / n_all:.0f}%)")
    print(f"[F1 bo lai] {len(dropped)} tensor, {n_drop / 1e6:.3f}M tham so:", sorted({'.'.join(k.split('.')[:3]) for k in dropped}))
    print("[moi hoc tu dau] lop", sorted({int(k.split('.')[1]) for k in sd if k not in moved}))
    out = resolve(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"model": deepcopy(dst).half(), "date": datetime.now().isoformat(), "train_args": {},
                "note": f"transplant {args.src} -> {args.cfg}"}, out)
    print(f"[ok] {out}")


if __name__ == "__main__":
    main()
