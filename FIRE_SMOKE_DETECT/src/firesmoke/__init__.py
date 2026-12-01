"""firesmoke - he thong canh bao chay/khoi cascade 3 tang.

Cau truc package:
    config.py    - doc file cau hinh YAML
    utils/       - logger, doc/ghi video
    camera/      - nhan video tu camera RTSP, ring buffer
    data/        - chuyen doi, gop, chia dataset
    edge_gate/   - TIER 0: risk gate re (Buoc 3-5)
    detection/   - TIER 1: YOLO (Buoc 6)
    temporal/    - TIER 2a: dac trung thoi gian (Buoc 7)
    fuzzy/       - TIER 2b: he mo (Buoc 8)
    cascade/     - noi 3 tang lai (Buoc 9)
    alert/       - Zalo + thiet bi chap hanh (Buoc 9)
    server/      - dashboard giam sat (Buoc 9)
    evaluation/  - do luong ket qua (Buoc 10)

Lo trinh lam viec: xem docs/00_START_HERE.md
"""

__version__ = "0.1.0"
