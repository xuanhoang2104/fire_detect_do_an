"""Thay LLMDet-L — LUU BOX THO (17/10/2026): moi box LLMDet >= .2 (ca anh + 2x2 o neu anh >= 1280) kem xac suat CLIP
ViT-L/14 tren anh cat (tren tu vung Tier 3). Bo loc chay rieng, offline (apply_filter.py) -> chinh tham so theo BO DEV ma khong
phai chay lai GPU. Khung video VAL (02/12-13, 03/07-08 — chua bo dev tay) chay TRUOC.
Ra: data/teacher_raw2.json {anh: [[x1,y1,x2,y2, diem_llmdet, nhan, p_clip_nhan, hang_clip_nhan, top1_clip, p_top1], ...]}
(pixel anh goc; p/hang = -1 neu box < 16 px khong chay CLIP)."""
import argparse
import json
import os
import sys
import time

import cv2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from objlib import PV2, LLMDet, vocab  # noqa: E402

os.environ["YOLO_AUTOINSTALL"] = "false"
sys.path.insert(0, PV2)
VAL_KEYS = ("12_nen_tu-sang_khach_dem_canh", "13_nen_led-mau_tu-sang", "07_giay_tu-nhien_cua-bep", "08_giay_tu-nhien_cua-bep")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="E:/firesmoke_obj/data")
    ap.add_argument("--chunk", type=int, default=48)
    a = ap.parse_args()
    while not os.path.exists(f"{a.data}/DOM_READY"):
        time.sleep(60)
    os.chdir(PV2)
    from pv2.common.boxes import Det
    from pv2.tier3.context import ClipVerifier, load_cfg
    cfg = load_cfg()
    V = vocab()
    phrases, ph2vi = [], []
    for vi, cat, prompts in V:
        for p in prompts:
            phrases.append(p)
            ph2vi.append(vi)
    teacher = LLMDet(phrases, chunk=a.chunk)
    clipv = ClipVerifier(cfg["verify"], cfg["vocabulary"])
    index = json.load(open(f"{a.data}/dom_index.json", encoding="utf-8"))
    out_path = f"{a.data}/teacher_raw2.json"
    raw = json.load(open(out_path, encoding="utf-8")) if os.path.exists(out_path) else {}
    bases = [n for n, m in index.items() if "tile" not in m]
    bases.sort(key=lambda n: 0 if any(v in index[n].get("src", "") for v in VAL_KEYS) else 1)
    t0 = time.time()
    for k, name in enumerate(bases):
        if name in raw:
            continue
        img = cv2.imread(f"{a.data}/images/dom/{name}.jpg")
        if img is None:
            continue
        H, W = img.shape[:2]
        dets = [d[:5] + (ph2vi[d[5]],) for d in teacher.sliced(img, 0.2, grid=(2, 2) if W >= 1280 else None)]
        big = [i for i, d in enumerate(dets) if min(d[2] - d[0], d[3] - d[1]) >= 16]
        probs = {}
        for j in range(0, len(big), 64):
            part = big[j:j + 64]
            probs.update(zip(part, clipv.probs(img, [Det(0, dets[i][0] / W, dets[i][1] / H, dets[i][2] / W, dets[i][3] / H)
                                                     for i in part])))
        rows = []
        for i, d in enumerate(dets):
            r = [round(d[0], 1), round(d[1], 1), round(d[2], 1), round(d[3], 1), round(d[4], 3), d[5]]
            if i in probs:
                rank = sorted(probs[i], key=probs[i].get, reverse=True)
                r += [round(probs[i][d[5]], 3), rank.index(d[5]), rank[0], round(probs[i][rank[0]], 3)]
            else:
                r += [-1, -1, "", -1]
            rows.append(r)
        raw[name] = rows
        if k % 25 == 0:
            json.dump(raw, open(out_path, "w", encoding="utf-8"), ensure_ascii=False)
            print(f"{k}/{len(bases)} {time.time() - t0:.0f}s", flush=True)
    json.dump(raw, open(out_path, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"XONG BOX THO: {len(raw)} anh", flush=True)


if __name__ == "__main__":
    main()
