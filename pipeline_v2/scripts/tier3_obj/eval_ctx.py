"""Cham he nhan do vat CHAY QUA pv2/tier3/context.py (dung cau hinh that) tren bo dev (khung Ezviz) va bo do. 19/10/2026.
python eval_ctx.py <cfg.yaml> <ten>  -> preds/dev_<ten>.json, preds/<ten>.json, in mAP/P/R/F1."""
import json
import sys

import cv2

PV2 = "G:/.shortcut-targets-by-id/1SZUQ1V8Xi460VLLE3izF3QmNnTOHE2QJ/uploads/Cuong/pipeline_v2"
sys.path.insert(0, PV2)
sys.path.insert(0, "E:/firesmoke_obj/scripts")
sys.stdout.reconfigure(encoding="utf-8")
from eval_objects import evaluate  # noqa: E402
from pv2.tier3.context import ContextModule, load_cfg  # noqa: E402

cfg_path, name = sys.argv[1], sys.argv[2]
ctx = ContextModule(load_cfg(cfg_path))
cfg = ctx.cfg
cat_of = {e["vi"]: e["cat"] for e in cfg["vocabulary"]}
ms = dict(cfg["geometry"]["min_score"], trung_lap=0.2, kho_chay=0.2)
out = {}
for split, d, pre in (("dev", "devset", "dev_"), ("bo_do", "testset", "")):
    gt = json.load(open(f"E:/firesmoke_obj/{d}/gt.json", encoding="utf-8"))
    if d == "devset":
        gt = {k: v for k, v in gt.items() if k.startswith("ez")}
    preds = {}
    for fid in gt:
        f = cv2.imread(f"E:/firesmoke_obj/{d}/frames/{fid}.jpg")
        H, W = f.shape[:2]
        preds[fid] = [[b.x1 * W, b.y1 * H, b.x2 * W, b.y2 * H, s, vi, ""] for vi, c, b, s in ctx.detect(f)]
    json.dump(preds, open(f"E:/firesmoke_obj/preds/{pre}{name}.json", "w", encoding="utf-8"), ensure_ascii=False)
    r = evaluate(gt, preds, ms, cat_of)
    out[split] = {k: r[k] for k in ("mAP50", "P", "R", "F1", "sai_nhan")}
    print(f"{split}: {name} mAP50 {r['mAP50']:.3f} P {r['P']:.2f} R {r['R']:.2f} F1 {r['F1']:.2f} sai {r['sai_nhan']}", flush=True)
json.dump(out, open(f"E:/firesmoke_obj/eval_ctx_{name}.json", "w"), indent=1)
