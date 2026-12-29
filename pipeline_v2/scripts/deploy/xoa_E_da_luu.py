"""29/11/2026 (nguoi dung: "xoa tren drive" = xoa tren E: phan du lieu DA CO tren Drive): giai phong E: sau luu_tru_E.py.

  python scripts/deploy/xoa_E_da_luu.py --thu     # chi liet ke
  python scripts/deploy/xoa_E_da_luu.py           # xoa that

Chi xoa file VIDEO / ANH tren E: khi ban tren Drive (Cuong/du_lieu_tao_ra) cung duong dan tuong doi + cung dung luong
(thu muc: file cung ten; zip: muc trong zip) VA ung dung Drive da tai len (co id tren mang trong metadata_sqlite_db, hang doi rong).
GIU: file text (giao thuc, json, log...), trong so, nhan_kappa (kappa chua cham), thu muc. Danh sach da xoa:
E:/firesmoke_tmp/xoa_E_da_luu_<ngay>.tsv. Lay lai: chep tu Drive (thu muc) hoac giai nen zip.
"""
import argparse
import os
import sqlite3
import sys
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import luu_tru_E as L  # noqa: E402  (cung danh sach nguon / dich)

sys.stdout.reconfigure(encoding="utf-8")
MEDIA = {".mp4", ".avi", ".mkv", ".mov", ".ts", ".webm", ".jpg", ".jpeg", ".png", ".bmp", ".webp", ".gif", ".tif", ".tiff"}
DB = Path(os.environ["LOCALAPPDATA"]) / "Google/DriveFS/117293961670823823522/metadata_sqlite_db"
OUT = Path(f"E:/firesmoke_tmp/xoa_E_da_luu_{time.strftime('%Y%m%d')}.tsv")


def cloud_index() -> tuple[set, int]:
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    pend = c.execute("select count(*) from operations").fetchone()[0]
    rows = c.execute("select local_title, file_size from items where id not like 'local%' and trashed=0 and is_tombstone=0")
    return {(t, s) for t, s in rows}, pend


def plan() -> list[tuple[Path, int, str]]:
    cloud, pend = cloud_index()
    if pend:
        sys.exit(f"Drive con {pend} thao tac cho tai len -> doi xong roi chay lai")
    out = []
    for name, src in {**L.VIDEO, **L.DEMO}.items():
        dst = L.DST / ("bo_danh_gia" if name in L.VIDEO else "demo") / name
        for p in L.files_of(src):
            if p.suffix.lower() not in MEDIA:
                continue
            q = dst / p.relative_to(src)
            sz = p.stat().st_size
            if q.exists() and q.stat().st_size == sz and (p.name, sz) in cloud:
                out.append((p, sz, str(q)))
    for zname, (src, _) in L.ZIPS.items():
        zp = L.DST / "anh_tao_ra" / zname
        if not ((L.DST / "anh_tao_ra" / (zname + ".json")).exists() and (zname, zp.stat().st_size) in cloud):
            print("BO QUA (zip chua xac nhan tren mang):", zname)
            continue
        with zipfile.ZipFile(zp) as z:
            idx = {i.filename: i.file_size for i in z.infolist()}
        for p in L.files_of(src):
            if p.suffix.lower() in MEDIA and idx.get(p.relative_to(src).as_posix()) == p.stat().st_size:
                out.append((p, p.stat().st_size, f"{zp}!{p.relative_to(src).as_posix()}"))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--thu", action="store_true")
    a = ap.parse_args()
    todo = plan()
    by = {}
    for p, sz, _ in todo:
        k = str(p).split(os.sep)[1:4]
        k = "/".join(k[:3] if k[0] == "firesmoke_obj" and k[1] in ("auto2", "bench") else k[:2])
        n, b = by.get(k, (0, 0))
        by[k] = (n + 1, b + sz)
    for k, (n, b) in sorted(by.items()):
        print(f"  {k:40} {n:7} tep {b / 1e9:7.2f} GB")
    print(f"TONG {len(todo)} tep, {sum(s for _, s, _ in todo) / 1e9:.2f} GB {'(chi liet ke)' if a.thu else ''}")
    if a.thu:
        return
    with OUT.open("a", encoding="utf-8") as f:
        for p, sz, where in todo:
            os.remove(p)
            f.write(f"{p}\t{sz}\t{where}\n")
    print("Da xoa. Danh sach:", OUT)


if __name__ == "__main__":
    main()
