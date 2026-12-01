"""BUOC 4b - Train mot CNN NHO TU THIET KE de doi chung voi MobileNetV3-Small
(scripts/train_tiny_cnn.py), phuc vu docs/03_model_selection.md phan A4:
"so sanh voi it nhat 1 ung vien khac de chung minh lua chon co can cu".

    python scripts/train_custom_cnn.py --epochs 30

DUNG CHUNG voi train_tiny_cnn.py: dataset (FireSmokeCropDataset), ham tien xu ly
(preprocess_frame), ham danh gia (evaluate), ham ve bieu do - CHI KHAC kien truc
model. Lam vay de phep so sanh la CONG BANG: cung du lieu, cung cach danh gia,
chi doi 1 bien duy nhat (kien truc) - dung nguyen tac "moi lan chi doi mot thu"
da ghi trong docs/04_experiment_log.md.

KIEN TRUC: 4 khoi Conv-BN-ReLU-MaxPool, khong dung pretrained, khong dung khoi
inverted-residual/depthwise-separable nhu MobileNet - don gian hon nhieu, it
tham so hon nhieu (~80 nghin so voi ~1.5 trieu), nhung phai tu hoc dac trung tu
dau tren du lieu nho (khong co loi the transfer learning).

KET QUA MONG DOI (gia thuyet can kiem chung, khong phai da biet truoc):
    - Hoi tu cham hon MobileNetV3-Small (khong co trong so pretrained lam diem xuat phat)
    - Recall co the thap hon, dac biet lop smoke (kho hoc nhat, xem log train_tiny_cnn.py lan 1)
    - Nhung nhe hon nhieu -> suy luan tren CPU co the nhanh hon - do that o Buoc 5
      bang scripts/quantize_int8.py, dung suy doan.

GHI CA HAI KET QUA (MobileNetV3-Small va CNN nay) VAO CUNG 1 BANG trong
docs/03_model_selection.md phan A4 va docs/04_experiment_log.md - do la "chung
minh bang so" ma hoi dong danh gia cao hon la chi noi "toi chon X vi no nhe".
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import torch
import torch.nn as nn
from torch.utils.data import DataLoader

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dotenv import load_dotenv  # noqa: E402

from firesmoke.config import PROJECT_ROOT, load_config  # noqa: E402
from firesmoke.edge_gate.tiny_cnn import CLASS_NAMES  # noqa: E402
from train_tiny_cnn import (  # noqa: E402
    FireSmokeCropDataset,
    evaluate,
    plot_confusion_matrix,
    plot_training_curves,
)

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


class TinyCustomCNN(nn.Module):
    """CNN tu thiet ke, train TU DAU (khong pretrained) - ung vien doi chung voi
    MobileNetV3-Small.

    Kien truc: 4 khoi Conv-BN-ReLU, giam kich thuoc dan bang MaxPool, ket thuc bang
    AdaptiveAvgPool2d(1) + 1 lop Linear. Khong dung depthwise separable conv hay
    inverted residual nhu MobileNet - don gian hon nhieu de giai thich trong bao cao,
    it tham so hon nhieu, nhung khong co loi the transfer learning.
    """

    def __init__(self, num_classes: int = 3):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 16, kernel_size=3, padding=1), nn.BatchNorm2d(16), nn.ReLU(inplace=True),
            nn.MaxPool2d(2),  # 96 -> 48
            nn.Conv2d(16, 32, kernel_size=3, padding=1), nn.BatchNorm2d(32), nn.ReLU(inplace=True),
            nn.MaxPool2d(2),  # 48 -> 24
            nn.Conv2d(32, 64, kernel_size=3, padding=1), nn.BatchNorm2d(64), nn.ReLU(inplace=True),
            nn.MaxPool2d(2),  # 24 -> 12
            nn.Conv2d(64, 96, kernel_size=3, padding=1), nn.BatchNorm2d(96), nn.ReLU(inplace=True),
            nn.AdaptiveAvgPool2d(1),  # -> 1x1, chap nhan anh dau vao kich thuoc bat ky
        )
        self.classifier = nn.Linear(96, num_classes)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.features(x)
        x = torch.flatten(x, 1)
        return self.classifier(x)


def count_parameters(model: nn.Module) -> int:
    return sum(p.numel() for p in model.parameters() if p.requires_grad)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=1e-3,
                         help="Cao hon MobileNetV3 (1e-4) vi train tu dau, khong tinh chinh")
    parser.add_argument("--negatives-per-image", type=int, default=1)
    parser.add_argument("--data-root", default="data/processed/final")
    parser.add_argument("--out", default="models/edge_gate/tiny_cnn_custom.pt")
    parser.add_argument("--plot-dir", default="logs/train_tiny_cnn_custom")
    parser.add_argument("--num-workers", type=int, default=0)
    parser.add_argument("--wandb", dest="use_wandb", action="store_true", default=True)
    parser.add_argument("--no-wandb", dest="use_wandb", action="store_false")
    parser.add_argument("--wandb-project", default="firesmoke-tiny-cnn",
                         help="Cung project voi train_tiny_cnn.py de so sanh tren cung 1 dashboard")
    parser.add_argument("--wandb-run-name", default="custom_cnn")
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
    )
    print(f"Train: {len(train_ds)} mau  |  Valid: {len(valid_ds)} mau")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Dung thiet bi: {device}")

    model = TinyCustomCNN(num_classes=len(CLASS_NAMES)).to(device)
    n_params = count_parameters(model)
    print(f"So tham so co the train: {n_params:,} (so sanh: MobileNetV3-Small ~1.5 trieu)")

    wandb_run = None
    if args.use_wandb:
        import wandb  # noqa: PLC0415

        wandb_run = wandb.init(
            project=args.wandb_project,
            name=args.wandb_run_name,
            config={
                "architecture": "custom_cnn (train tu dau, khong pretrained)",
                "num_params": n_params,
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

        if fire_smoke_recall > best_recall:
            best_recall = fire_smoke_recall
            torch.save(model.state_dict(), out_path)
            print(f"  [luu] recall(fire+smoke) tot nhat = {best_recall:.3f} -> {out_path}")
            if wandb_run is not None:
                wandb_run.summary["best_recall_fire_smoke"] = best_recall
                wandb_run.summary["best_epoch"] = epoch

    plot_training_curves(history, plot_dir / "loss_recall_curve.png")

    best_model = TinyCustomCNN(num_classes=len(CLASS_NAMES)).to(device)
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
    print(f"So tham so: {n_params:,}")
    print("\n⚠️ SO SANH voi ket qua MobileNetV3-Small (train_tiny_cnn.py) va ghi ca 2 vao "
          "docs/03_model_selection.md phan A4 + docs/04_experiment_log.md.")


if __name__ == "__main__":
    main()
