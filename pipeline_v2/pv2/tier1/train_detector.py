"""Train detector Tier 1 tu file YAML thi nghiem (configs/experiments/*.yaml).

Moi thi nghiem chi khac thi nghiem mau o 1 dong (`docs/04`: "moi lan chi doi MOT thu").
`base:` cho phep ke thua: C1.yaml chi ghi `base: C0_baseline.yaml` + `imgsz: 960`.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from ..config import load_yaml, resolve

# Tham so pipeline_v2 (khong phai cua Ultralytics) — tach ra truoc khi goi .train()
_OWN_KEYS = {"base", "name", "hypothesis", "model", "data", "notes"}


def load_experiment(path: str | Path) -> dict[str, Any]:
    p = resolve(path)
    leaf = load_yaml(p)
    exp = dict(leaf)
    if "base" in leaf:
        exp = load_experiment(p.parent / leaf["base"])
        exp.update({k: v for k, v in leaf.items() if k != "base"})
    # Ten luon lay tu file la (khong ke thua ten cua file base) de moi thi nghiem 1 thu muc rieng
    exp["name"] = leaf.get("name", p.stem)
    return exp


def train_args(exp: dict[str, Any], data_override: str | None = None, **overrides: Any) -> dict[str, Any]:
    args = {k: v for k, v in exp.items() if k not in _OWN_KEYS}
    args.update({k: v for k, v in overrides.items() if v is not None})
    args["data"] = str(resolve(data_override or exp["data"]))
    args["name"] = overrides.get("name") or exp["name"]
    if "project" in args:  # Ultralytics tinh duong dan tuong doi theo cwd -> co dinh ve goc pipeline_v2
        args["project"] = str(resolve(args["project"]))
    return args


def use_clean_labels(data_yaml: str | Path) -> Path | None:
    """data.yaml co khoa `labels_clean` (scripts/data/clean_labeled.py) -> Ultralytics doc nhan tu do.

    Dataset duoc dung o tien trinh chinh nen worker DataLoader (spawn tren Windows) nhan nhan da nap san.
    """
    from ..data.label_clean import label_finder, make_img2label
    root = load_yaml(data_yaml).get("labels_clean")
    if not root:
        return None
    import ultralytics.data.dataset as ud

    original = getattr(ud.img2label_paths, "__wrapped__", ud.img2label_paths)
    patched = make_img2label(label_finder(data_yaml), original)
    patched.__wrapped__ = original
    ud.img2label_paths = patched
    print(f"[train] nhan doc tu {root} (raw giu nguyen)")
    return Path(root)


def resume(last_pt: str | Path, **overrides: Any) -> Path:
    """Train tiep run bi dung tu last.pt (tham so lay tu checkpoint; Ultralytics chi cho doi vai khoa nhu
    workers, batch, device). Nhan sach van tro theo data.yaml luu trong checkpoint."""
    from ultralytics import RTDETR, YOLO
    from .custom_modules import register
    register()  # module tu viet (SimAM, C2SimAM) trong YAML kien truc
    from .robust_data import install
    install()  # Drive mat ket noi -> cho thay vi chet run
    last = resolve(last_pt)
    model = RTDETR(str(last)) if "rtdetr" in str(last).lower() else YOLO(str(last))
    use_clean_labels(model.ckpt["train_args"]["data"])
    print(f"[train] resume {last}  ghi de = {overrides}")
    results = model.train(resume=True, **{k: v for k, v in overrides.items() if v is not None})
    best = Path(getattr(results, "save_dir", None) or model.trainer.save_dir) / "weights" / "best.pt"
    print(f"[train] xong -> {best}")
    return best


def train(exp_path: str | Path, data_override: str | None = None, dry_run: bool = False, **overrides: Any) -> Path | None:
    """`overrides`: ghi de tham so Ultralytics tu dong lenh (vd project, device, batch, epochs)."""
    exp = load_experiment(exp_path)
    args = train_args(exp, data_override, **overrides)
    print(f"[train] {exp['name']}: model={exp['model']}  gia thuyet: {exp.get('hypothesis', '-')}")
    print(f"[train] args = {args}")
    if dry_run:
        return None
    try:
        from ultralytics import RTDETR, YOLO
        from .custom_modules import register
        register()  # module tu viet (SimAM, C2SimAM) trong YAML kien truc
        from .robust_data import install
        install()  # Drive mat ket noi -> cho thay vi chet run
    except ImportError as e:  # pragma: no cover
        raise ImportError("Can `pip install ultralytics`") from e
    use_clean_labels(args["data"])
    model = RTDETR(exp["model"]) if "rtdetr" in str(exp["model"]).lower() else YOLO(exp["model"])
    results = model.train(**args)
    save_dir = Path(getattr(results, "save_dir", None) or model.trainer.save_dir)
    best = save_dir / "weights" / "best.pt"
    print(f"[train] xong -> {best}")
    return best
