"""Danh muc model YOLO (kem so do) va video co san trong du an - de app cho chon."""

from __future__ import annotations

import json
from pathlib import Path

VIDEO_EXTS = {".mp4", ".avi", ".mkv", ".mov"}


def load_eval_summary(summary_path: Path) -> dict[str, dict[str, dict]]:
    """runs/eval/summary.json -> {model: {test_set: {mAP50, recall_fire, recall_smoke}}}."""
    if not summary_path.exists():
        return {}
    out: dict[str, dict[str, dict]] = {}
    for row in json.loads(summary_path.read_text(encoding="utf-8")):
        metrics = {k: v for k, v in row.items() if k not in ("model", "test_set")}
        out.setdefault(row["model"], {})[row["test_set"]] = metrics
    return out


def model_label(weights: Path) -> str:
    """runs/detect/<ten>/weights/best.pt -> <ten>; file .pt khac -> ten file (vd best(c))."""
    return weights.parent.parent.name if weights.parent.name == "weights" and weights.name == "best.pt" else weights.stem


def configured_model(root: Path, raw: str | None) -> Path | None:
    """Gia tri app.model_path trong configs/app.yaml -> file .pt (tuong doi theo goc du an). Trong -> None."""
    raw = (raw or "").strip().strip('"')
    if not raw:
        return None
    path = Path(raw) if Path(raw).is_absolute() else root / raw
    if not path.is_file():
        raise FileNotFoundError(f"model_path trong configs/app.yaml khong ton tai: {path}")
    return path


def resolve_model(root: Path, name: str, fixed: Path | None) -> Path:
    """Ten model (luu trong lan chay) -> file .pt: model co dinh neu trung ten, khong thi runs/detect/<ten>."""
    if fixed is not None and name == model_label(fixed):
        return fixed
    path = root / "runs" / "detect" / name / "weights" / "best.pt"
    if not path.exists():
        raise FileNotFoundError(f"Khong tim thay model: {path}")
    return path


def list_models(detect_dir: Path, summary_path: Path, recommended: str, fixed: Path | None = None) -> list[dict]:
    """Moi thu muc runs/detect/<ten>/weights/best.pt la 1 model. Model de xuat dung dau.

    fixed (app.model_path): chi tra ve dung model do - camera gia dinh chay 1 model co dinh.
    """
    metrics = load_eval_summary(summary_path)
    models = []
    for weights in [fixed] if fixed is not None else sorted(detect_dir.glob("*/weights/best.pt")):
        name = model_label(weights)
        models.append({
            "name": name,
            "path": str(weights),
            "size_mb": round(weights.stat().st_size / 1e6, 1),
            "modified": weights.stat().st_mtime,
            "recommended": fixed is not None or name == recommended,
            "metrics": metrics.get(name, {}),
        })
    models.sort(key=lambda m: (not m["recommended"], m["name"]))
    return models


def list_videos(root: Path, dirs: list[str]) -> list[dict]:
    """Video trong cac thu muc cau hinh. "." = chi thu muc goc (khong quet sau, tranh runs/, .venv/)."""
    videos = []
    for rel in dirs:
        base = (root / rel).resolve()
        if not base.is_dir():
            continue
        files = base.glob("*") if rel in (".", "") else base.rglob("*")
        for f in sorted(files):
            if f.is_file() and f.suffix.lower() in VIDEO_EXTS:
                group = "." if rel in (".", "") else f.parent.relative_to(base.parent).as_posix()
                videos.append({"group": group, "name": f.name, "path": str(f),
                               "size_mb": round(f.stat().st_size / 1e6, 1)})
    return videos
