"""Lan truyen box theo thoi gian bang SAM 2 video predictor.

Ravi et al. (2024), "SAM 2: Segment Anything in Images and Videos", arXiv:2408.00714. Mo hinh
nhan 1 box nhac (prompt) o 1 khung roi theo doi mask cua vat the sang cac khung khac.

Vi sao can: teacher tung-khung bo sot nhieu o khung kho (lua nho, khung IR mat mau — recall dem
0,18). Nhung trong cung video thuong co vai khung "de" teacher bat chac chan. SAM 2 mang box tu
khung de sang khung kho ma khong can teacher nhin ra lua o khung kho do. Box sinh ra la mot
"teacher" nua dua vao WBF, khong thay the teacher chinh.

Cai dat: `pip install git+https://github.com/facebookresearch/sam2.git` (can PyTorch >= 2.5).
"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Sequence

import numpy as np

from ...common.boxes import Det, mask_to_det


class Sam2Propagator:
    def __init__(self, hf_model_id: str = "facebook/sam2-hiera-small", device: str | None = None,
                 key_score: float = 0.6, max_keyframes: int = 6, max_span: int = 10, decay: float = 0.97):
        try:
            import torch
            from sam2.sam2_video_predictor import SAM2VideoPredictor
        except ImportError as e:  # pragma: no cover
            raise ImportError("Can cai SAM 2: pip install git+https://github.com/facebookresearch/sam2.git") from e
        self.torch = torch
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.predictor = SAM2VideoPredictor.from_pretrained(hf_model_id, device=self.device)
        self.key_score, self.max_keyframes = key_score, max_keyframes
        self.max_span, self.decay = max_span, decay

    def pick_keyframes(self, frames: Sequence[Sequence[Det]]) -> list[int]:
        """Khung co box diem cao nhat, cach nhau it nhat max_span//2 khung."""
        scored = sorted(((max((d.score for d in dets), default=0.0), i) for i, dets in enumerate(frames)),
                        reverse=True)
        chosen: list[int] = []
        for s, i in scored:
            if s < self.key_score or len(chosen) >= self.max_keyframes:
                break
            if all(abs(i - j) >= max(1, self.max_span // 2) for j in chosen):
                chosen.append(i)
        return sorted(chosen)

    def propagate(self, frame_paths: Sequence[str | Path], frames: Sequence[Sequence[Det]]) -> list[list[Det]]:
        """`frame_paths` va `frames` (box da gop) sap theo thoi gian, cung 1 video."""
        import cv2

        out: list[list[Det]] = [[] for _ in frame_paths]
        keyframes = self.pick_keyframes(frames)
        if not keyframes:
            return out
        h, w = cv2.imread(str(frame_paths[0])).shape[:2]
        tmp = Path(tempfile.mkdtemp(prefix="sam2_"))
        try:
            # SAM 2 doc thu muc JPEG ten so nguyen 00000.jpg, 00001.jpg, ...
            for i, p in enumerate(frame_paths):
                shutil.copyfile(p, tmp / f"{i:05d}.jpg")
            prompts: dict[int, tuple[int, Det]] = {}
            with self.torch.inference_mode():
                state = self.predictor.init_state(video_path=str(tmp))
                obj_id = 0
                for k in keyframes:
                    for d in frames[k]:
                        if d.score < self.key_score:
                            continue
                        box = np.array([d.x1 * w, d.y1 * h, d.x2 * w, d.y2 * h], dtype=np.float32)
                        self.predictor.add_new_points_or_box(inference_state=state, frame_idx=k,
                                                             obj_id=obj_id, box=box)
                        prompts[obj_id] = (k, d)
                        obj_id += 1
                for reverse in (False, True):
                    for f_idx, obj_ids, mask_logits in self.predictor.propagate_in_video(state, reverse=reverse):
                        masks = (mask_logits > 0.0).cpu().numpy()
                        for oid, m in zip(obj_ids, masks):
                            k, seed = prompts[int(oid)]
                            dist = abs(f_idx - k)
                            if dist == 0 or dist > self.max_span:
                                continue
                            det = mask_to_det(m.squeeze(), seed.cls, seed.score * self.decay ** dist, "sam2")
                            if det is not None:
                                out[f_idx].append(det)
                self.predictor.reset_state(state)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        return out
