"""Cham he thong nhan do vat tren BO DO giu rieng (gt.json do Claude duyet tay tu box de xuat).
GT: {fid: {"objs": [{"box": [x1,y1,x2,y2] pixel, "ok": [nhan chinh, nhan chap nhan khac...]}]}}
- AP50 moi lop (kieu COCO, noi suy 101 diem): du doan lop c khop GT (IoU >= .5) co c trong "ok" -> TP neu nhan chinh == c, BO QUA
  (khong tinh) neu c chi la nhan phu; khong khop -> FP. mAP = trung binh lop co >= 1 GT nhan chinh.
- Diem lam viec (nguong min_score theo vai tro nhu pipeline; trung_lap 0.2): ghep tham lam KHONG theo lop (IoU >= .5, diem cao
  truoc) -> dung nhan = TP; sai nhan / khong ghep = FP; GT khong co du doan dung nhan = FN. Tach theo kich thuoc (dien tich box /
  dien tich anh: nho < 0.25%, vua < 2.5%, lon) va theo nhom canh (goc cao / ngang / dien thoai / hong ngoai).
Dung: python eval_objects.py he1 he2 ...  (doc E:/firesmoke_obj/preds/<he>.json)"""
import json
import sys

import numpy as np
import yaml

sys.stdout.reconfigure(encoding="utf-8")
PV2 = "G:/.shortcut-targets-by-id/1SZUQ1V8Xi460VLLE3izF3QmNnTOHE2QJ/uploads/Cuong/pipeline_v2"
TEST = "E:/firesmoke_obj/testset"


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    i = ix * iy
    return i / max((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i, 1e-9)


def size_of(box, W, H):
    r = (box[2] - box[0]) * (box[3] - box[1]) / (W * H)
    return "nho" if r < 0.0025 else ("vua" if r < 0.025 else "lon")


def in_ignore(p, objs):
    """Du doan nam o vung BO QUA (IoU >= .5 hoac >= 50% dien tich du doan nam trong vung) -> khong tinh."""
    for o in objs:
        if o["ok"]:
            continue
        b = o["box"]
        ix = max(0, min(p[2], b[2]) - max(p[0], b[0]))
        iy = max(0, min(p[3], b[3]) - max(p[1], b[1]))
        if iou(p[:4], b) >= 0.5 or ix * iy >= 0.5 * max((p[2] - p[0]) * (p[3] - p[1]), 1e-9):
            return True
    return False


def ap101(tp, conf, npos):
    if npos == 0:
        return None
    if not tp:
        return 0.0
    o = np.argsort(-np.asarray(conf))
    tp = np.asarray(tp, dtype=float)[o]
    ctp, cfp = np.cumsum(tp), np.cumsum(1 - tp)
    rec, prec = ctp / npos, ctp / np.maximum(ctp + cfp, 1e-9)
    prec = np.maximum.accumulate(prec[::-1])[::-1]
    return float(np.mean([prec[rec >= r].max() if (rec >= r).any() else 0 for r in np.linspace(0, 1, 101)]))


def evaluate(gt, preds, min_score, cat_of, iou_thr=0.5):
    classes = sorted({o["ok"][0] for g in gt.values() for o in g["objs"] if o["ok"]})
    # ---- AP theo lop
    aps = {}
    for c in classes:
        tp, conf, npos = [], [], 0
        for fid, g in gt.items():
            objs = g["objs"]
            npos += sum(bool(o["ok"]) and o["ok"][0] == c for o in objs)
            used = set()
            for p in sorted([p for p in preds.get(fid, []) if p[5] == c], key=lambda p: -p[4]):
                best, bi = 0, -1
                for i, o in enumerate(objs):
                    if c in o["ok"] and i not in used:
                        v = iou(p[:4], o["box"])
                        if v > best:
                            best, bi = v, i
                if best >= iou_thr:
                    used.add(bi)
                    if objs[bi]["ok"][0] == c:
                        tp.append(1)
                        conf.append(p[4])
                    # nhan phu: bo qua
                elif not in_ignore(p, objs):
                    tp.append(0)
                    conf.append(p[4])
        aps[c] = ap101(tp, conf, npos)
    # ---- diem lam viec
    cnt = {"TP": 0, "FP": 0, "FN": 0, "sai_nhan": 0}
    by = {}
    for fid, g in gt.items():
        W, H = g["W"], g["H"]
        objs = g["objs"]
        ps = sorted([p for p in preds.get(fid, []) if p[4] >= min_score.get(cat_of.get(p[5], "trung_lap"), 0.2)], key=lambda p: -p[4])
        matched = {}
        for p in ps:
            best, bi = 0, -1
            for i, o in enumerate(objs):
                if i in matched or not o["ok"]:
                    continue
                v = iou(p[:4], o["box"])
                if v > best:
                    best, bi = v, i
            if best >= iou_thr:
                matched[bi] = p
                if p[5] in objs[bi]["ok"]:
                    cnt["TP"] += 1
                else:
                    cnt["FP"] += 1
                    cnt["sai_nhan"] += 1
            elif not in_ignore(p, objs):
                cnt["FP"] += 1
        for i, o in enumerate(objs):
            if not o["ok"]:
                continue
            ok = i in matched and matched[i][5] in o["ok"]
            cnt["FN"] += not ok
            for key in (("size", size_of(o["box"], W, H)), ("nhom", g["nhom"]), ("anh", "hong_ngoai" if g["ir"] else "mau"), ("vai_tro", cat_of.get(o["ok"][0], "?"))):
                d = by.setdefault(key, [0, 0])
                d[0] += ok
                d[1] += 1
    P = cnt["TP"] / max(cnt["TP"] + cnt["FP"], 1)
    R = cnt["TP"] / max(cnt["TP"] + cnt["FN"], 1)
    valid = [v for v in aps.values() if v is not None]
    return {"mAP50": float(np.mean(valid)) if valid else 0.0, "AP": aps, "P": P, "R": R, "F1": 2 * P * R / max(P + R, 1e-9),
            **cnt, "recall_theo": {f"{k[0]}:{k[1]}": (v[0], v[1], round(v[0] / v[1], 3)) for k, v in sorted(by.items())}}


def main():
    cfg = yaml.safe_load(open(f"{PV2}/configs/tier3_context.yaml", encoding="utf-8"))
    cat_of = {e["vi"]: e["cat"] for e in cfg["vocabulary"]}
    ms = dict(cfg["geometry"]["min_score"])
    ms.setdefault("trung_lap", 0.2)
    ms.setdefault("kho_chay", 0.2)
    gt = json.load(open(f"{TEST}/gt.json", encoding="utf-8"))
    n_obj = sum(len([o for o in g["objs"] if o["ok"]]) for g in gt.values())
    print(f"Bo do: {len(gt)} khung, {n_obj} do vat")
    res = {}
    for name in sys.argv[1:]:
        preds = json.load(open(f"E:/firesmoke_obj/preds/{name}.json", encoding="utf-8"))
        r = evaluate(gt, preds, ms, cat_of)
        res[name] = r
        sz = " ".join(f"{k.split(':')[1]} {v[2]:.2f}({v[1]})" for k, v in r["recall_theo"].items() if k.startswith("size"))
        gr = " ".join(f"{k.split(':')[1]} {v[2]:.2f}({v[1]})" for k, v in r["recall_theo"].items() if k.startswith(("nhom", "anh")))
        print(f"{name:28s} mAP50 {r['mAP50']:.3f} | P {r['P']:.2f} R {r['R']:.2f} F1 {r['F1']:.2f} | sai nhan {r['sai_nhan']:3d} "
              f"| recall kich thuoc: {sz} | nhom: {gr}")
    json.dump(res, open(f"{TEST}/ket_qua_{'_'.join(sys.argv[1:])[:80]}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
