"""BUOC 5 - Quantize INT8 va do toc do truoc/sau.

    python scripts/quantize_int8.py --model models/edge_gate/tiny_cnn_fp32.onnx

QUANTIZE LA GI: model luu trong so bang so thuc 32 bit (FP32). Quantize doi sang
so nguyen 8 bit (INT8) -> nho hon khoang 4 lan, tinh toan nhanh hon, doi lai
mat mot chut do chinh xac.

VI SAO CAN VOI DO AN NAY: Tier 0 chay lien tuc 24/7. Nhanh hon va nhe hon nghia la
he thong chay duoc tren may yeu hon, dung it dien hon, va con du tai nguyen cho YOLO
khi bi danh thuc.

HAI CACH:
    Dynamic (dong): quantize_dynamic() - de nhat, khong can du lieu hieu chuan.
        Lam truoc cach nay.
    Static (tinh):  quantize_static() - can vai tram anh dai dien de hieu chuan,
        thuong nhanh hon va giu do chinh xac tot hon.
        Lam khi cach dong lam giam do chinh xac qua nhieu.

BANG PHAI XUAT RA (dua thang vao bao cao va docs/04_experiment_log.md):

    Phien ban | Kich thuoc (MB) | ms/khung hinh | Recall | Ghi chu
    FP32      |                 |               |        |
    INT8      |                 |               |        |
    Thay doi  |     -75%        |     -60%      |  -1.2% |

⚠️ CACH DO TOC DO CHO DUNG:
  - Chay "lam nong" (warm-up) vai lan truoc khi bat dau do. Lan chay dau tien
    luon cham hon nhieu do phai nap thu vien va cap phat bo nho.
  - Do it nhat 100 lan roi lay trung binh, mot lan do khong dang tin.
  - Dong cac ung dung nang khac khi do, neu khong so lieu se nhieu.
  - Ghi ro cau hinh may da do tren (bao cao can thong tin nay moi co y nghia).

⚠️ PHAI DO LAI DO CHINH XAC SAU KHI QUANTIZE, khong chi do toc do.
Nhanh gap doi ma recall tut tu 0.99 xuong 0.85 la danh doi khong chap nhan duoc
voi he thong bao chay. Neu gap tinh huong do, thu quantize tinh, hoac giu FP32
va ghi nhan trong bao cao rang danh doi khong xung dang - do cung la mot ket luan
nghien cuu hop le.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
from onnxruntime.quantization import (
    CalibrationDataReader,
    QuantType,
    quantize_dynamic,
    quantize_static,
)
from torch.utils.data import DataLoader

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from firesmoke.config import PROJECT_ROOT, load_config  # noqa: E402
from firesmoke.edge_gate.tiny_cnn import CLASS_NAMES  # noqa: E402
from train_tiny_cnn import FireSmokeCropDataset  # noqa: E402


def benchmark_latency(
    session: ort.InferenceSession, input_shape: tuple[int, int, int],
    warmup: int = 10, n_runs: int = 100,
) -> float:
    """Do thoi gian suy luan trung binh (ms/khung hinh) tren dau vao gia (zeros).

    ⚠️ Dau vao ZEROS chi de do TOC DO tinh toan thuan tuy, khong dung de danh gia
    do chinh xac (recall dung du lieu that, xem evaluate_onnx() ben duoi).

    warmup: vai lan chay dau luon cham hon do phai nap thu vien + cap phat bo nho -
    khong tinh vao thoi gian do, neu khong so lieu se bi thoi phong sai.
    """
    input_name = session.get_inputs()[0].name
    dummy = np.zeros((1, *input_shape), dtype=np.float32)

    for _ in range(warmup):
        session.run(None, {input_name: dummy})

    start = time.perf_counter()
    for _ in range(n_runs):
        session.run(None, {input_name: dummy})
    elapsed_sec = time.perf_counter() - start

    return (elapsed_sec / n_runs) * 1000.0


class CropCalibrationDataReader(CalibrationDataReader):
    """Cung cap anh THAT (khong phai zeros) de quantize_static() hieu chuan scale.

    ⚠️ Dung du lieu that (khong phai anh gia) la diem khac biet cot loi voi dynamic
    quantization - static "nhin thay" phan bo gia tri thuc te truoc khi chon scale,
    nen thuong chinh xac hon nhieu cho model anh (CNN), trong khi dynamic quantization
    (ban dau da thu) chi phu hop tot voi cac lop dang MatMul (RNN/Transformer) hon la
    Conv - day chinh la ly do goc re cua ket qua vo hoan toan da do duoc.
    """

    def __init__(self, loader: DataLoader, input_name: str, max_samples: int = 300):
        self._input_name = input_name
        self._iterator = self._make_iterator(loader, max_samples)

    def _make_iterator(self, loader: DataLoader, max_samples: int):
        count = 0
        for inputs, _ in loader:
            inputs_np = inputs.numpy()
            for i in range(inputs_np.shape[0]):
                if count >= max_samples:
                    return
                yield {self._input_name: inputs_np[i : i + 1]}
                count += 1

    def get_next(self):
        return next(self._iterator, None)


def evaluate_onnx(session: ort.InferenceSession, loader: DataLoader) -> dict[str, float]:
    """Tinh recall tung lop tren du lieu THAT (tap valid), giong evaluate() trong
    train_tiny_cnn.py nhung suy luan bang ONNX Runtime thay vi PyTorch.
    """
    input_name = session.get_inputs()[0].name
    all_preds: list[int] = []
    all_labels: list[int] = []

    for inputs, labels in loader:
        logits = session.run(None, {input_name: inputs.numpy()})[0]
        all_preds.extend(logits.argmax(axis=1).tolist())
        all_labels.extend(labels.tolist())

    recalls: dict[str, float] = {}
    for idx, name in enumerate(CLASS_NAMES):
        true_positive = sum(1 for p, l in zip(all_preds, all_labels) if l == idx and p == idx)
        actual_positive = sum(1 for l in all_labels if l == idx)
        recalls[name] = true_positive / actual_positive if actual_positive else 0.0
    return recalls


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True,
                         help="Duong dan model ONNX FP32 dau vao, vi du models/edge_gate/tiny_cnn_fp32.onnx")
    parser.add_argument("--out", default=None,
                         help="Duong dan model INT8 xuat ra (mac dinh: doi 'fp32' -> 'int8' trong ten file)")
    parser.add_argument("--data-root", default="data/processed/final")
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--num-workers", type=int, default=0)
    parser.add_argument("--method", choices=["dynamic", "static"], default="dynamic",
                         help="dynamic: nhanh, khong can hieu chuan (thu truoc). "
                              "static: can du lieu hieu chuan that, thuong on dinh hon "
                              "voi model CNN - dung khi dynamic lam vo do chinh xac")
    parser.add_argument("--calib-samples", type=int, default=300,
                         help="Chi dung khi --method static: so anh that de hieu chuan")
    args = parser.parse_args()

    fp32_path = PROJECT_ROOT / args.model
    if not fp32_path.exists():
        raise FileNotFoundError(
            f"Khong thay {fp32_path}. Xuat ONNX tu model .pt (Buoc 4) truoc, vi du:\n"
            "  python -c \"import torch; from train_tiny_cnn import build_model; "
            "m=build_model(); m.load_state_dict(torch.load('models/edge_gate/tiny_cnn.pt')); "
            "m.eval(); torch.onnx.export(m, torch.zeros(1,3,96,96), "
            "'models/edge_gate/tiny_cnn_fp32.onnx')\""
        )

    int8_path = (
        PROJECT_ROOT / args.out if args.out
        else fp32_path.with_name(fp32_path.name.replace("fp32", f"int8_{args.method}"))
    )

    # ---------- 2. Chuan bi du lieu (dung chung cho ca hieu chuan lan danh gia) ----------
    cfg = load_config("cascade")
    input_size = tuple(cfg["tier0_edge_gate"]["tiny_cnn"]["input_size"])
    unified_classes: list[str] = load_config("datasets")["classes"]

    data_root = PROJECT_ROOT / args.data_root
    valid_ds = FireSmokeCropDataset(
        data_root / "valid" / "images", data_root / "valid" / "labels",
        unified_classes, crop_size=input_size[0], negatives_per_image=1, train=False,
    )
    valid_loader = DataLoader(valid_ds, batch_size=args.batch_size, shuffle=False,
                               num_workers=args.num_workers)

    # ---------- 1. Quantize ----------
    if args.method == "dynamic":
        print(f"Dang quantize {fp32_path.name} -> {int8_path.name} (dynamic, khong hieu chuan) ...")
        quantize_dynamic(
            model_input=str(fp32_path),
            model_output=str(int8_path),
            weight_type=QuantType.QUInt8,
        )
    else:
        print(f"Dang quantize {fp32_path.name} -> {int8_path.name} (static, hieu chuan bang "
              f"{args.calib_samples} anh that tu tap train) ...")
        train_ds = FireSmokeCropDataset(
            data_root / "train" / "images", data_root / "train" / "labels",
            unified_classes, crop_size=input_size[0], negatives_per_image=1, train=False,
        )
        calib_loader = DataLoader(train_ds, batch_size=1, shuffle=True, num_workers=args.num_workers)
        probe_session = ort.InferenceSession(str(fp32_path), providers=["CPUExecutionProvider"])
        input_name = probe_session.get_inputs()[0].name
        calib_reader = CropCalibrationDataReader(calib_loader, input_name, max_samples=args.calib_samples)
        quantize_static(
            model_input=str(fp32_path),
            model_output=str(int8_path),
            calibration_data_reader=calib_reader,
        )

    # ---------- 3. Do toc do + do chinh xac cho CA HAI phien ban ----------
    session_fp32 = ort.InferenceSession(str(fp32_path), providers=["CPUExecutionProvider"])
    session_int8 = ort.InferenceSession(str(int8_path), providers=["CPUExecutionProvider"])

    input_shape = (3, input_size[0], input_size[1])
    print("Dang do toc do suy luan (100 lan, sau 10 lan lam nong) ...")
    latency_fp32 = benchmark_latency(session_fp32, input_shape)
    latency_int8 = benchmark_latency(session_int8, input_shape)

    print("Dang do recall tren tap valid (co the mat vai chuc giay) ...")
    recalls_fp32 = evaluate_onnx(session_fp32, valid_loader)
    recalls_int8 = evaluate_onnx(session_int8, valid_loader)

    size_fp32_mb = fp32_path.stat().st_size / 1e6
    size_int8_mb = int8_path.stat().st_size / 1e6

    fs_recall_fp32 = (recalls_fp32["fire"] + recalls_fp32["smoke"]) / 2
    fs_recall_int8 = (recalls_int8["fire"] + recalls_int8["smoke"]) / 2

    # ---------- 4. In bang ket qua ----------
    print("\n" + "=" * 78)
    print(f"{'Phien ban':<10} {'Kich thuoc (MB)':>16} {'ms/khung hinh':>14} "
          f"{'Recall(fire)':>13} {'Recall(smoke)':>14} {'Recall(neg)':>12}")
    print("-" * 78)
    print(f"{'FP32':<10} {size_fp32_mb:>16.2f} {latency_fp32:>14.3f} "
          f"{recalls_fp32['fire']:>13.3f} {recalls_fp32['smoke']:>14.3f} {recalls_fp32['negative']:>12.3f}")
    print(f"{'INT8':<10} {size_int8_mb:>16.2f} {latency_int8:>14.3f} "
          f"{recalls_int8['fire']:>13.3f} {recalls_int8['smoke']:>14.3f} {recalls_int8['negative']:>12.3f}")
    size_change = (size_int8_mb / size_fp32_mb - 1) * 100
    speed_change = (latency_int8 / latency_fp32 - 1) * 100
    recall_change = (fs_recall_int8 - fs_recall_fp32) * 100
    print("-" * 78)
    print(f"{'Thay doi':<10} {size_change:>15.1f}% {speed_change:>13.1f}% "
          f"{'(fire+smoke) ' + format(recall_change, '+.2f') + ' diem':>39}")
    print("=" * 78)

    if speed_change > 0:
        print("\n[CANH BAO] INT8 CHAM HON FP32 - dieu nay bat thuong. Nguyen nhan thuong gap:\n"
              "  - May khong ho tro toi uu INT8 (mot so CPU cu/thieu tap lenh VNNI)\n"
              "  - Model qua nho, chi phi chuyen doi kieu du lieu lon hon loi ich tinh toan\n"
              "  Neu gap tinh huong nay, ghi nhan thang vao bao cao - do cung la mot ket luan hop le.")
    if recall_change < -2.0:
        print(f"\n[CANH BAO] Recall(fire+smoke) giam {abs(recall_change):.2f} diem sau quantize - "
              "kha nhieu. Xem xet dung quantize_static() (co hieu chuan) thay vi dynamic, "
              "hoac giu FP32 va ghi nhan danh doi khong xung dang trong bao cao.")

    print(f"\nNHO GHI KET QUA VAO docs/04_experiment_log.md (bang 'Quantize INT8 - Buoc 5').")


if __name__ == "__main__":
    main()
