"""Cac "teacher" sinh box cho anh khong nhan.

Moi teacher co cung giao dien `predict(paths) -> list[list[Det]]` de `fuse.py` gop lai.

| Teacher            | Vai tro                                    | Phu thuoc                  |
|--------------------|--------------------------------------------|----------------------------|
| YoloTeacher        | Teacher chinh, model lon train offline     | ultralytics                |
| GroundingDinoTeacher | Phieu bau doc lap, zero-shot theo chu    | transformers (+ tai trong so) |
| ColorRuleTeacher   | CHI de chay thu pipeline (--dry-run)       | khong                      |

Thu vien nang duoc import ben trong ham khoi tao, nen cai dat thieu chi lam hong teacher
do, khong lam hong ca pipeline.
"""
from __future__ import annotations

from pathlib import Path
from typing import Protocol, Sequence

import cv2
import numpy as np

from ...common.boxes import Det
from ... import FIRE, SMOKE


class Teacher(Protocol):
    name: str

    def predict(self, paths: Sequence[str | Path]) -> list[list[Det]]: ...


def _batched(seq: Sequence, n: int):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


class YoloTeacher:
    """Teacher Ultralytics (YOLOv8/YOLO11/RT-DETR deu dung chung API `predict`).

    Chay offline nen dung model lon + imgsz lon + TTA (`augment=True`); toc do khong quan trong.
    `conf` dat thap (0.05): loc theo diem o buoc fuse, khong loc som o day.
    """

    def __init__(self, weights: str, imgsz: int = 960, conf: float = 0.05, tta: bool = True,
                 device: str | int | None = None, batch: int = 16, name: str = "yolo"):
        try:
            from ultralytics import RTDETR, YOLO
        except ImportError as e:  # pragma: no cover - phu thuoc moi truong
            raise ImportError("Can `pip install ultralytics` de dung YoloTeacher") from e
        self.model = RTDETR(weights) if "rtdetr" in Path(weights).name.lower() else YOLO(weights)
        self.imgsz, self.conf, self.tta, self.device, self.batch = imgsz, conf, tta, device, batch
        self.name = name

    def predict(self, paths: Sequence[str | Path]) -> list[list[Det]]:
        out: list[list[Det]] = []
        for chunk in _batched([str(p) for p in paths], self.batch):
            results = self.model.predict(chunk, imgsz=self.imgsz, conf=self.conf, augment=self.tta,
                                         device=self.device, verbose=False)
            for r in results:
                dets = []
                if r.boxes is not None and len(r.boxes):
                    xyxyn = r.boxes.xyxyn.cpu().numpy()
                    cls = r.boxes.cls.cpu().numpy().astype(int)
                    score = r.boxes.conf.cpu().numpy()
                    for (x1, y1, x2, y2), c, s in zip(xyxyn, cls, score):
                        dets.append(Det(int(c), float(x1), float(y1), float(x2), float(y2), float(s), self.name))
                out.append(dets)
        return out


class GroundingDinoTeacher:
    """Grounding DINO zero-shot qua HuggingFace transformers.

    Canh bao (docs/18): detector mo-tu-vung yeu voi vat the vo dinh hinh nhu khoi. Teacher nay
    chi duoc bat neu AP50 tren tap test co nhan cua nhom >= `min_ap50` (xem
    `scripts/tier1/03_autolabel.py --gate-gdino`). Khong bao gio dung mot minh.
    """

    DEFAULT_PROMPTS = {"fire": FIRE, "flame": FIRE, "smoke": SMOKE}

    def __init__(self, model_id: str = "IDEA-Research/grounding-dino-tiny", box_threshold: float = 0.25,
                 text_threshold: float = 0.25, prompts: dict[str, int] | None = None,
                 device: str | None = None, name: str = "gdino"):
        try:
            import torch
            from PIL import Image  # noqa: F401
            from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor
        except ImportError as e:  # pragma: no cover
            raise ImportError("Can `pip install transformers pillow` de dung GroundingDinoTeacher") from e
        self.torch = torch
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.processor = AutoProcessor.from_pretrained(model_id)
        self.model = AutoModelForZeroShotObjectDetection.from_pretrained(model_id).to(self.device).eval()
        self.prompts = prompts or dict(self.DEFAULT_PROMPTS)
        self.text = " . ".join(self.prompts) + " ."
        self.box_threshold, self.text_threshold = box_threshold, text_threshold
        self.name = name

    def _phrase_to_cls(self, phrase: str) -> int | None:
        phrase = phrase.lower()
        for key, cls in self.prompts.items():
            if key in phrase:
                return cls
        return None

    def predict(self, paths: Sequence[str | Path]) -> list[list[Det]]:
        from PIL import Image
        out = []
        for p in paths:
            image = Image.open(p).convert("RGB")
            w, h = image.size
            inputs = self.processor(images=image, text=self.text, return_tensors="pt").to(self.device)
            with self.torch.no_grad():
                outputs = self.model(**inputs)
            res = self.processor.post_process_grounded_object_detection(
                outputs, inputs.input_ids, threshold=self.box_threshold,
                text_threshold=self.text_threshold, target_sizes=[(h, w)])[0]
            labels = res.get("text_labels", res.get("labels"))
            dets = []
            for box, score, phrase in zip(res["boxes"].tolist(), res["scores"].tolist(), labels):
                cls = self._phrase_to_cls(str(phrase))
                if cls is None:
                    continue
                x1, y1, x2, y2 = box
                dets.append(Det(cls, x1 / w, y1 / h, x2 / w, y2 / h, float(score), self.name))
            out.append(dets)
        return out


class ColorRuleTeacher:
    """Teacher luat mau YCbCr (Chen et al.) — CHI dung de chay thu pipeline khong can GPU/model.

    Khong dung de sinh nhan gia that: docs/07 §6c da chung minh luat mau that bai voi lua chay
    sang ban dem va voi anh IR.
    """

    def __init__(self, min_area: float = 0.002, name: str = "color"):
        self.min_area, self.name = min_area, name

    def predict(self, paths: Sequence[str | Path]) -> list[list[Det]]:
        out = []
        for p in paths:
            img = cv2.imread(str(p))
            out.append([] if img is None else self.predict_array(img))
        return out

    def predict_array(self, img: np.ndarray) -> list[Det]:
        ycc = cv2.cvtColor(img, cv2.COLOR_BGR2YCrCb).astype(np.int16)
        y, cr, cb = ycc[..., 0], ycc[..., 1], ycc[..., 2]
        mask = ((y > cb) & (cr > cb) & (y > y.mean()) & (cr - cb > 40)).astype(np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        n, _, stats, _ = cv2.connectedComponentsWithStats(mask)
        h, w = mask.shape
        dets = []
        for i in range(1, n):
            x, yy, bw, bh, area = stats[i]
            if area / (h * w) < self.min_area:
                continue
            fill = area / float(bw * bh)
            dets.append(Det(FIRE, x / w, yy / h, (x + bw) / w, (yy + bh) / h, float(min(0.99, 0.5 + fill / 2)), self.name))
        return dets
