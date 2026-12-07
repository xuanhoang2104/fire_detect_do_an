"""BUOC 9 - Tien trinh xu ly (worker): Tier 0 -> Tier 1 (YOLO) -> bo quyet dinh 3 muc.

Thuong do app tu khoi dong (scripts/run_app.py). Chay tay tu dong lenh:

    .\\.venv\\Scripts\\python.exe scripts/run_pipeline.py --video DATA/hard_negatives/red_led_light/red.mp4
    .\\.venv\\Scripts\\python.exe scripts/run_pipeline.py --camera-ip 192.168.1.11      # giam sat camera
    .\\.venv\\Scripts\\python.exe scripts/run_pipeline.py --camera-ip saved             # IP da luu
    them --model <ten thu muc trong runs/detect> --conf 0.3 neu can

Ket qua: runs/detect/app/<YYYYmmdd_HHMMSS>_<nguon>/ + runs/detect/app/firewatch.db.
Ctrl+C: dung gon, van ghi thong ke (ti le khung chay YOLO, do tre) vao SQLite + summary.json.

App goi:  run_pipeline.py --run-id <id>  (lan chay da tao san trong SQLite; nguon that truyen qua
bien moi truong FIRESMOKE_SOURCE de mat khau RTSP khong nam trong dong lenh / CSDL).
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from firesmoke.app import catalog  # noqa: E402
from firesmoke.app.store import Store  # noqa: E402
from firesmoke.app.worker import Job, new_out_dir, run_job  # noqa: E402
from firesmoke.camera import discovery  # noqa: E402
from firesmoke.camera.rtsp_client import redact  # noqa: E402
from firesmoke.config import PROJECT_ROOT, load_config  # noqa: E402
from firesmoke.decision.base import make_decider  # noqa: E402

SOURCE_ENV = "FIRESMOKE_SOURCE"


def output_root(app_cfg: dict) -> Path:
    return PROJECT_ROOT / app_cfg["app"]["output_dir"]


def fixed_model(app_cfg: dict) -> Path | None:
    """app.model_path trong configs/app.yaml (model co dinh) - trong -> None."""
    try:
        return catalog.configured_model(PROJECT_ROOT, app_cfg["app"].get("model_path"))
    except FileNotFoundError as exc:
        raise SystemExit(f"[loi] {exc}") from exc


def model_path(name: str, app_cfg: dict) -> Path:
    """Ten model -> file .pt: model co dinh neu trung ten, khong thi runs/detect/<ten>/weights/best.pt."""
    try:
        return catalog.resolve_model(PROJECT_ROOT, name, fixed_model(app_cfg))
    except FileNotFoundError as exc:
        raise SystemExit(f"[loi] {exc}") from exc


def default_model_name(app_cfg: dict) -> str:
    fixed = fixed_model(app_cfg)
    return catalog.model_label(fixed) if fixed else app_cfg["app"]["recommended_model"]


class _NoGate:
    """He thong nhom (v2) tu chay Tier 0 + YOLO cua no -> FireWatch khong danh thuc YOLOv8n cua minh."""

    def process(self, frame):
        return type("GateResult", (), {"triggered": False})()

    def reset(self) -> None:
        pass


def build_components(app_cfg: dict, model: Path | None, conf: float, backend: str | None = None,
                     imgsz: int | None = None, kind: str | None = None):
    """Tao Tier 0, Tier 1, bo quyet dinh tu config. backend 'v2': chi bo quyet dinh (goi he thong nhom qua HTTP).
    kind (video | live): chon lich quet do vat Tier 3 (decision.v2.tier3_schedule); None = nhip cua goi."""
    backend = backend or app_cfg["decision"]["backend"]
    if backend == "v2":   # conf = thanh truot nguong cua v2 -> nguong YOLO26n cua goi nhom
        v2 = {**app_cfg["decision"]["v2"], "tier1_conf": conf, "kind": kind}
        return _NoGate(), None, make_decider({**app_cfg["decision"], "backend": "v2", "v2": v2})
    from firesmoke.detection.yolo_detector import YoloDetector
    from firesmoke.edge_gate.gate import EdgeGate

    cascade = load_config("cascade")
    wcfg = app_cfg["worker"]
    tiny = None
    cnn_cfg = cascade["tier0_edge_gate"]["tiny_cnn"]
    cnn_path = PROJECT_ROOT / cnn_cfg["weights_path"]
    if wcfg.get("use_tiny_cnn", True) and cnn_path.exists():
        from firesmoke.edge_gate.tiny_cnn import TinyCnnGate

        tiny = TinyCnnGate(cnn_path, tuple(cnn_cfg["input_size"]))
    gate = EdgeGate(cascade, tiny_cnn=tiny, fps=float(wcfg["target_fps"]))
    t1 = cascade["tier1_yolo"]
    detector = YoloDetector(model, conf_threshold=conf, iou_threshold=t1["iou_threshold"],
                            imgsz=imgsz or t1["imgsz"])   # imgsz: ghi de khi danh gia model khac (vd F1 tot nhat o 800)
    return gate, detector, make_decider({**app_cfg["decision"], "backend": backend})


def build_alerter(kind: str, live_dir: Path, run_id: int):
    """TelegramAlerter neu bat trong configs/alert.yaml va .env co token + chat_id; khong thi None."""
    import ipaddress

    from dotenv import load_dotenv

    from firesmoke.alert.telegram import TelegramAlerter, TelegramClient
    from firesmoke.app.worker import write_control

    cfg = load_config("alert").get("telegram", {})
    if not cfg.get("enabled") or (kind != "live" and not cfg.get("notify_video_tests")):
        return None
    load_dotenv(PROJECT_ROOT / ".env")
    token, chat_id = os.environ.get(cfg["token_env"]), os.environ.get(cfg["chat_id_env"])
    if not token or not chat_id:
        print(f"[telegram] tat: chua co {cfg['token_env']} / {cfg['chat_id_env']} trong .env")
        return None

    live_status, live_frame = live_dir / "status.json", live_dir / "latest.jpg"

    def read_json():
        try:
            return json.loads(live_status.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def read_frame():
        try:
            return live_frame.read_bytes()
        except OSError:
            return None

    def allowed_ip(ip: str) -> bool:
        try:
            return discovery.is_valid_ipv4(ip) and ipaddress.IPv4Address(ip) in discovery.get_local_subnet()
        except OSError:
            return False

    client = TelegramClient(token, chat_id, retry_backoff_sec=tuple(cfg.get("retry_backoff_sec", (2, 5, 15))))
    print("[telegram] bat")
    return TelegramAlerter(
        client, camera_name=load_config("camera")["camera"].get("name", "camera"),
        get_status=read_json, get_snapshot=read_frame,
        send_control=lambda cmd: write_control(live_dir, {"run_id": run_id, **cmd}),
        is_allowed_ip=allowed_ip,
        suspicious_cooldown_sec=float(cfg.get("suspicious_cooldown_sec", 120)),
        danger_repeat_sec=float(cfg.get("danger_repeat_sec", 30)))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--run-id", type=int, help="(app dung) lan chay da tao trong SQLite")
    src.add_argument("--video", help="duong dan file video, hoac link rtsp://")
    src.add_argument("--camera-ip", help="IP camera EZVIZ (mat khau lay tu camera.local.yaml), 'saved' = IP da luu")
    parser.add_argument("--model", help="ten thu muc model trong runs/detect (mac dinh: app.model_path, "
                                        "neu trong thi model de xuat)")
    parser.add_argument("--conf", type=float, help="nguong tin cay YOLO")
    parser.add_argument("--decider", choices=["simple", "tier2", "assoc", "v2"],
                        help="bo quyet dinh (mac dinh: decision.backend trong configs/app.yaml)")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    app_cfg = load_config("app")
    wcfg = app_cfg["worker"]
    store = Store(output_root(app_cfg) / "firewatch.db")

    if args.run_id is not None:
        run = store.get_run(args.run_id)
        if run is None:
            raise SystemExit(f"[loi] Khong co lan chay {args.run_id}")
        source = os.environ.get(SOURCE_ENV) or run["source"]
        kind, out_dir, model_name, conf = run["kind"], Path(run["out_dir"]), run["model"], run["conf"]
        backend = run["decider"]  # dung DUNG bo quyet dinh da ghi khi tao lan chay
        run_id = run["id"]
    else:
        backend = args.decider or app_cfg["decision"]["backend"]
        model_name = "nhom_v2 (T_26n)" if backend == "v2" else (args.model or default_model_name(app_cfg))
        default_conf = app_cfg["decision"]["v2"].get("default_conf", 0.03) if backend == "v2" else wcfg["conf_threshold"]
        conf = args.conf if args.conf is not None else float(default_conf)
        if args.video:
            kind, source = "video", args.video
            name = Path(source).stem if not source.startswith("rtsp://") else "rtsp"
        else:
            kind = "live"
            source = discovery.saved_rtsp_url()
            if source is None:
                raise SystemExit("[loi] Chua co URL RTSP trong configs/camera.local.yaml")
            if args.camera_ip != "saved":
                if not discovery.is_valid_ipv4(args.camera_ip):
                    raise SystemExit(f"[loi] IP khong hop le: {args.camera_ip}")
                source = discovery.url_with_ip(source, args.camera_ip)
            name = f"camera_{discovery.ip_of(source)}"
        out_dir = new_out_dir(output_root(app_cfg), name)
        run_id = store.create_run(kind=kind, source=redact(source), model=model_name,
                                  decider=backend, conf=conf, out_dir=str(out_dir))

    store.update_run(run_id, pid=os.getpid())
    print(f"[run {run_id}] {kind}: {redact(source)} | model {model_name} | conf {conf} | quyet dinh {backend}")
    print(f"[run {run_id}] ket qua -> {out_dir}")
    try:
        weights = None if backend == "v2" else model_path(model_name, app_cfg)   # v2 dung mo hinh cua nhom
        gate, detector, decider = build_components(app_cfg, weights, conf, backend, kind=kind)
    except BaseException as exc:
        store.finish_run(run_id, status="error", summary={"error": f"Khoi tao loi: {exc}"})
        raise
    job = Job(run_id=run_id, kind=kind, source=source, out_dir=out_dir,
              live_dir=output_root(app_cfg) / "_live",
              # v2: dung nhip luc nhom kiem dinh (15) - Tier 0 / Tier 2 cua goi tinh theo fps nay
              target_fps=float(app_cfg["decision"]["v2"]["fps"] if backend == "v2" else wcfg["target_fps"]),
              width=int(wcfg["width"]), lost_retry_sec=float(wcfg["lost_retry_sec"]),
              preview_interval_sec=1.0 / float(wcfg.get("preview_fps", 5)),
              realtime=bool(wcfg.get("video_realtime", True)))
    alerter = build_alerter(kind, job.live_dir, run_id)
    if alerter is not None:
        alerter.note(f"▶️ Bắt đầu {'giám sát' if kind == 'live' else 'kiểm thử'} — lần chạy #{run_id}, "
                     f"model {model_name}.")
    state = run_job(job, store, gate=gate, detector=detector, decider=decider, alerter=alerter)

    run = store.get_run(run_id)
    s = run["summary"]
    print(f"[run {run_id}] {state}: {run['frames']} khung, YOLO chay {s.get('yolo_ratio')} so khung, "
          f"{s.get('fps')} fps, tre TB {s.get('mean_latency_ms')} ms, muc cao nhat {s.get('max_level')}, "
          f"canh bao dau tien t={s.get('first_alert_t')} s")
    if s.get("error"):
        print(f"[run {run_id}] loi: {s['error']}")


if __name__ == "__main__":
    main()
