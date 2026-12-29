"""Trich khung bo do (danh sach TEST trong build_test_cand.py) + ghi cand.json chi gom meta (src, frac, W, H)."""
import json, os, sys
import cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_test_cand import TEST
from objlib import grab
out = sys.argv[1]
meta = {}
for n, (path, frac) in enumerate(TEST):
    fid = f"t{n:02d}_{os.path.basename(path)[:22].replace(' ', '_')}_{int(frac * 100):02d}"
    p = f"{out}/frames/{fid}.jpg"
    if not os.path.exists(p):
        cv2.imwrite(p, grab(path, frac), [cv2.IMWRITE_JPEG_QUALITY, 95])
    f = cv2.imread(p)
    meta[fid] = {"src": path, "frac": frac, "W": f.shape[1], "H": f.shape[0]}
json.dump(meta, open(f"{out}/cand.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(meta), [k for k in meta][-4:])
