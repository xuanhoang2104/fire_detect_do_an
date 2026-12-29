"""Doc anh tu Google Drive (G:) ben vung: o mat ket noi -> CHO thay vi lam chet ca lan train.

06-07/10/2026 Drive for desktop mat ket noi 2 lan (ca o G: bien mat 2 gio) -> FileNotFoundError trong worker
DataLoader giet ca run. `install()` doi lop dataset Ultralytics sang RobustYOLODataset (lop cap module -> worker
spawn tren Windows unpickle duoc, tu import pv2). Chi cho khi THU MUC chua anh khong ton tai (o/Drive mat);
file mat that trong thu muc con ton tai van bao loi nhu cu.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from ultralytics.data.dataset import YOLODataset

MAX_WAIT_S = 6 * 3600
POLL_S = 60


class RobustYOLODataset(YOLODataset):
    def load_image(self, i, rect_mode=True):
        waited = 0
        while True:
            try:
                return super().load_image(i, rect_mode)
            except FileNotFoundError:
                parent = Path(self.im_files[i]).parent
                if os.path.isdir(parent) or waited >= MAX_WAIT_S:
                    raise
                # in ra stderr -> log van cap nhat nen watchdog cua chainlib khong kill nham
                print(f"[robust_data] o/Drive mat ({parent.anchor}), cho {waited // 60} phut...", file=sys.stderr, flush=True)
                time.sleep(POLL_S)
                waited += POLL_S


def _wrap(build):
    def wrapped(*a, **k):
        ds = build(*a, **k)
        if type(ds) is YOLODataset:
            ds.__class__ = RobustYOLODataset
        return ds
    wrapped.__wrapped__ = build
    return wrapped


def install() -> None:
    import ultralytics.models.yolo.detect.train as dt
    import ultralytics.models.yolo.detect.val as dv
    for mod in (dt, dv):
        if not hasattr(mod.build_yolo_dataset, "__wrapped__"):
            mod.build_yolo_dataset = _wrap(mod.build_yolo_dataset)
