"""29/11/2026: dong goi ho so nop KLTN FA26AI73 theo 4 muc cua cong nop bai.

  python scripts/deploy/nop_bai.py           # dung o E:/firesmoke_tmp/nop_bai_KLTN roi chep sang Cuong/nop_bai_KLTN
  python scripts/deploy/nop_bai.py --khong-chep   # chi dung tren E:

Final Thesis + Reports  FA26AI73.docx (= docs/FA26AI73.docx, khong sua) + FA26AI73.pdf (Word xuat) + bai AAIML 2027
Slides                  slide bao ve docs/38 (pptx + pdf)
Others                  FA26AI73_SourceCode.zip: pipeline_v2 (code, cau hinh, script, test) + repo app nhanh Cuong
                          (git archive HEAD, bo F(C)/ va file review / metadata da xep o muc khac)
                        FA26AI73_Weights_Samples.zip: firesmoke_deploy/weights + mau cua goi GScV8b (kiem SHA-256 voi BUILD_INFO)
                          + trong so .pt/.onnx cua repo app (FIRE_SMOKE_DETECT/runs, models, weights...), giai nen vao fire_detect_do_an/
                        FA26AI73_Datasets.md (link dataset), FA26AI73_Dataset_Metadata.xlsx (video nhom)
Progress reports        FA26AI73_Progress_reports.zip (bao cao ky thuat 9/2026, Review 1, chuong Tier 2 + ke hoach, Review 2)
Gioi han cong nop: 2 GB / tep, Progress reports 500 MB / tep (kiem cuoi).
Bao cao sua lai -> chay lai script (ghi de 4 thu muc).
"""
import argparse
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
CUONG = Path(__file__).resolve().parents[3]
assert CUONG.name == "Cuong", CUONG
PV2 = CUONG / "pipeline_v2"
TEP = Path(__file__).resolve().parent / "nop_bai_tep"
APP = Path("E:/fire_detect_do_an")
GOI = Path("E:/firesmoke_deploy_GScV8b_2711b")  # = Cuong/firesmoke_deploy (44/44 SHA-256), doc nhanh hon G:
REVIEW2 = Path.home() / "Downloads" / "REVIEW2_FINAL"
WORD_PDF = Path("E:/firesmoke_tmp/kltn_report/tools/word_pdf.ps1")
STAGE = Path("E:/firesmoke_tmp/nop_bai_KLTN")
DEST = CUONG / "nop_bai_KLTN"
MA = "FA26AI73"
MUC = {"thesis": "Final Thesis + Reports", "slides": "Slides", "others": "Others", "progress": "Progress reports"}
GIOI_HAN = {"progress": 500 * 2**20}  # con lai 2 GB
TRONG_SO = {".pt", ".onnx"}  # trong so trong repo app -> zip trong so (giu duong dan tuong doi), zip code chi con code
NEN_SAN = {".pt", ".ts", ".mp4", ".jpg", ".jpeg", ".png", ".pdf", ".docx", ".pptx", ".xlsx", ".zip", ".onnx", ".gif", ".webp"}

PV2_GIU = ["pv2", "configs", "scripts", "tests", "deploy", "README.md", "requirements.txt"]
APP_BO = ("FIRE_SMOKE_DETECT/F(C)/",)
APP_SANG_MUC_KHAC = {  # file trong repo app -> da xep vao muc khac, khong de trong zip code
    "review 1.pptx", "review1.1.pdf", "review1.1_EN.pdf", "bao_cao_cb_tier_2.pdf",
    "00 Bảng Mô Tả Dataset (Dataset Metadata).xlsx",
}
DOCS = CUONG / "docs"
PROGRESS = {  # thu muc trong zip : [nguon]
    "01_Technical_reports_2026-09": [DOCS / "11_Bao_cao_ky_thuat_Buoc4_5.docx", DOCS / "14_Bao_cao_tien_do_va_ky_thuat.docx"],
    "02_Review1": ["app:review 1.pptx", "app:review1.1.pdf", "app:review1.1_EN.pdf",
                   DOCS / "17_kich_ban_review1.1_pdf.docx"],
    "03_Tier2_chapter_and_plan_2026-10": ["app:bao_cao_cb_tier_2.pdf",
                                          "app:FIRE_SMOKE_DETECT/docs/23_Ke_hoach_hoan_thanh_du_an.docx"],
    "04_Review2": [REVIEW2 / "review2_VI.pdf", REVIEW2 / "review2_EN.pdf", REVIEW2 / "review2_kich_ban_kem_slide.pdf"],
}


def git(*a: str, text: bool = True):
    return subprocess.run(["git", "-C", str(APP), *a], check=True, capture_output=True, text=text).stdout


def app_files() -> dict[str, bytes]:
    """Noi dung da commit cua nhanh Cuong (HEAD), khong lay file bo qua / file may nay (app.local.yaml...)."""
    assert git("rev-parse", "--abbrev-ref", "HEAD").strip() == "Cuong"
    out = {}
    with tarfile.open(fileobj=io.BytesIO(git("archive", "--format=tar", "HEAD", text=False))) as t:
        for m in t:
            if m.isfile():
                out[m.name] = t.extractfile(m).read()
    return out


def zip_add(z: zipfile.ZipFile, arc: str, data: bytes | None = None, src: Path | None = None) -> None:
    kind = zipfile.ZIP_STORED if Path(arc).suffix.lower() in NEN_SAN else zipfile.ZIP_DEFLATED
    if src is not None:
        z.write(src, arc, compress_type=kind)
    else:
        z.writestr(zipfile.ZipInfo(arc, (2026, 11, 29, 0, 0, 0)), data, compress_type=kind)


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while b := f.read(1 << 22):
            h.update(b)
    return h.hexdigest()


def thesis(d: Path) -> None:
    shutil.copy2(DOCS / f"{MA}.docx", d / f"{MA}.docx")
    pdf = d / f"{MA}.pdf"
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(WORD_PDF),
                        "-In", str(d / f"{MA}.docx"), "-Out", str(pdf), "-UpdateToc", "0"],
                       capture_output=True, text=True, check=True)
    print("  PDF", r.stdout.strip())
    shutil.copy2(CUONG / "paper" / "AAIML 2027.pdf", d / f"{MA}_Paper_AAIML2027.pdf")


def slides(d: Path) -> None:
    for ext in ("pptx", "pdf"):
        shutil.copy2(DOCS / f"38_Slide_bao_ve_KLTN_2026-11-27.{ext}", d / f"{MA}_Slides.{ext}")


def others(d: Path, app: dict[str, bytes]) -> None:
    commit = git("rev-parse", "--short", "HEAD").strip()
    info = json.loads(app["firesmoke_deploy/BUILD_INFO.json"])
    readme = (TEP / "README_SourceCode.md").read_text(encoding="utf-8")
    readme = readme.replace("{VERSION}", info["phien_ban"]).replace("{COMMIT}", commit)
    n, app_w = 0, {}
    with zipfile.ZipFile(d / f"{MA}_SourceCode.zip", "w", compresslevel=6) as z:
        zip_add(z, f"{MA}_SourceCode/README.md", readme.encode("utf-8"))
        zip_add(z, f"{MA}_SourceCode/{MA}_Datasets.md", (TEP / f"{MA}_Datasets.md").read_bytes())
        for name in PV2_GIU:
            base = PV2 / name
            for p in sorted([base] if base.is_file() else base.rglob("*")):
                if p.is_dir() or "__pycache__" in p.parts or p.suffix in (".pyc", ".pt") or p.name == "desktop.ini":
                    continue
                zip_add(z, f"{MA}_SourceCode/pipeline_v2/{p.relative_to(PV2).as_posix()}", src=p)
                n += 1
        for arc, data in sorted(app.items()):
            if arc.startswith(APP_BO) or arc in APP_SANG_MUC_KHAC or "__pycache__/" in arc:
                continue
            if Path(arc).suffix.lower() in TRONG_SO:
                app_w[arc] = data
                continue
            zip_add(z, f"{MA}_SourceCode/fire_detect_do_an/{arc}", data)
            n += 1
    print(f"  SourceCode: {n} tep (trong so cua app -> Weights_Samples: {len(app_w)} tep)")

    want = {k: v for k, v in info["sha256"].items() if k.startswith(("weights/", "mau/"))}
    have = {p.relative_to(GOI).as_posix(): p for sub in ("weights", "mau") for p in (GOI / sub).rglob("*") if p.is_file()}
    assert set(want) == set(have), sorted(set(want) ^ set(have))
    bad = [k for k, p in have.items() if sha(p) != want[k]]
    assert not bad, f"lech SHA-256 voi BUILD_INFO: {bad}"
    with zipfile.ZipFile(d / f"{MA}_Weights_Samples.zip", "w") as z:
        for k, p in sorted(have.items()):
            zip_add(z, f"firesmoke_deploy/{k}", src=p)
        for arc, data in sorted(app_w.items()):
            zip_add(z, arc, data)
    print(f"  Weights_Samples: goi {len(have)} tep (khop SHA-256) + app {len(app_w)} tep")

    shutil.copy2(TEP / f"{MA}_Datasets.md", d / f"{MA}_Datasets.md")
    (d / f"{MA}_Dataset_Metadata.xlsx").write_bytes(app["00 Bảng Mô Tả Dataset (Dataset Metadata).xlsx"])


def progress(d: Path, app: dict[str, bytes]) -> None:
    with zipfile.ZipFile(d / f"{MA}_Progress_reports.zip", "w", compresslevel=6) as z:
        for sub, items in PROGRESS.items():
            for it in items:
                if isinstance(it, str):
                    key = it.removeprefix("app:")
                    zip_add(z, f"{MA}_Progress_reports/{sub}/{Path(key).name}", app[key])
                else:
                    zip_add(z, f"{MA}_Progress_reports/{sub}/{it.name}", src=it)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--khong-chep", action="store_true", help="chi dung o E:, khong chep len Drive")
    a = ap.parse_args()
    app = app_files()
    shutil.rmtree(STAGE, ignore_errors=True)
    for key, fn in (("thesis", thesis), ("slides", slides), ("others", others), ("progress", progress)):
        d = STAGE / MUC[key]
        d.mkdir(parents=True)
        print(MUC[key])
        fn(d) if fn in (thesis, slides) else fn(d, app)
    loi = []
    for key, name in MUC.items():
        for p in sorted((STAGE / name).iterdir()):
            sz = p.stat().st_size
            gh = GIOI_HAN.get(key, 2 * 2**30)
            if p.suffix == ".zip":
                with zipfile.ZipFile(p) as z:
                    assert z.testzip() is None, p
            print(f"  {name}/{p.name:42} {sz / 2**20:9.1f} MB")
            if sz > gh:
                loi.append(f"{p.name} > {gh / 2**20:.0f} MB")
    assert not loi, loi
    if a.khong_chep:
        return
    for name in MUC.values():
        r = subprocess.run(["robocopy", str(STAGE / name), str(DEST / name), "/MIR", "/R:2", "/W:5", "/NP", "/NFL", "/NDL"],
                           capture_output=True, text=True)
        assert r.returncode < 8, r.stdout[-2000:]
    print("Da chep:", DEST)


if __name__ == "__main__":
    main()
