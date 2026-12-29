"""Xem tung video da chay qua toan bo he thong (31_run_hybrid.py) de NHOM tu danh gia.

    python scripts/tier2/32_review.py --out E:/firesmoke_tmp/he_loc_review --reviewer Cuong [--start 0] [--only "03"]

Phim (bam trong CUA SO video):
  Enter      luu danh gia + sang video ke tiep        Backspace  quay lai video truoc
  1 / 2 / 3  he thong DUNG / SAI / CHUA CHAC          G          go ghi chu (o cua so dong lenh)
  Space      dung / chay tiep                          A / D      lui / toi 5 giay (hoac phim mui ten)
  R          xem lai tu dau                            Q / Esc    thoat (da luu)
Ket qua: <out>/danh_gia_<reviewer>.csv (moi video 1 dong, ghi de neu danh gia lai).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

LV = {0: "AN TOÀN", 1: "THEO DÕI", 2: "NGHI NGỜ", 3: "NGUY HIỂM"}
RATE = {ord("1"): "dung", ord("2"): "sai", ord("3"): "chua_chac"}
RATE_VI = {"dung": "ĐÚNG", "sai": "SAI", "chua_chac": "CHƯA CHẮC", "": "chưa chấm"}
RATE_COL = {"dung": (60, 200, 90), "sai": (230, 60, 60), "chua_chac": (240, 190, 40), "": (180, 180, 180)}
FONT = "C:/Windows/Fonts/arial.ttf"
WIN = "Danh gia he thong bao chay - bam Enter de sang video ke tiep"
FIELDS = ["thoi_gian", "nguoi_danh_gia", "stt", "nhom", "ten", "ky_vong", "he_thong_muc_cao_nhat", "he_thong_chot_cuoi",
          "lan_dau_nghi_ngo_s", "lan_dau_nguy_hiem_s", "danh_gia", "ghi_chu"]
KEY_LEFT, KEY_RIGHT = (2424832, 65361), (2555904, 65363)


def strip(w: int, lines: list[tuple[str, tuple[int, int, int]]], font) -> np.ndarray:
    h = (font.size + 6) * len(lines) + 6
    pil = Image.new("RGB", (w, h), (20, 20, 20))
    dr = ImageDraw.Draw(pil)
    for i, (txt, col) in enumerate(lines):
        dr.text((8, 4 + i * (font.size + 6)), txt, fill=col, font=font)
    return cv2.cvtColor(np.asarray(pil), cv2.COLOR_RGB2BGR)


def fmt(x):
    return "-" if x is None else f"{x:.1f}s"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="E:/firesmoke_tmp/he_loc_review")
    ap.add_argument("--reviewer", default="nhom")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--only", default="", help="chi xem nhom co ten bat dau bang chuoi nay, vd 03")
    a = ap.parse_args()
    out = Path(a.out)
    man = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    man = [m for m in man if m["nhom"].startswith(a.only)]
    csv_path = out / f"danh_gia_{a.reviewer}.csv"
    rows: dict[str, dict] = {}
    if csv_path.exists():
        with open(csv_path, encoding="utf-8-sig", newline="") as f:
            rows = {r["ten"] + "|" + r["nhom"]: r for r in csv.DictReader(f)}

    def save():
        with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            for r in sorted(rows.values(), key=lambda r: int(r["stt"])):
                w.writerow(r)

    font = ImageFont.truetype(FONT, 17)
    cv2.namedWindow(WIN, cv2.WINDOW_NORMAL)
    i = max(0, a.start)
    print(__doc__.split("Phim")[1].split("Ket qua")[0])
    while 0 <= i < len(man):
        m = man[i]
        key_id = m["ten"] + "|" + m["nhom"]
        prev = rows.get(key_id, {})
        rating, note = prev.get("danh_gia", ""), prev.get("ghi_chu", "")
        lan = m.get("lan_dau") or {}
        print(f"\n[{i + 1}/{len(man)}] {m['nhom']} / {m['ten']}\n   {m['ky_vong']}\n   He thong: cao nhat {LV[m['muc_cao_nhat']]}, "
              f"chot cuoi {LV[m['muc_chot_cuoi']]}, Nghi ngo dau {fmt(lan.get('nghi_ngo'))}, Nguy hiem dau {fmt(lan.get('nguy_hiem'))}"
              + (f"\n   Da cham truoc: {RATE_VI[rating]} {note}" if rating else ""), flush=True)
        cap = cv2.VideoCapture(m["video_ra"])
        fps = cap.get(cv2.CAP_PROP_FPS) or 15.0
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        paused, ended, frame, step = False, False, None, 0
        go = None
        while go is None:
            t0 = time.time()
            if not paused and not ended:
                ok, fr = cap.read()
                if ok:
                    frame = fr
                else:
                    ended = True
            if frame is None:
                go = 1
                break
            pos = cap.get(cv2.CAP_PROP_POS_FRAMES)
            w = frame.shape[1]
            info = [(f"[{i + 1}/{len(man)}] {m['nhom']} / {m['ten']}  ·  {pos / fps:.0f}/{n / fps:.0f}s" + ("  ·  ĐANG DỪNG" if paused else "")
                     + ("  ·  HẾT VIDEO" if ended else ""), (255, 230, 120)),
                    (f"Đánh giá: {RATE_VI[rating]}" + (f" — {note}" if note else ""), RATE_COL[rating]),
                    ("Enter: video kế · 1 Đúng · 2 Sai · 3 Chưa chắc · G: ghi chú", (200, 200, 200)),
                    ("Space: dừng · A/D: ±5s · R: xem lại · Backspace: video trước · Q: thoát", (200, 200, 200))]
            cv2.imshow(WIN, np.vstack([frame, strip(w, info, font)]))
            delay = max(1, int(1000 / fps - (time.time() - t0) * 1000)) if not (paused or ended) else 50
            k = cv2.waitKeyEx(delay)
            if k == -1:
                if cv2.getWindowProperty(WIN, cv2.WND_PROP_VISIBLE) < 1:
                    go = "quit"
                continue
            kc = k & 0xFF
            if kc == 13:
                go = 1
            elif kc == 8:
                go = -1
            elif kc in (ord("q"), ord("Q"), 27):
                go = "quit"
            elif k in RATE or kc in RATE:
                rating = RATE[kc]
            elif kc == ord(" "):
                paused = not paused
            elif kc in (ord("r"), ord("R")):
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ended, paused = False, False
            elif kc in (ord("a"), ord("A")) or k in KEY_LEFT:
                cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, pos - 5 * fps))
                ended = False
            elif kc in (ord("d"), ord("D")) or k in KEY_RIGHT:
                cap.set(cv2.CAP_PROP_POS_FRAMES, min(n - 1, pos + 5 * fps))
            elif kc in (ord("g"), ord("G")):
                note = input("   Ghi chu cho video nay (Enter de luu): ").strip()
        cap.release()
        if rating or note:
            rows[key_id] = {"thoi_gian": datetime.now().isoformat(timespec="seconds"), "nguoi_danh_gia": a.reviewer, "stt": i + 1,
                            "nhom": m["nhom"], "ten": m["ten"], "ky_vong": m["ky_vong"], "he_thong_muc_cao_nhat": LV[m["muc_cao_nhat"]],
                            "he_thong_chot_cuoi": LV[m["muc_chot_cuoi"]], "lan_dau_nghi_ngo_s": fmt(lan.get("nghi_ngo")),
                            "lan_dau_nguy_hiem_s": fmt(lan.get("nguy_hiem")), "danh_gia": rating, "ghi_chu": note}
            save()
            print(f"   -> da luu: {RATE_VI[rating]} {note}", flush=True)
        if go == "quit":
            break
        i += go
    cv2.destroyAllWindows()
    vals = [r["danh_gia"] for r in rows.values()]
    print(f"\nDa cham {len(vals)}/{len(man)} video: DUNG {vals.count('dung')}, SAI {vals.count('sai')}, CHUA CHAC {vals.count('chua_chac')}"
          f"\nFile: {csv_path}")


if __name__ == "__main__":
    sys.exit(main())
