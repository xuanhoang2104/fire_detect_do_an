"""Du doan cua tung HE THONG nhan do vat tren khung bo do -> E:/firesmoke_obj/preds/<he>.json {fid: [[x1,y1,x2,y2,diem,vi,tag]]}
(pixel anh goc, nguong thap 0.05 de tinh AP; diem dung la diem SAU xac minh CLIP neu he co CLIP).
  yoloe640        : YOLOE-26l 640, khong CLIP
  yoloe640_clip   : HIEN TAI (detect + verify cua pv2/tier3/context.py)
  yoloe1280_clip  : nhu tren, imgsz 1280
  yoloe_sahi_clip : ca anh 640 + 2x2 o cat (moi o 640) -> NMS -> verify
  llmdet_sahi_clip: LLMDet-L ca anh + 2x2 o -> NMS khong theo lop -> verify
  ft:<weights>    : model da fine-tune (lop dong = objclasses.CLASSES), them _sahi neu --sahi
"""
import argparse
import json
import os
import sys

import cv2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from objlib import PV2, LLMDet, nms_classwise, tiles, vocab  # noqa: E402

os.environ["YOLO_AUTOINSTALL"] = "false"
sys.path.insert(0, PV2)


def dedupe(dets, thr=0.7):
    """Box trung (IoU > thr) khac nhan -> giu diem cao nhat (giong ContextModule.detect)."""
    out = []
    for d in sorted(dets, key=lambda d: -d[4]):
        ok = True
        for o in out:
            ix = max(0, min(d[2], o[2]) - max(d[0], o[0]))
            iy = max(0, min(d[3], o[3]) - max(d[1], o[1]))
            i = ix * iy
            u = (d[2] - d[0]) * (d[3] - d[1]) + (o[2] - o[0]) * (o[3] - o[1]) - i
            if i / max(u, 1e-9) > thr:
                ok = False
                break
        if ok:
            out.append(d)
    return out


def yolo_tiled(model, frame, imgsz, conf, names_fn, grid=None, full=True, device=None, augment=False):
    """model.predict tren ca anh (+ cac o) -> [(x1,y1,x2,y2,s,vi)] pixel, NMS theo lop gop o."""
    H, W = frame.shape[:2]
    regions = ([(0, 0, W, H)] if full else []) + (tiles(W, H, *grid) if grid else [])
    dets = []
    for x1, y1, x2, y2 in regions:
        r = model.predict(frame[y1:y2, x1:x2], imgsz=imgsz, conf=conf, verbose=False, device=device, augment=augment)[0]
        for k, s, b in zip(r.boxes.cls.tolist(), r.boxes.conf.tolist(), r.boxes.xyxy.tolist()):
            dets.append((b[0] + x1, b[1] + y1, b[2] + x1, b[3] + y1, float(s), names_fn(int(k))))
    vis = sorted({d[5] for d in dets})
    keep = nms_classwise([d[:4] for d in dets], [d[4] for d in dets], [vis.index(d[5]) for d in dets], 0.5)
    return dedupe([dets[i] for i in keep])


def verify(ctx, frame, dets):
    """CLIP xac minh lan 2 dung nguyen logic pv2 (ContextModule.verify)."""
    from pv2.common.boxes import Det
    H, W = frame.shape[:2]
    cat_of = ctx.cat_of
    tup = [(vi, cat_of[vi], Det(0, d[0] / W, d[1] / H, d[2] / W, d[3] / H, d[4]), d[4]) for d in dets for vi in [d[5]]]
    out = []
    for vi, cat, b, s, tag in ctx.verify(frame, tup):
        out.append([b.x1 * W, b.y1 * H, b.x2 * W, b.y2 * H, s, vi, tag])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("system")
    ap.add_argument("--test", default="E:/firesmoke_obj/testset")
    ap.add_argument("--name", default=None)
    ap.add_argument("--sahi", action="store_true")
    ap.add_argument("--clip", action="store_true")
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--augment", action="store_true", help="TTA cua Ultralytics (lat + da ty le)")
    ap.add_argument("--device", default=None, help="cpu khi GPU dang ban (thay gan nhan)")
    a = ap.parse_args()
    os.chdir(PV2)
    from pv2.tier3.context import ContextModule, load_cfg
    cfg = load_cfg()
    cand = json.load(open(f"{a.test}/cand.json", encoding="utf-8"))
    ctx = ContextModule(cfg)
    sysname = a.system
    teacher = None
    if sysname.startswith("ft:"):
        from ultralytics import YOLO
        from objclasses import CLASSES
        model = YOLO(sysname[3:])
        names_fn = lambda k: CLASSES[k][0]  # noqa: E731
    elif sysname.startswith("llmdet"):
        V = vocab()
        phrases, ph2vi = [], []
        for vi, cat, prompts in V:
            for p in prompts:
                phrases.append(p)
                ph2vi.append(vi)
        teacher = LLMDet(phrases)
    else:
        ctx._load()
        model = ctx._model
        names_fn = lambda k: ctx.meta[model.names[k]][0]  # noqa: E731
    preds = {}
    for fid, c in cand.items():
        frame = cv2.imread(f"{a.test}/frames/{fid}.jpg")
        if teacher is not None:
            raw = teacher.sliced(frame, 0.15)
            dets = dedupe([d[:5] + (ph2vi[d[5]],) for d in raw])
        else:
            dets = yolo_tiled(model, frame, a.imgsz, 0.05, names_fn, (2, 2) if a.sahi else None, device=a.device, augment=a.augment)
        out = verify(ctx, frame, dets) if a.clip else [list(d) + [""] for d in dets]
        preds[fid] = [[round(float(v), 1) for v in o[:4]] + [round(float(o[4]), 4), o[5], o[6]] for o in out]
        print(fid, len(out), flush=True)
    os.makedirs("E:/firesmoke_obj/preds", exist_ok=True)
    name = a.name or sysname.replace(":", "_").replace("/", "_")
    json.dump(preds, open(f"E:/firesmoke_obj/preds/{name}.json", "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    main()
