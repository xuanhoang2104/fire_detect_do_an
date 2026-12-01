"""Nhanh 4 cua Tier 0: CNN nhe phan loai Fire / Smoke / Negative.

BUOC: 4 (train) va 5 (quantize INT8)
TRAIN QUA: scripts/train_tiny_cnn.py
QUANTIZE QUA: scripts/quantize_int8.py

🎯 TRUOC KHI VIET FILE NAY: mo docs/03_model_selection.md phan A va tra loi cac cau hoi
chon model. Viet ly do TRUOC khi train, khong phai train xong roi che ly do.

VI SAO CAN THEM CNN khi da co 3 nhanh co dien: 3 nhanh kia chi nhin mau va chuyen dong,
khong hieu HINH DANG. CNN bo sung goc nhin ve hinh dang/ket cau de tang recall.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort

# Thu tu lop CO DINH - dung chung giua train (scripts/train_tiny_cnn.py) va inference
# (file nay). Doi thu tu o day ma khong doi ben kia se lam nhan sai hoan toan.
CLASS_NAMES: list[str] = ["fire", "smoke", "negative"]

# Model dung backbone MobileNetV3-Small pretrained ImageNet (xem build_model() trong
# scripts/train_tiny_cnn.py va ly do trong docs/03_model_selection.md) - nen phai
# chuan hoa dung theo thong ke ImageNet, khong phai chi chia 255.
_IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
_IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


def preprocess_frame(frame_bgr: np.ndarray, input_size: tuple[int, int] = (96, 96)) -> np.ndarray:
    """Tien xu ly 1 anh BGR (OpenCV) thanh tensor dau vao cho model.

    ⚠️ HAM NAY DUNG CHUNG CHO CA TRAIN (scripts/train_tiny_cnn.py) VA INFERENCE
    (TinyCnnGate._preprocess). SUA O DAY LA SUA CHO CA HAI NOI - tuyet doi khong
    viet lai logic nay lan thu 2 o cho khac, day la nguon loi kinh dien da canh bao
    trong docstring goc cua file nay.

    Cac buoc (thu tu quan trong, sai 1 buoc la ket qua sai hoan toan ma khong bao loi):
      1. Resize ve input_size (mac dinh 96x96, doc tu configs/cascade.yaml)
      2. Doi BGR (OpenCV doc anh mac dinh) sang RGB (model pretrain ImageNet dung RGB)
      3. Chia 255 ve khoang [0,1]
      4. Chuan hoa theo mean/std cua ImageNet (vi dung backbone pretrained tren ImageNet)
      5. Doi truc tu (cao, rong, kenh) sang (kenh, cao, rong) - dinh dang PyTorch/ONNX can

    Returns:
        Mang float32 dang (3, H, W). CHUA co chieu batch - noi goi tu them.
    """
    resized = cv2.resize(frame_bgr, input_size)
    rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    normalized = (rgb - _IMAGENET_MEAN) / _IMAGENET_STD
    return normalized.transpose(2, 0, 1).astype(np.float32)


class TinyCnnGate:
    """Chay suy luan model CNN nhe da xuat sang ONNX (da quantize INT8 o Buoc 5).

    VI SAO DUNG ONNX RUNTIME thay vi PyTorch truc tiep:
      - Nhe hon nhieu khi trien khai (khong can keo ca PyTorch vao may chay that)
      - Ho tro quantize INT8 san
      - Chay nhanh tren CPU - phu hop may dat trong nha khong co GPU
    """

    def __init__(self, weights_path: str | Path, input_size: tuple[int, int] = (96, 96)):
        """Nap model ONNX bang ONNX Runtime, chi chay tren CPU."""
        self.input_size = input_size
        self.session = ort.InferenceSession(str(weights_path), providers=["CPUExecutionProvider"])
        self.input_name = self.session.get_inputs()[0].name

    def _preprocess(self, frame_bgr: np.ndarray) -> np.ndarray:
        """Chuan bi khung hinh truoc khi dua vao model, them chieu batch o dau."""
        tensor = preprocess_frame(frame_bgr, self.input_size)
        return tensor[np.newaxis, ...]  # (1, 3, H, W)

    def predict_score(self, frame_bgr: np.ndarray) -> float:
        """Tra ve xac suat "co the co lua/khoi" trong khoang 0-1.

        Tier 0 khong can biet la lua hay khoi, chi can biet "co dang goi YOLO khong"
        -> gop xac suat 2 lop fire va smoke thanh 1 diem duy nhat.

        Model tra ve 3 logits (fire, smoke, negative) CHUA chuan hoa - ap softmax
        truoc khi dung, so sanh logits truc tiep voi nguong 0.35 (trong cascade.yaml)
        se sai vi logits khong nam trong khoang 0-1.
        """
        input_tensor = self._preprocess(frame_bgr)
        logits = self.session.run(None, {self.input_name: input_tensor})[0][0]

        exp_logits = np.exp(logits - np.max(logits))  # tru max de on dinh so hoc, tranh tran so
        probs = exp_logits / exp_logits.sum()

        fire_idx = CLASS_NAMES.index("fire")
        smoke_idx = CLASS_NAMES.index("smoke")
        return float(probs[fire_idx] + probs[smoke_idx])
