"""Cham 1 VONG ung vien (19/10/2026): moi ung vien = (ten, [he:trong_so...], scale). Tao preds bang ensemble.py cho dev_ + bo do,
cham dev (4 khung Ezviz khoanh tay) va bo do; CHON theo dev mAP50 (hoa -> dev F1); bootstrap (300 lan, theo khung) chenh lech
bo do so voi he hien tai. Ghi E:/firesmoke_obj/round_<ten_vong>.json.  Dung: python round_eval.py <ten_vong> <file_ung_vien.json>"""
import json
import random
import subprocess
import sys

import numpy as np
import yaml

sys.path.insert(0, "E:/firesmoke_obj/scripts")
from eval_objects import evaluate  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
O = "E:/firesmoke_obj"
CFG = "G:/.shortcut-targets-by-id/1SZUQ1V8Xi460VLLE3izF3QmNnTOHE2QJ/uploads/Cuong/pipeline_v2/configs/tier3_context.yaml"


def main():
    rnd, cand_file = sys.argv[1], sys.argv[2]
    cands = json.load(open(cand_file, encoding="utf-8"))
    cfg = yaml.safe_load(open(CFG, encoding="utf-8"))
    cat_of = {e["vi"]: e["cat"] for e in cfg["vocabulary"]}
    ms = dict(cfg["geometry"]["min_score"], trung_lap=0.2, kho_chay=0.2)
    dev = {k: v for k, v in json.load(open(f"{O}/devset/gt.json", encoding="utf-8")).items() if k.startswith("ez")}
    test = json.load(open(f"{O}/testset/gt.json", encoding="utf-8"))
    rows = []
    for c in cands:
        name = f"{rnd}_{c['ten']}"
        for pre in ("dev_", ""):
            subprocess.run([sys.executable, "-P", f"{O}/scripts/ensemble.py", name, *c["he"], "--scale", str(c.get("scale", 1.0)),
                            "--prefix", pre], check=True)
        rd = evaluate(dev, json.load(open(f"{O}/preds/dev_{name}.json", encoding="utf-8")), ms, cat_of)
        rt = evaluate(test, json.load(open(f"{O}/preds/{name}.json", encoding="utf-8")), ms, cat_of)
        rows.append({"ten": name, "dev_mAP50": rd["mAP50"], "dev_F1": rd["F1"], "mAP50": rt["mAP50"], "P": rt["P"], "R": rt["R"],
                     "F1": rt["F1"], "sai_nhan": rt["sai_nhan"], "AP": rt["AP"]})
    best = max(rows, key=lambda r: (round(r["dev_mAP50"], 3), r["dev_F1"]))
    base = json.load(open(f"{O}/preds/yoloe640_clip.json", encoding="utf-8"))
    rng = random.Random(0)
    keys = list(test)
    for r in rows:
        p = json.load(open(f"{O}/preds/{r['ten']}.json", encoding="utf-8"))
        d = []
        for _ in range(300):
            s = [rng.choice(keys) for _ in keys]
            g2 = {f"{k}#{i}": test[k] for i, k in enumerate(s)}
            d.append(evaluate(g2, {f"{k}#{i}": p.get(k, []) for i, k in enumerate(s)}, ms, cat_of)["mAP50"]
                     - evaluate(g2, {f"{k}#{i}": base.get(k, []) for i, k in enumerate(s)}, ms, cat_of)["mAP50"])
        r["chenh_vs_hien_tai"] = [float(np.mean(d)), float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]
    print(f"{'ung vien':38s} {'dev mAP':>7s} {'devF1':>6s} | {'mAP50':>6s} {'P':>5s} {'R':>5s} {'F1':>5s} {'sai':>4s} | chenh [KTC95]")
    for r in rows:
        mk = " <== CHON" if r is best else ""
        c = r["chenh_vs_hien_tai"]
        print(f"{r['ten']:38s} {r['dev_mAP50']:7.3f} {r['dev_F1']:6.2f} | {r['mAP50']:6.3f} {r['P']:5.2f} {r['R']:5.2f} {r['F1']:5.2f} "
              f"{r['sai_nhan']:4d} | {c[0]:+.3f} [{c[1]:+.3f},{c[2]:+.3f}]{mk}")
    json.dump({"chon": best["ten"], "bang": rows}, open(f"{O}/round_{rnd}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
