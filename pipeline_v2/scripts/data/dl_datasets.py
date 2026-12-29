"""Tai cac bo du lieu cong khai tai duoc bang lenh (khong can dang nhap).

    python scripts/data/dl_datasets.py --out <thu_muc_raw> --tmp E:/firesmoke_tmp [--only firesense visifire]

File nen tai vao `--tmp` (o dia ngoai Google Drive), giai nen vao `--out/<ten bo>`, roi xoa file nen
de khong ton quota Drive. D-Fire KHONG co o day: link OneDrive cua tac gia doi dang nhap — tai tay.

| Bo                    | Loai                     | Nguon (tra 01/10/2026)                             |
|-----------------------|--------------------------|----------------------------------------------------|
| indoor_fire_smoke     | anh co bbox              | Zenodo 10.5281/zenodo.15826133 (CC-BY-4.0)         |
| home_fire             | anh co bbox              | GitHub PengBo0/Home-fire-dataset release v1.0.0 (CC BY-NC 4.0) |
| deepquest_fire_smoke  | anh KHONG bbox (3 lop)   | GitHub DeepQuestAI/Fire-Smoke-Dataset release v1   |
| firesense             | video, nhan muc video    | Zenodo 10.5281/zenodo.836749 (CC-BY)               |
| visifire              | video, nhan muc video    | signal.ee.bilkent.edu.tr/VisiFire (Bilkent)        |
| homefire_src          | video, KHONG nhan        | Link trong dataPath.md cua Home-fire (YouTube/Bilibili/Pexels/Pixabay) |
| mmodalfire            | video camera IP+IR trong nha, nhan doan 5 s | Figshare 10.6084/m9.figshare.28804448 (CC BY 4.0) |
| kmu_fire_smoke        | video, nhan muc video    | cvpr.kmu.ac.kr — chi nghien cuu hoc thuat, phai trich dan |
| firenet               | anh + video, nhan lop    | Google Drive cua tac gia (Jadon 2019), khong ghi giay phep |
| smokebench            | cap anh khoi trong nha (camera giam sat) | Google Drive (ncfjd/SmokeBench, ACM MM 2025) |
| ucf_crime_fire        | video CCTV that: Arson + Explosion | HF AllenXeon/ucf_crime (ban sao UCF-Crime, crcv.ucf.edu) |
| nist_fcd              | video thi nghiem chay bep/ghe/chao | NIST Fire Calorimetry Database (S3 cong khai) |

Zenodo co luc tra 403 "unusual traffic" theo dia chi mang: script thu lai co gian cach. Neu van
loi, tai bang trinh duyet va dat file .zip vao `--tmp/<ten bo>/` — script nhan file do va giai nen.

homefire_src (chay lai bao nhieu lan cung duoc, chi tai phan con thieu):
- Khu trung theo ID goc (YouTube/Pexels/Pixabay/Bilibili), khong theo so video: dataPath.md co
  video200 va video201 cung 1 ID YouTube -> chi tai 1 lan, dong kia ghi `trung_voi:video200`.
- YouTube/Bilibili: yt-dlp co gian nhip + retry (cach cua repo kira3008/crawl-audio-YTB). Loi vinh
  vien (Private / not available) khong thu lai. Video gioi han tuoi can `--cookies <cookies.txt>`.
- Pexels/Pixabay: trang web chan bot bang Cloudflare -> KHONG cao trang, dung API chinh thuc
  (mien phi, can key): dat bien moi truong PEXELS_API_KEY / PIXABAY_API_KEY. Thieu key -> `can_api_key`.
- `sources.csv` duoc gop: giu trang thai cu, chi ghi de dong vua thu lai.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import random
import re
import hashlib
import shutil
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

ZIPS = {
    "indoor_fire_smoke": ["https://zenodo.org/records/15826133/files/Indoor%20Fire%20Smoke.zip?download=1"],
    "home_fire": [f"https://github.com/PengBo0/Home-fire-dataset/releases/download/v1.0.0/{s}.zip"
                  for s in ("train", "val", "test")],
    "deepquest_fire_smoke": ["https://github.com/DeepQuestAI/Fire-Smoke-Dataset/releases/download/v1/FIRE-SMOKE-DATASET.zip"],
    "firesense": ["https://zenodo.org/records/836749/files/fire_videos.1406.zip?download=1",
                  "https://zenodo.org/records/836749/files/smoke_videos.1407.zip?download=1"],
}
VISIFIRE = "http://signal.ee.bilkent.edu.tr/VisiFire/Demo/"
VISIFIRE_DIRS = ("FireClips", "SmokeClips", "OtherClips")
HOMEFIRE_SRC_LIST = "https://raw.githubusercontent.com/PengBo0/Home-fire-dataset/main/dataPath/dataPath.md"
RETRY_WAIT_SEC = (600, 1200, 1800)
SEVEN_ZIP = r"C:\Program Files\7-Zip\7z.exe"

# ---- Nguon trong nha / camera giam sat (them 02/10/2026)
MMODALFIRE = ("https://ndownloader.figshare.com/files/53696243", "MmodalFire.rar",
              "88287408a7a36a25999cf6276fa902a9")  # figshare 10.6084/m9.figshare.28804448, md5 tu API
KMU_BASE = "https://cvpr.kmu.ac.kr/dataset/"
KMU_ZIPS = ("Indoor_outdoor(short_distance)flame.zip", "Indoor_outdoor(short_distance)smoke.zip",
            "Wildfire_smoke.zip", "Smoke_flame_like_moving_object.zip")
FIRENET_FOLDER = "https://drive.google.com/drive/folders/1HznoBFEd6yjaLFlSmkUGARwCUzzG4whq"
FIRENET_ZIPS = ("Our_Complete_Dataset_Video_and_extra_NoFire_Frames.zip", "Test_Dataset1__Our_Own_Dataset.zip",
                "Training Dataset.zip")
SMOKEBENCH_ID = "1NfusIRKwB9el2TpD2xYMOB1fIxPf8PW8"  # README ncfjd/SmokeBench: dataset (khong phai ket qua mo hinh)
UCF_REPO = "AllenXeon/ucf_crime"  # ban sao HF giu nguyen ten file goc cua UCF-Crime (crcv.ucf.edu)
UCF_DIRS = ("Anomaly-Videos-Part-1/Arson", "Anomaly-Videos-Part-2/Explosion")
UCF_FILES = ("UCF_Crimes-Train-Test-Split/Temporal_Anomaly_Annotation_for_Testing_Videos.txt",)
NIST_PROJECTS = ("kitchen-room-fire", "fire-barriers-full-scale-chair-mock-ups", "stovetop-cooking-pan-fire-safety")
NIST_SKIP = ("propane-burner-check",)  # dot chuan buong dot gas, khong phai dam chay


def free_gb(path: Path) -> float:
    return shutil.disk_usage(path.anchor or ".").free / 1e9


def check_quota(out: Path, min_free_gb: float) -> None:
    f = free_gb(out)
    if f < min_free_gb:
        raise SystemExit(f"[DUNG] {out.anchor} chi con {f:.2f} GB (< {min_free_gb} GB) — giai phong cho truoc")


def download(url: str, dst: Path, insecure: bool = False, quiet: bool = False) -> Path:
    """Tai ve `dst` qua file .part; file da co (kich thuoc > 0) thi bo qua -> chay lai khong tai trung.

    `insecure`: chi dung cho may chu thieu chung chi trung gian (KMU) — file la du lieu cong khai.
    """
    if dst.exists() and dst.stat().st_size > 0:
        if not quiet:
            print(f"  [co san] {dst.name}")
        return dst
    dst.parent.mkdir(parents=True, exist_ok=True)
    part = dst.with_suffix(dst.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    ctx = ssl._create_unverified_context() if insecure else None
    with urllib.request.urlopen(req, timeout=120, context=ctx) as r, open(part, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while chunk := r.read(1 << 20):
            f.write(chunk)
            done += len(chunk)
            if total and done % (500 << 20) < (1 << 20):
                print(f"    {dst.name}: {done / 1e6:.0f}/{total / 1e6:.0f} MB", flush=True)
    if total and done != total:
        raise IOError(f"{dst.name}: tai thieu {done}/{total} byte")
    part.replace(dst)
    print(f"  [tai xong] {dst.name} ({dst.stat().st_size / 1e6:.1f} MB)", flush=True)
    return dst


def extract(archive: Path, target: Path) -> None:
    """zip -> zipfile; rar/7z -> 7-Zip."""
    target.mkdir(parents=True, exist_ok=True)
    if archive.suffix.lower() == ".zip":
        with zipfile.ZipFile(archive) as zf:
            zf.extractall(target)
    else:
        r = subprocess.run([SEVEN_ZIP, "x", "-y", f"-o{target}", str(archive)], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(f"7z loi {archive.name}: {r.stderr.strip()[-200:]}")
    print(f"  [giai nen] {archive.name} -> {target}", flush=True)


def fetch_zip_set(name: str, urls: list[str], out: Path, tmp: Path) -> None:
    target = out / name
    if (target / ".done").exists():
        print(f"[{name}] da co -> bo qua")
        return
    print(f"[{name}]")
    for url in urls:
        fname = re.sub(r"[?].*$", "", url.rsplit("/", 1)[-1]).replace("%20", "_")
        manual = [p for p in (tmp / name).glob("*.zip") if p.name.replace(" ", "_") == fname] if (tmp / name).exists() else []
        if manual:
            z = manual[0]
            print(f"  [dung file tai tay] {z}")
        else:
            for attempt, wait in enumerate((0, *RETRY_WAIT_SEC)):
                if wait:
                    print(f"  [cho {wait // 60} phut roi thu lai lan {attempt + 1}]", flush=True)
                    time.sleep(wait)
                try:
                    z = download(url, tmp / name / fname)
                    break
                except urllib.error.HTTPError as e:
                    print(f"  [HTTP {e.code}] {url}", flush=True)
                    if e.code not in (403, 429, 503):
                        raise
            else:
                raise RuntimeError(f"Van bi chan sau {len(RETRY_WAIT_SEC)} lan thu. Tai tay {url} bang trinh duyet, "
                                   f"dat vao {tmp / name} roi chay lai --only {name}")
        with zipfile.ZipFile(z) as zf:
            zf.extractall(target)
        print(f"  [giai nen] {fname} -> {target}")
        z.unlink()  # khong giu file nen
    (target / ".done").write_text("ok", encoding="utf-8")


def fetch_visifire(out: Path) -> None:
    target = out / "visifire"
    if (target / ".done").exists():
        print("[visifire] da co -> bo qua")
        return
    print("[visifire]")
    for d in VISIFIRE_DIRS:
        html = urllib.request.urlopen(VISIFIRE + d + "/", timeout=60).read().decode("latin-1")
        for f in re.findall(r'href="([^"?/][^"]*\.(?:avi|mpg|mp4|wmv))"', html, flags=re.I):
            download(VISIFIRE + d + "/" + f, target / d / f)
    (target / ".done").write_text("ok", encoding="utf-8")


def homefire_video_links() -> list[tuple[str, str]]:
    """(ma video, url) cho phan 'Videos from ...' cua dataPath.md (bo phan anh)."""
    text = urllib.request.urlopen(HOMEFIRE_SRC_LIST, timeout=60).read().decode("utf-8")
    lines = text.splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith("### Videos"))
    out = []
    for line in lines[start:]:
        m = re.match(r"\[(video\d+)[^\]]*\]\((https?://[^)]+)\)", line.strip())
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def canonical_id(url: str) -> str:
    """ID goc cua video de khu trung (2 so video khac nhau co the tro cung 1 video)."""
    for pat, tag in ((r"(?:youtu\.be/|[?&]v=|/shorts/)([\w-]{11})", "yt"),
                     (r"bilibili\.com/video/(\w+)", "bili"),
                     (r"pexels\.com/.*?video/(?:[^/]*-)?(\d{4,})", "pexels"),
                     (r"pixabay\.com/.*?videos/(?:[^/]*-)?(\d{3,})", "pixabay")):
        m = re.search(pat, url)
        if m:
            return f"{tag}:{m.group(1)}"
    return url


# Loi YouTube khong the sua bang thu lai
PERMANENT = ("Private video", "not available", "has been removed", "account associated", "copyright",
             "does not exist", "Video unavailable")
NEEDS_COOKIES = ("confirm your age", "Sign in to confirm")


def _ytdlp(url: str, raw: Path, max_height: int, cookies: str | None) -> subprocess.CompletedProcess:
    # Gian nhip + retry chong bot-check (theo crawl-audio-YTB: khong cookies 3-7s, co cookies 1-3s)
    slow = ("1", "3") if cookies else ("3", "7")
    cmd = [sys.executable, "-m", "yt_dlp", "-q", "--no-warnings", "--no-playlist",
           "--retries", "5", "--fragment-retries", "5", "--sleep-requests", "1",
           "--sleep-interval", slow[0], "--max-sleep-interval", slow[1],
           "-f", f"bv*[height<={max_height}][ext=mp4]/bv*[height<={max_height}]/b[height<={max_height}]",
           "-o", str(raw), url]
    if cookies:
        cmd[3:3] = ["--cookies", cookies]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=900)


def _fetch_youtube(url: str, vid: str, work: Path, max_height: int, cookies: str | None) -> tuple[Path | None, str]:
    """Tra ve (file tai ve, trang thai). Loi tam thoi thu lai 3 lan, cach 30s/90s."""
    err = "?"
    for wait in (0, 30, 90):
        if wait:
            print(f"  [thu lai sau {wait}s] {vid}", flush=True)
            time.sleep(wait)
        r = _ytdlp(url, work / f"{vid}.%(ext)s", max_height, cookies)
        got = sorted(p for p in work.glob(f"{vid}.*") if not p.name.endswith(".part"))
        if not r.returncode and got:
            return got[0], "ok"
        err = (r.stderr.strip().splitlines() or ["?"])[-1][:150]
        if any(s in err for s in PERMANENT):
            return None, "chet: " + err
        if any(s in err for s in NEEDS_COOKIES):
            return None, ("loi_cookies: " if cookies else "can_cookies: ") + err
    return None, "loi_tai: " + err


def _api_json(url: str, headers: dict[str, str] | None = None) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "firesmoke-research/1.0", **(headers or {})})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def _pick(files: list[dict], max_height: int) -> dict:
    """File nho nhat co canh ngan >= max_height (khong co thi lay file lon nhat)."""
    def short(f: dict) -> int:
        return min(int(f.get("width") or 0), int(f.get("height") or 0))
    ok = [f for f in files if short(f) >= max_height]
    return min(ok, key=short) if ok else max(files, key=short)


def _stock_file_url(cid: str, max_height: int) -> str:
    """Link file mp4 qua API chinh thuc cua Pexels / Pixabay."""
    tag, num = cid.split(":", 1)
    if tag == "pexels":
        d = _api_json(f"https://api.pexels.com/videos/videos/{num}",
                      {"Authorization": os.environ["PEXELS_API_KEY"]})
        files = [f for f in d.get("video_files", []) if f.get("file_type") == "video/mp4" and f.get("link")]
        return _pick(files, max_height)["link"]
    d = _api_json(f"https://pixabay.com/api/videos/?key={os.environ['PIXABAY_API_KEY']}&id={num}")
    if not d.get("hits"):
        raise RuntimeError("Pixabay API khong tra video (da bi go?)")
    files = [v for v in d["hits"][0]["videos"].values() if v.get("url")]
    return _pick(files, max_height)["url"]


def fetch_homefire_src(out: Path, tmp: Path, ffmpeg_dir: str | None, max_sec: int, max_height: int,
                       min_free_gb: float, cookies: str | None = None) -> None:
    """Tai video nguon cua Home-fire, cat `max_sec` giay dau, <= max_height p, bo tieng."""
    target = out / "homefire_src"
    target.mkdir(parents=True, exist_ok=True)
    work = tmp / "homefire_src"
    work.mkdir(parents=True, exist_ok=True)
    csv_path = target / "sources.csv"
    old: dict[str, dict[str, str]] = {}
    if csv_path.exists():
        with open(csv_path, encoding="utf-8") as f:
            old = {r["video"]: r for r in csv.DictReader(f)}
    links = homefire_video_links()
    print(f"[homefire_src] {len(links)} link video", flush=True)
    ffmpeg = str(Path(ffmpeg_dir) / "ffmpeg.exe") if ffmpeg_dir else "ffmpeg"
    keys = {"pexels": "PEXELS_API_KEY", "pixabay": "PIXABAY_API_KEY"}

    rows: dict[str, tuple[str, str, str, str]] = {}
    owner: dict[str, str] = {}  # canonical id -> so video dau tien giu ID do
    for vid, url in links:
        cid = canonical_id(url)
        dst = target / f"{vid}.mp4"
        if cid in owner:
            rows[vid] = (vid, url, cid, f"trung_voi:{owner[cid]}")
            continue
        owner[cid] = vid
        if dst.exists():
            rows[vid] = (vid, url, cid, "ok")
            continue
        prev = old.get(vid, {}).get("status", "")
        if prev.startswith("chet"):
            rows[vid] = (vid, url, cid, prev)
            continue
        tag = cid.split(":", 1)[0]
        if tag not in ("yt", "bili", *keys):  # vd link trang tim kiem Pexels, khong phai 1 video
            rows[vid] = (vid, url, cid, "khong_phai_video")
            continue
        if tag in keys and not os.environ.get(keys[tag]):
            rows[vid] = (vid, url, cid, f"can_api_key: {keys[tag]}")
            continue
        check_quota(out, min_free_gb)
        try:
            if tag in keys:
                src = work / f"{vid}.src.mp4"
                download(_stock_file_url(cid, max_height), src)
                status = "ok"
                time.sleep(random.uniform(1, 3))
            else:
                src, status = _fetch_youtube(url, vid, work, max_height, cookies)
        except Exception as e:  # mang/API loi -> ghi lai, chay lai lan sau
            src, status = None, f"loi_tai: {type(e).__name__}: {str(e)[:120]}"
        if src is None:
            rows[vid] = (vid, url, cid, status)
            print(f"  [{status.split(':')[0]}] {vid} {url}", flush=True)
            continue
        # Cat max_sec giay dau, bo tieng. YouTube da <= max_height -> copy; stock co the lon hon -> thu nho.
        h = max_height  # gioi han canh ngan (video doc van giu ti le)
        vf = ["-vf", f"scale='if(gt(iw,ih),-2,min({h},iw))':'if(gt(iw,ih),min({h},ih),-2)'",
              "-c:v", "libx264", "-preset", "veryfast", "-crf", "23"] if tag in keys else ["-c", "copy"]
        r2 = subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(src), "-t", str(max_sec), "-an",
                             *vf, str(dst)], capture_output=True, text=True)
        for g in work.glob(f"{vid}.*"):
            g.unlink(missing_ok=True)
        if r2.returncode or not dst.exists():
            dst.unlink(missing_ok=True)
            rows[vid] = (vid, url, cid, "loi_cat: " + r2.stderr.strip()[-150:])
            continue
        rows[vid] = (vid, url, cid, "ok")
        print(f"  [ok] {vid} ({dst.stat().st_size / 1e6:.1f} MB)", flush=True)

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["video", "url", "canonical_id", "status"])
        w.writerows(rows[v] for v, _ in links)
    counts: dict[str, int] = {}
    for r in rows.values():
        k = r[3].split(":")[0]
        counts[k] = counts.get(k, 0) + 1
    print(f"[homefire_src] {counts} — chi tiet {csv_path}", flush=True)


def _md5(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        while chunk := f.read(8 << 20):
            h.update(chunk)
    return h.hexdigest()


def _finish(target: Path) -> None:
    (target / ".done").write_text("ok", encoding="utf-8")


def fetch_mmodalfire(out: Path, tmp: Path) -> None:
    target = out / "mmodalfire"
    if (target / ".done").exists():
        print("[mmodalfire] da co -> bo qua")
        return
    print("[mmodalfire]", flush=True)
    url, fname, md5 = MMODALFIRE
    z = download(url, tmp / "mmodalfire" / fname)
    if _md5(z) != md5:
        z.unlink()
        raise IOError("MmodalFire.rar sai md5 -> da xoa, chay lai de tai lai")
    extract(z, target)
    z.unlink()
    _finish(target)


def fetch_kmu(out: Path, tmp: Path) -> None:
    target = out / "kmu_fire_smoke"
    if (target / ".done").exists():
        print("[kmu_fire_smoke] da co -> bo qua")
        return
    print("[kmu_fire_smoke] (chi dung cho nghien cuu hoc thuat, phai trich dan bai cua KMU CVPR Lab)", flush=True)
    for name in KMU_ZIPS:
        z = download(KMU_BASE + urllib.parse.quote(name), tmp / "kmu" / name, insecure=True)
        extract(z, target / Path(name).stem)
        z.unlink()
    _finish(target)


def _gdrive_error(e: Exception) -> str:
    return (f"{type(e).__name__}: {str(e)[:200]} — neu Google Drive bao qua luot tai, cho 24h hoac tai bang "
            f"trinh duyet roi dat file vao thu muc --tmp tuong ung")


def fetch_firenet(out: Path, tmp: Path) -> None:
    import gdown
    target = out / "firenet"
    if (target / ".done").exists():
        print("[firenet] da co -> bo qua")
        return
    print("[firenet]", flush=True)
    work = tmp / "firenet"
    have = [work / n for n in FIRENET_ZIPS if (work / n).exists()]
    if len(have) == len(FIRENET_ZIPS):  # da tai du -> khong hoi lai Drive (de bi chan vi qua luot truy cap)
        files = have
    else:
        try:
            files = gdown.download_folder(FIRENET_FOLDER, output=str(work), quiet=False, resume=True)
        except Exception as e:
            raise RuntimeError(_gdrive_error(e)) from e
    # Ten ngan: ten zip goc lap lai trong zip -> vuot MAX_PATH 260 ky tu cua Windows
    short = {"Our_Complete": "complete", "Test_Dataset1": "test_own", "Training": "train"}
    for f in map(Path, files or []):
        sub = next((v for k, v in short.items() if f.name.startswith(k)), f.stem.replace(" ", "_"))
        extract(f, target / sub)
        f.unlink()
    _finish(target)


def fetch_smokebench(out: Path, tmp: Path) -> None:
    import gdown
    target = out / "smokebench"
    if (target / ".done").exists():
        print("[smokebench] da co -> bo qua")
        return
    print("[smokebench]", flush=True)
    work = tmp / "smokebench"
    work.mkdir(parents=True, exist_ok=True)
    try:
        f = gdown.download(id=SMOKEBENCH_ID, output=str(work) + os.sep, quiet=False, resume=True)
    except Exception as e:
        raise RuntimeError(_gdrive_error(e)) from e
    if not f:
        raise RuntimeError(_gdrive_error(RuntimeError("gdown khong tra file")))
    extract(Path(f), target)
    Path(f).unlink()
    _finish(target)


def _hf_tree(repo: str, path: str) -> list[dict]:
    return _api_json(f"https://huggingface.co/api/datasets/{repo}/tree/main/{urllib.parse.quote(path)}")


def fetch_ucf_fire(out: Path) -> None:
    """Chi 2 lop lien quan lua cua UCF-Crime (Arson, Explosion) + chu thich thoi gian tap test."""
    target = out / "ucf_crime_fire"
    if (target / ".done").exists():
        print("[ucf_crime_fire] da co -> bo qua")
        return
    print(f"[ucf_crime_fire] tu HF {UCF_REPO}", flush=True)
    paths = [e["path"] for d in UCF_DIRS for e in _hf_tree(UCF_REPO, d) if e["type"] == "file"]
    for p in [*paths, *UCF_FILES]:
        sub = Path(p).parent.name if p in paths else ""
        download(f"https://huggingface.co/datasets/{UCF_REPO}/resolve/main/{urllib.parse.quote(p)}",
                 target / sub / Path(p).name, quiet=True)
    print(f"  {len(paths)} video", flush=True)
    _finish(target)


def nist_experiment_links() -> list[str]:
    """Duong dan trang thi nghiem FCD thuoc NIST_PROJECTS (duyet het cac trang danh sach)."""
    seen: list[str] = []
    for page in range(50):
        req = urllib.request.Request(f"https://www.nist.gov/el/fcd/experiments?page={page}",
                                     headers={"User-Agent": "Mozilla/5.0"})
        html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
        new = [l for l in dict.fromkeys(re.findall(r'href="(/el/fcd/[a-z0-9-]+/[^"]+)"', html)) if l not in seen]
        if not new:
            break
        seen += new
    return [l for l in seen if l.split("/")[3] in NIST_PROJECTS and l.rsplit("/", 1)[-1] not in NIST_SKIP]


def fetch_nist(out: Path) -> None:
    target = out / "nist_fcd"
    if (target / ".done").exists():
        print("[nist_fcd] da co -> bo qua")
        return
    print("[nist_fcd]", flush=True)
    rows = []
    for link in nist_experiment_links():
        project, test = link.split("/")[3], link.rsplit("/", 1)[-1]
        req = urllib.request.Request("https://www.nist.gov" + link, headers={"User-Agent": "Mozilla/5.0"})
        html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
        vids = sorted(set(re.findall(r'https://nist-el-nfrlhrr\.s3\.amazonaws\.com/[^"]+?\.mp4', html)))
        for i, v in enumerate(vids):
            name = f"{test}.mp4" if len(vids) == 1 else f"{test}_{i}.mp4"
            download(v.replace(" ", "%20"), target / project / name)
            rows.append((project, test, name, "https://www.nist.gov" + link, v))
    with open(target / "sources.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["project", "test", "file", "page", "video_url"])
        w.writerows(rows)
    print(f"  {len(rows)} video", flush=True)
    _finish(target)


INDOOR = {"mmodalfire": fetch_mmodalfire, "kmu_fire_smoke": fetch_kmu, "firenet": fetch_firenet,
          "smokebench": fetch_smokebench, "ucf_crime_fire": None, "nist_fcd": None}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--tmp", required=True)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--ffmpeg-dir", help="thu muc chua ffmpeg.exe (cho homefire_src)")
    ap.add_argument("--max-sec", type=int, default=60)
    ap.add_argument("--max-height", type=int, default=360)
    ap.add_argument("--min-free-gb", type=float, default=1.5)
    ap.add_argument("--cookies", help="cookies.txt (Netscape) cho video YouTube gioi han tuoi")
    args = ap.parse_args()
    out, tmp = Path(args.out).resolve(), Path(args.tmp).resolve()  # bo "..\..": duong dan ngan hon
    names = args.only or [*ZIPS, "visifire", "homefire_src", *INDOOR]
    for n in names:
        try:
            check_quota(out, args.min_free_gb)
            if n == "ucf_crime_fire":
                fetch_ucf_fire(out)
            elif n == "nist_fcd":
                fetch_nist(out)
            elif n in INDOOR:
                INDOOR[n](out, tmp)
            elif n == "visifire":
                fetch_visifire(out)
            elif n == "homefire_src":
                fetch_homefire_src(out, tmp, args.ffmpeg_dir, args.max_sec, args.max_height, args.min_free_gb,
                                   args.cookies)
            else:
                fetch_zip_set(n, ZIPS[n], out, tmp)
        except SystemExit:
            raise
        except Exception as e:  # tiep tuc bo khac neu 1 bo loi mang
            print(f"[{n}] LOI: {e}", file=sys.stderr, flush=True)
    print(f"[xong] {out.anchor} con {free_gb(out):.2f} GB", flush=True)


if __name__ == "__main__":
    main()
