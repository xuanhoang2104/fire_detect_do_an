"""04/12/2026 — nguoi dung: "day toan bo phan can dung len Drive, sap xep gon roi xoa cac file da chuyen + file khong sai tren E".

  python scripts/deploy/chuyen_E_len_drive.py --thu     # chi liet ke viec + dung luong (khong chep, khong xoa)
  python scripts/deploy/chuyen_E_len_drive.py           # chay that

Chay SAU: dong_bo_drive.ps1 (code / ket qua), luu_tru_E.py --chi goi (goi cu), xoa_E_da_luu.py (video / anh da luu).
Thu tu:
  (1) don rac: cache (hf_cache, clip_cache), bo cai TinyTeX da tai, trong so trung gian (last.pt, epoch*.pt — best.pt da o
      Drive), goi build nham (GScV8b_2811), goi cu CHI KHI ban_su_dung/goi_cu/<goi> da co tren mang.
  (2) tung viec chep (<= ~12 GB / viec, vi ung dung Drive dem file qua bo nho dem tren E:): robocopy /E (KHONG xoa gi tren
      Drive) -> doi hang doi tai len cua Drive = 0 -> kiem TUNG file (ban tren G: cung dung luong VA (ten, dung luong) co id
      tren mang) -> xoa ban E:. File chua xac nhan duoc thi GIU (ghi chua_xac_nhan_<ngay>.tsv). Cache (*.cache, *.pyc,
      __pycache__) khong chep, xoa luon.
Dich (Cuong/): thi_nghiem/<ten> giu nguyen cau truc E: (du lieu cong khai bench, public, auto2/r2/vid, auto2/fsri_new nam dung
duong dan cu trong thi_nghiem/firesmoke_obj -> chay lai chi can doi goc E:/firesmoke_obj); demo -> du_lieu_tao_ra/demo;
nhan_kappa -> du_lieu_tao_ra/nhan_kappa (TRU khoa giai mu).
GIU tren E: app (fire_detect_do_an), goi app dang dung (firesmoke_deploy_GScV8b_2711b), tinytex, claude_agents, khoa giai mu
kappa (nhan_kappa/_KHOA_khong_mo.csv, nhan_kappa_videos_goc), Docker (E:/c), cache Drive, moi thu khong thuoc du an.
Log: E:/chuyen_drive/chuyen_<ngay>.log; da xoa: da_xoa_<ngay>.tsv (cot: nguon, byte, ban tren Drive / ly do).
"""
import argparse
import fnmatch
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
CUONG = Path(__file__).resolve().parents[3]
assert CUONG.name == "Cuong", CUONG
T = CUONG / "thi_nghiem"
LOGD = Path("E:/chuyen_drive")
DAY = time.strftime("%Y%m%d")
LOG, DEL, KEEP = LOGD / f"chuyen_{DAY}.log", LOGD / f"da_xoa_{DAY}.tsv", LOGD / f"chua_xac_nhan_{DAY}.tsv"
DB = Path(os.environ["LOCALAPPDATA"]) / "Google/DriveFS/117293961670823823522/metadata_sqlite_db"
XD = {"__pycache__", ".pytest_cache"}
XF = ["*.cache", "*.pyc"]                      # cache: khong chep, xoa luon
GIU = ["desktop.ini"]                          # file he thong Windows: bo qua
LIMIT = 12e9                                   # tach viec lon hon
RESERVE = 6e9                                  # can E: trong >= dung luong viec + 6 GB
KAPPA_KHOA = ["_KHOA_khong_mo.csv"]
LOG_GOC = ["firesmoke_*.log", "firesmoke_*.err", "firesmoke_*.lan1", "trial_*.log", "gpu_trial.txt", "firewatch_*.log",
           "firewatch*.log", "v2_test8011.*", "overleaf_upload.zip", "yolov8n.pt"]
GOI_CU = ["firesmoke_deploy_v8n", "firesmoke_deploy_V6", "firesmoke_deploy_V7a", "firesmoke_deploy_V6r2",
          "firesmoke_deploy_GScV8b", "firesmoke_deploy_GScV8b_2711", "firesmoke_deploy_GScV8b_N8"]
RAC = [Path("E:/hf_cache"), Path("E:/firesmoke_tmp/clip_cache"), Path("E:/tinytex_dl"), Path("E:/firesmoke_deploy_GScV8b_2811")]


def log(m: str) -> None:
    line = f"[{time.strftime('%H:%M:%S')}] {m}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def tsv(path: Path, *cols) -> None:
    with path.open("a", encoding="utf-8") as f:
        f.write("\t".join(str(c) for c in cols) + "\n")


def match(name: str, pats) -> bool:
    return any(fnmatch.fnmatch(name.lower(), p.lower()) for p in pats)


def walk(src: Path, recursive: bool, pats=None, skip=()):
    """File cua viec (bo thu muc XD). pats: chi lay file khop (viec 'goc'). skip: ten file giu lai tren E:."""
    if recursive:
        for root, dirs, files in os.walk(src):
            dirs[:] = [d for d in dirs if d not in XD]
            for n in files:
                if n not in skip:
                    yield Path(root) / n
    else:
        for p in src.iterdir():
            if p.is_file() and (pats is None or match(p.name, pats)) and p.name not in skip:
                yield p


def bytes_of(files) -> int:
    return sum(p.stat().st_size for p in files)


def free_e() -> int:
    return shutil.disk_usage("E:/").free


def queue() -> int:
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        return c.execute("select count(*) from operations").fetchone()[0]
    finally:
        c.close()


def cloud() -> set:
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        rows = c.execute("select local_title, file_size from items where id not like 'local%' and trashed=0 "
                         "and is_tombstone=0")
        return {(t, s) for t, s in rows}
    finally:
        c.close()


def wait_upload(max_h: float = 8) -> bool:
    time.sleep(60)
    t0, ok = time.time(), 0
    while time.time() - t0 < max_h * 3600:
        q = queue()
        ok = ok + 1 if q == 0 else 0
        if ok >= 2:
            return True
        if int(time.time() - t0) % 600 < 60:
            log(f"   doi Drive tai len: con {q} thao tac, E: trong {free_e() / 1e9:.1f} GB")
        time.sleep(60)
    return False


def wait_space(need: float, max_h: float = 3) -> bool:
    t0 = time.time()
    while free_e() < need:
        if time.time() - t0 > max_h * 3600:
            return False
        log(f"   cho E: trong {need / 1e9:.1f} GB (hien {free_e() / 1e9:.1f} GB) - doi Drive giai phong bo nho dem")
        time.sleep(180)
    return True


def rm_empty(src: Path) -> None:
    for root, dirs, files in os.walk(src, topdown=False):
        r = Path(root)
        for n in files:
            if n in GIU:
                try:
                    (r / n).unlink()
                except OSError:
                    pass
        try:
            r.rmdir()
        except OSError:
            pass


# ---------------------------------------------------------------- (1) don rac
def don_rac(thu: bool) -> None:
    log("== (1) don rac")
    for p in RAC:
        if p.exists():
            sz = bytes_of(walk(p, True))
            log(f"   rac {p}: {sz / 1e9:.2f} GB")
            if not thu:
                shutil.rmtree(p, ignore_errors=True)
                tsv(DEL, p, sz, "rac (cache / bo cai / goi build nham)")
    tg = [q for q in walk(Path("E:/firesmoke_obj"), True) if q.name == "last.pt" or fnmatch.fnmatch(q.name, "epoch*.pt")]
    log(f"   trong so trung gian: {len(tg)} tep, {bytes_of(tg) / 1e9:.2f} GB")
    if not thu:
        for q in tg:
            sz = q.stat().st_size
            q.unlink()
            tsv(DEL, q, sz, "trong so trung gian (best.pt da o Drive)")
    have = cloud() if not thu else set()
    for name in GOI_CU:
        src, dst = Path("E:/") / name, CUONG / "ban_su_dung" / "goi_cu" / name
        if not src.exists():
            continue
        ok = (dst / "TRUNG_VOI_2711b.txt").exists()
        if ok and not thu:
            ok = all((p.name, p.stat().st_size) in have for p in walk(dst, True) if p.name not in GIU)
        log(f"   goi cu {name}: {'da co tren Drive -> xoa' if ok else 'CHUA du tren Drive -> giu'}")
        if ok and not thu:
            sz = bytes_of(walk(src, True))
            shutil.rmtree(src, ignore_errors=True)
            tsv(DEL, src, sz, f"goi cu: {dst} + ban_su_dung/firesmoke_deploy_GScV8b_2711b")


# ---------------------------------------------------------------- (2) chuyen
def jobs() -> list:
    J = []

    def split(src: Path, dst: Path, skip_dirs=()):
        if not src.exists():
            return
        J.append(dict(src=src, dst=dst, rec=False, pats=None, skip=()))
        for c in sorted(src.iterdir()):
            if not c.is_dir() or c.name in XD or c in skip_dirs:
                continue
            sz = bytes_of(walk(c, True))
            if sz > LIMIT:
                split(c, dst / c.name)
            elif sz:
                J.append(dict(src=c, dst=dst / c.name, rec=True, pats=None, skip=()))

    split(Path("E:/firesmoke_obj"), T / "firesmoke_obj")
    split(Path("E:/firesmoke_tmp"), T / "firesmoke_tmp", skip_dirs=(Path("E:/firesmoke_tmp/clip_cache"),))
    for name, dst in [("hf_models", T / "hf_models"), ("tools", T / "tools"),
                      ("nhan_kappa_tmp_h264", T / "nhan_kappa_tmp_h264"),
                      ("firesmoke_demo_data", CUONG / "du_lieu_tao_ra/demo/firesmoke_demo_data"),
                      ("firesmoke_demo_data_v8n", CUONG / "du_lieu_tao_ra/demo/firesmoke_demo_data_v8n")]:
        if (Path("E:/") / name).exists():
            J.append(dict(src=Path("E:/") / name, dst=dst, rec=True, pats=None, skip=()))
    if Path("E:/nhan_kappa").exists():
        J.append(dict(src=Path("E:/nhan_kappa"), dst=CUONG / "du_lieu_tao_ra/nhan_kappa", rec=True, pats=None,
                      skip=tuple(KAPPA_KHOA)))
    J.append(dict(src=Path("E:/"), dst=T / "logs_E", rec=False, pats=LOG_GOC, skip=()))
    return J


def run_job(j: dict, thu: bool) -> tuple:
    files = list(walk(j["src"], j["rec"], j["pats"], j["skip"]))
    rac = [p for p in files if match(p.name, XF)]
    files = [p for p in files if p not in set(rac) and p.name not in GIU]
    sz = bytes_of(files)
    log(f"-- {j['src']} -> {j['dst']}: {len(files)} tep, {sz / 1e9:.2f} GB (+ {len(rac)} tep cache)")
    if thu or not (files or rac):
        return sz, 0, 0
    if not wait_space(sz + RESERVE):
        log("   KHONG du cho tren E: -> bo qua viec nay (giu nguyen)")
        return sz, 0, len(files)
    if files:
        a = ["robocopy", str(j["src"]), str(j["dst"])]
        a += (list(j["pats"]) if j["pats"] else []) + (["/E"] if j["rec"] else ["/LEV:1"])
        # /XO: khong ghi de ban tren Drive moi hon (vd CSV nguoi cham kappa sua tren Drive) -> khac dung luong thi giu ban E:
        a += ["/XO", "/R:2", "/W:5", "/XJ", "/NP", "/NFL", "/NDL", "/XD", *XD, "/XF", *XF, *GIU, *j["skip"],
              f"/UNILOG+:{LOG}"]
        rc = subprocess.run(a, capture_output=True).returncode
        if rc >= 8:
            log(f"   robocopy loi {rc} (van kiem tung file, chi xoa file da len may)")
        if not wait_upload():
            log("   Drive chua tai xong sau 8 gio - kiem phan da len")
    have = cloud()
    deleted = kept = 0
    for p in files:
        q = j["dst"] / p.relative_to(j["src"])
        s = p.stat().st_size
        if q.exists() and q.stat().st_size == s and (p.name, s) in have:
            p.unlink()
            tsv(DEL, p, s, q)
            deleted += s
        else:
            tsv(KEEP, p, s, q)
            kept += 1
    for p in rac:
        try:
            s = p.stat().st_size
            p.unlink()
            tsv(DEL, p, s, "cache")
        except OSError:
            pass
    if j["rec"]:
        rm_empty(j["src"])
    log(f"   xoa {deleted / 1e9:.2f} GB; giu (chua xac nhan) {kept} tep; E: trong {free_e() / 1e9:.1f} GB")
    return sz, deleted, kept


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--thu", action="store_true")
    a = ap.parse_args()
    LOGD.mkdir(exist_ok=True)
    log(f"=== bat dau {'(thu)' if a.thu else ''} -> {CUONG} | E: trong {free_e() / 1e9:.1f} GB | hang doi Drive {queue()}")
    don_rac(a.thu)
    tong = xoa = giu = 0
    for j in jobs():
        s, d, k = run_job(j, a.thu)
        tong, xoa, giu = tong + s, xoa + d, giu + k
    rm_empty(Path("E:/firesmoke_obj")) if not a.thu and Path("E:/firesmoke_obj").exists() else None
    rm_empty(Path("E:/firesmoke_tmp")) if not a.thu and Path("E:/firesmoke_tmp").exists() else None
    log(f"=== xong: viec {tong / 1e9:.1f} GB, da xoa {xoa / 1e9:.1f} GB, giu {giu} tep chua xac nhan | "
        f"E: trong {free_e() / 1e9:.1f} GB")


if __name__ == "__main__":
    main()
