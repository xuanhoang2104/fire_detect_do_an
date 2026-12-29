"""Dung danh sach train/valid/test tu cac bo co bbox doc tai cho (khong copy anh).

    python scripts/data/prepare_labeled.py --config configs/pipeline_real.yaml
    python scripts/data/prepare_labeled.py --config ... --subset-train 4000 --subset-test 1000 --out work/lists/cpu_trial

- Doi ma lop tai cho theo `class_map` (D-Fire: 0=smoke,1=fire -> 0=fire,1=smoke), an toan khi chay lai.
- Bo khong co valid (D-Fire) -> tach `carve_valid` ti le train theo cum pHash.
- Kiem tra: giao giua cac tap rong; in thong ke box theo lop de doi chieu README tac gia.
"""
from __future__ import annotations

import argparse
import random
import sys
from collections import Counter
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import P, get_config, resolve  # noqa: E402
from pv2.data.regroup_split import carve_grouped_valid
from pv2.data.sources import apply_class_map, collect, label_path, label_stats


def sample_by_source(paths: dict[str, list[Path]], n: int, seed: int) -> list[Path]:
    """Lay n anh, chia deu theo nguon (moi nguon toi da phan cua no)."""
    rng = random.Random(seed)
    per = max(1, n // max(1, len(paths)))
    out = []
    for src, ps in paths.items():
        ps = list(ps)
        rng.shuffle(ps)
        out += ps[:per]
    return sorted(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--out", help="thu muc danh sach (mac dinh paths.lists)")
    ap.add_argument("--subset-train", type=int)
    ap.add_argument("--subset-valid", type=int)
    ap.add_argument("--subset-test", type=int)
    ap.add_argument("--no-stats", action="store_true")
    ap.add_argument("--raw", help="ghi de paths.raw, vd ban sao cuc bo E:/firesmoke_local/raw de train nhanh")
    args = ap.parse_args()
    cfg = get_config(args.config)
    out = resolve(args.out) if args.out else P(cfg, "lists")
    out.mkdir(parents=True, exist_ok=True)
    base = resolve(args.raw or cfg["paths"]["raw"])
    per_split: dict[str, dict[str, list[Path]]] = {"train": {}, "valid": {}, "test": {}}

    for src in cfg["labeled_sources"]:
        name = src["name"]
        if not src.get("enabled", True):
            print(f"[{name}] tat trong config -> bo qua")
            continue
        splits = collect(src, base)
        if not any(splits.values()):
            print(f"[{name}] KHONG tim thay anh o {src['root']} -> bo qua")
            continue
        label_dirs = sorted({label_path(p).parent for ps in splits.values() for p in ps})
        n = apply_class_map(label_dirs, src.get("class_map", {0: 0, 1: 1}))
        if n:
            print(f"[{name}] doi ma lop {src['class_map']} cho {n} file nhan (ban goc: labels_orig/)")
        if src.get("carve_valid") and not splits.get("valid"):
            tr, va = carve_grouped_valid(splits["train"], src["carve_valid"], cfg["seed"])
            splits["train"], splits["valid"] = tr, va
            print(f"[{name}] tach {len(va)} anh train -> valid theo cum pHash")
        for s in ("train", "valid", "test"):
            per_split[s][name] = splits.get(s, [])
        if not args.no_stats:
            for s in ("train", "valid", "test"):
                if splits.get(s):
                    print(f"  {name:20s} {s:5s} {label_stats(splits[s])}", flush=True)

    sizes = {"train": args.subset_train, "valid": args.subset_valid, "test": args.subset_test}
    final = {}
    for s, by_src in per_split.items():
        all_imgs = sorted(p for ps in by_src.values() for p in ps)
        final[s] = sample_by_source(by_src, sizes[s], cfg["seed"]) if sizes[s] else all_imgs

    a, b, c = (set(map(str, final[s])) for s in ("train", "valid", "test"))
    assert not (a & b or a & c or b & c), "Ro ri: cung 1 anh nam o 2 tap"
    for s, ps in final.items():
        (out / f"{s}.txt").write_text("\n".join(str(p) for p in ps) + "\n", encoding="utf-8")
        chosen = set(ps)
        print(f"[{s}] {len(ps)} anh", dict(Counter(src for src, lst in per_split[s].items()
                                                    for p in lst if p in chosen)))
    (out / "data.yaml").write_text(yaml.safe_dump({
        "path": str(out), "train": "train.txt", "val": "valid.txt", "test": "test.txt",
        "names": {0: "fire", 1: "smoke"}}, sort_keys=False), encoding="utf-8")
    print(f"[ok] {out / 'data.yaml'}")


if __name__ == "__main__":
    main()
