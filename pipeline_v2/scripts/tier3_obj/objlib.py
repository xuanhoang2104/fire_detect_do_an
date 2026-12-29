"""Thu vien chung cho thi nghiem nhan dien DO VAT (Tier 3): tu vung, doc khung video, LLMDet (thay), cat o (SAHI), NMS, ve."""
import os
import sys

import cv2
import numpy as np
import torch
import torchvision
import yaml
from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

PV2 = "G:/.shortcut-targets-by-id/1SZUQ1V8Xi460VLLE3izF3QmNnTOHE2QJ/uploads/Cuong/pipeline_v2"
VID = "G:/.shortcut-targets-by-id/1g9Z3Z6sTe_8UdhTX9V3-bh_N7kUhvkfd/FIRE & SMOKE/"
LLMDET = "E:/hf_models/llmdet_large"
FONT = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 15)


def vocab():
    """[(vi, cat, prompts)] tu configs/tier3_context.yaml (nguon duy nhat cua tu vung)."""
    cfg = yaml.safe_load(open(f"{PV2}/configs/tier3_context.yaml", encoding="utf-8"))
    return [(e["vi"], e["cat"], e["prompts"]) for e in cfg["vocabulary"] if not e.get("chuyen_gia")]  # bo lop chuyen gia (xe may)


def grab(path, frac=None, idx=None):
    cap = cv2.VideoCapture(path)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.set(cv2.CAP_PROP_POS_FRAMES, idx if idx is not None else int(frac * max(n - 1, 0)))
    ok, f = cap.read()
    return f if ok else None


def nms_classwise(boxes, scores, labels, iou=0.5):
    if not len(boxes):
        return []
    b = torch.tensor(np.asarray(boxes, dtype=np.float32))
    s = torch.tensor(np.asarray(scores, dtype=np.float32))
    l = torch.tensor(np.asarray(labels, dtype=np.int64))
    return torchvision.ops.batched_nms(b, s, l, iou).tolist()


def tiles(W, H, n_x=2, n_y=2, overlap=0.2):
    """O cat chong nhau (x1, y1, x2, y2) pixel; n_x x n_y o + overlap ti le canh o."""
    tw, th = W / (n_x - (n_x - 1) * overlap), H / (n_y - (n_y - 1) * overlap)
    out = []
    for j in range(n_y):
        for i in range(n_x):
            x1, y1 = int(i * tw * (1 - overlap)), int(j * th * (1 - overlap))
            out.append((x1, y1, min(W, int(x1 + tw)), min(H, int(y1 + th))))
    return out


class LLMDet:
    """LLMDet-L (CVPR 2025, MM-Grounding-DINO Swin-L) lam detector THAY. Loi nhac chia nhom <= chunk cum tu (gioi han 256 token)."""

    def __init__(self, phrases, device="cuda", chunk=24):
        from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor
        self.proc = AutoProcessor.from_pretrained(LLMDET)
        self.model = AutoModelForZeroShotObjectDetection.from_pretrained(LLMDET).to(device).eval()
        self.device = device
        self.phrases = phrases
        self.groups = [phrases[i:i + chunk] for i in range(0, len(phrases), chunk)]

    @torch.no_grad()
    def __call__(self, img_bgr, thr=0.25, offset=(0, 0)):
        """-> [(x1, y1, x2, y2, score, phrase_idx)] toa do pixel cua anh goc (cong offset)."""
        im = Image.fromarray(cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB))
        out = []
        for g in self.groups:
            inp = self.proc(images=im, text=[g], return_tensors="pt").to(self.device)
            with torch.autocast("cuda", dtype=torch.float16):
                o = self.model(**inp)
            o.logits, o.pred_boxes = o.logits.float(), o.pred_boxes.float()
            r = self.proc.post_process_grounded_object_detection(o, inp.input_ids, threshold=thr, text_threshold=thr,
                                                                 target_sizes=[im.size[::-1]], text_labels=[g])[0]
            for b, s, lab in zip(r["boxes"].tolist(), r["scores"].tolist(), r["text_labels"]):
                if lab in self.phrases:
                    out.append((b[0] + offset[0], b[1] + offset[1], b[2] + offset[0], b[3] + offset[1], float(s),
                                self.phrases.index(lab)))
            del o, inp
        torch.cuda.empty_cache()
        return out

    def sliced(self, img, thr=0.25, grid=(2, 2), full=True, iou=0.5):
        """SAHI: ca anh + cac o cat; gop bang NMS theo lop."""
        H, W = img.shape[:2]
        dets = self(img, thr) if full else []
        if grid:
            for x1, y1, x2, y2 in tiles(W, H, *grid):
                dets += self(img[y1:y2, x1:x2], thr, (x1, y1))
        keep = nms_classwise([d[:4] for d in dets], [d[4] for d in dets], [d[5] for d in dets], iou)
        return [dets[k] for k in keep]


def draw(img_bgr, dets, names, color=(255, 60, 60), title=""):
    """dets: [(x1, y1, x2, y2, score, cls)] pixel."""
    im = Image.fromarray(cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB))
    d = ImageDraw.Draw(im)
    for k, (x1, y1, x2, y2, s, c) in enumerate(dets):
        d.rectangle([x1, y1, x2, y2], outline=color, width=3)
        t = f"{k}:{names[c]} {s:.2f}"
        tb = d.textbbox((x1 + 2, y1 + 2), t, font=FONT)
        d.rectangle(tb, fill=(0, 0, 0))
        d.text((x1 + 2, y1 + 2), t, fill=color, font=FONT)
    if title:
        d.rectangle([0, 0, 12 * len(title), 22], fill=(0, 0, 0))
        d.text((4, 2), title, fill=(255, 255, 0), font=FONT)
    return cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)
