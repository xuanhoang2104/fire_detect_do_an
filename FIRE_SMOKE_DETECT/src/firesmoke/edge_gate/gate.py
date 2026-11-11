"""Gop 4 nhanh cua Tier 0 thanh 1 quyet dinh: co danh thuc Tier 1 khong?

BUOC: 3 (ban co ban voi 3 nhanh) -> 4 (them CNN) -> 5 (tuning nguong)
CHAY THU QUA: scripts/run_edge_gate.py
TUNING QUA: scripts/tune_gate.py
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from firesmoke.edge_gate.coarse_flicker import CoarseFlickerDetector
from firesmoke.edge_gate.color_mask import fire_mask_ycbcr, mask_area_ratio, smoke_mask_hsv
from firesmoke.edge_gate.frame_diff import compute_motion_ratio, to_gray


@dataclass
class EdgeGateResult:
    """Ket qua cua Tier 0 tren 1 khung hinh.

    Luu ca gia tri THO cua tung nhanh, khong chi luu ket qua True/False cuoi cung.
    Vi sao: khi tuning o Buoc 5 va khi phan tich loi, ban can biet nhanh nao dang
    kich hoat va kich hoat manh den dau. Chi luu True/False la mat het thong tin do.
    """

    triggered: bool
    motion_ratio: float
    fire_color_ratio: float
    smoke_color_ratio: float
    flicker_hz: float
    cnn_score: float
    branches_triggered: int


class EdgeGate:
    """TIER 0. Chay tren MOI khung hinh. Muc tieu: recall ~0.99.

    CACH GOP 4 NHANH - ban tu chon va ghi ly do vao bao cao:

      Cach A - OR (bat ky nhanh nao kich hoat la danh thuc):
          Recall cao nhat, nhung danh thuc Tier 1 rat thuong xuyen.
      Cach B - k trong n (can it nhat k nhanh cung kich hoat):
          Can bang hon. min_branches_triggered trong config chinh la k nay.
      Cach C - cong diem co trong so:
          Moi nhanh mot trong so, tong diem vuot nguong thi danh thuc. Linh hoat nhat
          nhung co them n tham so phai tuning.

    Khung code duoi day theo cach B. Neu chon cach khac, sua lai cho phu hop
    va ghi ro lua chon + ly do vao bao cao - day la mot quyet dinh thiet ke dang ke.

    ⚠️ NHAC LAI: nhang ban tho SE lam gate kich hoat. Do la dung thiet ke, khong phai loi.
    Viec loai nhang la nhiem vu cua Tier 2.
    """

    def __init__(self, cascade_cfg: dict, tiny_cnn=None, fps: float = 10.0):
        """
        Args:
            cascade_cfg: dict doc tu configs/cascade.yaml (toan bo, hoac phan tier0_edge_gate).
                Chap nhan ca 2 dang de goi cho tien: neu co key "tier0_edge_gate" thi tu
                lay phan do ra, khong thi coi ca dict truyen vao da la phan tier0_edge_gate.
            tiny_cnn: doi tuong TinyCnnGate, hoac None neu chua train xong (Buoc 3 chua co).
                Khi None thi bo qua nhanh CNN, van chay duoc 3 nhanh con lai.
            fps: so khung hinh/giay THUC TE se dua vao process() (vd configs/camera.yaml
                muc target_fps). Rieng gia tri nay khong nam trong cascade.yaml vi no thuoc
                ve cau hinh camera, khong phai nguong thuat toan - nguoi goi tu doc va truyen vao.

        Nho doc TAT CA nguong tu config, khong hard-code so trong file nay.
        """
        cfg = cascade_cfg.get("tier0_edge_gate", cascade_cfg)

        self._frame_diff_cfg = cfg["frame_diff"]
        self._fire_color_cfg = cfg["color_mask"]["fire"]
        self._smoke_color_cfg = cfg["color_mask"]["smoke"]
        self._fire_area_threshold = cfg["color_mask"]["fire_area_ratio_threshold"]
        self._smoke_area_threshold = cfg["color_mask"]["smoke_area_ratio_threshold"]
        self._min_branches_triggered = cfg["gate_decision"]["min_branches_triggered"]

        flicker_cfg = cfg["coarse_flicker"]
        self._flicker_min_hz = flicker_cfg["min_freq_hz"]
        self._flicker_max_hz = flicker_cfg["max_freq_hz"]
        self._flicker = CoarseFlickerDetector(window_frames=flicker_cfg["window_frames"], fps=fps)

        self._tiny_cnn = tiny_cnn
        self._cnn_threshold = cfg["tiny_cnn"]["decision_threshold"]

        self._prev_gray: np.ndarray | None = None

    def process(self, frame_bgr: np.ndarray) -> EdgeGateResult:
        """Chay 4 nhanh tren 1 khung hinh va quyet dinh co danh thuc Tier 1 khong.

        CAC BUOC:
          1. Doi sang anh xam (dung chung cho nhanh chuyen dong va nhanh nhap nhay)
          2. Nhanh chuyen dong: so voi khung hinh truoc (khung hinh dau tien thi ti le = 0)
          3. Nhanh mau: mat na lua + mat na khoi, tinh ti le dien tich
          4. Nhanh nhap nhay: cap nhat bo dem truot
          5. Nhanh CNN: neu co model thi tinh diem, khong thi de 0
          6. Dem so nhanh vuot nguong -> so sanh voi min_branches_triggered

        ⚠️ Nho luu anh xam cua khung hinh nay lai de khung hinh sau con so sanh duoc.

        TOI UU (lam sau khi chay dung): nhanh CNN dat nhat trong 4 nhanh. Co the chi chay
        CNN khi da co it nhat 1 nhanh re kich hoat -> tiet kiem dang ke. Nhung luu y
        dieu do lam giam recall mot chut. Thu ca 2 cach, do lai, ghi vao nhat ky thi nghiem.
        """
        gray = to_gray(frame_bgr)

        # 2. Nhanh chuyen dong - khung hinh dau tien chua co gi de so sanh
        if self._prev_gray is None:
            motion_ratio = 0.0
        else:
            motion_ratio = compute_motion_ratio(
                self._prev_gray, gray, threshold=self._frame_diff_cfg["threshold"]
            )
        motion_triggered = motion_ratio >= self._frame_diff_cfg["min_changed_area_ratio"]

        # 3. Nhanh mau
        fire_mask = fire_mask_ycbcr(frame_bgr, **self._fire_color_cfg)
        fire_color_ratio = mask_area_ratio(fire_mask)
        smoke_mask = smoke_mask_hsv(frame_bgr, **self._smoke_color_cfg)
        smoke_color_ratio = mask_area_ratio(smoke_mask)
        color_triggered = (
            fire_color_ratio >= self._fire_area_threshold
            or smoke_color_ratio >= self._smoke_area_threshold
        )

        # 4. Nhanh nhap nhay
        flicker_hz = self._flicker.update(gray)
        flicker_triggered = self._flicker_min_hz <= flicker_hz <= self._flicker_max_hz

        # 5. Nhanh CNN (chua co o Buoc 3, gate van chay dung voi 3 nhanh con lai)
        if self._tiny_cnn is not None:
            cnn_score = self._tiny_cnn.predict_score(frame_bgr)
        else:
            cnn_score = 0.0
        cnn_triggered = cnn_score >= self._cnn_threshold

        # 6. Tong hop theo cach "k trong n"
        branches_triggered = sum(
            [motion_triggered, color_triggered, flicker_triggered, cnn_triggered]
        )
        triggered = branches_triggered >= self._min_branches_triggered

        self._prev_gray = gray

        return EdgeGateResult(
            triggered=triggered,
            motion_ratio=motion_ratio,
            fire_color_ratio=fire_color_ratio,
            smoke_color_ratio=smoke_color_ratio,
            flicker_hz=flicker_hz,
            cnn_score=cnn_score,
            branches_triggered=branches_triggered,
        )

    def reset(self) -> None:
        """Xoa trang thai (khung hinh truoc, bo dem nhap nhay).

        BAT BUOC goi khi chuyen sang video khac luc chay danh gia hang loat o Buoc 10,
        neu khong khung hinh cuoi video A se bi so sanh voi khung hinh dau video B
        -> tao ra chuyen dong gia.
        """
        self._prev_gray = None
        self._flicker.reset()
