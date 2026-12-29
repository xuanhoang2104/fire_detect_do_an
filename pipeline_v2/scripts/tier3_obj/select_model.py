"""Chon mo hinh do vat CUOI (quy tac chot truoc 17/10): mAP50 tren 4 khung DEV Ezviz Claude khoanh tay (video val 02/12, 02/13,
03/07, 03/08 — khong train, khong thuoc bo do). Ung vien = ten:duong_dan. Ghi data/../model_choice.json.
Dung: python select_model.py theta0=E:/.../theta0.pt B=E:/.../best.pt B_w0.5=...   (du doan bang predict_systems.py)"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from eval_objects import evaluate  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
O = "E:/firesmoke_obj"
S = os.path.dirname(os.path.abspath(__file__))


def main():
    gt = json.load(open(f"{O}/devset/gt.json", encoding="utf-8"))
    gt = {k: v for k, v in gt.items() if k.startswith("ez")}
    import yaml
    cfg = yaml.safe_load(open("G:/.shortcut-targets-by-id/1SZUQ1V8Xi460VLLE3izF3QmNnTOHE2QJ/uploads/Cuong/pipeline_v2/configs/tier3_context.yaml",
                              encoding="utf-8"))
    cat_of = {e["vi"]: e["cat"] for e in cfg["vocabulary"]}
    ms = dict(cfg["geometry"]["min_score"], trung_lap=0.2, kho_chay=0.2)
    res = {}
    for arg in sys.argv[1:]:
        name, w = arg.split("=", 1)
        subprocess.run([sys.executable, "-P", f"{S}/predict_systems.py", f"ft:{w}", "--test", f"{O}/devset", "--name", f"dev_{name}"],
                       check=True, capture_output=True)
        preds = json.load(open(f"{O}/preds/dev_{name}.json", encoding="utf-8"))
        r = evaluate(gt, preds, ms, cat_of)
        res[name] = {"weights": w, "dev_mAP50": r["mAP50"], "dev_P": r["P"], "dev_R": r["R"], "dev_F1": r["F1"]}
        print(f"{name:12s} dev mAP50 {r['mAP50']:.3f} P {r['P']:.2f} R {r['R']:.2f}", flush=True)
    best = max(res, key=lambda k: res[k]["dev_mAP50"])
    json.dump({"chon": best, "ung_vien": res, "quy_tac": "mAP50 cao nhat tren 4 khung dev Ezviz (khoanh tay)"},
              open(f"{O}/model_choice.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("CHON:", best)


if __name__ == "__main__":
    main()
