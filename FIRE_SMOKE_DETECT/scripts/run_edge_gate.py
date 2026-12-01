"""BUOC 3 - Chay Tier 0 tren video / webcam / camera that va xem truc quan.

    python scripts/run_edge_gate.py --show                         # camera trong configs/camera.local.yaml
    python scripts/run_edge_gate.py --video 0 --show               # webcam laptop
    python scripts/run_edge_gate.py --video posVideo2.871.avi --show
    python scripts/run_edge_gate.py --seconds 60                   # chay 60 giay roi in tong ket

Nguon video doc qua RtspClient (src/firesmoke/camera/rtsp_client.py): cung 1 duong code cho
webcam / file / RTSP, co san tu ket noi lai, ep TCP, timeout va bo khung theo fps.

MUC DICH: Tier 0 chi la vai con so, rat kho biet dung sai neu chi nhin so.
Script nay hien thi truc quan de ban kiem tra bang mat.

HIEN THI (chia man hinh lam 4 o):
    Goc anh + chu bao gate co kich hoat khong  |  Mat na chuyen dong
    Mat na mau lua                             |  Mat na mau khoi
Kem cac con so hien tai: ti le chuyen dong, ti le mau, tan so nhap nhay, so nhanh kich hoat.

⚠️ --fps phai khop toc do xu ly that (mac dinh lay target_fps trong configs/camera.yaml).
Chay o toc do goc 25-30fps se cho tan so nhap nhay khac han - khong phan anh dung thuc te.

KET QUA MONG DOI (kiem tra bang cach chay lan luot cac video sau):
    Video tuong trong, khong chuyen dong  ->  gate gan nhu khong kich hoat
    Video lua that                        ->  gate kich hoat gan nhu lien tuc
    Video nhang ban tho                   ->  gate VAN kich hoat  <- DUNG THIET KE, dung sua

⚠️ Neu ban dinh chinh nguong de nhang khong kich hoat nua -> DUNG LAI.
Lam vay se lam giam recall voi lua that. Nhiem vu loai nhang thuoc ve Tier 2.

⚠️ CAMERA BAN DEM (hong ngoai, anh xam): nhanh mau khoi se kich hoat tren phan lon khung hinh,
nhanh mau lua khong bao gio kich hoat. Script danh dau "HONG NGOAI" de ban phan biet khi
doc ket qua - day la han che da biet, chua xu ly (xem docs/12_camera_setup_report.md).
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from firesmoke.camera.rtsp_client import RtspClient, RtspConfig, looks_infrared, redact  # noqa: E402
from firesmoke.config import PROJECT_ROOT, load_config  # noqa: E402
from firesmoke.edge_gate.color_mask import fire_mask_ycbcr, smoke_mask_hsv  # noqa: E402
from firesmoke.edge_gate.frame_diff import to_gray  # noqa: E402
from firesmoke.edge_gate.gate import EdgeGate  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--video", default=None,
                        help="0 (webcam), duong dan file, hoac rtsp://. Bo trong = dung source "
                             "trong configs/camera.yaml (+ camera.local.yaml)")
    parser.add_argument("--show", action="store_true", help="Hien thi truc quan 4 o")
    parser.add_argument("--fps", type=float, default=None,
                        help="FPS xu ly (mac dinh: target_fps trong configs/camera.yaml)")
    parser.add_argument("--seconds", type=float, default=None,
                        help="Tu dung sau so giay nay (huu ich voi webcam/camera chay vo han)")
    parser.add_argument("--quiet", action="store_true", help="Khong in so lieu tung khung hinh")
    parser.add_argument("--save-dir", default="logs/edge_gate",
                        help="Thu muc luu anh khi nhan phim 's' luc dang --show")
    return parser.parse_args()


def _to_bgr(mask_gray: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(mask_gray, cv2.COLOR_GRAY2BGR)


def main() -> None:
    args = parse_args()

    cam_cfg = load_config("camera")
    camera_cfg = dict(cam_cfg["camera"])
    if args.video is not None:
        camera_cfg["source"] = args.video
    if args.fps is not None:
        camera_cfg["target_fps"] = args.fps

    source_cfg = RtspConfig.from_config(camera_cfg, cam_cfg.get("health_check"))
    fps = source_cfg.target_fps

    cascade_cfg = load_config("cascade")
    tier0_cfg = cascade_cfg["tier0_edge_gate"]
    # EdgeGate phai biet dung fps thuc te - nhanh nhap nhay quy doi so lan doi dau ra Hz theo fps
    gate = EdgeGate(cascade_cfg, fps=fps)

    if source_cfg.is_rtsp:
        video_tag = "camera"
    elif source_cfg.is_live:
        video_tag = "webcam"
    else:
        video_tag = Path(str(source_cfg.source)).stem
    save_dir = PROJECT_ROOT / args.save_dir

    print(f"Nguon: {redact(source_cfg.source)}  |  {fps:g} fps  |  resize {source_cfg.frame_size}")

    prev_gray: np.ndarray | None = None
    frame_idx = 0
    triggered_count = 0
    infrared_count = 0
    start = time.monotonic()

    with RtspClient(source_cfg) as client:
        try:
            for frame, _timestamp in client.stream():
                frame_idx += 1
                result = gate.process(frame)
                triggered_count += result.triggered
                infrared = looks_infrared(frame)
                infrared_count += infrared

                if not args.quiet:
                    print(
                        f"frame {frame_idx:5d}  triggered={str(result.triggered):5}  "
                        f"motion={result.motion_ratio:.4f}  fire={result.fire_color_ratio:.4f}  "
                        f"smoke={result.smoke_color_ratio:.4f}  flicker={result.flicker_hz:5.2f}Hz  "
                        f"branches={result.branches_triggered}{'  [HONG NGOAI]' if infrared else ''}"
                    )

                if args.show:
                    gray = to_gray(frame)
                    if prev_gray is None:
                        motion_mask = np.zeros_like(gray)
                    else:
                        diff = cv2.absdiff(prev_gray, gray)
                        _, motion_mask = cv2.threshold(
                            diff, tier0_cfg["frame_diff"]["threshold"], 255, cv2.THRESH_BINARY
                        )
                    prev_gray = gray

                    fire_mask = fire_mask_ycbcr(frame, **tier0_cfg["color_mask"]["fire"])
                    smoke_mask = smoke_mask_hsv(frame, **tier0_cfg["color_mask"]["smoke"])

                    labeled = frame.copy()
                    status = "TRIGGERED" if result.triggered else "safe"
                    color = (0, 0, 255) if result.triggered else (0, 200, 0)
                    cv2.putText(labeled, status, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)
                    cv2.putText(labeled, f"branches={result.branches_triggered}", (10, 60),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
                    if infrared:
                        cv2.putText(labeled, "HONG NGOAI", (10, 90),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)

                    top = cv2.hconcat([labeled, _to_bgr(motion_mask)])
                    bottom = cv2.hconcat([_to_bgr(fire_mask), _to_bgr(smoke_mask)])
                    grid = cv2.vconcat([top, bottom])
                    cv2.imshow("Tier 0 - goc+trigger | chuyen dong || mau lua | mau khoi", grid)

                    key = cv2.waitKey(1) & 0xFF
                    if key == ord("q"):
                        break
                    if key == ord("s"):
                        save_dir.mkdir(parents=True, exist_ok=True)
                        out_path = save_dir / f"{video_tag}_frame{frame_idx:04d}.png"
                        cv2.imwrite(str(out_path), grid)
                        print(f"[da luu] {out_path}")

                if args.seconds is not None and time.monotonic() - start >= args.seconds:
                    break
        except KeyboardInterrupt:
            print("\n[Ctrl+C] Dung.")
        reconnects = client.reconnect_count

    if args.show:
        cv2.destroyAllWindows()

    total = frame_idx
    elapsed = time.monotonic() - start
    pct = (triggered_count / total * 100) if total else 0.0
    print(f"\nTong: {total} khung hinh, kich hoat {triggered_count} ({pct:.1f}%)")
    if source_cfg.is_live and elapsed > 0:
        print(f"Thoi gian: {elapsed:.1f} giay, fps xu ly thuc te {total / elapsed:.2f}")
    if total:
        print(f"Khung hinh hong ngoai: {infrared_count}/{total} ({infrared_count / total * 100:.1f}%)")
    if source_cfg.is_rtsp:
        print(f"So lan ket noi lai camera: {reconnects}")


if __name__ == "__main__":
    main()
