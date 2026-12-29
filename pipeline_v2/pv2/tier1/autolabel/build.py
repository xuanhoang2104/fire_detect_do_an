"""Dung danh sach teacher tu config. `--teacher color` dung teacher luat mau de chay thu."""
from __future__ import annotations

from ...config import resolve
from .teachers import ColorRuleTeacher, GroundingDinoTeacher, YoloTeacher


def build_teachers(cfg: dict, mode: str = "config", weights: str | list[str] | None = None):
    """`weights`: 1 hoac nhieu "duong_dan[@imgsz]" -> nhieu teacher Ultralytics gop bang WBF (YOLO + RT-DETR
    khac kien truc -> it bo sot chung hon; tinh than multi-view pseudo-label cua Adaptive Self-Training)."""
    ac = cfg["autolabel"]
    if mode == "color":
        return [ColorRuleTeacher()], [1.0]
    ty = ac["teacher_yolo"]
    specs = weights if isinstance(weights, list) else [weights or ty["weights"]]
    teachers, w = [], []
    for i, spec in enumerate(specs):
        path, _, size = str(spec).partition("@")
        rtdetr = "rtdetr" in path.lower()
        teachers.append(YoloTeacher(str(resolve(path)), imgsz=int(size) if size else ty["imgsz"], conf=ty["conf"],
                                    tta=ty["tta"] and not rtdetr,  # TTA lat/scale chi ho tro head YOLO
                                    name=f"t{i}"))  # ten rieng: WBF dem so teacher dong y theo ten
        w.append(ty.get("weight", 1.0))
    tg = ac.get("teacher_gdino", {})
    if tg.get("enabled"):
        teachers.append(GroundingDinoTeacher(tg["model_id"], tg["box_threshold"], tg["text_threshold"]))
        w.append(tg.get("weight", 1.0))
    return teachers, w


def build_sam2(cfg: dict, mode: str = "config"):
    sc = cfg["autolabel"].get("sam2", {})
    if mode == "color" or not sc.get("enabled"):
        return None
    from .sam2_propagate import Sam2Propagator
    return Sam2Propagator(sc["hf_model_id"], key_score=sc["key_score"], max_keyframes=sc["max_keyframes"],
                          max_span=sc["max_span"])
