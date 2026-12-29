"""Doi ten anh vq_/wc_ trong images/dom sang ASCII + cap nhat dom_index.json (17/10/2026).
Ly do: cv2.imwrite tren Windows ghi ten co dau (vd "tiên") thanh ten loi ma (UTF-8 doc theo cp1252) -> khoa trong dom_index khong
khop file. Ghep file <-> khoa bang KHUNG ASCII (chi giu ky tu ASCII cua ten): ma loi chi thay ky tu khong-ASCII bang ky tu
khong-ASCII khac nen khung giu nguyen. Khung trung nhau (>1 file) -> bo muc do, xoa khoi index (khong doan)."""
import json
import os
import sys
import unicodedata
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")
D = "E:/firesmoke_obj/data"


def skel(s):
    return "".join(ch for ch in s if ord(ch) < 128)


def slug(s):
    s = s.replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return "".join(ch if ch.isalnum() else "_" for ch in s)


def main():
    index = json.load(open(f"{D}/dom_index.json", encoding="utf-8"))
    files = [f[:-4] for f in os.listdir(f"{D}/images/dom") if f.endswith(".jpg")]
    by_skel = defaultdict(list)
    for f in files:
        by_skel[skel(f)].append(f)
    used = set(files)
    n_ren = n_drop = n_ok = 0
    for k in list(index):
        if k.isascii() and k in used:
            n_ok += 1
            continue
        cand = by_skel.get(skel(k), [])
        if len(cand) != 1:
            index.pop(k)
            n_drop += 1
            continue
        new = slug(k)
        base, i = new, 1
        while new in used and new != cand[0]:
            new = f"{base}_{i}"
            i += 1
        if cand[0] != new:
            os.replace(f"{D}/images/dom/{cand[0]}.jpg", f"{D}/images/dom/{new}.jpg")
            used.discard(cand[0])
            used.add(new)
        index[new] = index.pop(k)
        n_ren += 1
    # file khong co trong index (ten loi khong ghep duoc) -> chuyen ra ngoai, tranh thanh anh nen khong nhan
    orphan = [f for f in os.listdir(f"{D}/images/dom") if f.endswith(".jpg") and f[:-4] not in index]
    os.makedirs(f"{D}/orphan", exist_ok=True)
    for f in orphan:
        os.replace(f"{D}/images/dom/{f}", f"{D}/orphan/{slug(f[:-4])}.jpg")
    json.dump(index, open(f"{D}/dom_index.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    json.dump({k: v for k, v in index.items() if k.startswith(("vq_", "wc_"))},
              open(f"{D}/altar_sources.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"giu {n_ok}, doi ten {n_ren}, bo {n_drop}, file mo coi chuyen ra orphan/ {len(orphan)}; index {len(index)} anh")


if __name__ == "__main__":
    main()
