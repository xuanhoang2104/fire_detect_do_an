"""BUOC 4 - Train CNN nhe cho Tier 0 (3 lop: fire / smoke / negative).

    python scripts/train_tiny_cnn.py --epochs 30

🎯 TRUOC KHI VIET FILE NAY: mo docs/03_model_selection.md phan A, tra loi cau hoi
chon kien truc. Viet ly do TRUOC khi train.

DU LIEU DAU VAO:
    fire, smoke  -> cat vung bbox tu dataset da chuan bi o Buoc 2
                    (Tier 0 phan loai anh nho, khong phai anh ca khung hinh)
    negative     -> anh cat tu video nhieu tu quay + vung nen ngau nhien trong anh co lua

    ⚠️ Ti le 3 lop nen can bang. Neu negative nhieu gap 10 lan thi model se
    "hoc" cach luon doan negative de dat accuracy cao - va bo sot het lua that.
    Cach xu ly: lay mau can bang, hoac dat trong so lop trong ham mat mat.

CHI SO PHAI TOI UU:
    ⚠️ RECALL cua lop fire va smoke, KHONG PHAI accuracy.
    Neu ban dang chon model theo accuracy cao nhat -> sai huong hoan toan.
    Nen theo doi recall tren tap validation sau moi epoch va giu lai model
    co recall tot nhat, khong phai loss thap nhat.

CAC BUOC:
    1. Dataset + DataLoader (torch.utils.data)
    2. Model theo lua chon o docs/03 (torchvision.models co san MobileNetV3, ShuffleNet...)
       - Dung pretrained ImageNet roi tinh chinh se nhanh hon nhieu so voi train tu dau
       - Nho doi lop dau ra cuoi cung thanh 3 lop
    3. Ham mat mat CrossEntropyLoss (co the them weight cho lop it mau)
    4. Vong lap train + validate moi epoch
    5. Luu model tot nhat theo RECALL
    6. Xuat sang ONNX (torch.onnx.export) de Buoc 5 quantize INT8

⚠️ TIEN XU LY PHAI GIONG HET voi TinyCnnGate._preprocess trong
src/firesmoke/edge_gate/tiny_cnn.py. Khac nhau du chi o thu tu kenh mau BGR/RGB
la model chay that se cho ket qua sai hoan toan ma khong bao loi.
Cach an toan: viet ham tien xu ly dung chung o mot cho, ca hai ben cung goi.

GHI VAO docs/04_experiment_log.md sau moi lan train.
"""

from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn as nn
from dotenv import load_dotenv
from torch.utils.data import DataLoader, Dataset
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

# Doc .env o thu muc goc du an (WANDB_API_KEY, ...) - file nay KHONG commit len git.
# wandb.init() tu doc bien moi truong WANDB_API_KEY, khong can goi ham nao khac o day.
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from firesmoke.config import PROJECT_ROOT, load_config  # noqa: E402
from firesmoke.edge_gate.tiny_cnn import CLASS_NAMES, preprocess_frame  # noqa: E402


class FireSmokeCropDataset(Dataset):
    """Cat vung fire/smoke tu bbox (du lieu da chuan hoa o Buoc 2), them Negative.

    Hai nguon Negative:
      1. Vung ngau nhien CACH XA moi bbox, cat ngay trong CHINH anh dang co lua/khoi.
         Ly do dung nguon nay thay vi chi dung anh nen "tuong trong": anh nen qua de
         phan biet, model se khong hoc duoc ranh gioi kho (vd goc bep gan lua nhung
         ban than khong phai lua/khoi).
      2. Anh nen co san (nhan rong) trong D-Fire - canh ngoai troi khong co gi.

    ⚠️ Video hard_negatives (nhang, den LED, hoi nuoc...) CHUA dua vao day - thu muc
    data/hard_negatives/ con rong (chua quay). Neu sau nay co du lieu, DOC LAI canh bao
    o docs/02_dataset_protocol.md muc 4b truoc khi them: KHONG duoc gan nhan Negative
    cho nhang/hoi nuoc vi mau thuan truc tiep voi nhan "smoke" cua Zenodo/Home-fire.
    """

    def __init__(
        self,
        images_dir: Path,
        labels_dir: Path,
        unified_classes: list[str],
        crop_size: int = 96,
        negatives_per_image: int = 1,
        train: bool = True,
        eval_seed: int = 0,
    ):
        self.images_dir = images_dir
        self.crop_size = crop_size
        self.train = train
        # Chi dung khi train=False: co dinh vung cat negative de moi lan danh gia deu
        # ra dung mot tap anh (xem docstring _rng_for).
        self.eval_seed = eval_seed
        # Moi phan tu: (ten_anh, thong_tin_crop, nhan)
        #   thong_tin_crop = None                    -> anh nen, cat ngau nhien
        #   thong_tin_crop = ("away", [box, ...])     -> cat cach xa cac box nay
        #   thong_tin_crop = (xc, yc, w, h)           -> cat dung vung box nay
        self.samples: list[tuple[str, object, int]] = []

        label_paths = sorted(labels_dir.glob("*.txt"))
        print(f"  Dang doc {len(label_paths)} file nhan tu {labels_dir} ...")

        for i, label_path in enumerate(label_paths, start=1):
            if i % 5000 == 0:
                print(f"    ... da doc {i}/{len(label_paths)} file")

            image_name = self._find_image_name(images_dir, label_path.stem)
            if image_name is None:
                continue

            lines = [ln for ln in label_path.read_text(encoding="utf-8").splitlines() if ln.strip()]

            if not lines:
                for _ in range(negatives_per_image):
                    self.samples.append((image_name, None, CLASS_NAMES.index("negative")))
                continue

            boxes: list[tuple[float, float, float, float]] = []
            for line in lines:
                parts = line.split()
                cls_id = int(parts[0])
                box = tuple(float(v) for v in parts[1:5])
                boxes.append(box)
                class_name = unified_classes[cls_id]
                self.samples.append((image_name, box, CLASS_NAMES.index(class_name)))

            for _ in range(negatives_per_image):
                self.samples.append((image_name, ("away", boxes), CLASS_NAMES.index("negative")))

    @staticmethod
    def _find_image_name(images_dir: Path, stem: str) -> str | None:
        for ext in (".jpg", ".jpeg", ".png"):
            if (images_dir / f"{stem}{ext}").exists():
                return f"{stem}{ext}"
        return None

    def __len__(self) -> int:
        return len(self.samples)

    @staticmethod
    def _crop_box(image: np.ndarray, box: tuple[float, float, float, float]) -> np.ndarray:
        h, w = image.shape[:2]
        xc, yc, bw, bh = box
        x1 = max(0, int((xc - bw / 2) * w))
        y1 = max(0, int((yc - bh / 2) * h))
        x2 = min(w, int((xc + bw / 2) * w))
        y2 = min(h, int((yc + bh / 2) * h))
        if x2 <= x1 or y2 <= y1:
            return image
        return image[y1:y2, x1:x2]

    def _rng_for(self, idx: int) -> random.Random:
        """Bo sinh so ngau nhien dung cho mau thu `idx`.

        ⚠️ LY DO PHAI CO HAM NAY (loi that da gap):
        Truoc day cac ham cat anh goi thang `random.randint(...)` tren bo sinh TOAN CUC.
        Voi tap train thi khong sao (moi epoch cat mot cho khac nhau = tang cuong du lieu,
        dung y do). Nhung voi tap VALID thi hong: moi lan danh gia lai cho ra mot bo anh
        negative KHAC NHAU, nen:
          - Khong the so sanh cong bang 2 model (Buoc 4) tren cung mot tap valid.
          - Khong the so sanh FP32 voi INT8 (Buoc 5) - hai lan goi evaluate_onnx() dung
            hai bo negative khac nhau.
        Cach sua: khi train=False, tra ve bo sinh rieng "gieo" bang (eval_seed, idx) - cung
        mot mau thi luon cat dung mot cho, du chay lai bao nhieu lan hay doi model nao.
        Khi train=True van dung bo toan cuc de giu tinh ngau nhien giua cac epoch.
        """
        if self.train:
            return random
        return random.Random((self.eval_seed, idx).__hash__())

    @staticmethod
    def _crop_away_from_boxes(
        image: np.ndarray, boxes: list[tuple[float, float, float, float]],
        rng: random.Random, max_tries: int = 10,
    ) -> np.ndarray:
        h, w = image.shape[:2]
        size = max(16, min(h, w) // 3)
        for _ in range(max_tries):
            y0 = rng.randint(0, max(0, h - size))
            x0 = rng.randint(0, max(0, w - size))
            cx, cy = (x0 + size / 2) / w, (y0 + size / 2) / h
            far_enough = all(
                abs(cx - bx) > bw / 2 + 0.05 or abs(cy - by) > bh / 2 + 0.05
                for bx, by, bw, bh in boxes
            )
            if far_enough:
                return image[y0 : y0 + size, x0 : x0 + size]
        # Khong tim duoc vi tri du xa sau max_tries lan - chap nhan co the lan mot phan lua/khoi
        return image[0:size, 0:size]

    @staticmethod
    def _crop_random(image: np.ndarray, rng: random.Random) -> np.ndarray:
        h, w = image.shape[:2]
        size = max(16, min(h, w) // 2)
        y0 = rng.randint(0, max(0, h - size))
        x0 = rng.randint(0, max(0, w - size))
        return image[y0 : y0 + size, x0 : x0 + size]

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, int]:
        image_name, crop_info, label = self.samples[idx]
        image = cv2.imread(str(self.images_dir / image_name))
        rng = self._rng_for(idx)

        if crop_info is None:
            crop = self._crop_random(image, rng)
        elif isinstance(crop_info, tuple) and crop_info[0] == "away":
            crop = self._crop_away_from_boxes(image, crop_info[1], rng)
        else:
            crop = self._crop_box(image, crop_info)

        if self.train and random.random() < 0.5:
            crop = cv2.flip(crop, 1)  # lat ngang - lua/khoi co the o ben trai hoac phai anh

        tensor = torch.from_numpy(preprocess_frame(crop, (self.crop_size, self.crop_size)))
        return tensor, label


def build_model(num_classes: int = 3) -> nn.Module:
    """MobileNetV3-Small pretrained ImageNet, doi lop phan loai cuoi thanh num_classes.

    Vi sao MobileNetV3-Small (xem docs/03_model_selection.md phan A de doi chieu voi
    cac ung vien khac da liet ke):
      - Nhe (~2.5 trieu tham so), toi uu san cho CPU/thiet bi nhung - dung muc tieu
        cua Tier 0 (chay lien tuc, khong GPU dam bao).
      - Dung pretrained ImageNet giup hoi tu nhanh hon nhieu so voi CNN tu thiet ke
        tren tap du lieu nho (vai nghin anh crop, khong phai hang trieu).

    ⚠️ MobileNetV3 pretrain o do phan giai 224x224, o day dung 96x96 (theo
    configs/cascade.yaml) de giu Tier 0 re - kien truc van chay dung (dung
    AdaptiveAvgPool2d) nhung do chinh xac co the thap hon so voi do phan giai goc.
    Day la mot danh doi ky thuat, nen ghi vao docs/03_model_selection.md khi ban
    danh gia ket qua.
    """
    weights = MobileNet_V3_Small_Weights.IMAGENET1K_V1
    model = mobilenet_v3_small(weights=weights)
    in_features = model.classifier[-1].in_features
    model.classifier[-1] = nn.Linear(in_features, num_classes)
    return model


def evaluate(
    model: nn.Module, loader: DataLoader, device: torch.device, return_preds: bool = False
):
    """Chay tren tap validation, tra ve (loss trung binh, recall theo tung lop).

    ⚠️ Theo doi RECALL, khong phai accuracy - dung tinh than da ghi trong docstring
    dau file: Tier 0 tha bao nham con hon bo sot lua/khoi that.

    return_preds=True: tra ve them (all_preds, all_labels) - dung de ve confusion
    matrix cuoi cung, khong dung trong vong lap train vi ton bo nho khong can thiet.
    """
    model.eval()
    criterion = nn.CrossEntropyLoss()
    total_loss = 0.0
    all_preds: list[int] = []
    all_labels: list[int] = []

    with torch.no_grad():
        for inputs, labels in loader:
            inputs, labels = inputs.to(device), labels.to(device)
            outputs = model(inputs)
            loss = criterion(outputs, labels)
            total_loss += loss.item() * inputs.size(0)
            all_preds.extend(outputs.argmax(dim=1).cpu().tolist())
            all_labels.extend(labels.cpu().tolist())

    avg_loss = total_loss / len(loader.dataset)

    recalls: dict[str, float] = {}
    for idx, name in enumerate(CLASS_NAMES):
        true_positive = sum(1 for p, l in zip(all_preds, all_labels) if l == idx and p == idx)
        actual_positive = sum(1 for l in all_labels if l == idx)
        recalls[name] = true_positive / actual_positive if actual_positive else 0.0

    if return_preds:
        return avg_loss, recalls, all_preds, all_labels
    return avg_loss, recalls


def plot_training_curves(history: dict[str, list[float]], out_path: Path) -> None:
    """Ve loss (train/val) va recall 3 lop theo epoch, luu thanh 1 file PNG."""
    import matplotlib.pyplot as plt

    epochs = history["epoch"]
    fig, (ax_loss, ax_recall) = plt.subplots(1, 2, figsize=(11, 4))

    ax_loss.plot(epochs, history["train_loss"], label="train_loss")
    ax_loss.plot(epochs, history["val_loss"], label="val_loss")
    ax_loss.set_xlabel("Epoch")
    ax_loss.set_ylabel("Loss")
    ax_loss.set_title("Loss theo epoch")
    ax_loss.legend()
    ax_loss.grid(alpha=0.3)

    for name in CLASS_NAMES:
        ax_recall.plot(epochs, history[f"recall_{name}"], label=f"recall({name})")
    ax_recall.set_xlabel("Epoch")
    ax_recall.set_ylabel("Recall")
    ax_recall.set_ylim(0, 1.05)
    ax_recall.set_title("Recall theo epoch (fire/smoke phai cao ~0.99)")
    ax_recall.legend()
    ax_recall.grid(alpha=0.3)

    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"[luu] Bieu do loss/recall -> {out_path}")


def plot_confusion_matrix(preds: list[int], labels: list[int], out_path: Path) -> None:
    """Ve confusion matrix 3x3 (fire/smoke/negative), luu thanh 1 file PNG."""
    import matplotlib.pyplot as plt
    from sklearn.metrics import confusion_matrix

    cm = confusion_matrix(labels, preds, labels=list(range(len(CLASS_NAMES))))

    fig, ax = plt.subplots(figsize=(4.5, 4))
    im = ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(len(CLASS_NAMES)))
    ax.set_yticks(range(len(CLASS_NAMES)))
    ax.set_xticklabels(CLASS_NAMES)
    ax.set_yticklabels(CLASS_NAMES)
    ax.set_xlabel("Du doan")
    ax.set_ylabel("Thuc te")
    ax.set_title("Confusion matrix (tap valid, model tot nhat)")

    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            color = "white" if cm[i, j] > cm.max() / 2 else "black"
            ax.text(j, i, str(cm[i, j]), ha="center", va="center", color=color)

    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"[luu] Confusion matrix -> {out_path}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=1e-4)
    parser.add_argument("--negatives-per-image", type=int, default=1,
                         help="So crop Negative sinh them cho MOI anh (ca anh co lua lan anh nen)")
    parser.add_argument("--eval-seed", type=int, default=0,
                         help="Co dinh vung cat Negative cua tap VALID. Phai giu nguyen giua "
                              "cac lan train khac nhau thi moi so sanh 2 model cong bang duoc "
                              "(doi seed = doi tap danh gia)")
    parser.add_argument("--data-root", default="data/processed/final")
    parser.add_argument("--out", default="models/edge_gate/tiny_cnn.pt")
    parser.add_argument("--num-workers", type=int, default=0,
                         help="0 an toan tren Windows; tang len neu may ban chay on dinh")
    parser.add_argument("--wandb", dest="use_wandb", action="store_true", default=True,
                         help="Bat log chi so len Weights & Biases (mac dinh: bat)")
    parser.add_argument("--no-wandb", dest="use_wandb", action="store_false",
                         help="Tat log wandb, chi in ra terminal")
    parser.add_argument("--wandb-project", default="firesmoke-tiny-cnn")
    parser.add_argument("--wandb-run-name", default=None,
                         help="Ten rieng cho lan chay nay (mac dinh: wandb tu sinh)")
    parser.add_argument("--plot-dir", default="logs/train_tiny_cnn",
                         help="Thu muc luu bieu do loss/recall + confusion matrix (file PNG that)")
    args = parser.parse_args()

    cfg = load_config("cascade")
    input_size = tuple(cfg["tier0_edge_gate"]["tiny_cnn"]["input_size"])
    unified_classes: list[str] = load_config("datasets")["classes"]

    data_root = PROJECT_ROOT / args.data_root
    train_ds = FireSmokeCropDataset(
        data_root / "train" / "images", data_root / "train" / "labels",
        unified_classes, crop_size=input_size[0],
        negatives_per_image=args.negatives_per_image, train=True,
    )
    valid_ds = FireSmokeCropDataset(
        data_root / "valid" / "images", data_root / "valid" / "labels",
        unified_classes, crop_size=input_size[0],
        negatives_per_image=args.negatives_per_image, train=False,
        eval_seed=args.eval_seed,
    )
    print(f"Train: {len(train_ds)} mau  |  Valid: {len(valid_ds)} mau "
          f"(eval_seed={args.eval_seed} - co dinh vung cat negative)")

    wandb_run = None
    if args.use_wandb:
        import wandb  # import tre - khong bat buoc cai wandb neu chay --no-wandb

        wandb_run = wandb.init(
            project=args.wandb_project,
            name=args.wandb_run_name,
            config={
                "architecture": "mobilenet_v3_small (pretrained ImageNet)",
                "epochs": args.epochs,
                "batch_size": args.batch_size,
                "lr": args.lr,
                "negatives_per_image": args.negatives_per_image,
                "input_size": input_size,
                "train_samples": len(train_ds),
                "valid_samples": len(valid_ds),
            },
        )

    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True,
                               num_workers=args.num_workers)
    valid_loader = DataLoader(valid_ds, batch_size=args.batch_size, shuffle=False,
                               num_workers=args.num_workers)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Dung thiet bi: {device}")

    model = build_model(num_classes=len(CLASS_NAMES)).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=args.lr)
    criterion = nn.CrossEntropyLoss()

    best_recall = -1.0
    out_path = PROJECT_ROOT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    plot_dir = PROJECT_ROOT / args.plot_dir

    history: dict[str, list[float]] = {
        "epoch": [], "train_loss": [], "val_loss": [],
        "recall_fire": [], "recall_smoke": [], "recall_negative": [],
    }

    for epoch in range(1, args.epochs + 1):
        model.train()
        running_loss = 0.0
        for inputs, labels in train_loader:
            inputs, labels = inputs.to(device), labels.to(device)
            optimizer.zero_grad()
            outputs = model(inputs)
            loss = criterion(outputs, labels)
            loss.backward()
            optimizer.step()
            running_loss += loss.item() * inputs.size(0)

        train_loss = running_loss / len(train_ds)
        val_loss, recalls = evaluate(model, valid_loader, device)
        fire_smoke_recall = (recalls["fire"] + recalls["smoke"]) / 2

        print(
            f"Epoch {epoch:3d}/{args.epochs}  train_loss={train_loss:.4f}  val_loss={val_loss:.4f}  "
            f"recall(fire)={recalls['fire']:.3f}  recall(smoke)={recalls['smoke']:.3f}  "
            f"recall(negative)={recalls['negative']:.3f}"
        )

        history["epoch"].append(epoch)
        history["train_loss"].append(train_loss)
        history["val_loss"].append(val_loss)
        history["recall_fire"].append(recalls["fire"])
        history["recall_smoke"].append(recalls["smoke"])
        history["recall_negative"].append(recalls["negative"])

        if wandb_run is not None:
            wandb_run.log({
                "epoch": epoch,
                "train_loss": train_loss,
                "val_loss": val_loss,
                "recall_fire": recalls["fire"],
                "recall_smoke": recalls["smoke"],
                "recall_negative": recalls["negative"],
                "recall_fire_smoke_avg": fire_smoke_recall,
            })

        # Luu model theo RECALL tot nhat, KHONG PHAI loss thap nhat - dung canh bao dau file.
        if fire_smoke_recall > best_recall:
            best_recall = fire_smoke_recall
            torch.save(model.state_dict(), out_path)
            print(f"  [luu] recall(fire+smoke) tot nhat = {best_recall:.3f} -> {out_path}")
            if wandb_run is not None:
                wandb_run.summary["best_recall_fire_smoke"] = best_recall
                wandb_run.summary["best_epoch"] = epoch

    plot_training_curves(history, plot_dir / "loss_recall_curve.png")

    # Nap lai model TOT NHAT (khong phai model o epoch cuoi) de ve confusion matrix
    # dung voi con so recall da bao cao - epoch cuoi khong nhat thiet la epoch tot nhat.
    best_model = build_model(num_classes=len(CLASS_NAMES)).to(device)
    best_model.load_state_dict(torch.load(out_path, map_location=device))
    _, _, best_preds, best_labels = evaluate(best_model, valid_loader, device, return_preds=True)
    plot_confusion_matrix(best_preds, best_labels, plot_dir / "confusion_matrix.png")

    if wandb_run is not None:
        wandb_run.log({
            "loss_recall_curve": wandb.Image(str(plot_dir / "loss_recall_curve.png")),
            "confusion_matrix_img": wandb.Image(str(plot_dir / "confusion_matrix.png")),
        })
        wandb_run.finish()

    print(f"\nHoan tat. Model tot nhat da luu: {out_path} (recall fire+smoke = {best_recall:.3f})")
    print(f"Bieu do da luu trong: {plot_dir}")
    print("Buoc tiep theo (Buoc 5): xuat sang ONNX de TinyCnnGate nap duoc, vi du:")
    print(
        "  python -c \"import torch; from train_tiny_cnn import build_model; "
        f"m=build_model(); m.load_state_dict(torch.load(r'{out_path}')); m.eval(); "
        f"torch.onnx.export(m, torch.zeros(1,3,{input_size[0]},{input_size[1]}), "
        "'models/edge_gate/tiny_cnn_fp32.onnx')\""
    )
    print("\n⚠️ NHO GHI KET QUA VAO docs/04_experiment_log.md: loss/recall theo epoch, "
          "va nhan xet rieng ve recall(negative) - neu no qua thap nghia la model 'nhut nhat', "
          "bao chay hau het moi thu (chap nhan duoc o Tier 0, nhung can ghi ro trong bao cao).")


if __name__ == "__main__":
    main()
