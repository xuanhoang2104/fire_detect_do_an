"""06/12/2026: lay lai tu Drive ve E: nhung thu muc can de chay lai thi nghiem (nguoc voi luu_tru_E.py / chuyen_E_len_drive.py).

  python scripts/deploy/khoi_phuc_E.py E:/firesmoke_obj/auto2/ir8 E:/firesmoke_obj/bench/variants ...   [--thu]
  python scripts/deploy/khoi_phuc_E.py --b1                # bo thu muc can cho B1 (Tier 1 V8c, docs/44 muc 3)

Nguon, theo thu tu (KHONG ghi de file da co tren E:, KHONG xoa gi):
  (1) du_lieu_tao_ra/bo_danh_gia/<ten> va demo/<ten>   — video (bang anh xa VIDEO / DEMO cua luu_tru_E.py)
  (2) du_lieu_tao_ra/anh_tao_ra/<zip>                  — giai nen cac muc thuoc duong dan (bang ZIPS cua luu_tru_E.py)
  (3) thi_nghiem/<firesmoke_obj|firesmoke_tmp|...>     — phan con lai (code, nhan, ket qua, anh da chuyen)
Duong dan la thu muc: lay ca cay; la file: lay 1 file; ket thuc bang '/*': chi file o goc thu muc.
Log: E:/chuyen_drive/khoi_phuc_<ngay>.log
"""
import argparse
import subprocess
import sys
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import luu_tru_E as L  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
T = L.CUONG / "thi_nghiem"
MIRROR = {Path("E:/firesmoke_obj"): T / "firesmoke_obj", Path("E:/firesmoke_tmp"): T / "firesmoke_tmp",
          Path("E:/hf_models"): T / "hf_models", Path("E:/tools"): T / "tools"}
LOG = Path(f"E:/chuyen_drive/khoi_phuc_{time.strftime('%Y%m%d')}.log")
O = Path("E:/firesmoke_obj")
B1 = [O / "bench/variants", O / "bench/data/V8b", O / "bench/data/fasdd9512.txt", O / "bench/data/fasdd_cv_test",
      O / "bench/runs/V8b", O / "bench/runs/V6", O / "bench/valid/V6", O / "bench/diag_small_ir", O / "bench/firesense/run_in",
      O / "testset", O / "eval_videos", O / "web_test", Path("E:/firesmoke_obj/auto2/*"), O / "auto2/t1", O / "auto2/ir8",
      O / "auto2/ir9", O / "auto2/fsri_tiles", O / "auto2/r2/tiles", O / "data/images/lvis", O / "data/images/ir_A",
      O / "moto/images/coco_tr", O / "moto/images/coco_va"]


def log(m: str) -> None:
    line = f"[{time.strftime('%H:%M:%S')}] {m}"
    print(line, flush=True)
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def within(p: Path, root: Path) -> bool:
    try:
        p.relative_to(root)
        return True
    except ValueError:
        return False


def robo(src: Path, dst: Path, top_only: bool, thu: bool, one_file: str | None = None) -> None:
    if not src.exists():
        return
    a = ["robocopy", str(src), str(dst)] + ([one_file] if one_file else [])
    # /MT:8: Drive tai tung file theo yeu cau -> chep tuan tu rat cham voi thu muc nhieu anh nho (06/12: ~1 anh/s)
    a += ([] if (top_only or one_file) else ["/E"]) + ["/MT:8", "/XC", "/XN", "/XO", "/R:2", "/W:5", "/NP", "/NFL", "/NDL",
                                                      "/XF", "desktop.ini"] + (["/L"] if thu else [])
    r = subprocess.run(a, capture_output=True, text=True, encoding="utf-8", errors="replace")
    files = [ln for ln in r.stdout.splitlines() if ln.strip().startswith("Files :")]
    log(f"   {src} -> {dst}: {files[0].split(':', 1)[1].split()[:2] if files else '?'} (tong, chep) | ma {r.returncode}")


def restore(p: Path, thu: bool) -> None:
    top_only = p.name == "*"
    if top_only:
        p = p.parent
    log(f"== {p}{'/*' if top_only else ''}")
    # (1) video da luu
    for name, src in {**L.VIDEO, **L.DEMO}.items():
        sub = "bo_danh_gia" if name in L.VIDEO else "demo"
        if within(p, src) or within(src, p):
            base = L.DST / sub / name
            if within(p, src):
                robo(base / p.relative_to(src), p, top_only, thu)
            else:
                robo(base, src, False, thu)
    # (2) anh trong zip
    for zname, (src, _) in L.ZIPS.items():
        if not (within(p, src) or within(src, p)):
            continue
        zp = L.DST / "anh_tao_ra" / zname
        if not zp.exists():
            log(f"   THIEU zip {zp}")
            continue
        n = 0
        with zipfile.ZipFile(zp) as z:
            for i in z.infolist():
                q = src / i.filename
                if i.is_dir() or not within(q, p) or (top_only and q.parent != p) or q.exists():
                    continue
                n += 1
                if not thu:
                    q.parent.mkdir(parents=True, exist_ok=True)
                    with z.open(i) as f, q.open("wb") as g:
                        while chunk := f.read(1 << 20):
                            g.write(chunk)
        log(f"   zip {zname}: {n} tep {'(thu)' if thu else 'giai nen'}")
    # (3) ban sao thi_nghiem
    for root, mir in MIRROR.items():
        if within(p, root):
            src = mir / p.relative_to(root)
            if src.is_file():
                robo(src.parent, p.parent, True, thu, one_file=src.name)
            else:
                robo(src, p, top_only, thu)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--b1", action="store_true")
    ap.add_argument("--thu", action="store_true")
    a = ap.parse_args()
    paths = (B1 if a.b1 else []) + [Path(x) for x in a.paths]
    log(f"=== khoi phuc {len(paths)} duong dan {'(thu)' if a.thu else ''}")
    for p in paths:
        restore(p, a.thu)
    log("=== xong")


if __name__ == "__main__":
    main()
