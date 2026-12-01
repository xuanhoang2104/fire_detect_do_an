"""Danh gia ca he thong theo VIDEO: nhieu bo quyet dinh tren cung ket qua Tier 0 + YOLO (Tier 2 - S6, Buoc 10).

    .\\.venv\\Scripts\\python.exe scripts/evaluate_system.py                     # lo tune, 3 bo quyet dinh
    .\\.venv\\Scripts\\python.exe scripts/evaluate_system.py --split eval        # lo eval (S8 - CHAY 1 LAN, khong chinh gi sau do)
    .\\.venv\\Scripts\\python.exe scripts/evaluate_system.py --limit 3           # thu nhanh 3 video

Video lay tu DATA/video_manifest.csv (usable = 1, cot split). Moi khung chay Tier 0 + YOLO MOT lan, ket qua dua
vao TAT CA bo quyet dinh (simple / assoc / tier2, deu boc chot Nguy hiem + giu Nghi ngo nhu app) -> so sanh cong bang.
Xu ly 15 khung/giay (= camera EZVIZ), thu ve rong 640 px.

Ket qua: runs/eval/system_<split>_<YYYYmmdd_HHMM>/
    videos.csv    - moi video x bo quyet dinh: muc cao nhat, bao dau tien, % thoi gian moi muc, ly do bao dau
    summary.md    - bang: phat hien lua that, bao nham THEO TUNG LOAI nhieu, recall/FPR theo 2 quy uoc
    timelines.json- cac lan doi muc (de ve bieu do / xem lai)
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from firesmoke.config import load_config  # noqa: E402
from firesmoke.decision.base import make_decider  # noqa: E402
from firesmoke.evaluation.system_eval import LevelTimeline, category_of, summarize, video_row  # noqa: E402
from run_pipeline import build_components, default_model_name, model_path  # noqa: E402
from tier2_demo import frames  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", default="tune", help="lo video trong video_manifest.csv (tune | eval)")
    parser.add_argument("--deciders", default="simple,assoc,tier2")
    parser.add_argument("--model", help="ten model trong runs/detect (mac dinh: model de xuat)")
    parser.add_argument("--model-path", help="file .pt bat ky (vd F(C)/F1/best.pt) - thay cho --model")
    parser.add_argument("--imgsz", type=int, help="kich thuoc dau vao YOLO (mac dinh: configs/cascade.yaml)")
    parser.add_argument("--tag", default="", help="them vao ten thu muc ket qua (vd F1_800)")
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--fps", type=float, default=15.0)
    parser.add_argument("--no-gate", action="store_true", help="bo Tier 0 (YOLO chay moi khung)")
    parser.add_argument("--limit", type=int, default=0, help="chi chay N video dau (thu nhanh)")
    parser.add_argument("--v2", default="", help="JSON ghi de decision.v2, vd {\"settings_overrides\": {}} = nguong goc nhom")
    args = parser.parse_args()

    app_cfg = load_config("app")
    if args.v2:   # thu thiet lap khac cho he thong nhom ma khong sua configs/app.yaml
        app_cfg["decision"]["v2"] = {**app_cfg["decision"]["v2"], **json.loads(args.v2)}
    names = [n.strip() for n in args.deciders.split(",") if n.strip()]
    with (ROOT / "DATA" / "video_manifest.csv").open(encoding="utf-8-sig") as fh:
        videos = [r for r in csv.DictReader(fh) if r["usable"] == "1" and r["split"] == args.split]
    if args.limit:
        videos = videos[:args.limit]
    if not videos:
        raise SystemExit(f"[loi] Khong co video nao co split = '{args.split}' trong DATA/video_manifest.csv")

    if args.model_path:
        weights = Path(args.model_path) if Path(args.model_path).is_absolute() else ROOT / args.model_path
        model_name = f"{weights.parent.name}/{weights.name}"
    else:
        model_name = args.model or default_model_name(app_cfg)   # ton trong app.model_path (model co dinh) neu co
        weights = model_path(model_name, app_cfg)
    gate, detector, _ = build_components(app_cfg, weights, args.conf, "simple", imgsz=args.imgsz)
    tag = f"_{args.tag}" if args.tag else ""
    out = ROOT / "runs" / "eval" / f"system_{args.split}{tag}_{time.strftime('%Y%m%d_%H%M')}"
    out.mkdir(parents=True, exist_ok=True)
    print(f"Lo '{args.split}': {len(videos)} video | model {model_name} | bo quyet dinh: {', '.join(names)} | "
          f"Tier 0: {'tat' if args.no_gate else 'bat'}\nKet qua -> {out}")

    rows, timelines, t_start = [], {}, time.time()
    total_sec = sum(float(v["seconds"] or 0) for v in videos)
    done_sec = 0.0
    for k, v in enumerate(videos, 1):
        meta = {"video": Path(v["path"]).name, "category": category_of(v), "expected": v["expected"]}
        deciders = {n: make_decider({**app_cfg["decision"], "backend": n}) for n in names}
        tls = {n: LevelTimeline() for n in names}
        gate.reset()
        n_frames = n_yolo = 0
        t = 0.0
        for fr, t in frames(ROOT / v["path"], args.fps, 640):
            triggered = args.no_gate or gate.process(fr).triggered
            dets = detector.detect(fr) if triggered else []
            n_frames += 1
            n_yolo += bool(triggered)
            for n, dec in deciders.items():
                d = dec.update(t, dets, fr)
                tls[n].update(t, d.level if d is not None else None, d.reason if d is not None else "")
        for n in names:
            tls[n].finish(t + 1.0 / args.fps)
            row = {**video_row(meta, n, tls[n]), "yolo_ratio": round(n_yolo / max(n_frames, 1), 3)}
            rows.append(row)
            timelines.setdefault(meta["video"], {})[n] = [(round(tt, 2), lv.label, why) for tt, lv, why in tls[n].changes]
            close = getattr(deciders[n], "close", None)   # v2: xoa camera tren may chu he thong nhom sau moi video
            if close is not None:
                close()
        done_sec += float(v["seconds"] or 0)
        el = time.time() - t_start
        eta = el / max(done_sec, 1) * (total_sec - done_sec) / 60
        print(f"[{k}/{len(videos)}] {meta['video'][:42]:42} {meta['category']:16} "
              + " ".join(f"{n}:{tls[n].max_level.label[:4]}" for n in names)
              + f" | {el / 60:.1f} ph, con ~{eta:.1f} ph", flush=True)
        _write(out, rows, timelines, args, model_name)   # ghi sau moi video - dung giua chung van con ket qua

    print(f"\nXONG -> {out / 'summary.md'}")


def _write(out: Path, rows, timelines, args, model_name) -> None:
    with (out / "videos.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (out / "timelines.json").write_text(json.dumps(timelines, ensure_ascii=False, indent=1), encoding="utf-8")
    head = (f"# Đánh giá hệ thống — lô `{args.split}`\n\n"
            f"- Model YOLO: `{model_name}` (conf {args.conf}, imgsz {args.imgsz or 'mặc định'}), {args.fps:g} khung/giây, rộng 640 px, "
            f"Tier 0 {'tắt' if args.no_gate else 'bật'}\n"
            f"- Bộ quyết định: {args.deciders} — đều bọc chốt Nguy hiểm + giữ Nghi ngờ 60 s như app"
            + (f" · v2 ghi đè: `{args.v2}`" if args.v2 else "") + "\n"
            f"- Đơn vị: **video** (báo = mức cao nhất trong video). Nguồn: `DATA/video_manifest.csv`\n\n")
    (out / "summary.md").write_text(head + summarize(rows), encoding="utf-8")


if __name__ == "__main__":
    main()
