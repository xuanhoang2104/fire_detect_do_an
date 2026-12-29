"""Dong goi TOAN BO he thong (Tier 0-3 + may chu HTTP + trong so) thanh 1 thu muc giao cho nhom lam may chu.

    python scripts/deploy/build_deploy.py [--out G:/.../Cuong/firesmoke_deploy] [--khong-mobileclip] [--khong-mau] [--tier1 EXT_v8n --out E:/...]
    (mac dinh --tier1 GScV8b = goi giao may chu tu 29/11; T_26n / ban khac -> --out rieng)

Nguon DUY NHAT: code chay (pv2/common, data/ir_utils, tier0/mog2_gate, tier2/hybrid+fuzzy, tier3/context) + configs/ cua
pipeline_v2 + khung trien khai deploy/ (firesmoke/pipeline.py, render.py, server/, run_video.py, README, Dockerfile, tests).
Sua code o pipeline_v2 roi build lai — KHONG sua tay trong thu muc goi. Goi `pv2` doi ten thanh `firesmoke` (import tuong doi
giu nguyen). Ghi BUILD_INFO.json (ngay build, SHA-256 tung file, phien ban thu vien).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

PV = Path(__file__).resolve().parents[2]          # pipeline_v2
CUONG = PV.parent
RUNTIME = ["common/__init__.py", "common/boxes.py", "data/__init__.py", "data/ir_utils.py", "tier0/__init__.py",
           "tier0/mog2_gate.py", "tier2/__init__.py", "tier2/hybrid.py", "tier2/fuzzy.py", "tier3/__init__.py", "tier3/context.py"]
CONFIGS = ["tier2_hybrid.yaml", "tier3_context.yaml", "xac_minh_probe_V7a.npz", "xac_minh_probe_V6.npz"]
TESTS_FROM_PV = ["test_hybrid.py", "test_tier3_context.py"]
SAMPLES = {"03_giay_chay_bep__ky_vong_NGUY_HIEM.mp4": "03 Ezviz Burning~Paper/05_giay_hat_bep_ngay_canh.mp4",
           "02_nen_nhang_ban_tho__ky_vong_KHONG_NGUY_HIEM.mp4": "02 Ezviz Incense~Altar/04_nhang_nen_trang_khach_dem_chinh.mp4"}
VIDEO_ROOT = Path("G:/.shortcut-targets-by-id/1g9Z3Z6sTe_8UdhTX9V3-bh_N7kUhvkfd/FIRE & SMOKE")
SKIP = {"desktop.ini", "__pycache__"}
# --tier1: mo hinh lua/khoi + sua tier2_hybrid.yaml di kem. EXT_v8n (YOLOv8n nhom, ban demo 29/10): mo vet o nguong cao —
# cau hinh tot nhat cua EXT khi tach thanh phan (E:/firesmoke_obj/ablate "open_hi": 14/14 chay NH, am >= Nghi ngo 7 -> 3)
TIER1 = {"T_26n": (CUONG / "firesmoke_data/work/runs/T_26n/weights/best.pt", "YOLO26n (2,38 trieu tham so) tu train", {}, ""),
         "EXT_v8n": (CUONG / "firesmoke_data/work/runs/EXT_v8n_night/weights/best.pt", "YOLOv8n cua nhom (EXT_v8n_night)",
                     {"open_fire": 0.5, "link": 0.25, "open_smoke": 0.5}, "-v8n"),
         # V6 (so voi bai bao 14/11, E:/firesmoke_obj/bench): YOLO26n + mau am kho; thang vong 1 (valid .7323, recall .9925).
         # Cung kien truc/nguong T_26n -> giu nguyen tier2_hybrid.yaml (K5 CHUA duoc duyet)
         "V6": (Path("E:/firesmoke_obj/bench/runs/V6/weights/best.pt"), "YOLO26n V6 (mau am kho, 14/11)", {}, "-V6"),
         # V7a (AUTO2 18/11, E:/firesmoke_obj/auto2/PROTOCOL.md): V6 + mau am COCO/LVIS loc + IR gia; anh am bao nham 10,3 -> 3,8%
         "V7a": (Path("E:/firesmoke_obj/bench/runs/V7a/weights/best.pt"), "YOLO26n V7a (AUTO2 18/11)", {}, "-V7a"),
         # V6r2 (AUTO2 vong 3, 18/11): V7a bo sot lua rat nho that (clip nguoi dung 3.mp4) -> quay ve Tier 1 V6
         # + K5 + R12 + bo xac minh A (probe V6) + vong 2 + giu cong Tier 0 khi con vet (DEV 47/50, bao nham 1/35)
         "V6r2": (Path("E:/firesmoke_obj/bench/runs/V6/weights/best.pt"), "YOLO26n V6 + vong 2 + giu cong (AUTO2 18/11)", {}, "-V6r2"),
         # GScV8b (AUTO2 IR10, 20/11): Tier 1 V8b (V6 + 3.000 lua nho IR tong hop) + V6r2 + C2b/C3b can A (anh mau ~0,9, IR 0,6)
         # + YOLO canh gac khi cong ngu. DEV 48/50, bao nham 1/35; HOLDOUT 2 95/95 46,3 s; dung ca 2.mp4 / 3.mp4 nguoi dung
         "GScV8b": (Path("E:/firesmoke_obj/bench/runs/V8b/weights/best.pt"), "YOLO26n V8b + GSc (AUTO2 20/11)", {}, "-GScV8b")}
# Luat Tier 2 THEM rieng cho tung mo hinh: chen ngay sau dong `- {id: <sau>, ...}` cua tier2_hybrid.yaml (giu chu thich goc).
# V6: K5 = 4 luat khoi -> nguy_hiem, chon bang CV long 5 phan tren FIRESENSE (E:/firesmoke_obj/bench/t2tune/PROTOCOL.md):
# 16/24, bao nham 4/25 -> CV 21/24, 5/25; chay that ca 49 video 22/24, 5/25. Nguoi dung duyet 17/11. KHONG co luat mau.
T2_RULES = {"V6": [("K4", ["    - {id: K5, if: {kich_thuoc: lon, lon_len: dang_lon}, then: nguy_hiem}         # V6/K5 (CV 17/11)",
                           "    - {id: K6, if: {kich_thuoc: vua, lon_len: dang_lon}, then: nguy_hiem}         # V6/K5",
                           "    - {id: K7, if: {kich_thuoc: lon, doi_hinh_dang: bien_dong}, then: nguy_hiem}  # V6/K5",
                           "    - {id: K8, if: {kich_thuoc: lon, dao_dong_canh: cao}, then: nguy_hiem}        # V6/K5"])]}
T2_RULES["V7a"] = T2_RULES["V6"] + [
    ("C4", ["    - {id: R13, if: {xac_minh: co13, tuoi: ben13}, then: nguy_hiem}   # V7a vong 2: A chac la lua + vet ben"]),
    ("C1", ["    - {id: N7, if: {xac_minh: khong}}   # V7a: bo xac minh A cho la KHONG phai lua -> uc che"])]
# Sua dong co san (regex, moi mau phai khop DUNG 1 lan). V7a = he CHINH + vong 2 (AUTO2, CV 20 seed DEV 46/50, bao nham 6/35;
# HOLDOUT 2 FSRI 95/95, tre tv 72 s). xac_minh = diem bo xac minh A (Tier 3 track_verify); chua co diem -> 0,5 trung tinh.
T2_SUB = {"V7a": [
    (r"^(    tuoi: \{lau: \[30, 60, 100000, 100000\])\}", r"\1, ben13: [2.5, 5, 100000, 100000]}"),
    (r"^(    mau_khoi: .*)$",
     r"\1" "\n" "    xac_minh: {khong: [0, 0, 0.30, 0.45], khong_chac: [0, 0, 0.8, 0.9], co13: [0.8, 0.9, 1, 1]}   # V7a (AUTO2)"),
    (r"^    - \{id: N2, if: \{tien_canh: tinh, doi_hinh_dang: on_dinh\}\}",
     "    - {id: N2, if: {tien_canh: tinh, doi_hinh_dang: on_dinh, xac_minh: khong_chac}}   # V7a vong 2: chi uc che khi A < 0,9")]}
T3_SUB = {"V7a": [(r"^(track_verify:[^\n]*\n(?:[ #][^\n]*\n)*?  enabled: )false", r"\1true")]}
# V6r2 = cfg E:/firesmoke_obj/auto2/port/cfg_V6_r2.yaml: nhu V7a + R12 (vet nho bien dong ben >= 5 s, YOLO >= 0,3 -> NH)
T2_RULES["V6r2"] = T2_RULES["V7a"] + [
    ("R11", ["    - {id: R12, if: {kich_thuoc: nho, doi_hinh_dang: bien_dong, tuoi: ben, diem_yolo: kha}, then: nguy_hiem}   # V6r2 (AUTO2)"])]
T2_SUB["V6r2"] = [
    (r"^(    diem_yolo: \{yeu: \[0, 0, 0\.08, 0\.15\], ro: \[0\.4, 0\.6, 1, 1\])\}", r"\1, kha: [0.2, 0.3, 1, 1]}"),
    (r"^(    tuoi: \{lau: \[30, 60, 100000, 100000\])\}", r"\1, ben: [2.5, 5, 100000, 100000], ben13: [2.5, 5, 100000, 100000]}"),
    *T2_SUB["V7a"][1:]]
T3_SUB["V6r2"] = T3_SUB["V7a"] + [(r"^(  probe: configs/xac_minh_probe_)V7a\.npz.*$", r"\1V6.npz   # V6r2: probe hoc tren DEV voi Tier 1 V6")]
# GScV8b = cfg E:/firesmoke_obj/auto2/port/cfg_V8b_r2_Gc.yaml: V6r2 + Gb (C2b/C3b them xac_minh: co_vua) + IR10 (xac_minh theo
# che do camera: anh mau co_vua = co13 vi canh tay nguoi A 0,41-0,84; IR giu 0,6 vi lua IR that chi A ~0,6)
_XM = "khong: [0, 0, 0.30, 0.45], khong_chac: [0, 0, 0.8, 0.9], co13: [0.8, 0.9, 1, 1], co_vua: "
T2_RULES["GScV8b"] = T2_RULES["V6r2"]
T2_SUB["GScV8b"] = [
    *T2_SUB["V6r2"][:2],
    (r"^(    mau_khoi: .*)$",
     r"\1" "\n" "    xac_minh:   # GScV8b (AUTO2 IR10): theo che do camera\n"
     "      mau: {" + _XM + "[0.8, 0.9, 1, 1]}\n      ir: {" + _XM + "[0.5, 0.6, 1, 1]}"),
    T2_SUB["V7a"][2],
    (r"^    - \{id: C2b, if: \{bat_thuong: co, doi_hinh_dang: bien_dong\}, then: nguy_hiem\}",
     "    - {id: C2b, if: {bat_thuong: co, doi_hinh_dang: bien_dong, xac_minh: co_vua}, then: nguy_hiem}   # GScV8b: can A"),
    (r"^    - \{id: C3b, if: \{lan: co, doi_hinh_dang: bien_dong\}, then: nguy_hiem\}",
     "    - {id: C3b, if: {lan: co, doi_hinh_dang: bien_dong, xac_minh: co_vua}, then: nguy_hiem}   # GScV8b: can A"),
    # 1.2 = GScV8b + N8 (AUTO2 HD1 02/12, E:/firesmoke_obj/auto2/PROTOCOL.md "Ket qua HD1"; port 07/12 theo yeu cau nguoi dung):
    # bien chop_canh (pv2/tier2/hybrid.py) + luat uc che N8 "ca khung chop". DEV 48/50, 1/35, khong video nao doi; HOLDOUT 2 95/95
    # y het; video LED hoi dong Nghi ngo -> Theo doi (TRONG MAU: cua so 10 s chon tren chinh video nay). Van ban = goi va tay
    # 1.2+20261202 (Cuong/ban_su_dung/goi_cu/firesmoke_deploy_GScV8b_N8).
    (r"^(  window_s: 4\.0)$",
     r"\1" "\n" "  chop_window_s: 10.0   # 1.2 (02/12, HD1): cua so rieng cho chop_canh (den chop co khoang nghi giua che do)"),
    (r"^(    tien_canh: \{tinh: \[0, 0, 0\.05, 0\.15\], dong: \[0\.10, 0\.30, 1, 1\]\})$",
     r"\1" "\n" "    chop_canh: {co: [0.08, 0.13, 1, 1]}   # 1.2 (HD1): ti le cap khung ca khung nhay sang > 25 trong 10 s (den chop)"),
    (r"^(    - \{id: N1, if: \{diem_yolo: yeu\}\})$",
     "    - {id: N8, if: {chop_canh: co, lon_len: khong}}   # 1.2 (HD1, 02/12): den chop / bat tat den lien tuc, vet khong lon"
     "\n" r"\1")]
T3_SUB["GScV8b"] = T3_SUB["V6r2"]
# Sua config.yaml cua goi (ngoai doi trong so Tier 1)
CFG_SUB = {"V6r2": [(r"^(  hold_while_track: )false", r"\1true")]}
CFG_SUB["GScV8b"] = CFG_SUB["V6r2"] + [(r"^(  sentinel_every: )0 ", r"\g<1>5 ")]


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while b := f.read(2**22):
            h.update(b)
    return h.hexdigest()


def weights_map(with_mobileclip: bool, tier1: str = "T_26n") -> dict[str, Path]:
    w = {f"weights/{tier1}.pt": TIER1[tier1][0],
         "weights/yoloe-26l-seg.pt": PV / "weights/yoloe-26l-seg.pt",
         "weights/tier3_text_pe_26l.pt": PV / "weights/tier3_text_pe_26l.pt",
         "weights/ViT-L-14.pt": Path.home() / ".cache/clip/ViT-L-14.pt",
         # che do gop Tier 3 (docs/32): 2 mo hinh lop dong hoc anh mo phong
         "weights/candidates/tier3_S_w0.25.pt": PV / "weights/candidates/tier3_S_w0.25.pt",
         "weights/candidates/tier3_S3.pt": PV / "weights/candidates/tier3_S3.pt",
         # chuyen gia "xe may" (detector.experts, 05/11): YOLO26s COCO goc
         "weights/yolo26s.pt": PV / "weights/yolo26s.pt"}
    if with_mobileclip:  # chi can khi SUA tu vung do vat (tinh lai embedding chu) tren may khong co mang
        w["weights/mobileclip2_b.ts"] = PV / "weights/mobileclip2_b.ts"
    return w


def copy(src: Path, dst: Path, files: dict[str, str], rel: str):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    files[rel] = sha(dst)


# Goi giao may chu (Cuong/firesmoke_deploy) dung mo hinh nay. 29/11/2026 nguoi dung chot thay T_26n (ban 19/10) bang GScV8b
# (AUTO2; file rieng cua ban 19/10 luu o Cuong/ban_su_dung/goi_cu/firesmoke_deploy_1910).
GIAO_MAY_CHU = "GScV8b"
PATCHED = ("config.yaml", "configs/tier2_hybrid.yaml", "configs/tier3_context.yaml")


def patch_configs(tier1: str, texts: dict[str, str]) -> dict[str, str]:
    """Van ban cau hinh cua goi = cau hinh nguon (deploy/config.yaml, configs/tier2_hybrid.yaml, configs/tier3_context.yaml)
    + ban va theo --tier1 (nguong T2, T2_RULES, T2_SUB, T3_SUB, CFG_SUB). Tach khoi main() 07/12 (docs/47 F4) de
    tests/test_cau_hinh_goi.py dung chung logic nay; thu tu va ket qua giong het cach ghep truoc do."""
    texts = dict(texts)
    _, desc, t2_set, _ = TIER1[tier1]
    if tier1 != "T_26n":
        txt, n = re.subn(r"^  weights: weights/T_26n\.pt.*$", f"  weights: weights/{tier1}.pt   # {desc}: lop 0 = lua, 1 = khoi",
                         texts["config.yaml"], flags=re.M)
        assert n == 1, "config.yaml: khong tim thay dong tier1.weights"
        texts["config.yaml"] = txt
    t2 = "configs/tier2_hybrid.yaml"
    for k, v in t2_set.items():
        texts[t2], n = re.subn(rf"^  {k}: *([0-9.]+) *(#.*)?$", rf"  {k}: {v}   # {tier1}: \1 -> {v} (tach thanh phan 29/10)",
                               texts[t2], flags=re.M)
        assert n == 1, f"tier2_hybrid.yaml: {k} xuat hien {n} lan"
    for after, lines in T2_RULES.get(tier1, []):
        texts[t2], n = re.subn(rf"^(    - \{{id: {after},.*)$", lambda m: m.group(1) + "\n" + "\n".join(lines), texts[t2], flags=re.M)
        assert n == 1, f"tier2_hybrid.yaml: luat {after} xuat hien {n} lan"
    for name, subs in ((t2, T2_SUB.get(tier1, [])), ("configs/tier3_context.yaml", T3_SUB.get(tier1, [])),
                       ("config.yaml", CFG_SUB.get(tier1, []))):
        for pat, new in subs:
            texts[name], n = re.subn(pat, new, texts[name], flags=re.M)
            assert n == 1, f"{name}: mau {pat[:40]} khop {n} lan"
    return texts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(CUONG / "firesmoke_deploy"))
    ap.add_argument("--khong-mobileclip", action="store_true")
    ap.add_argument("--khong-mau", action="store_true", help="khong kem 2 video mau")
    ap.add_argument("--tier1", choices=list(TIER1), default=GIAO_MAY_CHU,
                    help=f"mo hinh Tier 1 (khac {GIAO_MAY_CHU} -> bat buoc --out rieng)")
    a = ap.parse_args()
    if a.tier1 != GIAO_MAY_CHU and Path(a.out).resolve() == (CUONG / "firesmoke_deploy").resolve():
        sys.exit(f"--tier1 khac {GIAO_MAY_CHU}: chon --out rieng (khong ghi de goi giao may chu)")
    out = Path(a.out)
    marker = out / "BUILD_INFO.json"
    if out.exists() and any(p.name != "desktop.ini" for p in out.iterdir()):
        if not marker.exists():
            sys.exit(f"{out} co du lieu nhung khong phai goi da build (thieu BUILD_INFO.json) -> khong xoa, chon --out khac")
        for p in out.iterdir():  # xoa NOI DUNG, giu thu muc goc (co the dang mo trong shell / IDE) va marker
            if p != marker:
                shutil.rmtree(p) if p.is_dir() else p.unlink()
    out.mkdir(parents=True, exist_ok=True)
    marker.write_text('{"dang_build": true}', encoding="utf-8")  # build hong giua chung -> lan sau van nhan ra goi cua minh
    files: dict[str, str] = {}
    # 1. code chay: pv2 -> firesmoke
    pkg = out / "firesmoke"
    for rel in RUNTIME:
        copy(PV / "pv2" / rel, pkg / rel, files, f"firesmoke/{rel}")
    # 1.1: Tier 3 che do gop (docs/32); 1.2 (07/12): GScV8b them N8 (T2_SUB) — ban khac van danh so 1.1
    ver = ("1.2+" if a.tier1 == "GScV8b" else "1.1+") + datetime.now().strftime("%Y%m%d") + TIER1[a.tier1][3]
    init = (PV / "pv2/__init__.py").read_text(encoding="utf-8").replace('__version__ = "0.1.0"', f'__version__ = "{ver}"')
    (pkg / "__init__.py").write_text(init.replace("Pipeline v2 — cascade 3 tang + hoc tu du lieu khong co bbox.",
                                                  "firesmoke — goi trien khai he thong bao chay (build tu pipeline_v2)."), encoding="utf-8")
    files["firesmoke/__init__.py"] = sha(pkg / "__init__.py")
    # 2. khung trien khai
    for src in sorted((PV / "deploy").rglob("*")):
        if src.is_file() and not (SKIP & set(src.parts)):
            rel = src.relative_to(PV / "deploy").as_posix()
            copy(src, out / rel, files, rel)
    # 3. test dung lai tu pipeline_v2 (pv2 -> firesmoke)
    for t in TESTS_FROM_PV:
        dst = out / "tests" / t
        dst.write_text((PV / "tests" / t).read_text(encoding="utf-8").replace("pv2.", "firesmoke."), encoding="utf-8")
        files[f"tests/{t}"] = sha(dst)
    # 4. cau hinh + khai bao do vat da co
    for c in CONFIGS:
        copy(PV / "configs" / c, out / "configs" / c, files, f"configs/{c}")
    goc = {k: (out / k).read_text(encoding="utf-8") for k in PATCHED}
    for k, txt in patch_configs(a.tier1, goc).items():
        if txt != goc[k]:
            (out / k).write_text(txt, encoding="utf-8")
            files[k] = sha(out / k)
    (out / "configs/khai_bao").mkdir(parents=True, exist_ok=True)
    for kb in sorted((PV / "configs/khai_bao").glob("*.json")) if (PV / "configs/khai_bao").exists() else []:
        copy(kb, out / "configs/khai_bao" / kb.name, files, f"configs/khai_bao/{kb.name}")
    (out / "configs/khai_bao/README.txt").write_text(
        "Moi camera 1 file <camera_id>.json: {\"do_vat\": [{\"vi\": \"đèn trang trí\", \"box\": [x1, y1, x2, y2]}]}\n"
        "box chuan hoa 0-1. Tao / sua qua API: PUT /v1/cameras/{camera_id}/khai_bao (xem README goc).\n", encoding="utf-8")
    # 5. font (DejaVu, giay phep tu do; du dau tieng Viet) — lay tu matplotlib
    import matplotlib
    ttf = Path(matplotlib.__file__).parent / "mpl-data/fonts/ttf"
    for f, d in (("DejaVuSans.ttf", "DejaVuSans.ttf"), ("DejaVuSans-Bold.ttf", "DejaVuSans-Bold.ttf"), ("LICENSE_DEJAVU", "LICENSE_DEJAVU.txt")):
        copy(ttf / f, out / "fonts" / d, files, f"fonts/{d}")
    # 6. trong so
    for rel, src in weights_map(not a.khong_mobileclip, a.tier1).items():
        if not src.exists():
            sys.exit(f"Thieu trong so {src} (chay Tier 3 1 lan de tai CLIP ViT-L/14 ve ~/.cache/clip)")
        print(f"  trong so {rel} ({src.stat().st_size / 2**20:.0f} MB)", flush=True)
        copy(src, out / rel, files, rel)
    # 7. video mau (nhom tu quay) de thu nhanh
    if not a.khong_mau:
        for dst, src in SAMPLES.items():
            for s in (VIDEO_ROOT / src, CUONG / "firesmoke_deploy/mau" / dst):  # thu muc nhom mat quyen -> lay tu goi da build
                try:
                    if s.exists() and s.resolve() != (out / "mau" / dst).resolve():
                        copy(s, out / "mau" / dst, files, f"mau/{dst}")
                        break
                except OSError:
                    continue
            else:
                print(f"  bo qua video mau {dst} (khong doc duoc)")
    import torch
    import ultralytics
    info = {"phien_ban": ver, "build_luc": datetime.now().astimezone().isoformat(timespec="seconds"), "nguon": str(PV),
            "kiem_thu_voi": {"python": sys.version.split()[0], "torch": torch.__version__, "ultralytics": ultralytics.__version__},
            "dung_luong_mb": round(sum(p.stat().st_size for p in out.rglob("*") if p.is_file()) / 2**20, 1), "sha256": files}
    (out / "BUILD_INFO.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"XONG {out} — {len(files)} file, {info['dung_luong_mb']} MB, phien ban {ver}")


if __name__ == "__main__":
    main()
