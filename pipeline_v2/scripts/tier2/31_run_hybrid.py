"""Chay TOAN BO he thong tren video: Tier 0 (MOG2) -> Tier 1 (T_26n, conf 0.03) -> Tier 2 ket hop (docs/30) -> video co chu thich.

    python scripts/tier2/31_run_hybrid.py --root "G:/.shortcut-targets-by-id/1g9Z3Z6sTe_8UdhTX9V3-bh_N7kUhvkfd/FIRE & SMOKE" \
        --out E:/firesmoke_tmp/he_loc_review [--worker 0 --n-workers 2] [--no-gate]

Moi video: <out>/videos/<nhom>__<ten>.mp4 (chu thich tieng Viet), <out>/json/<...>.json (dong thoi gian + tom tat).
Cuoi: <out>/manifest.json (thu tu xem cho 32_review.py) — ghi lai sau moi video.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import pv2.cli  # noqa: F401,E402
from pv2.common.boxes import Det, iou  # noqa: E402
from pv2.tier0.mog2_gate import Mog2Gate  # noqa: E402
from pv2.tier1.zoom import MODES as ZOOM_MODES, ZoomConfig, zoom_dets  # noqa: E402
from pv2.tier2.hybrid import LEVEL_VI, NGHI_NGO, NGUY_HIEM, THEO_DOI, HybridTier2, load_cfg  # noqa: E402
from pv2.tier3.context import ContextModule, describe, location_text  # noqa: E402

COL = {0: (40, 150, 70), 1: (90, 105, 130), 2: (235, 140, 0), 3: (215, 30, 30)}
BOX = {THEO_DOI: (175, 175, 175), NGHI_NGO: (255, 165, 0), NGUY_HIEM: (255, 40, 40)}
FONT = "C:/Windows/Fonts/arial.ttf"
POS_KEYS = ("burn_trash", "giay", "lua_", "khoi_")


def install_app_tier3_schedule(first_s: float, every_s: float) -> None:
    """docs/47 F5 (07/12): mo phong lich quet do vat Tier 3 cua app FireWatch (E:/fire_detect_do_an, scripts/v2_server.py
    `install_tier3_schedule`, 30/11) de do DEV dung voi cau hinh app. Than ham `call` chep NGUYEN tu app: detector do vat
    lan dau o giay `first_s` roi moi `every_s` giay, ca khi co vet >= Nghi ngo; vet >= Nghi ngo van tinh ngu canh moi
    timing.event_every_s tren ban do da co. Khong dat co -> lich cua goi (refresh_s / event_every_s, da kiem dinh)."""
    import pv2.tier3.context as cm
    orig_reset = cm.ContextModule.reset

    def reset(self, *a, **k):
        orig_reset(self, *a, **k)
        self._fw_lich = {"first": first_s, "every": every_s, "next": None}

    def call(self, t, frame, tracks):
        lich = self._fw_lich
        tv = self._get_tv()
        if tv is not None:
            tv(t, frame, tracks)
        fires = [tr.box for tr in tracks if tr.state in ("visible", "hidden")]
        if lich["next"] is None:
            lich["next"] = t + lich["first"]
        if t >= lich["next"]:
            self._update_map(t, frame, self.detect(frame), fires)
            self.last_refresh, lich["next"] = t, t + lich["every"]
        every = float(self.tm["event_every_s"])
        hot = [tr for tr in tracks if tr.state in ("visible", "hidden") and tr.max_level >= 2
               and t - getattr(tr, "ctx_t", -1e9) >= every]
        if hot:
            objs = self.all_objects
            for tr in hot:
                tr.ctx_t, tr.context = t, cm.context_vars(tr.box, objs, self.g, self.w)

    cm.ContextModule.__call__, cm.ContextModule.reset = call, reset


def expected(rel: str) -> tuple[str, str]:
    name = Path(rel).stem
    if "Burning" in rel or any(k in name for k in POS_KEYS):
        return "chay", "CÓ CHÁY — kỳ vọng: lên NGUY HIỂM"
    return "khong_chay", "KHÔNG CHÁY — kỳ vọng: không lên NGUY HIỂM"


def dashed(dr: ImageDraw.ImageDraw, xy, color, w=3, dash=10):
    x1, y1, x2, y2 = xy
    for (a, b, c, d) in ((x1, y1, x2, y1), (x2, y1, x2, y2), (x2, y2, x1, y2), (x1, y2, x1, y1)):
        n = max(1, int(max(abs(c - a), abs(d - b)) // dash))
        for i in range(0, n, 2):
            dr.line((a + (c - a) * i / n, b + (d - b) * i / n, a + (c - a) * min(i + 1, n) / n, b + (d - b) * min(i + 1, n) / n),
                    fill=color, width=w)


CTX_COL = {"nguon_hop_le": (120, 220, 120), "nguon_sang": (120, 220, 120), "de_chay_cao": (255, 120, 220), "de_chay_vua": (200, 150, 255),
           "dien": (255, 230, 0)}


def render(frame, dec, dets, awake, name, exp_txt, out_w, fonts, ctx=None):
    h, w = frame.shape[:2]
    s = out_w / w
    img = cv2.resize(frame, (out_w, int(round(h * s))), interpolation=cv2.INTER_AREA)
    pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    dr = ImageDraw.Draw(pil)
    W, Hh = pil.size
    f, fs = fonts
    if ctx is not None:  # ban do do vat Tier 3 (chi vat co vai tro): khai bao tay = net DAY + "(KB)", detector = net manh
        for o in ctx.all_objects:
            col = CTX_COL.get(o.cat)
            if col and o.score >= ctx.g["min_score"].get(o.cat, 1.0):
                kb = o.n_seen >= 999
                dr.rectangle((o.box.x1 * W, o.box.y1 * Hh, o.box.x2 * W, o.box.y2 * Hh), outline=col, width=3 if kb else 1)
                dr.text((o.box.x1 * W + 2, o.box.y1 * Hh + 1), o.name + (" (KB)" if kb else "*" if o.verify == "doi" else ""), fill=col, font=fs)
    shown: list[Det] = []  # box tho cua YOLO >= 0.10 (mong, xanh, da bo box trung) de nhom thay Tier 1 thay gi
    for d in sorted(dets, key=lambda d: -d.score):
        if d.score >= 0.10 and all(k.cls != d.cls or iou(k, d) <= 0.5 for k in shown):
            shown.append(d)
            dr.rectangle((d.x1 * W, d.y1 * Hh, d.x2 * W, d.y2 * Hh), outline=(0, 200, 230), width=1)
            dr.text((d.x1 * W + 2, d.y2 * Hh + 1), f"{'L' if d.cls == 0 else 'K'}{d.score:.2f}", fill=(0, 200, 230), font=fs)
    top = None
    for tr in dec.tracks:
        b = tr.box
        xy = (b.x1 * W, b.y1 * Hh, b.x2 * W, b.y2 * Hh)
        c = BOX.get(tr.level, BOX[THEO_DOI])
        if tr.state == "hidden":
            dashed(dr, xy, c)
        else:
            dr.rectangle(xy, outline=c, width=3)
        lab = f"#{tr.tid} {'lửa' if tr.cls == 0 else 'khói'} {LEVEL_VI[tr.level]} {tr.reason}"[:70]
        tw = dr.textlength(lab, font=fs)
        ty = max(0, xy[1] - fs.size - 4)
        dr.rectangle((xy[0], ty, xy[0] + tw + 4, ty + fs.size + 3), fill=(0, 0, 0))
        dr.text((xy[0] + 2, ty + 1), lab, fill=c, font=fs)
        if top is None or (tr.level, tr.risk or 0) > (top.level, top.risk or 0):
            top = tr
    bh = int(f.size * 1.6)
    dr.rectangle((0, 0, W, bh), fill=COL[dec.latched])
    txt = LEVEL_VI[dec.latched]
    if dec.latched == NGUY_HIEM and dec.first["nguy_hiem"] is not None:
        txt += f" (chốt {dec.first['nguy_hiem']:.1f}s)"
    dr.text((8, (bh - f.size) // 2), txt, fill=(255, 255, 255), font=f)
    info = f"tức thời: {LEVEL_VI[dec.level]} · t={dec.t:.1f}s · Tier0 {'thức' if awake else 'ngủ'} · {'hồng ngoại' if dec.mode == 'ir' else 'màu'}"
    dr.rectangle((0, bh, W, bh + fs.size + 6), fill=(0, 0, 0))
    dr.text((8, bh + 3), info, fill=(255, 255, 255), font=fs)
    lines = [f"{name}", exp_txt]
    if top is not None and top.context:
        lines.append("Ngữ cảnh: " + describe(top.context))
    if top is not None and top.features:
        ft = top.features
        lines.append(f"#{top.tid}: KT {ft.get('kich_thuoc', 0):.1f}% · HD {ft.get('doi_hinh_dang', 0):.2f} · LL {ft.get('lon_len', 0):.1f} · "
                     f"DĐC {ft.get('dao_dong_canh', 0):.1f}% · YOLO {ft.get('diem_yolo', 0):.2f} · TC {ft.get('tien_canh', 0):.2f}")
    ph = (fs.size + 4) * len(lines) + 6
    dr.rectangle((0, Hh - ph, W, Hh), fill=(0, 0, 0))
    for i, ln in enumerate(lines):
        dr.text((8, Hh - ph + 3 + i * (fs.size + 4)), ln[:110], fill=(255, 255, 255) if i else (255, 230, 120), font=fs)
    return cv2.cvtColor(np.asarray(pil), cv2.COLOR_RGB2BGR)


def yolo_dets(model, frame, args) -> list:
    r = model.predict(frame, imgsz=args.imgsz, conf=args.conf, verbose=False)[0]
    return [Det(int(c), *map(float, xy), float(s)) for c, s, xy in zip(r.boxes.cls.tolist(), r.boxes.conf.tolist(), r.boxes.xyxyn.tolist())]


def run_video(path: Path, rel: str, out: Path, model, args, cfg, ctx=None):
    group = rel.split("/")[0].split("\\")[0]
    key = f"{group[:2]}__{path.stem}"
    vout, jout = out / "videos" / f"{key}.mp4", out / "json" / f"{key}.json"
    if jout.exists() and (args.no_video or vout.exists()):
        return json.loads(jout.read_text(encoding="utf-8"))
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 15.0
    stride = max(1, round(fps / args.target_fps))
    pfps = fps / stride
    w, h = int(cap.get(3)), int(cap.get(4))
    out_w = args.out_w if w >= h else max(360, int(round(w * 900 / h)))
    if ctx is not None:  # do vat khai bao tay cho camera/video nay (scripts/tier3/33_khai_bao.py), neu co
        ctx.reset(Path(args.khai_bao_dir) / f"{key}.json")
    gate, t2 = Mog2Gate(pfps), HybridTier2(cfg, context=ctx)
    alert = None
    lab, exp_txt = expected(rel)
    fonts = (ImageFont.truetype(FONT, max(18, out_w // 38)), ImageFont.truetype(FONT, max(13, out_w // 70)))
    writer, timeline, awake_n, n, i = None, [], 0, 0, 0
    sent_hist, sent_until, sent_n = [], -1.0, 0  # AUTO2 vong 5 (S): YOLO canh gac
    zcfg, z_calls, z_boxes, z_frames = ZoomConfig(mode=args.zoom), 0, 0, 0  # B2 (docs/44 muc 4.1): phong to co muc tieu
    crop_last: dict[int, float] = {}
    t0 = time.time()
    while True:
        if i % stride:
            if not cap.grab():
                break
            i += 1
            continue
        ok, frame = cap.read()
        if not ok:
            break
        t = i / fps
        i += 1
        g = gate.process(frame)
        awake = g.awake or args.no_gate or (args.gate_hold and any(tr.state in ("visible", "hidden") for tr in t2.tracks))
        # AUTO2 vong 3 (--gate-hold): con vet song (da xac nhan) -> YOLO van chay du canh 'tinh' (lua nho dung yen khong lam thuc MOG2)
        if args.sentinel_every and not awake:  # AUTO2 vong 5 (S, 19/11): cong ngu -> YOLO canh gac thua moi k khung;
            if t < sent_until:                 # 2/3 lan gan nhat co box >= sentinel_conf -> danh thuc sentinel_hold giay
                awake = True
            elif n % args.sentinel_every == 0:
                sent_hist.append(any(d.score >= args.sentinel_conf for d in yolo_dets(model, frame, args)))
                if sum(sent_hist[-3:]) >= 2:
                    sent_until, awake = t + args.sentinel_hold, True
                    sent_n += 1
        awake_n += awake
        dets = yolo_dets(model, frame, args) if awake else []
        if awake and zcfg.mode:  # B2: chi o khung YOLO chay cho Tier 2 (khong o lan canh gac)
            extra, nz = zoom_dets(lambda im: yolo_dets(model, im, args), frame, dets, gate.last_fg, g.is_ir, zcfg)
            dets = dets + extra
            z_calls, z_boxes, z_frames = z_calls + nz, z_boxes + len(extra), z_frames + bool(extra)
        dec = t2.update(t, frame, dets, gate.last_fg)
        if alert is None and dec.latched == NGUY_HIEM:  # cau canh bao gui nguoi dung (lan dau len Nguy hiem)
            top = max(dec.tracks, key=lambda tr: (tr.level, tr.risk or 0), default=None)
            where = describe(top.context) if top is not None and top.context else (
                f"vị trí {location_text(top.box)}" if top is not None else "")
            alert = {"t": round(t, 2), "noi_dung": f"NGUY HIỂM — {group} / {path.stem}: phát hiện {'lửa' if top is None or top.cls == 0 else 'khói'}"
                                                   f" · {where} · luật: {top.reason if top else ''}"}
        if not args.no_video:
            img = render(frame, dec, dets, awake, f"{group} / {path.name}", exp_txt, out_w, fonts, ctx)
            if writer is None:
                vout.parent.mkdir(parents=True, exist_ok=True)
                writer = cv2.VideoWriter(str(vout), cv2.VideoWriter_fourcc(*"mp4v"), pfps, (img.shape[1], img.shape[0]))
            writer.write(img)
        if not timeline or t - timeline[-1]["t"] >= 0.5:
            timeline.append({"t": round(t, 2), "muc": dec.level, "chot": dec.latched, "vet": [
                {"id": tr.tid, "lop": tr.cls, "muc": tr.level, "trang_thai": tr.state, "rui_ro": None if tr.risk is None else round(tr.risk, 1),
                 "ly_do": tr.reason, "dac_trung": {k: round(v, 3) for k, v in tr.features.items()},
                 "box": [round(tr.box.x1, 4), round(tr.box.y1, 4), round(tr.box.x2, 4), round(tr.box.y2, 4)],
                 "ngu_canh": describe(tr.context) if tr.context else None} for tr in dec.tracks]})
            # AUTO2 (18/11): anh cat vet (noi 20%, 224 px) toi da 1 anh / giay / vet dang thay -> du lieu bo xac minh hoc
            if args.dump_crops:
                H_, W_ = frame.shape[:2]
                for tr in dec.tracks:
                    if tr.state != "visible" or t - crop_last.get(tr.tid, -9) < 1.0:
                        continue
                    b = tr.box; pw, ph = 0.2 * (b.x2 - b.x1), 0.2 * (b.y2 - b.y1)
                    x1, y1 = max(0, int((b.x1 - pw) * W_)), max(0, int((b.y1 - ph) * H_))
                    x2, y2 = min(W_, int((b.x2 + pw) * W_) + 1), min(H_, int((b.y2 + ph) * H_) + 1)
                    if x2 - x1 < 4 or y2 - y1 < 4:
                        continue
                    cdir = out / "crops" / key; cdir.mkdir(parents=True, exist_ok=True)
                    cv2.imwrite(str(cdir / f"{tr.tid}_{t:08.2f}_{tr.cls}.jpg"), cv2.resize(frame[y1:y2, x1:x2], (224, 224)))
                    crop_last[tr.tid] = t
        n += 1
    if writer is not None:
        writer.release()
    levels = [x["muc"] for x in timeline]
    res = {"video": str(path), "nhom": group, "ten": path.stem, "nhan": lab, "ky_vong": exp_txt, "video_ra": str(vout),
           "fps_xu_ly": round(pfps, 2), "so_khung": n, "giay_xu_ly": round(time.time() - t0, 1),
           "tier0_thuc": round(awake_n / max(1, n), 3), "canh_gac_danh_thuc": sent_n, "muc_cao_nhat": max(levels + [0]), "muc_chot_cuoi": timeline[-1]["chot"] if timeline else 0,
           "lan_dau": dec.first if n else {}, "ti_le_thoi_gian": {LEVEL_VI[k]: round(sum(1 for x in levels if x == k) / max(1, len(levels)), 3) for k in range(4)},
           "canh_bao": alert,
           "tier3": None if ctx is None else {"so_lan_goi": ctx.n_calls, "ms_trung_vi": round(float(np.median(ctx.ms)), 1) if ctx.ms else None,
                                              "ms_p90": round(float(np.percentile(ctx.ms, 90)), 1) if ctx.ms else None,
                                              "do_vat": sorted({o.name for o in ctx.objects}),
                                              "khai_bao": sorted({o.name for o in ctx.declared}),
                                              "xac_minh_ms_trung_vi": round(float(np.median(ctx.ms_verify)), 1) if ctx.ms_verify else None,
                                              "xac_minh_lan": len(ctx.ms_verify),
                                              "doi_nhan": sorted({f"{a}->{b}" for a, b, tag in ctx.relabels if tag == "doi"}),
                                              "nghi_nhan": sorted({a for a, b, tag in ctx.relabels if tag == "nghi"})},
           "dong_thoi_gian": timeline}
    if zcfg.mode:  # B2: chi phi + so box them (khong ghi khi tat -> JSON giong het ban cu)
        res["phong_to"] = {"che_do": zcfg.mode, "lan_goi": z_calls, "box_them": z_boxes, "khung_co_box_them": z_frames,
                           "khung_thuc": awake_n, "goi_moi_khung_thuc": round(z_calls / max(1, awake_n), 4)}
    jout.parent.mkdir(parents=True, exist_ok=True)
    jout.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--weights", default=str(Path(__file__).resolve().parents[3] / "firesmoke_data/work/runs/T_26n/weights/best.pt"))
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--conf", type=float, default=0.03)
    ap.add_argument("--target-fps", type=float, default=15.0)
    ap.add_argument("--out-w", type=int, default=1280)
    ap.add_argument("--no-gate", action="store_true", help="bo Tier 0 (YOLO chay moi khung)")
    ap.add_argument("--gate-hold", action="store_true", help="AUTO2 vong 3: giu YOLO chay khi Tier 2 con vet song")
    ap.add_argument("--sentinel-every", type=int, default=0, help="AUTO2 vong 5 (S): YOLO canh gac moi k khung khi cong ngu (0 = tat)")
    ap.add_argument("--sentinel-conf", type=float, default=0.10)
    ap.add_argument("--sentinel-hold", type=float, default=10.0)
    ap.add_argument("--cfg", default=None)
    ap.add_argument("--worker", type=int, default=0)
    ap.add_argument("--n-workers", type=int, default=1)
    ap.add_argument("--context", action="store_true", help="bat Tier 3 ngu canh (pv2/tier3/context.py, docs/31)")
    ap.add_argument("--ctx-cfg", default=None, help="cau hinh Tier 3 khac (vd configs/tier3_context_gop.yaml, docs/32)")
    ap.add_argument("--khai-bao-dir", default=str(Path(__file__).resolve().parents[2] / "configs" / "khai_bao"),
                    help="thu muc do vat khai bao tay: <nhom 2 so>__<ten video>.json")
    ap.add_argument("--dump-crops", action="store_true", help="AUTO2: luu anh cat vet (out/crops/<video>/)")
    ap.add_argument("--no-video", action="store_true", help="AUTO2: khong ghi video chu thich (nhanh hon)")
    ap.add_argument("--zoom", default="", choices=ZOOM_MODES,
                    help="B2 (docs/44 muc 4.1): phong to 2x vung ung vien; M = tien canh & mau lua, B = box lua yeu, MB = ca hai")
    ap.add_argument("--t3-lich", default="", metavar="FIRST,EVERY",
                    help="docs/47 F5: lich quet do vat cua app (vd 3,60 = video; 3,30 = camera); trong = lich cua goi")
    a = ap.parse_args()
    if a.t3_lich:
        install_app_tier3_schedule(*(float(x) for x in a.t3_lich.split(",")))
    from ultralytics import YOLO
    model, cfg = YOLO(a.weights), load_cfg(a.cfg)
    from pv2.tier3.context import load_cfg as load_ctx_cfg
    ctx = ContextModule(load_ctx_cfg(a.ctx_cfg) if a.ctx_cfg else None) if a.context else None
    root, out = Path(a.root), Path(a.out)
    vids = sorted(p for p in root.rglob("*.mp4"))
    mine = [v for k, v in enumerate(vids) if k % a.n_workers == a.worker]
    print(f"worker {a.worker}: {len(mine)}/{len(vids)} video", flush=True)
    for v in mine:
        rel = v.relative_to(root).as_posix()
        r = run_video(v, rel, out, model, a, cfg, ctx)
        print(f"  {rel}: muc cao nhat {LEVEL_VI[r['muc_cao_nhat']]}, chot {LEVEL_VI[r['muc_chot_cuoi']]}, lan dau {r['lan_dau']}, "
              f"Tier0 thuc {r['tier0_thuc']:.0%}, {r['giay_xu_ly']}s", flush=True)
    done = sorted((json.loads(p.read_text(encoding="utf-8")) for p in (out / "json").glob("*.json")), key=lambda r: (r["nhom"], r["ten"]))
    man = [{**{k: r[k] for k in ("nhom", "ten", "nhan", "ky_vong", "video_ra", "muc_cao_nhat", "muc_chot_cuoi", "lan_dau", "ti_le_thoi_gian",
                                 "tier0_thuc")}, "canh_bao": r.get("canh_bao"), "tier3": r.get("tier3")} for r in done]
    (out / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"worker {a.worker} XONG, manifest {len(man)} video", flush=True)


if __name__ == "__main__":
    main()
