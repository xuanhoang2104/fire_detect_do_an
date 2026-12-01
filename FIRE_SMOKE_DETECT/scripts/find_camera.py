"""Do tim IP camera EZVIZ tren mang hien tai - dung khi doi wifi/mang khac IP cu.

    python scripts/find_camera.py                  # chi do tim, in ket qua
    python scripts/find_camera.py --update          # do tim + tu cap nhat configs/camera.local.yaml

VI SAO CAN FILE NAY: IP do router DHCP cap, doi mang (doi wifi, doi noi o) la doi ca dai IP -
gan IP tinh tren router CU khong giup gi tren mang MOI. Script nay quet lai TU DAU moi lan,
khong phu thuoc mang nao ca.

CACH NHAN DIEN: dua vao 2 dac diem da xac nhan that tren camera EZVIZ CS-H1c
(xem docs/12_camera_setup_report.md muc 2, Buoc 5):
    - Cong 8000 + 9010 cung mo dong thoi  -> dau hieu giao thuc rieng Hikvision/EZVIZ
    - Cong 554 mo                          -> RTSP da duoc bat (neu da tung bat 1 lan)
Khong dua vao dia chi MAC vi mot so may/adapter ngau nhien hoa MAC (privacy MAC).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from firesmoke.camera.discovery import (  # noqa: E402
    CAMERA_PORTS,
    get_local_subnet,
    looks_like_camera,
    save_camera_ip,
    scan_subnet,
)
from firesmoke.config import PROJECT_ROOT  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--update", action="store_true",
                        help="Tu ghi IP tim duoc vao configs/camera.local.yaml (giu nguyen mat khau)")
    args = parser.parse_args()

    network = get_local_subnet()
    print(f"Dang quet {network} (254 dia chi, cong {', '.join(map(str, CAMERA_PORTS))}) ...")

    found = scan_subnet(network)
    candidates = {ip: ports for ip, ports in found.items() if looks_like_camera(ports)}

    if not candidates:
        print("\nKhong tim thay thiet bi nao giong camera EZVIZ tren mang nay.")
        print("Kiem tra: camera da bat nguon va ket noi wifi chua? Laptop dang dung dung mang do chua?")
        raise SystemExit(1)

    print(f"\nTim thay {len(candidates)} thiet bi nghi la camera:")
    for ip, ports in sorted(candidates.items()):
        tag = " <- giong nhat (8000+9010)" if {8000, 9010} <= ports else ""
        print(f"  {ip:15}  cong mo: {sorted(ports)}{tag}")

    best = next((ip for ip, p in candidates.items() if {8000, 9010} <= p), None)
    if best is None:
        best = next(iter(candidates))
        print(f"\n[luu y] Khong thay dung dau hieu 8000+9010, dung tam {best} (chi co cong 554).")

    if args.update:
        updated = save_camera_ip(best)
        if updated:
            print(f"\n[ok] Da cap nhat IP -> {best} trong {updated.relative_to(PROJECT_ROOT)}")
        else:
            print(f"\n[canh bao] Khong tim thay configs/camera.local.yaml de cap nhat.\n"
                  f"Tu tao file do voi noi dung:\n"
                  f'  camera:\n    source: "rtsp://admin:<MAT_KHAU>@{best}:554/H.264"')
    else:
        print(f"\nDe tu dong ghi vao configs/camera.local.yaml, chay lai voi: --update")


if __name__ == "__main__":
    main()
