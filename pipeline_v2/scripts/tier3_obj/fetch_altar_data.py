"""Du lieu RIENG cho nhom do vat THO CUNG (ban tho, lu huong, nhang, nen/den cay, chan nen, den dau) — 17/10/2026.
Nguon (giay phep tu do, ghi lai tung anh trong altar_sources.json):
  1) Viet Cultural VQA (HF Dangindev/viet-cultural-vqa, Apache-2.0): thu muc ban tho gia tien, Tet, Vu Lan, chua/den, bep, gia dinh.
  2) Wikimedia Commons: cac chuyen muc ban tho / nhang / den dau / nen (anh thu nho 1280 px qua API, kem giay phep).
Anh -> <data>/images/dom/{vq,wc}_*.jpg + them vao dom_index.json voi "hint" = cac lop gan nhu chac co trong anh (teacher_label.py
noi long nguong cho lop goi y). Anh tai ve de rieng o public/ (du lieu khong tin cay), chi doc anh, khong chay gi trong do."""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from normalize_names import slug  # noqa: E402  ten file ASCII (cv2 tren Windows ghi sai ten co dau)

sys.stdout.reconfigure(encoding="utf-8")
DATA = "E:/firesmoke_obj/data"
PUB = "E:/firesmoke_obj/public"
UA = {"User-Agent": "firesmoke-student-research/1.0 (fire-risk context detector; contact via project)"}
THO = ["bàn thờ", "lư hương", "nhang", "nến", "chân nến", "đèn dầu", "đèn trang trí", "hoa", "đĩa trái cây"]
VQA = {"doi_song_hang_ngay/ban_tho_gia_tiên": THO, "doi_song_hang_ngay/Tet_celebration_family": THO,
       "le_hoi/Tet_Nguyên_Đan_Việt_Nam": THO, "le_hoi/Vu_Lan_festival": ["nến", "chân nến", "nhang", "lư hương", "đèn trang trí"],
       "kien_truc/chùa_Việt_Nam": ["lư hương", "nhang", "nến", "bàn thờ"],
       "kien_truc/chùa_Ngọc_Hoang": ["lư hương", "nhang", "nến", "bàn thờ"],
       "kien_truc/đen_Ngọc_Sơn": ["lư hương", "nhang", "bàn thờ"],
       "doi_song_hang_ngay/Vietnamese_kitchen": ["bếp gas", "nồi", "chảo"], "doi_song_hang_ngay/nha_bep_Việt_Nam": ["bếp gas", "nồi", "chảo"],
       "doi_song_hang_ngay/Vietnamese_family": [], "doi_song_hang_ngay/gia_đinh_Việt_Nam": [],
       "doi_song_hang_ngay/bữa_cơm_gia_đinh": []}
WC = {"Household shrines in Vietnam": ["bàn thờ", "lư hương", "nhang", "nến", "chân nến", "hoa", "đĩa trái cây"],
      "Altars in Vietnam": ["bàn thờ", "lư hương", "nhang", "nến", "chân nến", "hoa"],
      "Butsudan": ["bàn thờ", "nến", "chân nến", "lư hương", "hoa"], "Kamidana": ["bàn thờ"],
      "Incense in Vietnam": ["nhang", "lư hương"], "Incense burners from Vietnam": ["lư hương", "nhang"],
      "Joss sticks": ["nhang", "lư hương"], "Kerosene lamps": ["đèn dầu"], "Butter lamps": ["đèn dầu", "nến"],
      "Candles": ["nến"], "Candlesticks": ["chân nến", "nến"], "Candle holders": ["chân nến", "nến"],
      "Altar candles": ["nến", "chân nến"], "Votive candle racks": ["nến", "chân nến"]}


def save(img_bytes, dst, max_side=1280):
    im = cv2.imdecode(np.frombuffer(img_bytes, np.uint8), cv2.IMREAD_COLOR)
    if im is None or min(im.shape[:2]) < 200:
        return False
    s = max_side / max(im.shape[:2])
    if s < 1:
        im = cv2.resize(im, (int(im.shape[1] * s), int(im.shape[0] * s)), interpolation=cv2.INTER_AREA)
    cv2.imwrite(dst, im, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return True


def api(params):
    q = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({**params, "format": "json"})
    for k in range(4):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(q, headers=UA), timeout=60))
        except Exception:
            time.sleep(3 * (k + 1))
    return {}


def cat_files(cat, depth=1, limit=260):
    files, subcats, cont = [], [], {}
    while len(files) < limit:
        d = api({"action": "query", "list": "categorymembers", "cmtitle": f"Category:{cat}", "cmlimit": 200,
                 "cmtype": "file|subcat", **cont})
        for m in d.get("query", {}).get("categorymembers", []):
            (files if m["ns"] == 6 else subcats).append(m["title"])
        if "continue" not in d:
            break
        cont = d["continue"]
    if depth > 0:
        for sc in subcats:
            if len(files) >= limit:
                break
            files += cat_files(sc[9:], depth - 1, limit - len(files))
    return [f for f in dict.fromkeys(files) if f.lower().endswith((".jpg", ".jpeg", ".png"))][:limit]


def main():
    os.makedirs(f"{DATA}/images/dom", exist_ok=True)
    index = json.load(open(f"{DATA}/dom_index.json", encoding="utf-8"))
    src_log = {}
    # 1) Viet Cultural VQA
    from huggingface_hub import snapshot_download
    local = snapshot_download("Dangindev/viet-cultural-vqa", repo_type="dataset", local_dir=f"{PUB}/vietvqa", token=False,
                              allow_patterns=[f"images/{k}/*" for k in VQA])
    n_vq = 0
    for k, hint in VQA.items():
        d = os.path.join(local, "images", *k.split("/"))
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            name = slug(f"vq_{k.split('/')[1][:24]}_{os.path.splitext(f)[0]}")
            if save(open(os.path.join(d, f), "rb").read(), f"{DATA}/images/dom/{name}.jpg"):
                index[name] = {"src": f"hf:Dangindev/viet-cultural-vqa/images/{k}/{f}", "hint": hint, "license": "Apache-2.0"}
                n_vq += 1
    print("Viet VQA:", n_vq, "anh", flush=True)
    # 2) Wikimedia Commons
    n_wc = 0
    for cat, hint in WC.items():
        titles = cat_files(cat)
        got = 0
        for i in range(0, len(titles), 40):
            d = api({"action": "query", "titles": "|".join(titles[i:i + 40]), "prop": "imageinfo",
                     "iiprop": "url|extmetadata", "iiurlwidth": 1280})
            for p in d.get("query", {}).get("pages", {}).values():
                ii = (p.get("imageinfo") or [{}])[0]
                url = ii.get("thumburl") or ii.get("url")
                if not url:
                    continue
                lic = ii.get("extmetadata", {}).get("LicenseShortName", {}).get("value", "?")
                name = "wc_" + slug(p["title"][5:])[:60]
                dst = f"{DATA}/images/dom/{name}.jpg"
                try:
                    ok = os.path.exists(dst) or save(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read(), dst)
                except Exception:
                    ok = False
                if ok:
                    index[name] = {"src": ii.get("descriptionurl", p["title"]), "hint": hint, "license": lic,
                                   "wc_category": cat}
                    got += 1
                time.sleep(0.2)
        n_wc += got
        print(f"Commons {cat}: {got}/{len(titles)}", flush=True)
    json.dump(index, open(f"{DATA}/dom_index.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    json.dump({k: v for k, v in index.items() if k.startswith(("vq_", "wc_"))},
              open(f"{DATA}/altar_sources.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"XONG DU LIEU THO CUNG: VQA {n_vq} + Commons {n_wc} anh -> dom_index.json ({len(index)} anh)", flush=True)


if __name__ == "__main__":
    main()
