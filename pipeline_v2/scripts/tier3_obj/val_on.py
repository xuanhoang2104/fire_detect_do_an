"""mAP50 cua 1 model tren tap val cua 1 data.yaml (quy tac chon A/B chot truoc: theo val_B, KHONG theo bo do)."""
import json, sys
from ultralytics import YOLO
w, data, out = sys.argv[1], sys.argv[2], sys.argv[3]
r = YOLO(w).val(data=data, imgsz=640, batch=8, device=0, plots=False, verbose=False)
json.dump({"weights": w, "data": data, "mAP50": float(r.box.map50), "mAP50_95": float(r.box.map)}, open(out, "w"), indent=1)
print(out, r.box.map50)
