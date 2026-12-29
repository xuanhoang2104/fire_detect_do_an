"""KHAI BAO DO VAT CO DINH cho tung camera / video (docs/31): ban tho, bep, den ban, rem, o cam... — detector do vat chua nhan dung
het (vd tu tho go cham khac, den ban bi goi "ghe"), nguoi dung ve 1 lan khi lap camera; Tier 3 uu tien do vat khai bao.

    python scripts/tier3/33_khai_bao.py --root "G:/.shortcut-targets-by-id/1g9Z3Z6sTe_8UdhTX9V3-bh_N7kUhvkfd/FIRE & SMOKE" [--only 02]

Moi video: hien khung dau (truoc khi co lua) + GOI Y cua detector (khung manh). Trong cua so:
  - keo chuot ve 1 khung quanh do vat -> Enter/Space de nhan khung do; ve tiep khung khac ...; Esc khi xong video nay
  - o cua so dong lenh: go SO cua ten do vat cho tung khung (Enter de bo khung do)
Phim truoc khi ve: K = giu khai bao cu (neu co) va sang video ke, S = bo qua video, Q = thoat.
Ghi: configs/khai_bao/<nhom 2 so>__<ten video>.json  (31_run_hybrid.py --context tu nap).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pv2.tier3.context import ContextModule, load_cfg  # noqa: E402

FONT = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 16)
WIN = "Khai bao do vat - ve khung, Enter de nhan, Esc khi xong"


def draw(frame, boxes, color, label=True, width=2):
    pil = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    dr = ImageDraw.Draw(pil)
    H, W = frame.shape[:2]
    for name, (x1, y1, x2, y2) in boxes:
        dr.rectangle((x1 * W, y1 * H, x2 * W, y2 * H), outline=color, width=width)
        if label:
            dr.text((x1 * W + 3, y1 * H + 2), name, fill=color, font=FONT)
    return cv2.cvtColor(np.asarray(pil), cv2.COLOR_RGB2BGR)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--t", type=float, default=0.5, help="giay lay khung (truoc khi co lua)")
    ap.add_argument("--out-dir", default=str(ROOT / "configs" / "khai_bao"))
    a = ap.parse_args()
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cfg = load_cfg()
    names = [(v["vi"], v.get("cat_khai_bao", v["cat"])) for v in cfg["vocabulary"] if v["vi"] != "người"]
    menu = "  ".join(f"{i + 1}.{n}" for i, (n, _) in enumerate(names))
    ctx = ContextModule(cfg)
    vids = sorted(p for p in Path(a.root).rglob("*.mp4") if p.relative_to(a.root).as_posix().startswith(a.only))
    cv2.namedWindow(WIN, cv2.WINDOW_NORMAL)
    print(__doc__.split("Moi video:")[1].split("Ghi:")[0])
    for k, v in enumerate(vids):
        group = v.relative_to(a.root).as_posix().split("/")[0]
        key = f"{group[:2]}__{v.stem}"
        jp = out / f"{key}.json"
        cap = cv2.VideoCapture(str(v))
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(a.t * (cap.get(cv2.CAP_PROP_FPS) or 15)))
        ok, frame = cap.read()
        if not ok:
            continue
        scale = min(1.0, 1280 / frame.shape[1], 860 / frame.shape[0])
        frame = cv2.resize(frame, (int(frame.shape[1] * scale), int(frame.shape[0] * scale)))
        # goi y = nhan SAU xac minh CLIP (giong ban do Tier 3 dang dung); "*" = CLIP da doi nhan cua detector
        sugg = [(f"{vi}{'*' if tag == 'doi' else ''} {s:.2f}?", (b.x1, b.y1, b.x2, b.y2))
                for vi, cat, b, s, tag in ctx.verify(frame, [d for d in ctx.detect(frame) if d[0] != "người"])]
        old = json.loads(jp.read_text(encoding="utf-8"))["do_vat"] if jp.exists() else []
        view = draw(frame, sugg, (150, 150, 255), width=1)
        view = draw(view, [(f"[KB] {d['vi']}", d["box"]) for d in old], (0, 255, 120), width=3)
        print(f"\n[{k + 1}/{len(vids)}] {group} / {v.name}  — goi y detector (khung tim): {', '.join(s[0] for s in sugg) or 'khong'}"
              + (f"\n   Da khai bao truoc: {', '.join(d['vi'] for d in old)}" if old else ""))
        print("   Bam phim bat ky trong cua so de bat dau ve | K giu khai bao cu | S bo qua | Q thoat", flush=True)
        cv2.imshow(WIN, view)
        key_p = cv2.waitKey(0) & 0xFF
        if key_p in (ord("q"), ord("Q"), 27):
            break
        if key_p in (ord("s"), ord("S")) or (key_p in (ord("k"), ord("K")) and old):
            continue
        rois = cv2.selectROIs(WIN, view, showCrosshair=False, fromCenter=False)
        H, W = frame.shape[:2]
        items = []
        for x, y, w, h in (rois if len(rois) else []):
            print(f"   Khung ({x},{y},{w}x{h}) la gi?  {menu}")
            s = input("   So (Enter = bo khung nay): ").strip()
            if s.isdigit() and 1 <= int(s) <= len(names):
                vi, cat = names[int(s) - 1]
                items.append({"vi": vi, "cat": cat, "box": [x / W, y / H, (x + w) / W, (y + h) / H]})
        if items or not old:
            jp.write_text(json.dumps({"video": str(v), "khung_luc_s": a.t, "do_vat": items}, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"   -> da luu {len(items)} do vat: {jp.name}", flush=True)
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
