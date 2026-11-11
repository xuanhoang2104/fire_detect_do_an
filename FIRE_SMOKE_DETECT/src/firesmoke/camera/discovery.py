"""Tim camera EZVIZ tren mang LAN hien tai + ghep/kiem tra URL RTSP theo IP.

Dung chung boi scripts/find_camera.py va app (nut "Tu do camera", tu do lai khi mat camera).

CACH NHAN DIEN (docs/12_camera_setup_report.md muc 2):
    - Cong 8000 + 9010 cung mo  -> giao thuc rieng Hikvision/EZVIZ
    - Cong 554 mo               -> RTSP da bat
Khong dua vao MAC (may co the ngau nhien hoa MAC). Vi nhieu thiet bi co the mo 554
(dau ghi, camera nha hang xom dung chung wifi...), chi coi la "da xac minh" khi MO DUOC
RTSP bang mat khau da luu trong configs/camera.local.yaml.

⚠️ Mat khau chi nam trong camera.local.yaml - module nay khong in/ghi URL day du ra log.
"""

from __future__ import annotations

import ipaddress
import re
import socket
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from firesmoke.config import PROJECT_ROOT, load_config

CAMERA_PORTS = (554, 8000, 9010)
SCAN_TIMEOUT_SEC = 0.35
CAMERA_LOCAL_YAML = PROJECT_ROOT / "configs" / "camera.local.yaml"

_HOST_RE = re.compile(r"(rtsp://(?:[^@/\s]+@)?)(\d{1,3}(?:\.\d{1,3}){3})")


def is_valid_ipv4(ip: str) -> bool:
    try:
        ipaddress.IPv4Address(ip)
        return True
    except (ipaddress.AddressValueError, ValueError):
        return False


def ip_of(url: str) -> str | None:
    m = _HOST_RE.search(url or "")
    return m.group(2) if m else None


def url_with_ip(url: str, ip: str) -> str:
    """Doi phan IP trong URL RTSP, giu nguyen user:pass, cong va duong dan."""
    return _HOST_RE.sub(lambda m: m.group(1) + ip, url, count=1)


def saved_rtsp_url() -> str | None:
    """URL RTSP da luu (camera.local.yaml de len camera.yaml), None neu chua cau hinh camera that."""
    source = load_config("camera")["camera"].get("source")
    return source if isinstance(source, str) and source.startswith("rtsp://") else None


def get_local_subnet() -> ipaddress.IPv4Network:
    """Dai /24 cua card mang dang ra ngoai.

    "Ket noi" UDP toi 8.8.8.8 khong gui goi tin nao, chi buoc he dieu hanh chon card mang/IP.
    """
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
    finally:
        s.close()
    return ipaddress.ip_network(f"{local_ip}/24", strict=False)


def check_ports(ip: str) -> set[int]:
    open_ports: set[int] = set()
    for port in CAMERA_PORTS:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(SCAN_TIMEOUT_SEC)
            if s.connect_ex((ip, port)) == 0:
                open_ports.add(port)
    return open_ports


def scan_subnet(network: ipaddress.IPv4Network) -> dict[str, set[int]]:
    hosts = [str(h) for h in network.hosts()]
    results: dict[str, set[int]] = {}
    with ThreadPoolExecutor(max_workers=100) as pool:
        for ip, ports in zip(hosts, pool.map(check_ports, hosts)):
            if ports:
                results[ip] = ports
    return results


def looks_like_camera(ports: set[int]) -> bool:
    return {8000, 9010} <= ports or 554 in ports


def probe_rtsp(url: str, timeout_sec: float = 6.0) -> bool:
    """Mo thu luong RTSP va doc 1 khung - True neu duoc (dung mat khau, RTSP dang bat)."""
    import os

    import cv2

    os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp"
    ms = int(timeout_sec * 1000)
    cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG,
                           [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, ms, cv2.CAP_PROP_READ_TIMEOUT_MSEC, ms])
    try:
        if not cap.isOpened():
            return False
        ok, frame = cap.read()
        return bool(ok and frame is not None)
    finally:
        cap.release()


def discover(url: str | None = None,
             verify: Callable[[str], bool] = probe_rtsp) -> list[dict]:
    """Quet dai /24 hien tai, tra ve cac thiet bi giong camera (da xac minh dung len dau).

    url: URL RTSP mau (mac dinh: URL da luu) - moi ung vien duoc thu bang URL nay voi IP cua no.
    Moi phan tu: {"ip", "ports" (list), "verified" (bool)}.
    """
    url = url or saved_rtsp_url()
    found = scan_subnet(get_local_subnet())
    candidates = []
    for ip, ports in sorted(found.items(), key=lambda kv: ipaddress.IPv4Address(kv[0])):
        if not looks_like_camera(ports):
            continue
        verified = bool(url) and verify(url_with_ip(url, ip))
        candidates.append({"ip": ip, "ports": sorted(ports), "verified": verified})
    # da xac minh truoc; trong cung nhom, dau hieu 8000+9010 truoc
    candidates.sort(key=lambda c: (not c["verified"], not {8000, 9010} <= set(c["ports"])))
    return candidates


def save_camera_ip(new_ip: str, path: Path = CAMERA_LOCAL_YAML) -> Path | None:
    """Doi IP trong URL RTSP cua camera.local.yaml, GIU NGUYEN user:pass va duong dan.

    Tra ve None neu khong co file hoac file chua co URL RTSP nao.
    """
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    new_text, n = re.subn(r"(rtsp://[^@/\s]+@)\d{1,3}(?:\.\d{1,3}){3}(?=[:/\"'\s]|$)",
                          rf"\g<1>{new_ip}", text)
    if n == 0:
        return None
    path.write_text(new_text, encoding="utf-8")
    return path
