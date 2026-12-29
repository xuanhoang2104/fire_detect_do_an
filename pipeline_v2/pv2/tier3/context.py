"""Tier 3 NGU CANH CHAY (docs/31, 15/10/2026): lua dang chay TREN / CANH vat gi, vat do de chay toi dau, co phai cho "duoc phep
co lua" khong — dua 4 bien vao logic mo Tier 2 (pv2/tier2/hybrid.py) + cau canh bao co VI TRI.

- Detector do vat tu vung mo: YOLOE co loi nhac (Ultralytics), tu vung + vai tro trong `configs/tier3_context.yaml`.
- Quan he: HINH HOC (bai RelateAnything, arXiv 2609.12552: tren quan he khong gian, baseline chi dung toa do box 68,8 ~ model 69,0).
- BAN DO DO VAT chi nhan vat KHONG chong len vet lua luc phat hien: tren khung dang chay, detector hay goi chinh ngon lua la
  "den", "lu huong", "nen" -> neu tin se thanh "nguon lua hop le" va CHAN bao dong.
- Chay theo su kien: cap nhat ban do moi `refresh_s` khi khong co vet >= Nghi ngo; vet da tung >= Nghi ngo -> moi `event_every_s`.
- XAC MINH LAN 2 (`ClipVerifier`): moi do vat MOI vao ban do duoc cat ra cho CLIP ViT-L/14 xep hang lai tren cung tu vung — detector
  dung loi nhac chu hay nham (den ban -> "ghe", bo phat wifi -> "laptop", LED hoa sen -> "hoa", ban tho cham do -> "quan ao");
  luat hop nhat `fuse_label` chi doi nhan khi CLIP gan nhu bac nhan detector.

Bien tra ve cho moi vet (0-1): hop_le (lua nam gon trong nguon hop le), bat_thuong (lua tren vat de chay / thiet bi dien),
lan (vat de chay cao sat ben), vuot_nguon (lua o nguon hop le nhung to bat thuong).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import yaml

from ..common.boxes import Det

ROOT = Path(__file__).resolve().parents[2]
GRID_Y, GRID_X = ("trên", "giữa", "dưới"), ("trái", "giữa", "phải")


def load_cfg(path: str | Path | None = None) -> dict[str, Any]:
    p = Path(path) if path else ROOT / "configs" / "tier3_context.yaml"
    return yaml.safe_load(p.read_text(encoding="utf-8"))


SOURCE_CATS = ("nguon_hop_le", "nguon_sang")  # nguon_sang: den nguoi dung KHAI BAO (anh sang nam gon trong den = binh thuong)


@dataclass
class Obj:
    name: str        # tieng Viet (sau xac minh)
    cat: str         # nguon_hop_le | nguon_sang | de_chay_cao | de_chay_vua | dien | kho_chay | trung_lap
    box: Det
    score: float
    first_t: float
    last_t: float
    n_seen: int = 1
    det_name: str = ""   # nhan goc cua detector (de khop lai o lan thay sau, khong xac minh lai)
    verify: str = ""     # "" chua xac minh | giu | doi | nghi


def _inter(a: Det, b: Det) -> float:
    return max(0.0, min(a.x2, b.x2) - max(a.x1, b.x1)) * max(0.0, min(a.y2, b.y2) - max(a.y1, b.y1))


def _gap(a: Det, b: Det) -> float:
    dx = max(0.0, max(a.x1, b.x1) - min(a.x2, b.x2))
    dy = max(0.0, max(a.y1, b.y1) - min(a.y2, b.y2))
    return float(np.hypot(dx, dy))


def _source_zone(o: Det, up: float, side: float) -> Det:
    w, h = o.x2 - o.x1, o.y2 - o.y1
    return Det(o.cls, o.x1 - side * w, o.y1 - up * h, o.x2 + side * w, o.y2, o.score)


def location_text(fire: Det) -> str:
    cx, cy = (fire.x1 + fire.x2) / 2, (fire.y1 + fire.y2) / 2
    gy, gx = GRID_Y[min(2, int(cy * 3))], GRID_X[min(2, int(cx * 3))]
    return f"{gy}-{gx}" if (gy, gx) != ("giữa", "giữa") else "chính giữa"


def context_vars(fire: Det, objects: Sequence[Obj], g: dict[str, Any], weight: dict[str, float]) -> dict[str, Any]:
    """Quan he hinh hoc giua box lua va cac do vat (toa do chuan hoa) -> 4 bien + vat dang chay / vat gan + vi tri."""
    fa = max(fire.area, 1e-9)
    side = max(fire.x2 - fire.x1, fire.y2 - fire.y1, 1e-6)
    hop_le = bat_thuong = lan = vuot = 0.0
    on_obj, near_obj = None, None
    for o in objects:
        if o.score < g["min_score"].get(o.cat, 1.0):
            continue
        if o.cat in SOURCE_CATS:
            z = _source_zone(o.box, g["source_up"], g["source_side"])
            contain = _inter(fire, z) / fa
            ratio = fa / max(z.area, 1e-9)
            if ratio <= g["source_area_k"]:
                hop_le = max(hop_le, contain)
            elif _inter(fire, z) / max(z.area, 1e-9) >= 0.5:  # lua to TRUM len nguon (>= 50% vung nguon nam trong lua)
                vuot = max(vuot, min(1.0, (ratio - g["source_area_k"]) / g["source_area_k"]))
            if contain >= 0.5 and (on_obj is None or contain > on_obj[1]):
                on_obj = (o, contain)
        elif o.cat in weight:
            contact = _inter(fire, o.box) / fa
            if contact > 0:
                v = min(1.0, contact / g["contact_full"]) * weight[o.cat]
                bat_thuong = max(bat_thuong, v)
                if on_obj is None or (on_obj[0].cat != "nguon_hop_le" and v > on_obj[1]):
                    on_obj = (o, v)
            elif o.cat == "de_chay_cao":
                d = _gap(fire, o.box) / side
                if d <= g["near_max"]:
                    lan = max(lan, 1.0 - d / g["near_max"])
                    if near_obj is None or d < near_obj[1]:
                        near_obj = (o, d)
    if hop_le >= 0.5:
        # lua nam gon trong nguon hop le (nen) -> box chong len do dac BEN DUOI (tu, ban, sofa) la binh thuong, khong phai
        # "do dac dang chay" (kiem dinh 15/10: nen tren tu / LED tren sofa bi C2 nang nham len Nguy hiem); nen CANH HOA tren ban
        # tho cung binh thuong. Lua lan ra khoi nguon -> hop_le giam -> bat_thuong / lan tinh lai.
        bat_thuong = lan = 0.0
        if on_obj is not None and on_obj[0].cat not in SOURCE_CATS:
            on_obj = None
    if near_obj is None:  # vat gan nhat bat ky (lam moc vi tri)
        cands = [(o, _gap(fire, o.box) / side) for o in objects if o.cat != "trung_lap" and (on_obj is None or o is not on_obj[0])]
        near_obj = min(cands, key=lambda c: c[1]) if cands else None
    return {"hop_le": hop_le, "bat_thuong": bat_thuong, "lan": lan, "vuot_nguon": vuot,
            "vat_chay": None if on_obj is None else (on_obj[0].name, on_obj[0].cat),
            "vat_gan": None if near_obj is None else (near_obj[0].name, near_obj[0].cat),
            "vi_tri": location_text(fire)}


CAT_VI = {"nguon_hop_le": "nguồn lửa hợp lệ", "nguon_sang": "nguồn sáng", "de_chay_cao": "dễ cháy cao", "de_chay_vua": "dễ cháy vừa",
          "dien": "thiết bị điện", "kho_chay": "khó cháy", "trung_lap": ""}


def fuse_label(det_vi: str, det_cat: str, score: float, p: dict[str, float], cat_of: dict[str, str],
               v: dict[str, Any]) -> tuple[str, str, float, str]:
    """Hop nhat nhan detector + xac suat CLIP tren anh cat (p: ten -> xac suat, tong 1). Kiem dinh 15/10 (docs/31 muc 7):
    - CLIP con cho nhan detector >= keep_p -> GIU (vd ban tho co bo hoa lon phia truoc: CLIP 'hoa' 0.76 nhung 'ban tho' 0.15).
    - CLIP bac nhan detector: DOI sang top-1 neu p >= adopt_p; doi SANG nguon lua hop le (co the chan bao dong qua C1) can
      top-1 >= adopt_p_nguon (03/07 noi giay dang chay: CLIP 'nen' 0.49 -> KHONG doi).
    - Bac nhung khong chac nhan nao: detector diem thap (< doubt_below) -> ha diem (doubt_scale) de de rot min_score; detector
      da chac thi giu (CLIP hay khong nhan ra anh hong ngoai / goc nhin la). Ca hai chieu an toan vi ngu canh chi NANG rui
      ro (Tier 2 lay max) — tru nguon hop le, ma ha diem nguon thi chi lam MAT kha nang chan."""
    if p.get(det_vi, 0.0) >= v["keep_p"]:
        return det_vi, det_cat, score, "giu"
    top = max(p, key=p.get)
    to_source = cat_of[top] == "nguon_hop_le" and det_cat != "nguon_hop_le"
    if p[top] >= (v["adopt_p_nguon"] if to_source else v["adopt_p"]):
        return top, cat_of[top], float(p[top]), "doi"
    if score < v["doubt_below"]:
        return det_vi, det_cat, score * v["doubt_scale"], "nghi"
    return det_vi, det_cat, score, "giu"


class ClipVerifier:
    """CLIP (goi `clip`, ban Ultralytics) xep hang anh cat tren tu vung Tier 3; mau loi nhac `template`, moi ten = max cac tu
    dong nghia, softmax tren cac ten. ViT-L/14 ~23 ms/anh cat (RTX 3060), chi chay cho do vat MOI vao ban do."""

    def __init__(self, v: dict[str, Any], vocabulary: list[dict[str, Any]], device: str | None = None):
        import clip
        import torch
        self.v, self.torch = v, torch
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        local = ROOT / v.get("model_file", "")  # file trong goi (may chu khong co mang); khong co -> tai ve ~/.cache/clip
        self.model, self.prep = clip.load(str(local) if v.get("model_file") and local.is_file() else v["model"], device=self.device)
        names, prompts = [], []
        for e in vocabulary:
            for q in e.get("prompts", [e.get("prompt")]):
                names.append(e["vi"])
                prompts.append(v["template"].format(q))
        self.names = list(dict.fromkeys(names))
        self.idx = [[i for i, m in enumerate(names) if m == n] for n in self.names]
        # 27/11: ma tran chi so (ten x so tu dong nghia lon nhat), dem bang chinh chi so dau -> max khong doi; 1 phep index thay vong Python
        L = max(len(ix) for ix in self.idx)
        self.idx_pad = torch.tensor([ix + ix[:1] * (L - len(ix)) for ix in self.idx], device=self.device)
        with torch.no_grad():
            tf = self.model.encode_text(clip.tokenize(prompts).to(self.device)).float()
        self.text = tf / tf.norm(dim=-1, keepdim=True)

    def probs(self, frame: np.ndarray, boxes: Sequence[Det]) -> list[dict[str, float]]:
        from PIL import Image
        if not boxes:
            return []
        H, W = frame.shape[:2]
        pad = self.v["pad"]
        crops = []
        for b in boxes:
            pw, ph = pad * (b.x2 - b.x1), pad * (b.y2 - b.y1)
            x1, y1 = int(max(0.0, b.x1 - pw) * W), int(max(0.0, b.y1 - ph) * H)
            x2, y2 = max(int(min(1.0, b.x2 + pw) * W), x1 + 2), max(int(min(1.0, b.y2 + ph) * H), y1 + 2)
            crops.append(self.prep(Image.fromarray(frame[y1:y2, x1:x2, ::-1].copy())))
        with self.torch.no_grad():
            f = self.model.encode_image(self.torch.stack(crops).to(self.device)).float()
            f = f / f.norm(dim=-1, keepdim=True)
            logit = 100.0 * f @ self.text.T
            per = logit[:, self.idx_pad].max(dim=2).values.softmax(dim=1).cpu().numpy()  # = stack(max moi ten) (27/11)
        return [dict(zip(self.names, map(float, row))) for row in per]


def describe(ctx: dict[str, Any]) -> str:
    parts = []
    if ctx.get("vat_chay"):
        n, c = ctx["vat_chay"]
        if c in SOURCE_CATS:  # chi noi "hop le" khi lua that su nam gon trong nguon (hop_le cao); khong thi la lua vuot nguon
            parts.append(f"trong {n.upper()} ({CAT_VI[c]})" if ctx.get("hop_le", 0) >= 0.5 else f"tại {n.upper()} — LỬA VƯỢT NGUỒN")
        else:
            parts.append(f"trên {n.upper()}" + (f" ({CAT_VI[c]})" if CAT_VI[c] else ""))
    if ctx.get("vat_gan"):
        n, c = ctx["vat_gan"]
        parts.append(f"cạnh {n}" + (f" ({CAT_VI[c]})" if c in ("de_chay_cao", "dien") else ""))
    parts.append(f"vị trí {ctx['vi_tri']}")
    return " · ".join(parts)


class TrackVerifier:
    """AUTO2 (18/11, auto2/PROTOCOL.md): bo xac minh HOC cho vet Tier 2. Moi vet dang thay, toi da 1 anh cat / `every_s`
    (noi `pad`, ep 224x224 nhu luc tao du lieu) -> CLIP (dung chung model voi ClipVerifier) -> hoi quy logistic `probe`
    -> tr.xm = trung binh `n_mean` diem gan nhat; Tier 2 dung lam bien mo `xac_minh` (luat uc che N7)."""

    def __init__(self, tv: dict[str, Any], clip_pair=None, device: str | None = None):
        import torch
        self.tv, self.torch = tv, torch
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        if clip_pair is None:
            import clip
            local = ROOT / tv.get("model_file", "")
            clip_pair = clip.load(str(local) if tv.get("model_file") and local.is_file() else tv.get("model", "ViT-L/14"), device=self.device)
        self.model, self.prep = clip_pair
        z = np.load(ROOT / tv["probe"])
        self.W = torch.tensor(z["W"].reshape(-1), dtype=torch.float32, device=self.device)
        self.b = float(z["b"].reshape(-1)[0])
        self.ms: list[float] = []

    def __call__(self, t: float, frame: np.ndarray, tracks: Sequence[Any]):
        import time
        import cv2
        from PIL import Image
        H, W = frame.shape[:2]
        pad, every, n_mean = float(self.tv.get("pad", 0.2)), float(self.tv.get("every_s", 1.0)), int(self.tv.get("n_mean", 3))
        todo, crops = [], []
        for tr in tracks:
            if tr.state != "visible" or t - tr.xm_t < every:
                continue
            b = tr.box
            pw, ph = pad * (b.x2 - b.x1), pad * (b.y2 - b.y1)
            x1, y1 = max(0, int((b.x1 - pw) * W)), max(0, int((b.y1 - ph) * H))
            x2, y2 = min(W, int((b.x2 + pw) * W) + 1), min(H, int((b.y2 + ph) * H) + 1)
            if x2 - x1 < 4 or y2 - y1 < 4:
                continue
            c = cv2.resize(frame[y1:y2, x1:x2], (224, 224))
            crops.append(self.prep(Image.fromarray(c[:, :, ::-1].copy())))
            todo.append(tr)
        if not todo:
            return
        t0 = time.time()
        with self.torch.no_grad():
            f = self.model.encode_image(self.torch.stack(crops).to(self.device)).float()
            f = f / f.norm(dim=-1, keepdim=True)
            p = self.torch.sigmoid(f @ self.W + self.b).cpu().numpy()
        self.ms.append((time.time() - t0) * 1000)
        for tr, q in zip(todo, p):
            tr.xm_t = t
            tr.xm_hist = (tr.xm_hist + [float(q)])[-n_mean:]
            tr.xm = float(np.mean(tr.xm_hist))


class ContextModule:
    """Goi tu HybridTier2 (tham so `context`): `__call__(t, frame, tracks)` gan `tr.context` cho vet da tung >= Nghi ngo."""

    def __init__(self, cfg: dict[str, Any] | None = None, device: str | None = None):
        self.cfg = cfg or load_cfg()
        self.g, self.w, self.tm = self.cfg["geometry"], self.cfg["weight"], self.cfg["timing"]
        voc = self.cfg["vocabulary"]
        # lop "chuyen_gia: true" (xe may, 04/11) CHI do mo hinh chuyen gia rieng nhan: khong vao loi nhac YOLOE, khong vao CLIP,
        # nam CUOI tu vung -> 40 lop cu va cac mo hinh lop dong giu nguyen chi so / ket qua (moto/PROTOCOL.md)
        self.voc_main = [v for v in voc if not v.get("chuyen_gia")]
        # moi do vat nhieu tu dong nghia (prompts) -> cung 1 ten tieng Viet + vai tro
        self.prompts = [p for v in self.voc_main for p in v.get("prompts", [v.get("prompt")])]
        self.meta = {p: (v["vi"], v["cat"]) for v in self.voc_main for p in v.get("prompts", [v.get("prompt")])}
        self.cat_khai_bao = {v["vi"]: v.get("cat_khai_bao", v["cat"]) for v in voc}
        self.cat_of = {v["vi"]: v["cat"] for v in voc}
        self.objects: list[Obj] = []
        self.declared: list[Obj] = []  # do vat NGUOI DUNG khai bao cho camera nay (uu tien hon detector)
        self.last_refresh = -1e9
        self.n_calls = 0
        self.ms: list[float] = []
        self.ms_verify: list[float] = []
        self.relabels: list[tuple[str, str, str]] = []  # (nhan detector, nhan sau xac minh, giu|doi|nghi)
        self._model = None
        self._verifier = None
        self._extra: list = []  # mo hinh lop dong cua che do gop (docs/32)
        self._tv = None  # TrackVerifier (track_verify.enabled)
        self._experts: list = []  # mo hinh chuyen gia (detector.experts): (model, {chi so lop: ten vi}, nguong)
        self.device = device

    def reset(self, declared_path: str | Path | None = None):
        """Sang video / camera khac: xoa ban do do vat, giu model; nap do vat khai bao tay (neu co) cho camera do."""
        self.objects, self.last_refresh, self.n_calls, self.ms = [], -1e9, 0, []
        self.ms_verify, self.relabels = [], []
        self.declared = []
        if declared_path and Path(declared_path).exists():
            import json
            for d in json.loads(Path(declared_path).read_text(encoding="utf-8"))["do_vat"]:
                cat = d.get("cat") or self.cat_khai_bao.get(d["vi"], "trung_lap")
                self.declared.append(Obj(d["vi"], cat, Det(0, *d["box"], 1.0), 1.0, -1e9, 1e9, 999))

    @property
    def all_objects(self) -> list[Obj]:
        """Khai bao tay + detector; vat detector trung voi vat khai bao (>= 50% nam trong) bi bo — tin nguoi dung."""
        keep = [o for o in self.objects if not any(_inter(o.box, d.box) / max(o.box.area, 1e-9) >= 0.5 for d in self.declared)]
        return self.declared + keep

    def load_models(self) -> "ContextModule":
        """Nap san detector (+ CLIP neu bat) — may chu goi 1 lan truoc khi nhan camera (tranh tre o khung dau)."""
        if self._model is None:
            self._load()
        v = self.cfg.get("verify", {})
        if v.get("enabled") and self._verifier is None:
            self._verifier = ClipVerifier(v, self.voc_main, self.device)
        self._get_tv()
        return self

    def _get_tv(self):
        tv = self.cfg.get("track_verify", {})
        if tv.get("enabled") and self._tv is None:
            v = self.cfg.get("verify", {})
            if v.get("enabled") and self._verifier is None:  # dung chung 1 CLIP ViT-L/14 (~1 GB GPU)
                self._verifier = ClipVerifier(v, self.voc_main, self.device)
            pair = (self._verifier.model, self._verifier.prep) if self._verifier is not None else None
            self._tv = TrackVerifier(tv, pair, self.device)
        return self._tv

    def clone_empty(self) -> "ContextModule":
        """ContextModule cho camera khac: ban do do vat / khai bao RIENG, DUNG CHUNG model (khong nap lai ~1 GB GPU).
        Goi model khong an toan da luong -> nguoi goi tu khoa (firesmoke/pipeline.py: Engine.gpu_lock)."""
        c = ContextModule(self.cfg, self.device)
        c._model, c._verifier, c._extra, c._experts = self._model, self._verifier, self._extra, self._experts
        c._tv = self._tv
        return c

    def _load(self):
        import torch
        from ultralytics import YOLO
        d = self.cfg["detector"]
        m = YOLO(str(ROOT / d["weights"]))
        cache = ROOT / d["text_pe_cache"]
        pe = None
        if cache.exists():
            c = torch.load(cache, map_location="cpu")
            if c.get("prompts") == self.prompts and c.get("weights") == d["weights"]:
                pe = c["pe"]
        if pe is None:
            pe = m.get_text_pe(self.prompts)
            torch.save({"prompts": self.prompts, "pe": pe.cpu(), "weights": d["weights"]}, cache)
        m.set_classes(self.prompts, pe)
        self._model = m
        e = d.get("ensemble", {})
        if e.get("enabled"):  # mo hinh LOP DONG (fine-tune, docs/32): lop k = vocabulary[k]
            self._extra = []
            for item in e["models"]:
                em = YOLO(str(ROOT / item["weights"]))
                assert len(em.names) == len(self.voc_main), f"{item['weights']}: so lop != tu vung (khong tinh lop chuyen gia)"
                self._extra.append((em, float(item.get("w", 1.0))))
        self._experts = []
        for item in d.get("experts", []):
            xm = YOLO(str(ROOT / item["weights"]))
            lop = {int(k): v for k, v in item["lop"].items()}
            assert all(v in self.cat_of for v in lop.values()), f"{item['weights']}: lop khong co trong tu vung"
            self._experts.append((xm, lop, float(item["conf"])))

    def _detect_experts(self, frame: np.ndarray) -> list[tuple[str, str, Det, float]]:
        """Mo hinh chuyen gia (vd xe may): NMS rieng, KHONG gop WBF / CLIP voi 40 lop cu (khong lam doi diem cua chung).
        Box >= nguong chuyen gia (chon tren bo dev, P >= 0,8) duoc nang toi min_score cua vai tro -> vao luat hinh hoc."""
        out = []
        for m, lop, conf in self._experts:
            r = m.predict(frame, imgsz=self.cfg["detector"]["imgsz"], conf=conf, classes=sorted(lop), verbose=False,
                          device=self.device)[0]
            for k, s, xy in zip(r.boxes.cls.tolist(), r.boxes.conf.tolist(), r.boxes.xyxyn.tolist()):
                vi = lop[int(k)]
                cat = self.cat_of[vi]
                s = max(float(s), self.g["min_score"].get(cat, 0.0))
                out.append((vi, cat, Det(0, *map(float, xy), s), s))
        return out

    def _raw(self, model, frame: np.ndarray, conf: float, name_of) -> list[tuple[str, str, Det, float]]:
        """Du doan 1 mo hinh -> NMS theo lop (.5) + bo trung khac lop (dedupe_iou) — giong cach cham o docs/32."""
        import torch
        import torchvision
        d = self.cfg["detector"]
        r = model.predict(frame, imgsz=d["imgsz"], conf=conf, verbose=False, device=self.device)[0]
        if not len(r.boxes):
            return []
        xy, sc = r.boxes.xyxyn.float().cpu(), r.boxes.conf.float().cpu()
        vis = [name_of(int(k)) for k in r.boxes.cls.tolist()]
        labs = sorted(set(vis))
        keep = torchvision.ops.batched_nms(xy, sc, torch.tensor([labs.index(v) for v in vis]), 0.5).tolist()
        out: list[tuple[str, str, Det, float]] = []
        for i in sorted(keep, key=lambda i: -float(sc[i])):
            b = Det(0, *map(float, xy[i].tolist()), float(sc[i]))
            if any(_inter(b, o[2]) / max(b.area + o[2].area - _inter(b, o[2]), 1e-9) > d.get("dedupe_iou", 0.7) for o in out):
                continue
            out.append((vis[i], self.cat_of[vis[i]], b, float(sc[i])))
        return out

    def _detect_ensemble(self, frame: np.ndarray) -> list[tuple[str, str, Det, float]]:
        """GOP mo hinh tu vung mo + cac mo hinh lop dong (docs/32): moi mo hinh -> xac minh CLIP -> WBF theo lop -> nhan diem."""
        e = self.cfg["detector"]["ensemble"]
        voc = self.voc_main
        lists = [self.verify(frame, self._raw(self._model, frame, e["conf"], lambda k: self.meta[self._model.names[k]][0]))]
        ws = [float(e.get("main_w", 1.0))]
        for m, w in self._extra:
            lists.append(self.verify(frame, self._raw(m, frame, e["conf"], lambda k: voc[k]["vi"])))
            ws.append(w)
        clusters: list[dict[str, Any]] = []
        allb = sorted([(it, k) for k, lst in enumerate(lists) for it in lst], key=lambda x: -x[0][3])
        for (vi, _, b, s, _), k in allb:
            for c in clusters:
                cb = c["box"]
                if c["vi"] == vi and _inter(cb, b) / max(cb.area + b.area - _inter(cb, b), 1e-9) >= e["iou"]:
                    c["m"].append((b, s, k))
                    tw = sum(ss * ws[kk] for _, ss, kk in c["m"])
                    c["box"] = Det(0, *[sum(getattr(bb, a) * ss * ws[kk] for bb, ss, kk in c["m"]) / tw
                                        for a in ("x1", "y1", "x2", "y2")])
                    break
            else:
                clusters.append({"vi": vi, "box": Det(0, b.x1, b.y1, b.x2, b.y2), "m": [(b, s, k)]})
        out = []
        for c in clusters:
            best: dict[int, float] = {}
            for _, s, k in c["m"]:
                best[k] = max(best.get(k, 0.0), s)
            # AN TOAN (19/10, video 03/12: mo hinh mo phong tuong tuong "nen" trong phong toi -> C1 lam cham NGUY HIEM 3,2 s):
            # vat NGUON LUA HOP LE (co the chan bao dong) chi nhan khi mo hinh GOC (k = 0) cung thay.
            if e.get("source_needs_main", True) and self.cat_of[c["vi"]] in SOURCE_CATS and 0 not in best:
                continue
            s = min(1.0, sum(ws[k] * v for k, v in best.items()) / sum(ws) * e["scale"])
            # KHONG LAM YEU mo hinh goc (19/10, 03/12: "tui nilon" chi mo hinh goc thay, trung binh 3 mo hinh ha diem duoi nguong
            # -> mat ngu canh "tren vat de chay" -> NGUY HIEM cham 3,2 s): box mo hinh goc thay giu toi thieu diem goc.
            if e.get("keep_main_score", True) and 0 in best:
                s = max(s, best[0])
            cb = c["box"]
            out.append((c["vi"], self.cat_of[c["vi"]], Det(0, cb.x1, cb.y1, cb.x2, cb.y2, s), s))
        return out

    def detect(self, frame: np.ndarray) -> list[tuple[str, str, Det, float]]:
        import time
        if self._model is None:
            self._load()
        d = self.cfg["detector"]
        t0 = time.time()
        if d.get("ensemble", {}).get("enabled"):
            out = self._detect_ensemble(frame) + self._detect_experts(frame)
            self.ms.append((time.time() - t0) * 1000)
            self.n_calls += 1
            return out
        r = self._model.predict(frame, imgsz=d["imgsz"], conf=d["conf"], verbose=False, device=self.device)[0]
        self.ms.append((time.time() - t0) * 1000)
        self.n_calls += 1
        out: list[tuple[str, str, Det, float]] = []
        cand = sorted(zip(r.boxes.cls.tolist(), r.boxes.conf.tolist(), r.boxes.xyxyn.tolist()), key=lambda c: -c[1])
        for k, s, xy in cand:  # box trung (IoU > dedupe_iou) mang nhan khac -> chi giu nhan diem cao nhat
            b = Det(int(k), *map(float, xy), float(s))
            if any(_inter(b, o[2]) / max(b.area + o[2].area - _inter(b, o[2]), 1e-9) > d.get("dedupe_iou", 0.7) for o in out):
                continue
            vi, cat = self.meta[self._model.names[int(k)]]
            out.append((vi, cat, b, float(s)))
        return out + self._detect_experts(frame)

    def verify(self, frame: np.ndarray, dets) -> list[tuple[str, str, Det, float, str]]:
        """Xac minh lan 2 (CLIP tren anh cat) -> (ten, vai tro, box, diem, giu|doi|nghi); tat trong config -> giu nguyen."""
        v = self.cfg.get("verify", {})
        if not v.get("enabled") or not dets:
            return [(vi, cat, b, s, "") for vi, cat, b, s in dets]
        import time
        if self._verifier is None:
            self._verifier = ClipVerifier(v, self.voc_main, self.device)
        H, W = frame.shape[:2]
        big = [i for i, (_, _, b, _) in enumerate(dets) if min((b.x2 - b.x1) * W, (b.y2 - b.y1) * H) >= v["min_px"]]
        if not big:  # anh cat qua nho: CLIP doan bua -> giu nhan detector
            return [(vi, cat, b, s, "") for vi, cat, b, s in dets]
        t0 = time.time()
        probs = dict(zip(big, self._verifier.probs(frame, [dets[i][2] for i in big])))
        self.ms_verify.append((time.time() - t0) * 1000)
        out = []
        for i, (vi, cat, b, s) in enumerate(dets):
            if i not in probs:
                out.append((vi, cat, b, s, ""))
                continue
            nv, nc, ns, tag = fuse_label(vi, cat, s, probs[i], self.cat_of, v)
            self.relabels.append((vi, nv, tag))
            out.append((nv, nc, b, ns, tag))
        return out

    def _update_map(self, t: float, frame: np.ndarray, dets, fire_boxes: Sequence[Det]):
        new = []
        for vi, cat, box, s in dets:
            if any(_inter(box, f) / max(box.area, 1e-9) >= self.g["fire_overlap_reject"] or
                   _inter(box, f) / max(f.area, 1e-9) >= 0.5 for f in fire_boxes):
                continue  # chong len lua -> co the chinh la ngon lua bi goi nham ten
            best = None
            for o in self.objects:  # khop theo nhan GOC cua detector -> vat da xac minh khong phai xac minh lai
                if (o.det_name or o.name) == vi and _inter(o.box, box) / max(min(o.box.area, box.area), 1e-9) >= 0.5:
                    best = o
                    break
            if best:
                best.box, best.last_t, best.n_seen = box, t, best.n_seen + 1
                if best.verify in ("", "giu"):  # diem cua nhan CLIP (doi / nghi) khong cap nhat bang diem detector
                    best.score = max(best.score * 0.9, s)
            else:
                new.append((vi, cat, box, s))
        ens = self.cfg["detector"].get("ensemble", {}).get("enabled")  # che do gop: moi mo hinh da xac minh CLIP truoc khi gop
        verified = [(vi, cat, box, s, "gop") for vi, cat, box, s in new] if ens else self.verify(frame, new)
        for (vi, _, _, _), (nv, nc, box, ns, tag) in zip(new, verified):
            self.objects.append(Obj(nv, nc, box, ns, t, t, det_name=vi, verify=tag))
        self.objects = [o for o in self.objects if t - o.last_t <= self.tm["keep_s"]]

    def __call__(self, t: float, frame: np.ndarray, tracks: Sequence[Any]):
        tv = self._get_tv()
        if tv is not None:  # bo xac minh hoc: moi vet dang thay, doc lap voi lich ban do do vat
            tv(t, frame, tracks)
        # chi vet lua DA XAC NHAN: nen thap san tu dau video (vet chua xac nhan) van duoc ghi vao ban do o khung dau
        fires = [tr.box for tr in tracks if tr.state in ("visible", "hidden")]
        hot = [tr for tr in tracks if tr.state in ("visible", "hidden") and tr.max_level >= 2]
        if not hot:
            if t - self.last_refresh >= self.tm["refresh_s"]:
                self._update_map(t, frame, self.detect(frame), fires)
                self.last_refresh = t
            return
        due = [tr for tr in hot if t - getattr(tr, "ctx_t", -1e9) >= self.tm["event_every_s"]]
        if not due:
            return
        self._update_map(t, frame, self.detect(frame), fires)  # vat moi thay, KHONG chong len lua (vd rem phia tren)
        objs = self.all_objects
        for tr in due:
            tr.ctx_t = t
            tr.context = context_vars(tr.box, objs, self.g, self.w)
