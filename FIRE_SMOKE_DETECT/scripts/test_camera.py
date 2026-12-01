"""BUOC 9 - Kiem tra nguon video: webcam / file / camera RTSP that.

    python scripts/test_camera.py                    # dung source trong configs/camera.yaml
    python scripts/test_camera.py --webcam            # ep dung webcam laptop (source=0)
    python scripts/test_camera.py --webcam 1          # webcam thu 2 neu may co nhieu camera
    python scripts/test_camera.py --video <duong dan> # ep dung 1 file video co san
    python scripts/test_camera.py --rtsp              # ep dung rtsp_url trong config (camera that)

⭐ THU TU KHUYEN NGHI: chay --webcam TRUOC. Webcam khong can mang, khong can mat khau,
khong can biet IP camera - cam laptop la thay hinh ngay. Viet xong logic doc frame +
hien thi + do fps voi webcam, roi MOI chuyen sang --rtsp voi camera EZVIZ that.
Neu --rtsp loi, ban se biet chac loi nam o RTSP (mang/mat khau/duong dan) chu khong
phai o code doc frame - vi code doc frame da chay OK voi webcam roi.

⚠️ CHAY SCRIPT NAY TRUOC KHI GHEP CAMERA VAO PIPELINE (du la webcam hay camera that).
Neu ghep thang vao pipeline roi moi phat hien khong hien duoc hinh, ban se khong biet
loi nam o nguon video hay o code pipeline.

TRINH TU KIEM TRA KHI DUNG --rtsp (lam theo dung thu tu, dung nhay coc):
    1. Ping duoc camera khong?           ping 192.168.1.xxx
    2. VLC mo duoc luong RTSP khong?     Media > Open Network Stream > dan duong dan
       ⚠️ VLC khong mo duoc thi code cung khong mo duoc. Loi o duong dan/mang/mat khau,
       khong phai o code. Dung mat thoi gian sua code.
    3. Chay script nay - hien duoc hinh chua?

SCRIPT NEN LAM:
    - Doc configs/camera.yaml (+ camera.local.yaml chua mat khau that)
    - Neu co --webcam/--video/--rtsp thi ghi de gia tri `source` doc tu config
    - Mo nguon, hien video len man hinh
    - Hien so lieu goc len khung hinh: do phan giai, fps thuc te
    - Do do tre: so sanh thoi gian giua cac khung hinh
    - Bam 'q' de thoat, 's' de luu 1 anh (tien lay anh mau cho bao cao)

⚠️ LUU Y VE MAT KHAU: dat mat khau that trong configs/camera.local.yaml
(da nam trong .gitignore), khong sua truc tiep camera.yaml. Lo mat khau camera
len git la lo quyen xem camera trong nha ban.

CAC LOI THUONG GAP:
    --webcam khong hien hinh    -> may co nhieu camera, thu --webcam 1, --webcam 2...
                                   hoac ung dung khac (Zoom, Teams) dang chiem webcam
    --rtsp khong ket noi duoc   -> sai IP/mat khau; hoac chua bat RTSP trong app EZVIZ
    --rtsp ket noi duoc nhung den -> sai duong dan luong; thu /H.264, /Streaming/Channels/101,
                                   /live/ch0 (moi hang mot kieu, tra tai lieu EZVIZ)
    Hinh vo/nhoe (chi RTSP)     -> dang dung UDP, chuyen sang TCP
    Do tre tang dan (chi RTSP)  -> chua dat CAP_PROP_BUFFERSIZE = 1
    RTSP chay mot luc thi dung  -> chua co co che tu ket noi lai

Ghi lai fps thuc te do duoc vao bao cao va doi chieu voi target_fps trong config.
⚠️ Con so nay quan trong: no quyet dinh tan so toi da ma Buoc 7 co the do duoc
(gioi han Nyquist = fps / 2).
"""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from firesmoke.camera.rtsp_client import RtspClient, RtspConfig, looks_infrared, redact  # noqa: E402
from firesmoke.config import PROJECT_ROOT, load_config  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--webcam", nargs="?", const=0, type=int, default=None,
                        help="Dung webcam. So tuy chon la chi so thiet bi (mac dinh 0)")
    parser.add_argument("--video", default=None, help="Duong dan file video co san")
    parser.add_argument("--rtsp", action="store_true",
                        help="Dung duong dan rtsp:// trong configs/camera.local.yaml (camera that)")
    parser.add_argument("--seconds", type=float, default=None,
                        help="Tu dung sau so giay nay (mac dinh: chay den khi bam q)")
    parser.add_argument("--headless", action="store_true",
                        help="Khong mo cua so hinh, chi in so lieu (dung khi chay tu xa/qua SSH)")
    parser.add_argument("--raw", action="store_true",
                        help="Khong resize - xem dung do phan giai goc cua camera")
    parser.add_argument("--save-dir", default="logs/camera",
                        help="Thu muc luu anh khi bam phim 's'")
    parser.add_argument("--record", action="store_true",
                        help="Vua xem vua ghi video ra file .mp4 trong --save-dir (dung --seconds "
                             "de tu dung sau N giay, hoac bam 'q' de dung som)")
    parser.add_argument("--fps", type=float, default=None,
                        help="So khung/giay muon xu ly/ghi (mac dinh: target_fps trong configs/camera.yaml). "
                             "Quay du lieu cho Tier 2 nen dat bang fps goc cua camera (vd 25) - "
                             "do nhap nhay toi fps/2 Hz")
    args = parser.parse_args()

    cam_cfg = load_config("camera")
    camera_cfg = dict(cam_cfg["camera"])
    if args.fps is not None:
        camera_cfg["target_fps"] = args.fps
    if args.webcam is not None:
        camera_cfg["source"] = args.webcam
    elif args.video:
        camera_cfg["source"] = args.video
    elif args.rtsp and not str(camera_cfg["source"]).startswith("rtsp://"):
        raise SystemExit(
            "--rtsp nhung source trong config khong phai rtsp://. Tao configs/camera.local.yaml:\n"
            "  camera:\n    source: \"rtsp://admin:<MAT_KHAU_ADMIN>@<IP>:554/H.264\""
        )
    if args.raw:
        camera_cfg["frame_size"] = None

    config = RtspConfig.from_config(camera_cfg, cam_cfg.get("health_check"))
    # Khi TEST: sai mat khau/IP thi bao loi sau 2 lan thu, khong treo vo han nhu luc chay 24/7
    config.max_reconnect_attempts = 2
    config.reconnect_interval_sec = min(config.reconnect_interval_sec, 2.0)

    print("=" * 60)
    print(f"Nguon   : {redact(config.source)}")
    print(f"Loai    : {'RTSP (camera that)' if config.is_rtsp else 'webcam' if config.is_live else 'file video'}")
    print(f"Muc tieu: {config.target_fps:g} fps, resize {config.frame_size or 'khong'}")
    print("=" * 60)

    save_dir = PROJECT_ROOT / args.save_dir
    intervals: list[float] = []
    frames = 0
    infrared_frames = 0
    first_at = last_ts = None
    open_started = time.monotonic()
    writer: cv2.VideoWriter | None = None
    record_path: Path | None = None

    with RtspClient(config) as client:
        try:
            for frame, ts in client.stream():
                now = time.monotonic()
                if first_at is None:
                    first_at = now
                    print(f"Mo ket noi mat   : {now - open_started:.2f} giay")
                    print(f"Do phan giai goc : {client.source_resolution}  |  fps goc: {client.source_fps}")
                    print(f"Khung hinh xu ly : {frame.shape[1]}x{frame.shape[0]}")
                    if args.record:
                        save_dir.mkdir(parents=True, exist_ok=True)
                        record_path = save_dir / f"record_{time.strftime('%Y%m%d_%H%M%S')}.mp4"
                        h, w = frame.shape[:2]
                        # Ghi theo target_fps trong config (fps ma he thong THUC SU xu ly,
                        # khong phai fps goc cua camera) - de video phat lai dung toc do.
                        writer = cv2.VideoWriter(
                            str(record_path), cv2.VideoWriter_fourcc(*"mp4v"),
                            config.target_fps, (w, h),
                        )
                        print(f"[GHI VIDEO] -> {record_path}")
                if writer is not None:
                    writer.write(frame)  # ghi frame goc, khong chen chu overlay
                if last_ts is not None:
                    intervals.append(ts - last_ts)
                last_ts = ts
                frames += 1
                ir = looks_infrared(frame)
                infrared_frames += ir

                elapsed = now - first_at
                fps = (frames - 1) / elapsed if elapsed > 0 else 0.0

                if not args.headless:
                    view = frame.copy()
                    lines = [f"{frame.shape[1]}x{frame.shape[0]}  {fps:.1f} fps",
                             "HONG NGOAI (anh xam)" if ir else "Anh mau"]
                    for i, text in enumerate(lines):
                        cv2.putText(view, text, (10, 30 + 30 * i), cv2.FONT_HERSHEY_SIMPLEX,
                                    0.8, (0, 255, 255), 2)
                    cv2.imshow("test_camera - q: thoat, s: luu anh", view)
                    key = cv2.waitKey(1) & 0xFF
                    if key == ord("q"):
                        break
                    if key == ord("s"):
                        save_dir.mkdir(parents=True, exist_ok=True)
                        out = save_dir / f"camera_{time.strftime('%Y%m%d_%H%M%S')}.jpg"
                        cv2.imwrite(str(out), frame)
                        print(f"[da luu] {out}")

                if args.seconds is not None and elapsed >= args.seconds:
                    break
        except ConnectionError as exc:
            raise SystemExit(f"\n[LOI KET NOI] {exc}") from None
        except KeyboardInterrupt:
            pass

        reconnects = client.reconnect_count

    if writer is not None:
        writer.release()
    if not args.headless:
        cv2.destroyAllWindows()

    print("\n" + "=" * 60)
    print("KET QUA")
    print("=" * 60)
    if frames == 0:
        print("Khong nhan duoc khung hinh nao.")
        return
    total = time.monotonic() - first_at
    print(f"So khung hinh        : {frames}  trong {total:.1f} giay")
    print(f"FPS thuc te          : {(frames - 1) / total:.2f}  (muc tieu {config.target_fps:g})"
          if total > 0 else "FPS thuc te          : -")
    if intervals:
        print(f"Khoang cach khung    : trung binh {statistics.mean(intervals) * 1000:.0f} ms, "
              f"lon nhat {max(intervals) * 1000:.0f} ms")
    print(f"Khung hinh hong ngoai: {infrared_frames}/{frames}")
    print(f"So lan ket noi lai   : {reconnects}")
    if record_path is not None:
        print(f"Video da ghi         : {record_path}  ({frames} khung, {config.target_fps:g} fps)")
    if config.target_fps > 0:
        print(f"\n[LUU Y] Gioi han Nyquist: o {config.target_fps:g} fps, Buoc 7 chi do duoc tan so "
              f"nhap nhay toi {config.target_fps / 2:g} Hz.")


if __name__ == "__main__":
    main()
