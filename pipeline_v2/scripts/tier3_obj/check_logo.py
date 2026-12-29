"""Dem nhan gia / du doan o vung LOGO EZVIZ (goc trai tren) — kiem tra loi he thong cua thay (19/10)."""
import collections
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from objclasses import CLASSES  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
O = "E:/firesmoke_obj"
cnt, n_img = collections.Counter(), 0
for f in glob.glob(f"{O}/data/labels/dom/ez*.txt"):
    if "_o" in os.path.basename(f):
        continue
    n_img += 1
    for l in open(f):
        c, cx, cy, w, h = map(float, l.split())
        if cx < 0.16 and cy < 0.11 and w < 0.2 and h < 0.15:
            cnt[CLASSES[int(c)][0]] += 1
print("khung Ezviz goc:", n_img, "| nhan gia o vung logo:", dict(cnt))
gt = json.load(open(f"{O}/testset/gt.json", encoding="utf-8"))
ez = [k for k, g in gt.items() if g["W"] == 1920]
for n in sys.argv[1:]:
    P = json.load(open(f"{O}/preds/{n}.json", encoding="utf-8"))
    c2 = collections.Counter(p[5] for k in ez for p in P.get(k, []) if p[2] < 330 and p[3] < 130 and p[4] >= 0.2)
    print(f"{n:22s} du doan o logo ({len(ez)} khung Ezviz bo do, diem>=.2):", dict(c2))
