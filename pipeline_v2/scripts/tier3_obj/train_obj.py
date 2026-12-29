"""Fine-tune YOLOE-26 (lop dong = tu vung Tier 3) tu trong so co loi nhac yoloe-26?-seg.pt.
YOLOEPETrainer: dau phan lop khoi tao tu embedding chu cua ten lop (data.yaml names) -> giu tri thuc tu vung mo.
--freeze backbone (MAC DINH tu 17/10): dong bang lop 0-10 (backbone), train neck + dau, LR 1e-4, 20 epoch.
  Ly do: ban A (train toan bo, LR 3e-4, 25 ep, anh cong khai) val .385 nhung bo do .115 (goc .313) -> mat tong quat.
--freeze head : chi train lop cuoi nhanh phan lop (linear probing); --freeze none: train toan bo (cong thuc ban A).
Tang cuong cho NHIEU GOC + XA: mosaic, scale 0.6 (thu nho toi 0.4 -> vat nho), xoay 8 do, nghieng, phoi canh, lat ngang.
(Ban sao gia hong ngoai / meo goc rong da tao san trong make_dataset.py.)"""
import argparse
import os
import sys

os.environ["YOLO_AUTOINSTALL"] = "false"
PV2 = "G:/.shortcut-targets-by-id/1SZUQ1V8Xi460VLLE3izF3QmNnTOHE2QJ/uploads/Cuong/pipeline_v2"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--size", default="l")
    ap.add_argument("--epochs", type=int, default=20)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--lr0", type=float, default=1e-4)
    ap.add_argument("--freeze", default="backbone")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--resume", action="store_true")
    a = ap.parse_args()
    from ultralytics import YOLOE
    from ultralytics.models.yolo.yoloe import YOLOEPETrainer
    proj = "E:/firesmoke_obj/runs"
    if a.resume:
        m = YOLOE(f"{proj}/{a.name}/weights/last.pt")
        m.train(resume=True, trainer=YOLOEPETrainer)
        return
    m = YOLOE(f"yoloe-26{a.size}.yaml")
    m.load(f"{PV2}/weights/yoloe-26{a.size}-seg.pt")
    freeze = None
    if a.freeze == "backbone":
        freeze = 11  # lop 0..10 = backbone YOLOE-26 (Conv/C3k2/SPPF/C2PSA)
    elif a.freeze == "head":
        head = len(m.model.model) - 1
        freeze = [str(i) for i in range(head)]
        for n, _ in m.model.model[-1].named_children():
            if "cv3" not in n:
                freeze.append(f"{head}.{n}")
        freeze += [f"{head}.cv3.{i}.{j}" for i in range(3) for j in range(2)]
    m.train(data=a.data, epochs=a.epochs, imgsz=a.imgsz, batch=a.batch, workers=a.workers, device=0, project=proj,
            name=a.name, exist_ok=True, trainer=YOLOEPETrainer, freeze=freeze, optimizer="AdamW", lr0=a.lr0,
            weight_decay=0.025, warmup_epochs=1, warmup_bias_lr=0.0, momentum=0.9, cos_lr=True, close_mosaic=5,
            mosaic=1.0, mixup=0.0, scale=0.6, degrees=8.0, shear=2.0, perspective=0.0003, translate=0.1, fliplr=0.5,
            hsv_h=0.015, hsv_s=0.5, hsv_v=0.4, patience=8, cache=False, amp=True, plots=True, seed=0)


if __name__ == "__main__":
    main()
