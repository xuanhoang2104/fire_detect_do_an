"""29/11/2026: chep 1 lan DU LIEU DO DU AN TU TAO tu E: len Drive. KHONG xoa gi tren E:.

  python scripts/deploy/luu_tru_E.py [--chi video,kappa,demo,zip,goi] [--thu]

Dich (thu muc Cuong/ tren G:):
  du_lieu_tao_ra/bo_danh_gia/<ten>/   video DEV / holdout / clip kiem tra (robocopy, giu nguyen file)
  du_lieu_tao_ra/nhan_kappa/          bo gan nhan kappa DA CHE MU (V01..V23 + huong dan + CSV nguoi cham).
                                      KHONG chep _KHOA_khong_mo.csv va video goc: kappa chua cham, Drive dung chung voi nguoi cham.
  du_lieu_tao_ra/demo/                du lieu demo goi (19/10, 29/10)
  du_lieu_tao_ra/anh_tao_ra/*.zip     bo anh nhieu file -> 1 zip / bo (anh luu nguyen, text nen) — Drive tai len nhanh hon
                                      vai chuc nghin file le. Bo trong so (*.pt...): best.pt da o thi_nghiem/ (dong_bo_drive.ps1).
  ban_su_dung/goi_cu/<goi>/           cac goi cu tren E:; file trung SHA-256 voi goi GScV8b_2711b KHONG chep lai (liet ke trong
                                      TRUNG_VOI_2711b.txt) — muon chay goi cu thi chep cac file do tu ban_su_dung/firesmoke_deploy_GScV8b_2711b.
Chay lai: bo qua zip / thu muc da xong (zip co manifest khop). Log: E:/firesmoke_tmp/luu_tru_E_<ngay>.log
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
CUONG = Path(__file__).resolve().parents[3]
assert CUONG.name == "Cuong", CUONG
DST = CUONG / "du_lieu_tao_ra"
GOI_CU = CUONG / "ban_su_dung" / "goi_cu"
O = Path("E:/firesmoke_obj")
LOG = Path(f"E:/firesmoke_tmp/luu_tru_E_{time.strftime('%Y%m%d')}.log")

VIDEO = {  # ten dich trong bo_danh_gia : nguon
    "auto2_fsri_tiles": O / "auto2/fsri_tiles",        # DEV + val FSRI (AUTO2)
    "auto2_r2_tiles": O / "auto2/r2/tiles",            # HOLDOUT 2 (AUTO2 r2)
    "auto2_diag_r5_in": O / "auto2/diag_r5/in",
    "auto2_app_check": O / "auto2/app_check",
    "firesense_run_in": O / "bench/firesense/run_in",  # tap con FireSense dung trong DEV
    "eval_videos": O / "eval_videos",                  # video nhom (lo eval)
    "devset": O / "devset",
    "testset": O / "testset",
    "user_clips_1811": O / "user_clips_1811",
    "web_test": O / "web_test",
    "demo3": O / "demo3",
}
DEMO = {"firesmoke_demo_data": Path("E:/firesmoke_demo_data"), "firesmoke_demo_data_v8n": Path("E:/firesmoke_demo_data_v8n")}
NO_WEIGHTS = {".pt", ".pth", ".onnx", ".engine", ".ts", ".safetensors", ".cache", ".pyc"}
ZIPS = {  # ten zip : (nguon, thu muc con bo qua)
    "synth.zip": (O / "synth", set()),                          # anh render tong hop (Blender) cho Tier 3 / xe may
    "auto2_ir8.zip": (O / "auto2/ir8", set()),                  # anh hong ngoai tao ra (AUTO2 IR8)
    "auto2_negimg.zip": (O / "auto2/negimg", set()),            # 2.088 anh am kho cua V7a
    "tier3_data.zip": (O / "data", set()),                      # bo do vat Tier 3 (anh OI/LVIS + nhan gia)
    "moto.zip": (O / "moto", set()),                            # bo xe may (05/11)
    "firesmoke_tmp_exp6.zip": (Path("E:/firesmoke_tmp/exp6"), set()),
}
TEXT = {".txt", ".json", ".csv", ".yaml", ".yml", ".md", ".log", ".py", ".xml"}
PACKAGES = ["firesmoke_deploy_v8n", "firesmoke_deploy_V6", "firesmoke_deploy_V7a", "firesmoke_deploy_V6r2",
            "firesmoke_deploy_GScV8b", "firesmoke_deploy_GScV8b_2711",
            "firesmoke_deploy_GScV8b_N8"]  # 04/12: goi thu luat N8 (vong HD, 02/12)
# KHONG chep E:/firesmoke_deploy_GScV8b_2811: build nham ten 2,5 phut truoc 2711b, chi khac chu thich ngay sai trong 3 file.
REF = Path("E:/firesmoke_deploy_GScV8b_2711b")


def log(msg: str) -> None:
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def files_of(src: Path, skip_ext=frozenset(), skip_names=frozenset({"desktop.ini"})):
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in {"__pycache__", ".pytest_cache"}]
        for n in files:
            p = Path(root) / n
            if n in skip_names or p.suffix.lower() in skip_ext:
                continue
            yield p


def robocopy(src: Path, dst: Path, thu: bool, xf=()) -> dict:
    want = [p for p in files_of(src, NO_WEIGHTS - {".ts"}, frozenset({"desktop.ini", *xf}))]
    n, b = len(want), sum(p.stat().st_size for p in want)
    if thu:
        log(f"(thu) {src} -> {dst}: {n} tep, {b / 1e9:.2f} GB")
        return {"nguon": str(src), "tep": n, "byte": b}
    a = ["robocopy", str(src), str(dst), "/E", "/R:2", "/W:5", "/NP", "/NFL", "/NDL", "/NJH", "/XJ", "/FFT",
         "/XD", "__pycache__", ".pytest_cache", "/XF", "desktop.ini", "*.pyc", "*.pt", "*.pth", "*.onnx", "*.engine", *xf]
    r = subprocess.run(a, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode >= 8:
        raise RuntimeError(f"robocopy {src} loi {r.returncode}: {r.stdout[-800:]}")
    got = [p for p in files_of(dst)]
    gn, gb = len(got), sum(p.stat().st_size for p in got)
    ok = gn >= n and gb >= b
    log(f"{'OK ' if ok else 'THIEU'} {src} -> {dst}: nguon {n} tep {b / 1e9:.3f} GB, dich {gn} tep {gb / 1e9:.3f} GB")
    if not ok:
        raise RuntimeError(f"thieu file o {dst}")
    return {"nguon": str(src), "tep": n, "byte": b}


def make_zip(name: str, src: Path, thu: bool) -> dict:
    out = DST / "anh_tao_ra" / name
    man = out.with_suffix(".zip.json")
    want = sorted(files_of(src, NO_WEIGHTS))
    n, b = len(want), sum(p.stat().st_size for p in want)
    if thu:
        log(f"(thu) zip {name} <- {src}: {n} tep, {b / 1e9:.2f} GB")
        return {"nguon": str(src), "tep": n, "byte": b}
    if out.exists() and man.exists():
        m = json.loads(man.read_text(encoding="utf-8"))
        if m.get("tep") == n and m.get("byte") == b and m.get("kiem_tra") == "OK":
            log(f"da co {name} ({n} tep) - bo qua")
            return m
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_suffix(".zip.part")
    t0 = time.time()
    with zipfile.ZipFile(part, "w", allowZip64=True) as z:
        for i, p in enumerate(want):
            ct = zipfile.ZIP_DEFLATED if p.suffix.lower() in TEXT else zipfile.ZIP_STORED
            z.write(p, p.relative_to(src).as_posix(), compress_type=ct)
            if i and i % 5000 == 0:
                log(f"  {name}: {i}/{n}")
    with zipfile.ZipFile(part) as z:
        bad = z.testzip()
        zn = len(z.infolist())
    if bad is not None or zn != n:
        raise RuntimeError(f"zip {name} hong: bad={bad}, {zn}/{n}")
    os.replace(part, out)
    m = {"nguon": str(src), "tep": n, "byte": b, "zip_byte": out.stat().st_size, "kiem_tra": "OK",
         "bo_qua_duoi": sorted(NO_WEIGHTS), "luc": time.strftime("%Y-%m-%d %H:%M")}
    man.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"OK zip {name}: {n} tep, {b / 1e9:.2f} GB -> {m['zip_byte'] / 1e9:.2f} GB ({time.time() - t0:.0f} s, testzip OK)")
    return m


def copy_package(name: str, ref_hashes: set, thu: bool) -> dict:
    src = Path("E:/") / name
    info = json.loads((src / "BUILD_INFO.json").read_text(encoding="utf-8"))
    new, same = [], []
    for rel, h in info["sha256"].items():
        (same if h in ref_hashes else new).append((rel, h))
    nb = sum((src / r).stat().st_size for r, _ in new if (src / r).exists())
    if thu or not new:
        log(f"{'(thu) ' if thu else ''}goi {name} ({info.get('phien_ban')}): chep {len(new)} tep {nb / 1e6:.1f} MB, "
            f"trung 2711b {len(same)} tep" + ("" if new else " -> TRUNG HOAN TOAN, khong chep"))
        if not new and not thu:
            return {"goi": name, "phien_ban": info.get("phien_ban"), "chep": 0, "trung": len(same)}
        if thu:
            return {"goi": name, "chep": len(new), "byte": nb}
    dst = GOI_CU / name
    for rel, h in new + [("BUILD_INFO.json", None)]:
        s, d = src / rel, dst / rel
        if not s.exists():
            continue
        d.parent.mkdir(parents=True, exist_ok=True)
        if not d.exists() or d.stat().st_size != s.stat().st_size:
            d.write_bytes(s.read_bytes())
        if h and hashlib.sha256(d.read_bytes()).hexdigest() != h:
            raise RuntimeError(f"SHA-256 lech {d}")
    (dst / "TRUNG_VOI_2711b.txt").write_text(
        "File giong het (SHA-256) ban_su_dung/firesmoke_deploy_GScV8b_2711b - khong chep lai. Chay goi nay: chep cac file sau "
        "tu goi 2711b vao dung duong dan.\n" + "\n".join(f"{r}\t{h}" for r, h in same) + "\n", encoding="utf-8")
    log(f"OK goi {name} ({info.get('phien_ban')}): {len(new)} tep {nb / 1e6:.1f} MB (SHA-256 khop), trung 2711b {len(same)}")
    return {"goi": name, "phien_ban": info.get("phien_ban"), "chep": len(new), "byte": nb, "trung": len(same)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--chi", default="video,kappa,demo,zip,goi")
    ap.add_argument("--thu", action="store_true", help="chi liet ke")
    a = ap.parse_args()
    chi = set(a.chi.split(","))
    log(f"=== bat dau {sorted(chi)} {'(thu)' if a.thu else ''} -> {CUONG}")
    out = {}
    if "video" in chi:
        out["bo_danh_gia"] = {k: robocopy(v, DST / "bo_danh_gia" / k, a.thu) for k, v in VIDEO.items()}
    if "kappa" in chi:
        out["nhan_kappa"] = robocopy(Path("E:/nhan_kappa"), DST / "nhan_kappa", a.thu, xf=("_KHOA_khong_mo.csv",))
    if "demo" in chi:
        out["demo"] = {k: robocopy(v, DST / "demo" / k, a.thu) for k, v in DEMO.items()}
    if "zip" in chi:
        out["anh_tao_ra"] = {k: make_zip(k, s, a.thu) for k, (s, _) in ZIPS.items()}
    if "goi" in chi:
        ref = set(json.loads((REF / "BUILD_INFO.json").read_text(encoding="utf-8"))["sha256"].values())
        out["goi_cu"] = [copy_package(p, ref, a.thu) for p in PACKAGES]
    if not a.thu:
        mf = DST / "MANIFEST.json"
        old = json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else {}
        old.update(out)
        old["cap_nhat"] = time.strftime("%Y-%m-%d %H:%M")
        mf.write_text(json.dumps(old, ensure_ascii=False, indent=1), encoding="utf-8")
    log("=== xong")


if __name__ == "__main__":
    main()
