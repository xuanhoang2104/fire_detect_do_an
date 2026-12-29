"""Tao goi CHU THICH KHOANG THOI GIAN (lua thay / lua khuat / chi khoi) cho video danh gia — docs/23 muc 5.

    python scripts/data/make_annotation_pack.py --spec E:/firesmoke_tmp/annot/p1_spec.json --out E:/firesmoke_tmp/annot/p1

Moi video trong spec ({"videos": [{"name", "video", "crop"}]}) -> trong <out>:
  videos/<ten>.mp4     : dung o camera can gan (da cat), DONG HO (giay) in tren khung, H.264 xem duoc moi noi
  sheets/<ten>_pNN.jpg : to anh 1 khung / --sheet-step giay, co ghi giay — de tim nhanh moc
  annot_A.csv, annot_B.csv : mau cho 2 nguoi gan DOC LAP (cung dinh dang), HUONG_DAN.md : quy trinh
Tinh do dong thuan + gop nhan: scripts/data/interval_agreement.py
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.tier2.track_eval import crop_frame  # noqa: E402

GUIDE = """# Huong dan chu thich khoang thoi gian (2 nguoi, doc lap)

Muc dich: xac dinh, theo tung GIAY, trong o camera da cat co gi — de do Tier 1/Tier 2 tren video (paper, docs/23).

## Nhan (moi giay dung 1 nhan; neu trong 1 giay doi trang thai thi lay trang thai chiem nhieu thoi gian hon)
| Ma | Nghia | Vi du |
|---|---|---|
| L | Thay ngon lua (it nhat 1 phan ngon lua phat sang nhin thay truc tiep) | lua nho tren bep, lua lo sau do vat |
| K | Lua dang chay nhung KHONG thay ngon lua trong khung (bi che hoan toan); chi biet nho thay truoc/sau hoac thay anh lua phan chieu | lua sau may pha ca phe |
| S | Khong thay lua, thay KHOI ro rang | phong day khoi sau khi lua tat/bi che |
| N | Khong lua, khong khoi | truoc khi bat lua |

## Cach lam
1. Mo `videos/<ten>.mp4` (dong ho o goc tren ben trai). Co the tua tung khung (VLC: phim E).
2. Ghi vao file CSV CUA MINH (`annot_A.csv` hoac `annot_B.csv`) cac DOAN lien tiep: `video,bat_dau_s,ket_thuc_s,nhan,ghi_chu`.
   Moi video phai phu het tu 0 den het video, khong chong doan. Giay lam tron xuong (vd 12.6 s -> 12).
3. KHONG xem file cua nguoi kia, KHONG xem ket qua model truoc khi gan xong.
4. Truong hop kho (anh qua sang, khong chac co lua): van chon 1 nhan, ghi `kho` vao ghi_chu.
5. Xong: chay `python scripts/data/interval_agreement.py --a annot_A.csv --b annot_B.csv --out ...` -> kappa, lech moc,
   danh sach giay bat dong. Nguoi thu 3 phan xu cac giay bat dong vao `annot_C.csv` (chi can ghi cac doan da phan xu).

Thoi gian du kien: ~3-6 phut/video ngan, ~15 phut/video thi nghiem FSRI (15 phut phim).
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sheet-step", type=float, default=2.0)
    ap.add_argument("--max-side", type=int, default=640)
    args = ap.parse_args()
    from imageio_ffmpeg import get_ffmpeg_exe
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    out = Path(args.out)
    (out / "videos").mkdir(parents=True, exist_ok=True)
    (out / "sheets").mkdir(parents=True, exist_ok=True)
    for v in spec["videos"]:
        dst = out / "videos" / f"{v['name']}.mp4"
        cap = cv2.VideoCapture(v["video"])
        fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
        ok, f = cap.read()
        if not ok:
            print(f"[bo qua] {v['name']}")
            continue
        f = crop_frame(f, v.get("crop"))
        s = min(1.0, args.max_side / max(f.shape[:2])) if max(f.shape[:2]) > args.max_side else max(1.0, 480 / max(f.shape[:2]))
        W, H = int(f.shape[1] * s) // 2 * 2, int(f.shape[0] * s) // 2 * 2
        ff = subprocess.Popen([get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
                               "-s", f"{W}x{H}", "-r", f"{fps}", "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                               "-crf", "24", "-preset", "veryfast", str(dst)], stdin=subprocess.PIPE)
        thumbs, i, next_t = [], 0, 0.0
        while ok:
            t = i / fps
            img = cv2.resize(crop_frame(f, v.get("crop")), (W, H))
            cv2.rectangle(img, (0, 0), (118, 22), (0, 0, 0), -1)
            cv2.putText(img, f"{t:7.2f} s", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
            ff.stdin.write(np.ascontiguousarray(img).tobytes())
            if t >= next_t:
                thumbs.append(cv2.resize(img, (240, int(240 * H / W))))
                next_t += args.sheet_step
            ok, f = cap.read()
            i += 1
        ff.stdin.close()
        ff.wait()
        per = 48
        for p in range(0, len(thumbs), per):
            chunk = thumbs[p:p + per]
            while len(chunk) % 8:
                chunk.append(np.zeros_like(chunk[0]))
            sheet = np.vstack([np.hstack(chunk[r:r + 8]) for r in range(0, len(chunk), 8)])
            cv2.imwrite(str(out / "sheets" / f"{v['name']}_p{p // per:02d}.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 80])
        print(f"[ok] {v['name']}: {i / fps:.0f} s, {len(thumbs)} anh xem nhanh", flush=True)
    header = "video,bat_dau_s,ket_thuc_s,nhan,ghi_chu\n"
    for who in ("A", "B"):
        p = out / f"annot_{who}.csv"
        if not p.exists():
            p.write_text(header, encoding="utf-8")
    (out / "HUONG_DAN.md").write_text(GUIDE, encoding="utf-8")
    (out / "danh_sach_video.txt").write_text("".join(f"{v['name']}\n" for v in spec["videos"]), encoding="utf-8")
    print(f"[ok] goi chu thich: {out}")


if __name__ == "__main__":
    main()
