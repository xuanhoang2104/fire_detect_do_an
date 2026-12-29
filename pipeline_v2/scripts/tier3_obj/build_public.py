"""Chon + tai anh CONG KHAI cho tu vung Tier 3: OpenImages V7 (val + test, box nguoi xac minh) va LVIS v1 (anh COCO train2017).
Uu tien lop hiem (chon tham lam tu lop it anh nhat), moi lop toi da --cap anh moi nguon. Bo anh can xoay (OI), bo anh co box
"IsGroupOf" cua lop minh can (con vat chua gan nhan). Anh thu nho canh dai <= 1280. Nhan YOLO theo thu tu CLASSES.
Ra: <out>/images/{oi,lvis}/*.jpg, <out>/labels/{oi,lvis}/*.txt, <out>/public_index.json."""
import argparse
import csv
import json
import os
import random
import sys
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from objclasses import CLASSES, LVIS_MAP, OI_MAP  # noqa: E402

PUB = "E:/firesmoke_obj/public"


def load_oi():
    """-> {image_id: [(cls, x1, y1, x2, y2) chuan hoa]}, {image_id: split}"""
    mid2cls = {}
    names = {r[1]: r[0] for r in csv.reader(open(f"{PUB}/oi/oidv7-class-descriptions-boxable.csv", encoding="utf-8"))}
    for ci, (vi, en) in enumerate(CLASSES):
        for n in OI_MAP.get(vi, []):
            mid2cls[names[n]] = ci
    rot = set()
    for split in ("validation", "test"):
        for r in csv.DictReader(open(f"{PUB}/oi/{split}-images-with-rotation.csv", encoding="utf-8")):
            if r["Rotation"] and float(r["Rotation"] or 0) != 0:
                rot.add(r["ImageID"])
    boxes, split_of, group = defaultdict(list), {}, set()
    for split in ("validation", "test"):
        for r in csv.DictReader(open(f"{PUB}/oi/{split}-annotations-bbox.csv", encoding="utf-8")):
            c = mid2cls.get(r["LabelName"])
            if c is None:
                continue
            iid = r["ImageID"]
            split_of[iid] = split
            if r["IsGroupOf"] == "1":
                group.add(iid)
                continue
            boxes[iid].append((c, float(r["XMin"]), float(r["YMin"]), float(r["XMax"]), float(r["YMax"])))
    bad = rot | group
    return {k: v for k, v in boxes.items() if k not in bad}, split_of


def load_lvis():
    name2cls = {}
    for ci, (vi, en) in enumerate(CLASSES):
        for n in LVIS_MAP.get(vi, []):
            name2cls[n] = ci
    boxes, meta = defaultdict(list), {}
    for f in ("lvis_v1_train.json", "lvis_v1_val.json"):
        d = json.load(open(f"{PUB}/lvis/{f}", encoding="utf-8"))
        cid2cls = {c["id"]: name2cls[c["name"]] for c in d["categories"] if c["name"] in name2cls}
        ims = {im["id"]: im for im in d["images"]}
        for a in d["annotations"]:
            c = cid2cls.get(a["category_id"])
            if c is None:
                continue
            im = ims[a["image_id"]]
            x, y, w, h = a["bbox"]
            W, H = im["width"], im["height"]
            boxes[im["id"]].append((c, x / W, y / H, (x + w) / W, (y + h) / H))
            meta[im["id"]] = im["coco_url"]
    return boxes, meta


def pick(boxes, cap, person_cls):
    """Tham lam: lop it anh nhat truoc; moi anh tinh cho moi lop no chua. Bo anh chi co nguoi."""
    per = defaultdict(set)
    for iid, bs in boxes.items():
        cl = {b[0] for b in bs}
        if cl == {person_cls}:
            continue
        for c in cl:
            per[c].add(iid)
    chosen, cnt = set(), Counter()
    rng = random.Random(0)
    for c in sorted(per, key=lambda c: len(per[c])):
        cand = sorted(per[c])
        rng.shuffle(cand)
        for iid in cand:
            if cnt[c] >= cap:
                break
            if iid in chosen:
                continue
            chosen.add(iid)
            for cc in {b[0] for b in boxes[iid]}:
                cnt[cc] += 1
    return chosen, cnt


def fetch(url, dst, max_side=1280):
    if os.path.exists(dst):
        return True
    try:
        data = urllib.request.urlopen(url, timeout=60).read()
        im = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if im is None:
            return False
        h, w = im.shape[:2]
        s = max_side / max(h, w)
        if s < 1:
            im = cv2.resize(im, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
        cv2.imwrite(dst, im, [cv2.IMWRITE_JPEG_QUALITY, 92])
        return True
    except Exception:
        return False


def write_label(path, bs):
    with open(path, "w") as f:
        for c, x1, y1, x2, y2 in bs:
            x1, y1, x2, y2 = max(0, x1), max(0, y1), min(1, x2), min(1, y2)
            if x2 - x1 > 0.002 and y2 - y1 > 0.002:
                f.write(f"{c} {(x1 + x2) / 2:.6f} {(y1 + y2) / 2:.6f} {x2 - x1:.6f} {y2 - y1:.6f}\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="E:/firesmoke_obj/data")
    ap.add_argument("--cap_oi", type=int, default=500)
    ap.add_argument("--cap_lvis", type=int, default=400)
    ap.add_argument("--threads", type=int, default=24)
    a = ap.parse_args()
    person = [en for vi, en in CLASSES].index("person")
    index = {}
    jobs = []
    oi, split_of = load_oi()
    ch, cnt = pick(oi, a.cap_oi, person)
    print("OI chon", len(ch), "anh;", {CLASSES[c][0]: n for c, n in sorted(cnt.items())}, flush=True)
    for iid in sorted(ch):
        jobs.append(("oi", iid, f"https://open-images-dataset.s3.amazonaws.com/{split_of[iid]}/{iid}.jpg", oi[iid]))
    lv, meta = load_lvis()
    ch, cnt = pick(lv, a.cap_lvis, person)
    print("LVIS chon", len(ch), "anh;", {CLASSES[c][0]: n for c, n in sorted(cnt.items())}, flush=True)
    for iid in sorted(ch):
        jobs.append(("lvis", f"{iid:012d}", meta[iid], lv[iid]))
    for src in ("oi", "lvis"):
        os.makedirs(f"{a.out}/images/{src}", exist_ok=True)
        os.makedirs(f"{a.out}/labels/{src}", exist_ok=True)

    def run(j):
        src, iid, url, bs = j
        ok = fetch(url, f"{a.out}/images/{src}/{iid}.jpg")
        if ok:
            write_label(f"{a.out}/labels/{src}/{iid}.txt", bs)
        return src, iid, url, ok

    n_ok = 0
    with ThreadPoolExecutor(a.threads) as ex:
        for k, (src, iid, url, ok) in enumerate(ex.map(run, jobs)):
            n_ok += ok
            index[f"{src}/{iid}"] = {"url": url, "ok": ok}
            if k % 500 == 0:
                print(f"tai {k}/{len(jobs)} ok {n_ok}", flush=True)
    json.dump(index, open(f"{a.out}/public_index.json", "w"), indent=0)
    print(f"XONG TAI CONG KHAI: {n_ok}/{len(jobs)}", flush=True)


if __name__ == "__main__":
    main()
