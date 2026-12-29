"""Nhan GIA cho anh dung mien (images/dom): LLMDet-L (ca anh + 2x2 o neu anh >= 1280), LOC CHAT (chot truoc, 16/10, sau khi
thay thay tren bo do: P .18 @.3 — loi chinh la box vao CHI TIET (tung bong hoa, 1 phan ban tho), sai nhan, trung lap):
  1) diem LLMDet >= --thr; 2) CLIP ViT-L/14 top-1 tren anh cat == nhan LLMDet va p >= --clip_p (box < 24 px: can diem >= .45);
  3) NMS khong theo lop IoU .5; 4) bo box nam >= 70% trong box LON hon CUNG nhan.
  17/10: anh tai theo chuyen muc (fetch_altar_data.py) co "hint" = lop gan nhu chac co -> lop do: LLMDet >= .25, CLIP top-2 va
  p >= .15 (cac lop khac van loc chat). Anh O CAT (_o0.._o3) KHONG chay
thay rieng: nhan = nhan anh goc cat theo o (giu box con >= 50% dien tich trong o) -> nhat quan giua anh goc va o.
Ra: labels/dom/<ten>.txt (YOLO, thu tu lop objclasses.CLASSES) + teacher_raw.json (moi box truoc nguong, de xem lai)."""
import argparse
import json
import os
import sys
import time

import cv2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from objclasses import CLASSES  # noqa: E402
from objlib import PV2, LLMDet, vocab  # noqa: E402
from predict_systems import dedupe  # noqa: E402

os.environ["YOLO_AUTOINSTALL"] = "false"
sys.path.insert(0, PV2)


def clean(img, dets, ctx, clip_p, hint=()):
    """dets [(x1,y1,x2,y2,s,vi)] pixel -> [(x1,y1,x2,y2,s,vi,p_clip)] sau loc 2-4 (xem docstring)."""
    from pv2.common.boxes import Det
    if not dets:
        return []
    if ctx._verifier is None:
        from pv2.tier3.context import ClipVerifier
        ctx._verifier = ClipVerifier(ctx.cfg["verify"], ctx.cfg["vocabulary"], ctx.device)
    H, W = img.shape[:2]
    big = [i for i, d in enumerate(dets) if min(d[2] - d[0], d[3] - d[1]) >= 24]
    probs = dict(zip(big, ctx._verifier.probs(img, [Det(0, d[0] / W, d[1] / H, d[2] / W, d[3] / H) for d in [dets[i] for i in big]])))
    ok = []
    for i, d in enumerate(dets):
        if d[5] not in hint and d[4] < 0.30:
            continue
        if i in probs:
            rank = sorted(probs[i], key=probs[i].get, reverse=True)
            if rank[0] == d[5] and probs[i][d[5]] >= clip_p:
                ok.append(d + (probs[i][d[5]],))
            elif d[5] in hint and d[5] in rank[:2] and probs[i][d[5]] >= 0.15:  # lop GOI Y (anh tai theo chuyen muc): noi long
                ok.append(d + (probs[i][d[5]],))
        elif d[4] >= (0.35 if d[5] in hint else 0.45):
            ok.append(d + (-1.0,))
    ok = dedupe(ok, 0.5)
    out = []
    for d in sorted(ok, key=lambda d: -(d[2] - d[0]) * (d[3] - d[1])):
        inside = False
        for o in out:
            if o[5] != d[5]:
                continue
            ix = max(0, min(d[2], o[2]) - max(d[0], o[0]))
            iy = max(0, min(d[3], o[3]) - max(d[1], o[1]))
            if ix * iy >= 0.7 * (d[2] - d[0]) * (d[3] - d[1]):
                inside = True
                break
        if not inside:
            out.append(d)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="E:/firesmoke_obj/data")
    ap.add_argument("--thr", type=float, default=0.30)
    ap.add_argument("--chunk", type=int, default=48)
    ap.add_argument("--clip_p", type=float, default=0.35)
    a = ap.parse_args()
    while not os.path.exists(f"{a.data}/DOM_READY"):  # 17/10: cho du lieu tho cung (fetch_altar_data + doi ten ASCII) xong
        print("cho DOM_READY ...", flush=True)
        time.sleep(60)
    os.chdir(PV2)
    from pv2.common.boxes import Det
    from pv2.tier3.context import ContextModule, load_cfg
    ctx = ContextModule(load_cfg())
    V = vocab()
    phrases, ph2vi = [], []
    for vi, cat, prompts in V:
        for p in prompts:
            phrases.append(p)
            ph2vi.append(vi)
    teacher = LLMDet(phrases, chunk=a.chunk)
    cls_of = {vi: i for i, (vi, en) in enumerate(CLASSES)}
    index = json.load(open(f"{a.data}/dom_index.json", encoding="utf-8"))
    os.makedirs(f"{a.data}/labels/dom", exist_ok=True)
    raw_path = f"{a.data}/teacher_raw.json"
    raw = json.load(open(raw_path, encoding="utf-8")) if os.path.exists(raw_path) else {}
    bases = [n for n, m in index.items() if "tile" not in m]
    t0 = time.time()
    for k, name in enumerate(bases):
        if name in raw:
            continue
        img = cv2.imread(f"{a.data}/images/dom/{name}.jpg")
        H, W = img.shape[:2]
        dets = teacher.sliced(img, 0.2, grid=(2, 2) if W >= 1280 else None)
        hint = set(index[name].get("hint", []))
        dets = [d[:5] + (ph2vi[d[5]],) for d in dets if d[4] >= (0.25 if ph2vi[d[5]] in hint else a.thr)]
        dets = clean(img, dets, ctx, a.clip_p, hint)
        raw[name] = [[round(d[0], 1), round(d[1], 1), round(d[2], 1), round(d[3], 1), round(d[4], 3), d[5], round(d[6], 3)]
                     for d in dets]
        if k % 20 == 0:
            json.dump(raw, open(raw_path, "w", encoding="utf-8"), ensure_ascii=False)
            print(f"{k}/{len(bases)} {time.time() - t0:.0f}s", flush=True)
    json.dump(raw, open(raw_path, "w", encoding="utf-8"), ensure_ascii=False)
    n_box = 0
    for name, m in index.items():
        base = name if "tile" not in m else name.rsplit("_o", 1)[0]
        keep = raw.get(base, [])
        lines = []
        if "tile" in m:
            x1, y1, x2, y2 = m["tile"]
            tw, th = x2 - x1, y2 - y1
            for r in keep:
                bx1, by1, bx2, by2 = max(r[0], x1), max(r[1], y1), min(r[2], x2), min(r[3], y2)
                if bx2 <= bx1 or by2 <= by1:
                    continue
                if (bx2 - bx1) * (by2 - by1) < 0.5 * (r[2] - r[0]) * (r[3] - r[1]):
                    continue
                lines.append((cls_of[r[5]], (bx1 + bx2) / 2 - x1, (by1 + by2) / 2 - y1, bx2 - bx1, by2 - by1, tw, th))
        else:
            im = cv2.imread(f"{a.data}/images/dom/{name}.jpg")
            Hh, Ww = im.shape[:2]
            for r in keep:
                lines.append((cls_of[r[5]], (r[0] + r[2]) / 2, (r[1] + r[3]) / 2, r[2] - r[0], r[3] - r[1], Ww, Hh))
        with open(f"{a.data}/labels/dom/{name}.txt", "w") as f:
            for c, cx, cy, w, h, Ww, Hh in lines:
                f.write(f"{c} {cx / Ww:.6f} {cy / Hh:.6f} {w / Ww:.6f} {h / Hh:.6f}\n")
        n_box += len(lines)
    print(f"XONG NHAN GIA: {len(index)} anh, {n_box} box (nguong {a.thr})", flush=True)


if __name__ == "__main__":
    main()
