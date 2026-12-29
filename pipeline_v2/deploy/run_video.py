"""Chay he thong tren 1 hay nhieu video (khong can may chu HTTP) -> JSON ket qua (+ video co chu thich).

    python run_video.py duong/dan/video.mp4 [video2.mp4 ...] --out ket_qua [--khong-ve] [--cpu] [--khong-tier3]

Moi video: <out>/<ten>.json (tom tat, canh bao, dong thoi gian moi 0,5 s) va <out>/<ten>_chu_thich.mp4.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):  # console Windows: in duoc tieng Viet
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

from firesmoke.pipeline import Engine, load_settings, process_video  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("videos", nargs="+")
    ap.add_argument("--out", default="ket_qua")
    ap.add_argument("--config", default=None, help="mac dinh config.yaml cua goi")
    ap.add_argument("--khong-ve", action="store_true", help="khong xuat video chu thich (nhanh hon)")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--khong-tier3", action="store_true", help="tat ngu canh do vat (YOLOE + CLIP) — vd may khong co GPU")
    a = ap.parse_args()
    s = load_settings(a.config)
    if a.khong_tier3:
        s["tier3"]["enabled"] = False
    eng = Engine(s, device="cpu" if a.cpu else None)
    print(f"San sang: {eng.info()}", flush=True)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for v in a.videos:
        stem = Path(v).stem
        res = process_video(eng, v, None if a.khong_ve else out / f"{stem}_chu_thich.mp4", camera_id=stem)
        (out / f"{stem}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        nh = res["lan_dau"].get("nguy_hiem")
        print(f"{stem}: muc cao nhat {res['nhan_muc_cao_nhat']}"
              + (f", Nguy hiem luc {nh:.1f}s" if nh is not None else "")
              + f" | {res['so_khung']} khung / {res['giay_xu_ly']} s"
              + "".join(f"\n   canh bao t={x['t']}s: {x['noi_dung']}" for x in res["canh_bao"]), flush=True)


if __name__ == "__main__":
    main()
