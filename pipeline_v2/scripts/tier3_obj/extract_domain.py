"""Anh DUNG MIEN cho train detector do vat: khung tu cac canh KHONG thuoc bo do (xem build_test_cand.TEST) + anh chay trong nha.
Video: moi ~8 s 1 khung, toi da --per khung/video, bo khung gan giong khung truoc (anh thu nho 32x18, sai khac TB < 4).
Anh 1920 -> them 4 O CAT 2x2 (chong 20%) thanh anh rieng (vat to gap doi; kieu SAHI fine-tune).
Ra: <out>/images/dom/*.jpg + <out>/dom_index.json (nguon moi anh)."""
import glob
import json
import os
import random
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from objlib import tiles  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
VID = "G:/.shortcut-targets-by-id/1g9Z3Z6sTe_8UdhTX9V3-bh_N7kUhvkfd/FIRE & SMOKE/"
DATA = "G:/.shortcut-targets-by-id/1SZUQ1V8Xi460VLLE3izF3QmNnTOHE2QJ/uploads/DATA/"
A, B, P = VID + "02 Ezviz Incense~Altar/", VID + "03 Ezviz Burning~Paper/", VID + "01 My Phone Cà~mé~rà/"
TRAIN_VIDEOS = ([A + f for f in ("01_nhang_trang_khach_dem_canh.mp4", "02_nhang_nen_trang_khach_dem_canh.mp4",
                                 "03_nhang_nen_hat_khach_dem_canh.mp4", "04_nhang_nen_trang_khach_dem_chinh.mp4",
                                 "05_nhang_nen_hat_khach_dem_chinh.mp4", "12_nen_tu-sang_khach_dem_canh.mp4",
                                 "13_nen_led-mau_tu-sang_khach_dem_canh.mp4")]
                + sorted(glob.glob(B + "0[1-9]_*.mp4")) + [VID + "04 Ezviz Sunshine~/01_anh-nang-mat-troi_vuon_ngay_xa.mp4"]
                + sorted(glob.glob(P + "0[89]_*.mp4") + glob.glob(P + "1[0-6]_*.mp4"))
                + sorted(glob.glob(DATA + "positives/real_fire_night/*.mp4")) + [DATA + "positives/real_fire/dot_lua_ban_ngay.mp4"])
IMG_SETS = [(DATA + "interim/home_fire/train", 800), (DATA + "interim/indoor_fire_smoke/train", 700)]


def main():
    out = sys.argv[1]
    per = int(sys.argv[2]) if len(sys.argv) > 2 else 14
    os.makedirs(f"{out}/images/dom", exist_ok=True)
    index = {}
    for v in TRAIN_VIDEOS:
        cap = cv2.VideoCapture(v)
        fps, n = cap.get(cv2.CAP_PROP_FPS) or 25, int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        step = max(int(fps * 8), n // per if n // per > 0 else 1)
        tag = ("ez" if "Ezviz" in v else "ph" if "My Phone" in v else "da") + os.path.basename(os.path.dirname(v))[:2] + "_" + \
            os.path.splitext(os.path.basename(v))[0][:24]
        prev, k = None, 0
        for i in range(0, n, step):
            cap.set(cv2.CAP_PROP_POS_FRAMES, i)
            ok, f = cap.read()
            if not ok:
                continue
            th = cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (32, 18)).astype(np.float32)
            if prev is not None and np.abs(th - prev).mean() < 4:
                continue
            prev = th
            name = f"{tag}_{i:06d}"
            cv2.imwrite(f"{out}/images/dom/{name}.jpg", f, [cv2.IMWRITE_JPEG_QUALITY, 93])
            index[name] = {"src": v, "frame": i}
            H, W = f.shape[:2]
            if W >= 1280:
                for t, (x1, y1, x2, y2) in enumerate(tiles(W, H, 2, 2)):
                    cv2.imwrite(f"{out}/images/dom/{name}_o{t}.jpg", f[y1:y2, x1:x2], [cv2.IMWRITE_JPEG_QUALITY, 93])
                    index[f"{name}_o{t}"] = {"src": v, "frame": i, "tile": [x1, y1, x2, y2]}
            k += 1
        print(f"{tag}: {k} khung", flush=True)
    rng = random.Random(0)
    for d, cap_n in IMG_SETS:
        files = sorted(glob.glob(f"{d}/**/*.jpg", recursive=True) + glob.glob(f"{d}/**/*.png", recursive=True))
        rng.shuffle(files)
        for p in files[:cap_n]:
            im = cv2.imread(p)
            if im is None:
                continue
            name = "im_" + os.path.basename(d.rstrip("/").replace("/train", "")) + "_" + os.path.splitext(os.path.basename(p))[0][:40]
            cv2.imwrite(f"{out}/images/dom/{name}.jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 93])
            index[name] = {"src": p}
        print(d, min(cap_n, len(files)), flush=True)
    json.dump(index, open(f"{out}/dom_index.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("XONG", len(index), "anh mien")


if __name__ == "__main__":
    main()
