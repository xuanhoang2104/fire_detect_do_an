"""Xoa nhan gia o vung LOGO EZVIZ (goc trai tren, x < 330, y < 130 pixel khung 1920x1080) — thay hay goi logo la "den trang tri"/"hoa".
Ap dung: labels/dom ez* (anh goc + o cat _o0 theo toa do o), labels/syn* (anh ghep 1920x1080 tu nen ez). Sao luu labels_logo_bak/."""
import glob
import json
import os
import shutil
import sys

import cv2

sys.stdout.reconfigure(encoding="utf-8")
D = "E:/firesmoke_obj/data"
LOGO = (0, 0, 330, 130)
index = json.load(open(f"{D}/dom_index.json", encoding="utf-8"))
n_rm = n_f = 0
files = glob.glob(f"{D}/labels/dom/ez*.txt") + glob.glob(f"{D}/labels/syn*/*.txt")
for f in files:
    name = os.path.basename(f)[:-4]
    sub = os.path.basename(os.path.dirname(f))
    if sub == "dom":
        m = index.get(name, {})
        if "tile" in m:
            ox, oy = m["tile"][0], m["tile"][1]
            W, H = m["tile"][2] - ox, m["tile"][3] - oy
        else:
            ox = oy = 0
            W, H = 1920, 1080
    else:
        im = cv2.imread(f"{D}/images/{sub}/{name}.jpg", cv2.IMREAD_REDUCED_GRAYSCALE_8)
        if im is None or abs(im.shape[1] * 8 - 1920) > 16:
            continue
        ox = oy = 0
        W, H = 1920, 1080
    rows = [l for l in open(f) if l.strip()]
    keep = []
    for l in rows:
        c, cx, cy, w, h = map(float, l.split())
        x2, y2 = (cx + w / 2) * W + ox, (cy + h / 2) * H + oy
        if x2 <= LOGO[2] and y2 <= LOGO[3]:
            continue
        keep.append(l)
    if len(keep) != len(rows):
        bak = f"{D}/labels_logo_bak/{sub}"
        os.makedirs(bak, exist_ok=True)
        shutil.copy2(f, f"{bak}/{name}.txt")
        open(f, "w").write("".join(keep))
        n_rm += len(rows) - len(keep)
        n_f += 1
print(f"xoa {n_rm} box logo trong {n_f} file (sao luu labels_logo_bak/)")
