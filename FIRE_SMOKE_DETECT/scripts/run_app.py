"""BUOC 9 - Mo app bao chay (web): kiem thu video, giam sat truc tiep, lich su.

    .\\.venv\\Scripts\\python.exe scripts/run_app.py          # http://localhost:8000 (chi may nay)
    .\\.venv\\Scripts\\python.exe scripts/run_app.py --lan    # cho dien thoai cung wifi xem

Tat app (Ctrl+C) KHONG dung lan chay dang chay - worker la tien trinh rieng. Dung bang nut "Dung"
trong app. Mo lai app se thay lan chay do tiep tuc.
"""

from __future__ import annotations

import argparse
import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import uvicorn  # noqa: E402

from firesmoke.config import load_config  # noqa: E402
from firesmoke.server.api import create_app  # noqa: E402


def lan_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "?"
    finally:
        s.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--lan", action="store_true", help="nghe tren 0.0.0.0 (ca mang wifi nha)")
    parser.add_argument("--port", type=int, help="cong (mac dinh trong configs/app.yaml)")
    args = parser.parse_args()

    cfg = load_config("app")
    host = "0.0.0.0" if args.lan else cfg["app"]["host"]
    port = args.port or int(cfg["app"]["port"])
    print(f"FireWatch: http://localhost:{port}")
    if args.lan:
        print(f"  tu dien thoai cung wifi: http://{lan_ip()}:{port}  (chi trong mang nha, khong mo ra internet)")
    # luong MJPEG giu ket noi mo -> khong cho qua 2 s khi tat app
    uvicorn.run(create_app(app_cfg=cfg), host=host, port=port, log_level="warning",
                timeout_graceful_shutdown=2)


if __name__ == "__main__":
    main()
