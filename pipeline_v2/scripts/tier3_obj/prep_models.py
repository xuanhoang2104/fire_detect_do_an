"""Them truong dir (thu muc ASCII cXX theo lop) cho danh sach mo hinh 3D: python prep_models.py <vao.json> <ra.json>"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from objclasses import CLASSES  # noqa: E402

idx = {vi: i for i, (vi, en) in enumerate(CLASSES)}
m = json.load(open(sys.argv[1], encoding="utf-8"))
for x in m:
    x["dir"], x["cls"] = f"c{idx[x['vi']]:02d}", idx[x["vi"]]
json.dump(m, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print(len(m))
