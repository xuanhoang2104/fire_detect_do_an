"""Demo tung buoc Tier 2 tren 1 video - xem output bang mat (bang moi giay + video ve vet).

    .\\.venv\\Scripts\\python.exe scripts/tier2_demo.py --stage tracker  --video DATA/positives/real_fire_night/04_giay_hong-ngoai_vuon_dem_chinh.mp4
    .\\.venv\\Scripts\\python.exe scripts/tier2_demo.py --stage features --video DATA/hard_negatives/altar_night/13_nen_led-mau_tu-sang_khach_dem_canh.mp4

Cac stage (them dan theo cac buoc trong docs/21_thiet_ke_tier2.md):
    tracker   - S2: tach vet. Moi giay: so khung co box, dien tich, vet song bao lau.
    features  - S3: 4 dac trung moi vet: K = kich thuoc (% khung), H = doi hinh dang (0..1),
                L = lon len (log2: 1 = to gap doi), C = dao dong anh sang ca khung (%); che do mau / ir.
    fuzzy     - S4: logic mo: moi vet -> bo luat (fire/smoke), diem rui ro 0..100, muc, luat kich hoat manh nhat.
    tier2     - S5: Tier 2 hoan chinh NHU TRONG APP (chong nhieu 2 s + chot Nguy hiem): muc + ly do moi giay.
    compare   - S5: cung ket qua YOLO -> 3 bo quyet dinh: simple (tam) / assoc (kieu bai AAIML) / tier2.

Ket qua video: runs/eval/tier2_demo/<ten video>_<stage>.mp4  (mo bang trinh phat video tren may).
Xu ly giong app: ~15 khung/giay, thu ve rong 640 px, model de xuat trong configs/app.yaml.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from firesmoke.config import PROJECT_ROOT, load_config  # noqa: E402
from firesmoke.detection.yolo_detector import YoloDetector  # noqa: E402
from firesmoke.decision.base import Level, make_decider  # noqa: E402
from firesmoke.fuzzy.inference import FuzzyInferenceEngine, rule_set_for_track  # noqa: E402
from firesmoke.temporal.features import FeatureExtractor, SceneState  # noqa: E402
from firesmoke.temporal.tracker import TrackAssociator  # noqa: E402

LEVEL_VN = {"safe": "AN TOAN", "suspicious": "NGHI NGO", "danger": "NGUY HIEM"}
COLORS = [(40, 40, 230), (230, 170, 40), (60, 200, 60), (200, 60, 200), (0, 200, 230), (230, 120, 120)]


def demo_model(app_cfg: dict) -> Path:
    """Model giong app: app.model_path (model co dinh) neu co, khong thi model de xuat."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from run_pipeline import default_model_name, model_path

    return model_path(default_model_name(app_cfg), app_cfg)


def frames(video: Path, target_fps: float, width: int):
    """(khung da thu nho, thoi diem giay) - bo bot khung cho dung target_fps."""
    cap = cv2.VideoCapture(str(video))
    src_fps = cap.get(cv2.CAP_PROP_FPS) or target_fps
    step = max(1, round(src_fps / target_fps))
    i = -1
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        i += 1
        if i % step:
            continue
        h, w = fr.shape[:2]
        if w > width:
            fr = cv2.resize(fr, (width, round(h * width / w)), interpolation=cv2.INTER_AREA)
        yield fr, i / src_fps
    cap.release()


def draw(frame, tracks, t, labels: dict[int, str], header: str, colors: dict | None = None):
    out = frame.copy()
    used: list[tuple[int, int, int, int]] = []          # o chu da ve - nhan sau khong de len nhan truoc
    for tr in sorted(tracks, key=lambda tr: tr.box[1]):
        x1, y1, x2, y2 = (int(v) for v in tr.box)
        color = (colors or {}).get(tr.id) or COLORS[tr.id % len(COLORS)]
        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2 if tr.confirmed else 1)
        tag = labels.get(tr.id) or f"#{tr.id} {tr.cls}{'' if tr.confirmed else ' ?'}"
        (tw, th), _ = cv2.getTextSize(tag, cv2.FONT_HERSHEY_SIMPLEX, 0.42, 1)
        tx, ty = x1, max(th + 22, y1 - 4)
        while any(tx < ux2 and tx + tw > ux1 and ty - th < uy2 and ty > uy1 for ux1, uy1, ux2, uy2 in used):
            ty += th + 4                                    # trung nhan khac -> dich xuong 1 dong
        used.append((tx, ty - th, tx + tw, ty + 2))
        cv2.rectangle(out, (tx - 1, ty - th - 2), (tx + tw + 1, ty + 3), (20, 20, 20), -1)
        cv2.putText(out, tag, (tx, ty), cv2.FONT_HERSHEY_SIMPLEX, 0.42, color, 1, cv2.LINE_AA)
    cv2.rectangle(out, (0, 0), (out.shape[1], 20), (30, 30, 30), -1)
    cv2.putText(out, f"t={t:5.1f}s  {header}", (6, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
    return out


def run(args, app_cfg):
    t2 = app_cfg["decision"]["tier2"]
    fcfg = t2["features"]
    assoc = TrackAssociator(**t2["tracker"])
    scene = SceneState(bright_threshold=fcfg["bright_threshold"], mode_vote_sec=fcfg["mode_vote_sec"],
                       jump_threshold=fcfg["jump_threshold"], transition_sec=fcfg["transition_sec"],
                       keep_sec=fcfg["scene_growth_sec"] + fcfg["window_sec"] + 5)
    fx = FeatureExtractor(**fcfg)
    engine = FuzzyInferenceEngine(load_config(t2["fuzzy_config"])) if args.stage == "fuzzy" else None
    core_thr = float(t2["ir_smoke_as_fire_core"])

    def evaluate(tr, t):
        """(dac trung, bo luat, InferenceResult) hoac None neu vet chua du dieu kien."""
        f = fx.compute(tr, scene, t)
        if f is None:
            return None
        rs = rule_set_for_track(tr.cls, f.mode, f.loi_sang, core_thr)
        inputs = {"kich_thuoc": f.kich_thuoc, "doi_hinh_dang": f.doi_hinh_dang, "lon_len": f.lon_len,
                  "dao_dong_canh": f.dao_dong_canh}
        return f, rs, engine.infer_detail(inputs, variant=f.mode, rule_set=rs)
    model = demo_model(app_cfg)
    det = YoloDetector(model, conf_threshold=args.conf)
    video = Path(args.video) if Path(args.video).is_absolute() else PROJECT_ROOT / args.video
    out_dir = PROJECT_ROOT / "runs" / "eval" / "tier2_demo"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{video.stem}_{args.stage}.mp4"
    writer, seen, next_print = None, {}, 0.0

    print(f"Video: {video.name}")
    if args.stage == "tracker":
        print("Moi giay: vet DA XAC NHAN (#so lop, so khung CO box trong giay vua qua, dien tich trung vi % khung, "
              "vet song bao lau)")
    elif args.stage == "features":
        print("Moi giay: vet DA XAC NHAN va du 4 s du lieu. K = kich thuoc (% khung), H = doi hinh dang (0..1), "
              "L = lon len (log2, 1 = to gap doi), C = dao dong anh sang ca khung (%)")
    else:
        print("Moi giay: vet lop->bo luat, 4 dac trung => diem rui ro/100 MUC (luat kich hoat manh nhat). "
              "Bo luat 'fire': vet lua + vet khoi co loi sang o hong ngoai; 'smoke': khoi (toi da Nghi ngo).")
    for fr, t in frames(video, args.fps, 640):
        if args.max_seconds and t > args.max_seconds:
            break
        dets = det.detect(fr)
        scene.update(t, fr, dets)
        tracks = assoc.update(t, dets, fr.shape[:2])
        fx.observe(t, tracks, scene)

        labels, parts, colors = {}, [], {}
        for tr in tracks:
            info = seen.setdefault(tr.id, {"cls": tr.cls, "born": tr.born_at, "last": t, "n": 0, "hit": 0,
                                           "areas": [], "confirmed": False, "feats": []})
            s = tr.samples[-1]
            info.update(last=t, confirmed=info["confirmed"] or tr.confirmed)
            info["n"] += 1
            info["hit"] += s.detected
            if s.detected:
                info["areas"].append(s.area_ratio * 100)
            if args.stage == "features" and tr.confirmed:
                f = fx.compute(tr, scene, t)
                if f is not None:
                    info["feats"].append(f)
                    labels[tr.id] = f"#{tr.id} {tr.cls} K{f.kich_thuoc:.1f} H{f.doi_hinh_dang:.2f} L{f.lon_len:.1f}"
            if args.stage == "fuzzy" and tr.confirmed:
                ev = evaluate(tr, t)
                if ev is not None:
                    f, rs, res = ev
                    info["feats"].append(f)
                    info.setdefault("scores", []).append(res.score)
                    rules = info.setdefault("rules", {})
                    if res.fired:
                        rules[res.fired[0].rule.id] = rules.get(res.fired[0].rule.id, 0) + 1
                    labels[tr.id] = f"#{tr.id} {rs} {res.score:.0f} {LEVEL_VN[res.label]}"
                    colors[tr.id] = {"safe": (60, 200, 60), "suspicious": (0, 200, 240),
                                     "danger": (40, 40, 230)}[res.label]

        if t >= next_print:
            for tr in tracks:
                if not tr.confirmed:
                    continue
                if args.stage == "tracker":
                    last = tr.samples_between(t - 1.0, t)
                    hits = [x.area_ratio * 100 for x in last if x.detected]
                    area = f"{np.median(hits):5.2f}%" if hits else "  -   "
                    parts.append(f"#{tr.id} {tr.cls:5} thay {len(hits):2}/{len(last):2} khung, {area} song {tr.age(t):4.1f}s")
                elif args.stage == "fuzzy":
                    ev = evaluate(tr, t)
                    if ev is None:
                        parts.append(f"#{tr.id} {tr.cls:5} (chua du 4 s / it box)")
                    else:
                        f, rs, res = ev
                        top = res.fired[0].rule.id if res.fired else "-"
                        parts.append(f"#{tr.id} {tr.cls}->{rs} K{f.kich_thuoc:.1f} H{f.doi_hinh_dang:.2f} "
                                     f"L{f.lon_len:.1f} C{f.dao_dong_canh:.1f} => {res.score:3.0f} "
                                     f"{LEVEL_VN[res.label]} ({top})")
                else:
                    f = fx.compute(tr, scene, t)
                    parts.append(f"#{tr.id} {tr.cls:5} " + (
                        f"K{f.kich_thuoc:5.2f} H{f.doi_hinh_dang:4.2f} L{f.lon_len:4.2f} C{f.dao_dong_canh:4.2f}"
                        if f else "(chua du 4 s / it box)"))
            pending = sum(not tr.confirmed for tr in tracks)
            mode = f"[{scene.mode}{' chuyen canh' if scene.in_transition(t) else ''}] " if args.stage != "tracker" else ""
            print(f"t={t:5.1f}s {mode}| " + (" | ".join(parts) if parts else "(khong co vet xac nhan)")
                  + (f"  (+{pending} chua xac nhan)" if pending else ""))
            next_print += 1.0

        if not args.no_video:
            header = f"vet: {sum(tr.confirmed for tr in tracks)} xac nhan / {len(tracks)}"
            if args.stage != "tracker":
                header += f"  che do: {scene.mode}"
            img = draw(fr, tracks, t, labels, header, colors)
            if writer is None:
                writer = cv2.VideoWriter(str(out_path), cv2.VideoWriter_fourcc(*"mp4v"), args.fps,
                                         (img.shape[1], img.shape[0]))
            writer.write(img)
    if writer is not None:
        writer.release()

    print("\nTONG KET CAC VET (chi vet da xac nhan):")
    head = f"{'vet':>4} {'lop':6} {'tu':>6} {'den':>6} {'song':>6} {'% khung thay':>12} {'dien tich tv':>12}"
    if args.stage == "features":
        head += f" {'K max':>7} {'H tv':>6} {'L max':>6} {'C tv':>6}"
    if args.stage == "fuzzy":
        head += f" {'diem max':>8} {'muc cao nhat':>12}  luat manh nhat (so lan)"
    print(head)
    n_conf = 0
    for tid, info in sorted(seen.items()):
        if not info["confirmed"]:
            continue
        n_conf += 1
        area = f"{np.median(info['areas']):.2f}%" if info["areas"] else "-"
        line = (f"#{tid:>3} {info['cls']:6} {info['born']:6.1f} {info['last']:6.1f} {info['last'] - info['born']:6.1f} "
                f"{100 * info['hit'] / info['n']:11.0f}% {area:>12}")
        if args.stage == "features":
            fs = info["feats"]
            line += (f" {max(f.kich_thuoc for f in fs):7.2f} {np.median([f.doi_hinh_dang for f in fs]):6.2f} "
                     f"{max(f.lon_len for f in fs):6.2f} {np.median([f.dao_dong_canh for f in fs]):6.2f}"
                     if fs else "   (vet song < 4 s - khong tinh dac trung)")
        if args.stage == "fuzzy":
            sc = info.get("scores", [])
            if sc:
                top = ", ".join(f"{k} x{v}" for k, v in sorted(info["rules"].items(), key=lambda kv: -kv[1])[:3])
                line += f" {max(sc):8.0f} {LEVEL_VN[engine.label_of(max(sc))]:>12}  {top}"
            else:
                line += "   (vet song < 4 s - khong danh gia)"
        print(line)
    print(f"=> {n_conf} vet xac nhan, {len(seen) - n_conf} box thoang qua bi loai")
    if args.stage == "fuzzy":
        worst = max((max(i.get("scores") or [0]) for i in seen.values()), default=0)
        verdict = f"{LEVEL_VN[engine.label_of(worst)]} ({worst:.0f}/100)" if worst else "chua co vet du 4 s"
        print(f"MUC CAO NHAT CA VIDEO (vet nguy hiem nhat; chua co chong nhieu 2 s + chot - them o S5): {verdict}")
    if args.stage == "features":
        print("Doc nhanh (so do T1b): nen ~ K<1, H thap (mau ~0.1 / ir ~0.03), L<0.9 | "
              "lua ~ K 3-15, H cao hon (ir ~0.2), L >= 1 khi dang lan, C > 1")
    if writer is not None:
        print(f"Video: {out_path}")


def ascii_vn(text: str) -> str:
    """Bo dau tieng Viet de in ra console (quy uoc du an: print ASCII)."""
    import unicodedata

    text = text.replace("đ", "d").replace("Đ", "D").replace("×", "x").replace("·", "|").replace("≥", ">=")
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()


LV_NAME = {Level.SAFE: "AN TOAN", Level.SUSPICIOUS: "NGHI NGO", Level.DANGER: "NGUY HIEM"}
LV_COLOR = {Level.SAFE: (60, 200, 60), Level.SUSPICIOUS: (0, 200, 240), Level.DANGER: (40, 40, 230)}


def run_deciders(args, app_cfg):
    """--stage tier2 | compare: chay bo quyet dinh hoan chinh (boc chot Nguy hiem nhu app)."""
    names = ["tier2"] if args.stage == "tier2" else ["simple", "assoc", "tier2"]
    deciders = {n: make_decider({**app_cfg["decision"], "backend": n}) for n in names}
    model = demo_model(app_cfg)
    det = YoloDetector(model, conf_threshold=args.conf)
    video = Path(args.video) if Path(args.video).is_absolute() else PROJECT_ROOT / args.video
    out_dir = PROJECT_ROOT / "runs" / "eval" / "tier2_demo"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{video.stem}_{args.stage}.mp4"
    writer, next_print = None, 0.0
    level = {n: Level.SAFE for n in names}
    changes = {n: [] for n in names}
    time_in = {n: {lv: 0.0 for lv in Level} for n in names}
    last_t = None
    print(f"Video: {video.name} | bo quyet dinh: {', '.join(names)} (deu boc chot Nguy hiem + giu Nghi ngo nhu app)")
    for fr, t in frames(video, args.fps, 640):
        if args.max_seconds and t > args.max_seconds:
            break
        dets = det.detect(fr)
        dt = 0.0 if last_t is None else t - last_t
        last_t = t
        decisions = {}
        for n, dec in deciders.items():
            d = dec.update(t, dets, fr)
            decisions[n] = d
            time_in[n][level[n]] += dt
            if d is not None and d.level != level[n]:
                level[n] = d.level
                changes[n].append((t, d.level, d.reason))
        if t >= next_print:
            if args.stage == "tier2":
                d = decisions["tier2"]
                why = ascii_vn(d.reason) if d is not None else "chua du thong tin (vet < 4 s)"
                print(f"t={t:5.1f}s {LV_NAME[level['tier2']]:9} | {why}")
            else:
                print(f"t={t:5.1f}s " + "  ".join(f"{n}: {LV_NAME[level[n]]:9}" for n in names))
            next_print += 1.0
        if not args.no_video:
            img = fr.copy()
            t2 = deciders["tier2"].inner if hasattr(deciders["tier2"], "inner") else deciders["tier2"]
            labels, colors = {}, {}
            for tid, v in t2.verdicts.items():
                labels[tid] = f"#{tid} {v.rule_set} {v.score:.0f} {LV_NAME[v.level]} {v.rule_id}"
                colors[tid] = LV_COLOR[v.level]
            img = draw(img, t2.assoc.tracks, t, labels, "  ".join(f"{n}:{LV_NAME[level[n]]}" for n in names), colors)
            lv = level["tier2"]
            cv2.rectangle(img, (0, img.shape[0] - 8), (img.shape[1], img.shape[0]), LV_COLOR[lv], -1)
            if writer is None:
                writer = cv2.VideoWriter(str(out_path), cv2.VideoWriter_fourcc(*"mp4v"), args.fps,
                                         (img.shape[1], img.shape[0]))
            writer.write(img)
    if writer is not None:
        writer.release()

    print("\nCAC LAN DOI MUC:")
    for n in names:
        print(f"  [{n}]")
        for t, lv, why in changes[n] or [(None, None, None)]:
            print("    (khong doi muc - An toan suot)" if t is None else
                  f"    t={t:6.1f}s -> {LV_NAME[lv]:9} {ascii_vn(why)[:150]}")
    total = sum(time_in[names[0]].values()) or 1.0
    print("\nTONG KET:")
    print(f"{'bo quyet dinh':14} {'Nghi ngo dau':>12} {'Nguy hiem dau':>14} {'% thoi gian Nguy hiem':>22} {'muc cao nhat':>13}")
    for n in names:
        first = {lv: next((t for t, l2, _ in changes[n] if l2 >= lv), None) for lv in (Level.SUSPICIOUS, Level.DANGER)}
        top = max([lv for _, lv, _ in changes[n]] or [Level.SAFE])
        fmt = lambda x: "-" if x is None else f"{x:.1f}s"  # noqa: E731
        print(f"{n:14} {fmt(first[Level.SUSPICIOUS]):>12} {fmt(first[Level.DANGER]):>14} "
              f"{100 * time_in[n][Level.DANGER] / total:21.0f}% {LV_NAME[top]:>13}")
    if writer is not None:
        print(f"Video: {out_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stage", choices=["tracker", "features", "fuzzy", "tier2", "compare"], default="tier2")
    parser.add_argument("--video", required=True, help="duong dan video (tuong doi thu muc du an hoac tuyet doi)")
    parser.add_argument("--fps", type=float, default=15.0, help="so khung xu ly moi giay (mac dinh 15 = camera EZVIZ)")
    parser.add_argument("--conf", type=float, default=0.25, help="nguong tin cay YOLO")
    parser.add_argument("--max-seconds", type=float, default=0, help="chi chay N giay dau (0 = ca video)")
    parser.add_argument("--no-video", action="store_true", help="khong ghi video ket qua")
    args = parser.parse_args()
    app_cfg = load_config("app")
    (run_deciders if args.stage in ("tier2", "compare") else run)(args, app_cfg)


if __name__ == "__main__":
    main()
