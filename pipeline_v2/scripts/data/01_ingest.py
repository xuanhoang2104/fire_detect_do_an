"""Giai doan A — nap video/anh khong nhan -> work/frames + manifest.csv + videos.csv.

    python scripts/data/01_ingest.py [--config ...]
    python scripts/data/01_ingest.py --report-ir     # in ti le khung IR tung video de chinh nguong

Chay `prepare_labeled.py` TRUOC: bo loc ro ri can danh sach valid/test cua cac bo co bbox
(`paths.lists`). Neu chua co, bo loc bi bo qua va script canh bao.

`videos.csv` co cot `fire_start_sec` (mac dinh 0 cho video duong). Sua tay neu lua khong co tu dau
video — chi so ONFIRE (docs/06) phu thuoc moc nay.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import P, get_config, resolve  # noqa: E402
from pv2.data.ingest_videos import (IMAGE_EXTS, VIDEO_EXTS, assign_splits, check_no_video_leak, find_media,
                                    ingest_images, ingest_video, resolve_label)
from pv2.data.leak_filter import filter_leaks, load_or_hash
from pv2.data.manifest import write_manifest


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--report-ir", action="store_true")
    args = ap.parse_args()
    cfg = get_config(args.config)
    ic = cfg["ingest"]
    labels = ic["category_labels"]
    records, videos = [], []
    for src in ic.get("video_sources") or []:
        root = resolve(src["root"])
        if not root.exists():
            print(f"[bo qua] khong co thu muc {root}")
            continue
        for vp in find_media(root, VIDEO_EXTS):
            res = resolve_label(vp, root, src, labels)
            if res is None:
                print(f"[bo qua] {vp.name}: chua khai bao nhan (category_labels/folder_labels/default_label)")
                continue
            label, cat = res
            try:
                recs = ingest_video(vp, P(cfg, "frames"), source=src["source"], video_label=label, category=cat,
                                    sample_fps=src.get("sample_fps", ic["sample_fps"]),
                                    scene_change=ic["scene_change"],
                                    dedup_dist=ic["dedup_dist"], max_ir_colorfulness=ic["max_ir_colorfulness"],
                                    jpeg_quality=ic.get("jpeg_quality", 92),
                                    min_gap_sec=ic.get("min_gap_sec", 0.5))
            except IOError as e:
                print(f"[loi] {e}")
                continue
            records += recs
            vid = f"{src['source']}__{vp.stem}"
            videos.append({"video_id": vid, "path": str(vp), "video_label": label, "category": cat,
                           "fire_start_sec": 0.0 if label == "pos" else "", "source": src["source"]})
            ir = sum(r.is_ir for r in recs) / max(1, len(recs))
            print(f"  {vid:55s} {label:15s} {len(recs):4d} khung  IR={ir:.2f}", flush=True)
    for src in ic.get("image_sources") or []:
        root = resolve(src["root"])
        if not root.exists():
            print(f"[bo qua] khong co thu muc {root}")
            continue
        recs = ingest_images(root, source=src["source"], max_ir_colorfulness=ic["max_ir_colorfulness"],
                             label_fn=lambda p, root=root, src=src: resolve_label(p, root, src, labels))
        records += recs
        print(f"  [anh] {src['source']}: {len(recs)} anh", dict(Counter(r.video_label for r in recs)), flush=True)

    if not records:
        raise SystemExit("Khong nap duoc khung nao — kiem tra paths/video_sources trong config")

    # Bo loc ro ri: bo khung khong nhan trung anh valid/test cua bo co bbox
    lists = P(cfg, "lists")
    ref_imgs = [Path(l) for s in ("valid", "test") if (lists / f"{s}.txt").exists()
                for l in (lists / f"{s}.txt").read_text(encoding="utf-8").splitlines() if l]
    # Bo danh gia muc anh (image_eval_sets) cung la "test": khung gan trung chung khong duoc train
    raw = resolve(cfg["paths"]["raw"])
    ref_imgs += [p for d in cfg.get("image_eval_sets", []) for p in sorted((raw / d).rglob("*"))
                 if p.suffix.lower() in IMAGE_EXTS]
    if ref_imgs:
        print(f"[ro ri] tinh pHash {len(ref_imgs)} anh valid/test (co cache)...", flush=True)
        ref = load_or_hash(ref_imgs, P(cfg, "work") / "phash_cache_ref.csv")
        before = len(records)
        records, dropped = filter_leaks(records, ref, ic.get("leak_max_dist", 6))
        print(f"[ro ri] loai {before - len(records)} khung trung anh valid/test:", dict(dropped))
    else:
        print("[CANH BAO] chua co danh sach valid/test (chay prepare_labeled.py truoc) -> bo qua loc ro ri")

    assign_splits(records, ic["split_fractions"], cfg["seed"], ic.get("holdout_patterns", []))
    check_no_video_leak(records)
    write_manifest(P(cfg, "manifest"), records)
    vcsv = P(cfg, "manifest").parent / "videos.csv"
    split_of = {r.video_id: r.split for r in records}
    with open(vcsv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["video_id", "path", "video_label", "category", "fire_start_sec", "split",
                                          "source"])
        w.writeheader()
        for v in videos:
            w.writerow({**v, "split": split_of.get(v["video_id"], "")})

    print(f"\n[manifest] {len(records)} khung -> {P(cfg, 'manifest')}")
    print("  theo nguon :", dict(Counter(r.source for r in records)))
    print("  theo nhan  :", dict(Counter(r.video_label for r in records)))
    print("  theo tap   :", dict(Counter(r.split for r in records)))
    print(f"  khung IR   : {sum(r.is_ir for r in records)}")
    print(f"[videos] {len(videos)} video -> {vcsv}  (sua fire_start_sec neu can)")
    if args.report_ir:
        by_vid = defaultdict(list)
        for r in records:
            by_vid[r.video_id].append(r.is_ir)
        for v, flags in sorted(by_vid.items()):
            print(f"  {v:55s} ti le IR = {sum(flags) / len(flags):.2f}")


if __name__ == "__main__":
    main()
