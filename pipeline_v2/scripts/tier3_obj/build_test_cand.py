"""Bo do DO VAT (giu rieng): trich khung tu cac CANH KHONG dung de train, sinh box DE XUAT (LLMDet ca anh + o cat 2x2, YOLOE-26l
640 + 1280) -> gop theo IoU, ve so thu tu + luoi toa do de nguoi/Claude duyet. Ra: <out>/frames/*.jpg, cand.json, review/*.jpg."""
import json
import os
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from objlib import FONT, PV2, VID, LLMDet, grab, vocab  # noqa: E402

os.environ["YOLO_AUTOINSTALL"] = "false"
DATA = "G:/.shortcut-targets-by-id/1SZUQ1V8Xi460VLLE3izF3QmNnTOHE2QJ/uploads/DATA/"
A, B, P = VID + "02 Ezviz Incense~Altar/", VID + "03 Ezviz Burning~Paper/", VID + "01 My Phone Cà~mé~rà/"
# CANH GIU RIENG (khong bao gio vao train): 02/06-11 khach nhin cao, 02/14-18 ban tho trang IR, 03/10-14 khach, 01/01-07 dien thoai,
# DATA: den cay, LED do, nang rem cua.
TEST = [(A + "06_nen_hong-ngoai_khach_dem_cao.mp4", 0.02), (A + "07_nen_trang_khach_dem_cao.mp4", 0.02),
        (A + "07_nen_trang_khach_dem_cao.mp4", 0.6), (A + "08_nen_tu-sang_khach_dem_cao.mp4", 0.02),
        (A + "09_nen_led-mau_hong-ngoai_khach_dem_cao.mp4", 0.02), (A + "11_nen_led-mau_tu-sang_khach_dem_cao.mp4", 0.02),
        (A + "11_nen_led-mau_tu-sang_khach_dem_cao.mp4", 0.6),
        (A + "14_led-mau_hong-ngoai_khach_dem_canh.mp4", 0.02), (A + "17_nhang-nen_hong-ngoai_khach_dem_canh.mp4", 0.5),
        (B + "10_giay_trang_khach_ngay_canh.mp4", 0.02), (B + "11_giay_trang_khach_ngay_canh.mp4", 0.02),
        (B + "12_giay_hong-ngoai_khach_toi_canh.mp4", 0.02), (B + "14_giay_hong-ngoai_khach_toi_canh.mp4", 0.02),
        (P + "01_cooking_smoke.mp4", 0.1), (P + "02_cooking_smoke.mp4", 0.5), (P + "03_water_vapor.mp4", 0.1),
        (P + "04_water_vapor.mp4", 0.5), (P + "05_incense_altar.mp4", 0.1), (P + "06_incense_altar.mp4", 0.5),
        (P + "07_incense_altar.mp4", 0.1),
        (DATA + "hard_negatives/Den_cay.mp4", 0.1), (DATA + "hard_negatives/red_led_light/red.mp4", 0.1),
        (DATA + "hard_negatives/sunlight_curtain/nang_rem_cua.mp4", 0.1), (DATA + "hard_negatives/sunlight_curtain/nang_rem_cua.mp4", 0.7)]


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    i = ix * iy
    return i / max((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i, 1e-9)


def merge(dets, thr=0.6):
    """dets [(x1,y1,x2,y2,s,vi_idx,src)] -> cum box (IoU > thr), moi cum: box diem cao nhat + top nhan."""
    dets = sorted(dets, key=lambda d: -d[4])
    clusters = []
    for d in dets:
        for c in clusters:
            if iou(c["box"], d[:4]) > thr:
                c["labels"].setdefault(d[5], (d[4], d[6]))
                break
        else:
            clusters.append({"box": [float(v) for v in d[:4]], "labels": {d[5]: (d[4], d[6])}})
    return clusters


def render(img, clusters, names, step=100):
    H, W = img.shape[:2]
    k = 2 if W < 1000 else 1
    im = Image.fromarray(cv2.cvtColor(cv2.resize(img, (W * k, H * k)), cv2.COLOR_BGR2RGB))
    d = ImageDraw.Draw(im)
    for x in range(0, W, step):
        d.line([(x * k, 0), (x * k, H * k)], fill=(0, 255, 255), width=1)
        d.text((x * k + 2, H * k - 16), str(x), fill=(0, 255, 255), font=FONT)
    for y in range(0, H, step):
        d.line([(0, y * k), (W * k, y * k)], fill=(0, 255, 255), width=1)
        d.text((2, y * k + 2), str(y), fill=(0, 255, 255), font=FONT)
    pal = [(255, 60, 60), (60, 255, 60), (255, 200, 0), (255, 60, 255), (60, 160, 255)]
    for i, c in enumerate(clusters):
        x1, y1, x2, y2 = [v * k for v in c["box"]]
        col = pal[i % len(pal)]
        d.rectangle([x1, y1, x2, y2], outline=col, width=2)
        top = sorted(c["labels"].items(), key=lambda kv: -kv[1][0])[:2]
        t = f"{i}:" + "/".join(f"{names[l]}" for l, _ in top)
        tb = d.textbbox((x1 + 2, y1 + 2), t, font=FONT)
        d.rectangle(tb, fill=(0, 0, 0))
        d.text((x1 + 2, y1 + 2), t, fill=col, font=FONT)
    out = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)
    Wk = W * k
    if Wk <= 1100:
        return [out]
    return [out[:, : Wk // 2 + 120], out[:, Wk // 2 - 120:]]


def main():
    out = sys.argv[1]
    os.makedirs(f"{out}/frames", exist_ok=True)
    os.makedirs(f"{out}/review", exist_ok=True)
    sys.path.insert(0, PV2)
    os.chdir(PV2)
    from pv2.tier3.context import ContextModule, load_cfg
    V = vocab()
    names = [v[0] for v in V]
    phrases, ph2vi = [], []
    for i, (vi, cat, prompts) in enumerate(V):
        for p in prompts:
            phrases.append(p)
            ph2vi.append(i)
    cfg = load_cfg()
    cfg["verify"]["enabled"] = False
    cfg["detector"]["conf"] = 0.1
    ctx = ContextModule(cfg)
    teacher = LLMDet(phrases)
    cand = {}
    for n, (path, frac) in enumerate(TEST):
        f = grab(path, frac)
        H, W = f.shape[:2]
        fid = f"t{n:02d}_{os.path.basename(path)[:22].replace(' ', '_')}_{int(frac * 100):02d}"
        cv2.imwrite(f"{out}/frames/{fid}.jpg", f, [cv2.IMWRITE_JPEG_QUALITY, 95])
        dets = [d[:5] + (ph2vi[d[5]], "llmdet") for d in teacher.sliced(f, 0.22)]
        for sz in (640, 1280):
            ctx.cfg["detector"]["imgsz"] = sz
            dets += [(b.x1 * W, b.y1 * H, b.x2 * W, b.y2 * H, s, names.index(vi), f"yoloe{sz}") for vi, c, b, s in ctx.detect(f)]
        cl = merge(dets)
        cand[fid] = {"src": path, "frac": frac, "W": W, "H": H,
                     "clusters": [{"box": c["box"], "labels": {names[l]: [round(s, 3), src] for l, (s, src) in c["labels"].items()}}
                                  for c in cl]}
        for h, im in enumerate(render(f, cl, names)):
            cv2.imwrite(f"{out}/review/{fid}_{h}.jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 88])
        print(fid, W, H, "de xuat", len(cl), flush=True)
    json.dump(cand, open(f"{out}/cand.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
