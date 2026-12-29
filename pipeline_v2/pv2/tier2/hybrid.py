"""Tier 2 KET HOP (docs/30, 15/10/2026) — loc bao gia + bat lua bi che, nguong Tier 1 = 0,03.

Ghep hai thiet ke:
- Cua nhom (`fire_track.py`): bam kieu ByteTrack — box diem thap NOI DAI vet da co; vet da xac nhan duoc giu khi mat box.
- Cua thanh vien khac (`21_thiet_ke_tier2.md`): 4 dac trung hanh vi (kich thuoc, doi hinh dang, lon len, dao dong anh sang
  ca canh) + logic mo Mamdani R1-R11 / K1-K4.
Them (docs/30): R0 duong nhanh; N1-N3 chan nhieu bang UC CHE (s <- min(s, 1 - muy_N)); H1-H3 cho vet BI CHE; 4 muc
An toan / Theo doi / Nghi ngo / Nguy hiem; muc camera chot Nguy hiem, giu Nghi ngo 60 s.

Khong phu thuoc YOLO: `HybridTier2.update(t, frame_bgr, dets, fg_mask)` — dets la `Det` toa do chuan hoa, fg_mask la mat na
tien canh MOG2 (Tier 0, `Mog2Gate.last_fg`) hoac None. Moi nguong nam o `configs/tier2_hybrid.yaml`.
"""
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import cv2
import numpy as np
import yaml

from ..common.boxes import Det, iou
from ..data.ir_utils import is_ir_frame
from .fuzzy import membership

AN_TOAN, THEO_DOI, NGHI_NGO, NGUY_HIEM = 0, 1, 2, 3
LEVEL_NAME = {AN_TOAN: "an_toan", THEO_DOI: "theo_doi", NGHI_NGO: "nghi_ngo", NGUY_HIEM: "nguy_hiem"}
LEVEL_VI = {AN_TOAN: "AN TOÀN", THEO_DOI: "THEO DÕI", NGHI_NGO: "NGHI NGỜ", NGUY_HIEM: "NGUY HIỂM"}
WORK_W = 640  # anh lam viec cho mat na vung sang / do sang


def _chan_max_min(img: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """= (img.max(axis=2), img.min(axis=2)), giong het tung diem anh (uint8), bang OpenCV. 27/11: numpy rut gon tren truc mau
    dai 3 rat cham (~10 ms/lan voi anh 640x1138) — Tier 2 chiem ~40 % thoi gian moi khung chi vi 3 phep nay."""
    if img.ndim != 3 or img.shape[2] != 3:
        return img.max(axis=2), img.min(axis=2)
    b, g, r = cv2.split(img)
    return cv2.max(cv2.max(b, g), r), cv2.min(cv2.min(b, g), r)


def load_cfg(path: str | Path | None = None) -> dict[str, Any]:
    p = Path(path) if path else Path(__file__).resolve().parents[2] / "configs" / "tier2_hybrid.yaml"
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def _grow(d: Det, k: float) -> Det:
    cx, cy, w, h = (d.x1 + d.x2) / 2, (d.y1 + d.y2) / 2, (d.x2 - d.x1) * k, (d.y2 - d.y1) * k
    return Det(d.cls, cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, d.score)


def _roi(d: Det, shape: tuple[int, int], k: float = 1.0) -> tuple[slice, slice]:
    g = _grow(d, k) if k != 1.0 else d
    h, w = shape
    x1, x2 = int(np.clip(g.x1 * w, 0, w - 1)), int(np.clip(math.ceil(g.x2 * w), 1, w))
    y1, y2 = int(np.clip(g.y1 * h, 0, h - 1)), int(np.clip(math.ceil(g.y2 * h), 1, h))
    return slice(y1, max(y1 + 1, y2)), slice(x1, max(x1 + 1, x2))


def _cover(a: Det, b: Det) -> float:
    """Dien tich giao / dien tich box NHO hon — 1 box nam gon trong box kia -> 1."""
    ix = max(0.0, min(a.x2, b.x2) - max(a.x1, b.x1))
    iy = max(0.0, min(a.y2, b.y2) - max(a.y1, b.y1))
    small = min(a.area, b.area)
    return ix * iy / small if small > 0 else 0.0


def _detrended_cv(vals: Sequence[float]) -> float:
    """std(y - xu huong tuyen tinh) / mean * 100 — dao dong anh sang (ban fuzzy muc 5.4)."""
    y = np.asarray(vals, dtype=np.float64)
    if len(y) < 4 or y.mean() <= 1e-6:
        return 0.0
    x = np.arange(len(y))
    a, b = np.polyfit(x, y, 1)
    return float(np.std(y - (a * x + b)) / y.mean() * 100)


@dataclass
class Sample:
    t: float
    has_box: bool
    area: float = 0.0
    score: float = 0.0
    shape: float | None = None
    fg: float = 0.0
    core: float = 0.0
    region_y: float = 0.0
    change: bool = False
    mau: tuple[float, float] | None = None  # (ti le diem anh lua, ti le diem anh xam) trong box; None = khung IR / khong box


@dataclass
class HTrack:
    tid: int
    cls: int
    box: Det
    born: float
    last_box_t: float
    hits: list[float] = field(default_factory=list)
    confirmed_at: float | None = None
    state: str = "tentative"  # tentative | visible | hidden | closed
    samples: deque = field(default_factory=lambda: deque(maxlen=2400))
    base_area: float | None = None
    max_growth: float = 0.0
    risk: float | None = None
    level: int = THEO_DOI
    max_level: int = THEO_DOI
    danger_since: float | None = None
    hidden_since: float | None = None
    last_decay: float | None = None
    last_eval: float = -1e9
    features: dict[str, float] = field(default_factory=dict)
    fired: list[tuple[str, float, float]] = field(default_factory=list)  # (luat, suc manh, sau uc che)
    noise: list[tuple[str, float]] = field(default_factory=list)
    reason: str = ""
    rule_set: str = "fire"
    context: dict[str, Any] = field(default_factory=dict)  # Tier 3 (pv2/tier3/context.py): hop_le, bat_thuong, lan, vuot_nguon, ...
    ctx_t: float = -1e9
    xm: float | None = None  # AUTO2 18/11: diem bo xac minh hoc (Tier 3 track_verify), TB 3 anh cat gan nhat
    xm_t: float = -1e9
    xm_hist: list[float] = field(default_factory=list)


@dataclass
class Decision:
    t: float
    level: int            # muc tuc thoi cua camera = max muc cac vet
    latched: int          # muc sau chot (Nguy hiem chot, Nghi ngo giu)
    tracks: list[HTrack]
    first: dict[str, float | None]
    mode: str


class FuzzyEngine:
    """Mamdani + uc che (docs/30 muc 4). Dung lai `membership` cua pv2/tier2/fuzzy.py."""

    def __init__(self, cfg: dict[str, Any], fallback: float):
        self.inputs, self.output = cfg["inputs"], cfg["output"]
        self.rules = {"fire": cfg["rules_fire"], "smoke": cfg["rules_smoke"]}
        self.noise_rules = cfg["rules_noise"]
        self.fallback = fallback
        self.universe = np.linspace(0, 100, 501)
        self._hi: dict[tuple[str, str], float] = {}
        for r in self.rules["fire"] + self.rules["smoke"] + self.noise_rules:
            for var, term in r["if"].items():
                self._params(var, term, "mau")  # bao loi som neu luat tham chieu tap khong ton tai

    def _params(self, var: str, term: str, mode: str) -> list[float]:
        v = self.inputs[var]
        if "mau" in v and "ir" in v:  # ham thuoc theo che do camera: doi_hinh_dang; AUTO2 IR10 (20/11): moi bien co khoi mau + ir
            v = v["ir" if mode == "ir" else "mau"]
        if term not in v:
            raise ValueError(f"Luat tham chieu tap khong ton tai: {var}={term}")
        return v[term]

    # Bien thieu = 0 (bien ngu canh Tier 3 khi tat Tier 3), TRU xac_minh: thieu = 0,5 trung tinh — 0 se kich N7 (uc che moi vet)
    MISSING = {"xac_minh": 0.5}

    def _upper(self, var: str, mode: str) -> float:
        """Goc lon nhat cua moi tap mo cua bien (theo che do camera)."""
        key = (var, mode)
        if key not in self._hi:
            v = self.inputs[var]
            if "mau" in v and "ir" in v:
                v = v["ir" if mode == "ir" else "mau"]
            self._hi[key] = max(p for term in v.values() for p in term)
        return self._hi[key]

    def _strength(self, cond: dict[str, str], x: dict[str, float], mode: str) -> float:
        # 27/11 (nhan xet giang vien): kep TREN gia tri do ve goc lon nhat cua bien — vuot goc cuoi (vd lon_len > 10,
        # dao_dong_canh > 100 %) giu muc thuoc 1 o tap ngoai cung thay vi roi ve 0 o moi tap (nhu MamdaniSystem trong fuzzy.py).
        # Khong kep duoi: moi dac trung >= 0, va kep duoi se doi tap vai trai a = b > 0.
        return min(float(membership(min(x.get(var, self.MISSING.get(var, 0.0)), self._upper(var, mode)), self._params(var, term, mode)))
                   for var, term in cond.items())

    def _defuzz(self, agg: np.ndarray, any_fired: bool, mu_n: float) -> float:
        if agg.sum() > 0:
            return float((agg * self.universe).sum() / agg.sum())
        if any_fired or mu_n > 0:
            return 15.0  # moi luat day rui ro len deu bi uc che -> Theo doi
        return float(self.fallback)  # khong luat nao kich hoat: khong bo qua am tham (ban fuzzy)

    @staticmethod
    def _noise_applies(r: dict[str, Any], x: dict[str, float], rule_set: str, mode: str) -> bool:
        """Luat N co `chi_mau: true` (N5/N6 mau, 17/11) TAT o che do hong ngoai va khi thieu dac trung mau;
        `bo_luat` gioi han luat cho bo luat lua / khoi."""
        if r.get("bo_luat") and r["bo_luat"] != rule_set:
            return False
        if r.get("chi_mau") and (mode == "ir" or any(v not in x for v in r["if"])):
            return False
        return True

    def infer(self, x: dict[str, float], rule_set: str, mode: str):
        """Luat NGU CANH (tham chieu bien Tier 3) chi duoc NANG rui ro. Mamdani lay trong tam nen luat C2 (-> nghi_ngo) kich hoat
        canh R8 (-> nguy_hiem) KEO rui ro xuong (kiem dinh 15/10, 03/02: 81 -> 66d, Nguy hiem tre 19 s) -> rui ro = max(chi luat
        co ban, ca luat ngu canh). Ngu canh chi HA rui ro qua uc che C1 (nhom N, tac dong ca hai)."""
        noise = [(r["id"], self._strength(r["if"], x, mode)) for r in self.noise_rules
                 if self._noise_applies(r, x, rule_set, mode)]
        mu_n = max([s for _, s in noise] + [0.0])
        agg, agg_base = np.zeros_like(self.universe), np.zeros_like(self.universe)
        fired, base_fired, ctx_fired = [], False, False
        for r in self.rules[rule_set]:
            s = self._strength(r["if"], x, mode)
            if s <= 0:
                continue
            s_eff = s if r["then"] == "an_toan" else min(s, 1.0 - mu_n)
            fired.append((r["id"], s, s_eff))
            is_ctx = any(v in CTX_VARS for v in r["if"])
            ctx_fired |= is_ctx
            base_fired |= not is_ctx
            if s_eff > 0:
                m = np.minimum(s_eff, membership(self.universe, self.output[r["then"]]))
                agg = np.maximum(agg, m)
                if not is_ctx:
                    agg_base = np.maximum(agg_base, m)
        risk = self._defuzz(agg, bool(fired), mu_n)
        if ctx_fired:
            risk = max(risk, self._defuzz(agg_base, base_fired, mu_n))
        return risk, sorted(fired, key=lambda f: -f[2]), sorted([n for n in noise if n[1] > 0], key=lambda n: -n[1])


CTX_VARS = ("hop_le", "bat_thuong", "lan", "vuot_nguon")  # 0 khi khong co Tier 3 -> luat C khong kich hoat


class HybridTier2:
    def __init__(self, cfg: dict[str, Any] | None = None, context=None):
        """`context`: tuy chon, vd `pv2.tier3.context.ContextModule` — goi(t, frame, tracks) gan `tr.context` (docs/31)."""
        self.context = context
        cfg = cfg or load_cfg()
        self.c_tr, self.c_ft, self.c_dc, self.c_h = cfg["track"], cfg["features"], cfg["decision"], cfg["fuzzy"]["hidden"]
        self.c_mau = self.c_ft.get("mau")  # 17/11: dac trung mau (chi anh mau); thieu muc nay -> khong tinh
        self._masks = None
        self.engine = FuzzyEngine(cfg["fuzzy"], self.c_dc["fallback_risk"])
        self.use_xm = "xac_minh" in cfg["fuzzy"]["inputs"]  # luat N7: chua co diem -> 0,5 trung tinh (thieu bien = 0 -> uc che nham)
        self.tracks: list[HTrack] = []
        self._next = 0
        self.scene: deque = deque(maxlen=4000)  # (t, y, change, mode_ir, area_fire, area_smoke, nhay_sang)
        self.use_chop = "chop_canh" in cfg["fuzzy"]["inputs"]  # 1.2 (02/12, HD1): bien "ca khung chop" cho luat N8
        self._jump = False
        self.prev_bright: np.ndarray | None = None
        self.prev_y: float | None = None
        self.prev_mode: str | None = None
        self.change_until = -1.0
        self.mode = "mau"
        self.latched, self.latched_at, self.susp_until = AN_TOAN, None, -1.0
        self.first: dict[str, float | None] = {"theo_doi": None, "nghi_ngo": None, "nguy_hiem": None}

    # ------------------------------------------------------------------ canh
    def _color_masks(self, work: np.ndarray, ir: bool, mx: np.ndarray | None = None, mn: np.ndarray | None = None):
        """Mat na diem anh LUA (do-cam-vang, bao hoa, sang) va XAM (do dam mau thap) — None voi khung IR / thieu cau hinh.
        mx / mn: max / min theo truc mau da tinh o _scene (27/11: tinh 1 lan, dung chung)."""
        m = self.c_mau
        if not m or ir or work.ndim != 3:
            return None
        h, s, v = cv2.split(cv2.cvtColor(work, cv2.COLOR_BGR2HSV))
        fire = ((h <= m["lua_h_max"]) | (h >= m["lua_h_min2"])) & (s >= m["lua_s_min"]) & (v >= m["lua_v_min"])
        if mx is None or mn is None:
            mx, mn = _chan_max_min(work)
        chroma = mx.astype(np.int16) - mn.astype(np.int16)
        return fire, chroma <= m["xam_chroma_max"]

    def _scene(self, t: float, frame: np.ndarray):
        h, w = frame.shape[:2]
        work = cv2.resize(frame, (WORK_W, max(1, int(round(h * WORK_W / w)))), interpolation=cv2.INTER_AREA) if w != WORK_W else frame
        gray = cv2.cvtColor(work, cv2.COLOR_BGR2GRAY) if work.ndim == 3 else work
        mx, mn = _chan_max_min(work) if work.ndim == 3 else (work, work)
        bright = mx >= self.c_ft["bright_thr"]
        y = float(gray.mean())
        ir = is_ir_frame(work)
        self._masks = self._color_masks(work, ir, mx, mn)
        votes = [s[3] for s in self.scene if t - s[0] <= 2.0] + [ir]
        mode = "ir" if sum(votes) * 2 > len(votes) else "mau"
        self._jump = self.prev_y is not None and abs(y - self.prev_y) > self.c_ft["scene_jump"]  # ca khung nhay sang (HD1)
        if self._jump or (self.prev_mode and mode != self.prev_mode):
            self.change_until = t + 1.0
        self.prev_y, self.prev_mode, self.mode = y, mode, mode
        return gray, bright, y, ir, t <= self.change_until

    # ------------------------------------------------------------------ lien ket vet
    def _associate(self, t: float, dets: Sequence[Det], shape_wh: tuple[int, int]) -> dict[int, Det]:
        W, H = shape_wh
        c = self.c_tr
        matched: dict[int, Det] = {}
        live = [tr for tr in self.tracks if tr.state != "closed"]
        kept: list[Det] = []  # NMS theo lop: YOLO26 end-to-end o conf 0.03 tra nhieu box gan trung
        for d in sorted((d for d in dets if d.score >= c["link"] and d.cls in (0, 1)), key=lambda d: -d.score):
            if all(k.cls != d.cls or iou(k, d) <= 0.5 for k in kept):
                kept.append(d)
        for d in kept:
            best, best_v = None, -1.0
            for tr in live:
                if tr.cls != d.cls or tr.tid in matched:
                    continue
                v = iou(_grow(tr.box, c["expand"]), d)
                dc = math.hypot(((tr.box.x1 + tr.box.x2) - (d.x1 + d.x2)) / 2 * W, ((tr.box.y1 + tr.box.y2) - (d.y1 + d.y2)) / 2 * H)
                side = max((tr.box.x2 - tr.box.x1) * W, (tr.box.y2 - tr.box.y1) * H, 1.0)
                if v >= c["match_iou"] or dc < c["center_k"] * side:
                    score = v if v >= c["match_iou"] else 0.5 * (1 - dc / (c["center_k"] * side)) * c["match_iou"]
                    if score > best_v:
                        best, best_v = tr, score
            open_thr = c["open_fire"] if d.cls == 0 else c["open_smoke"]
            if best is not None:
                k = c["smooth"]
                b = best.box
                best.box = Det(d.cls, k * d.x1 + (1 - k) * b.x1, k * d.y1 + (1 - k) * b.y1, k * d.x2 + (1 - k) * b.x2,
                               k * d.y2 + (1 - k) * b.y2, d.score)
                best.last_box_t = t
                if d.score >= open_thr:
                    best.hits.append(t)
                matched[best.tid] = d
            elif d.score >= open_thr and not any(o.cls == d.cls and _cover(o.box, d) >= 0.6 for o in live):
                # box nam chong len vet dang co (phan khac cua cung dam chay) -> khong mo vet moi
                tr = HTrack(self._next, d.cls, d, born=t, last_box_t=t, hits=[t])
                self._next += 1
                self.tracks.append(tr)
                live.append(tr)
                matched[tr.tid] = d
        return matched

    # ------------------------------------------------------------------ dac trung
    def _features(self, tr: HTrack, t: float) -> dict[str, float] | None:
        win = [s for s in tr.samples if t - s.t <= self.c_ft["window_s"] and not s.change]
        boxed = [s for s in win if s.has_box]
        if not boxed:
            return None
        area_now = float(np.median([s.area for s in boxed]))
        if tr.base_area is None and t - tr.confirmed_at >= self.c_ft["window_s"]:
            first = [s.area for s in tr.samples if s.has_box and tr.confirmed_at <= s.t <= tr.confirmed_at + self.c_ft["window_s"]]
            tr.base_area = float(np.median(first)) if first else None
        if tr.base_area:
            tr.max_growth = max(tr.max_growth, max(0.0, math.log2(max(area_now, 1e-9) / max(tr.base_area, 1e-9))))
        col = 4 if tr.cls == 0 else 5
        now_tot = [s[col] for s in self.scene if t - s[0] <= self.c_ft["window_s"]]
        lag = self.c_ft["scene_growth_lag_s"]
        old_tot = [s[col] for s in self.scene if lag <= t - s[0] <= lag + self.c_ft["window_s"]]
        scene_growth = 0.0
        if now_tot and old_tot and np.median(old_tot) > 0:
            scene_growth = max(0.0, math.log2(max(np.median(now_tot), 1e-9) / np.median(old_tot)))
        shapes = [s.shape for s in boxed if s.shape is not None]
        ys = [s[1] for s in self.scene if t - s[0] <= self.c_ft["window_s"] and not s[2]]
        f = {"kich_thuoc": area_now * 100, "doi_hinh_dang": float(np.median(shapes)) if shapes else 0.0,
             "lon_len": max(tr.max_growth, scene_growth), "dao_dong_canh": _detrended_cv(ys),
             "diem_yolo": max(s.score for s in boxed), "tien_canh": float(np.median([s.fg for s in boxed])),
             "tuoi": t - tr.confirmed_at, "loi_sang": float(np.median([s.core for s in boxed]))}
        if self.use_chop:  # 1.2 (02/12, HD1): ti le cap khung lien tiep trong cua so co ca khung nhay sang > scene_jump (den chop)
            win_s = [s for s in self.scene if t - s[0] <= self.c_ft.get("chop_window_s", self.c_ft["window_s"])]
            f["chop_canh"] = sum(1 for s in win_s if len(s) > 6 and s[6]) / max(1, len(win_s))
        mau = [s.mau for s in boxed if s.mau is not None]
        if self.c_mau and len(mau) >= self.c_mau["min_mau"]:  # chi khi du mau ANH MAU; khung IR khong dong gop
            f["mau_lua"] = float(np.median([m[0] for m in mau]))
            f["mau_khoi"] = float(np.median([m[1] for m in mau]))
        return f

    def _set_level_from_risk(self, tr: HTrack, t: float):
        dc = self.c_dc
        if tr.risk is None:
            tr.level = THEO_DOI
            return
        if tr.risk > dc["danger_min"]:
            tr.danger_since = t if tr.danger_since is None else tr.danger_since
            tr.level = NGUY_HIEM if t - tr.danger_since >= dc["danger_confirm_s"] else NGHI_NGO
        else:
            tr.danger_since = None
            tr.level = NGHI_NGO if tr.risk > dc["watch_max"] else THEO_DOI

    def _hidden(self, tr: HTrack, t: float):
        c, h = self.c_tr, self.c_h
        if tr.max_level < NGHI_NGO:  # vet chua tung dang ngai: dong sau hold_s
            tr.level = THEO_DOI
            tr.reason = "bị che (chưa từng ≥ Nghi ngờ)"
            if t - tr.last_box_t > c["hold_s"]:
                tr.state = "closed"
            return
        ys = [s.region_y for s in tr.samples if t - s.t <= self.c_ft["window_s"] and not s.change]
        g = _detrended_cv(ys)
        mu_g = float(membership(g, h["gian_tiep_cao"]))
        smoke_near = False
        reg = _grow(tr.box, self.c_ft["indirect_grow"])
        for o in self.tracks:
            if o.cls == 1 and o.state == "visible" and o.features.get("lon_len", 0) >= h["khoi_gan_lon_len"]:
                cx, cy = (o.box.x1 + o.box.x2) / 2, (o.box.y1 + o.box.y2) / 2
                smoke_near |= reg.x1 <= cx <= reg.x2 and reg.y1 <= cy <= reg.y2
        dur = t - tr.hidden_since
        tr.features = {**tr.features, "gian_tiep": g}
        if smoke_near:
            tr.level, tr.reason = NGUY_HIEM, f"H2: bị che {dur:.0f}s, khói gần đang lớn"
        elif mu_g >= 0.5 and dur <= c["hidden_max_s"]:
            tr.reason = f"H1: bị che {dur:.0f}s, ánh lửa hắt {g:.1f}% -> giữ mức"
        else:
            if tr.last_decay is None:
                tr.last_decay = tr.hidden_since
            if t - tr.last_decay >= c["hold_s"]:
                tr.last_decay = t
                if tr.level <= THEO_DOI:
                    tr.state = "closed"
                tr.level = max(THEO_DOI, tr.level - 1)
            tr.reason = f"H3: bị che {dur:.0f}s, không bằng chứng -> hạ dần"

    def _merge(self):
        """Gop vet cung lop chong nhau (>= 60% box nho nam trong box lon): giu vet CU, mang theo muc cao nhat."""
        live = sorted((tr for tr in self.tracks if tr.state in ("visible", "hidden")), key=lambda tr: tr.tid)
        for i, a in enumerate(live):
            if a.state == "closed":
                continue
            for b in live[i + 1:]:
                if b.state == "closed" or b.cls != a.cls or _cover(a.box, b.box) < 0.6:
                    continue
                a.max_level = max(a.max_level, b.max_level)
                if b.level > a.level:
                    a.level, a.risk, a.reason, a.fired, a.noise = b.level, b.risk, b.reason, b.fired, b.noise
                if b.danger_since is not None:
                    a.danger_since = b.danger_since if a.danger_since is None else min(a.danger_since, b.danger_since)
                if b.last_box_t > a.last_box_t:
                    a.box, a.last_box_t = b.box, b.last_box_t
                b.state = "closed"

    # ------------------------------------------------------------------ cap nhat 1 khung
    def update(self, t: float, frame: np.ndarray, dets: Sequence[Det], fg_mask: np.ndarray | None = None) -> Decision:
        gray, bright, y, ir, change = self._scene(t, frame)
        Hh, Ww = gray.shape
        matched = self._associate(t, dets, (Ww, Hh))
        c = self.c_tr
        area_fire = sum(d.area for d in dets if d.cls == 0 and d.score >= c["link"])
        area_smoke = sum(d.area for d in dets if d.cls == 1 and d.score >= c["link"])
        self.scene.append((t, y, change, ir, area_fire, area_smoke, self._jump))
        for tr in self.tracks:
            if tr.state == "closed":
                continue
            tr.hits = [x for x in tr.hits if t - x <= c["confirm_s"]]
            if tr.state == "tentative":
                if len(tr.hits) >= c["confirm_n"]:
                    tr.state, tr.confirmed_at = "visible", t
                    self.first["theo_doi"] = self.first["theo_doi"] if self.first["theo_doi"] is not None else t
                elif t - tr.last_box_t > c["tent_drop_s"]:
                    tr.state = "closed"
                    continue
                else:
                    continue
            # vet da xac nhan: mau cho dac trung
            d = matched.get(tr.tid)
            sy, sx = _roi(tr.box, (Hh, Ww), self.c_ft["indirect_grow"])
            smp = Sample(t, d is not None, region_y=float(gray[sy, sx].mean()), change=change)
            if d is not None:
                smp.area, smp.score = d.area, d.score
                ry, rx = _roi(d, (Hh, Ww), 1 + self.c_ft["roi_grow"])
                if self.prev_bright is not None:
                    a, b = bright[ry, rx], self.prev_bright[ry, rx]
                    uni = np.logical_or(a, b).sum()
                    smp.shape = None if uni == 0 else float(1 - np.logical_and(a, b).sum() / uni)
                by, bx = _roi(d, (Hh, Ww))
                smp.core = float(bright[by, bx].mean())
                if self._masks is not None and bright[by, bx].size:
                    smp.mau = (float(self._masks[0][by, bx].mean()), float(self._masks[1][by, bx].mean()))
                if fg_mask is not None:
                    fy, fx = _roi(d, fg_mask.shape[:2])
                    smp.fg = float(np.asarray(fg_mask[fy, fx], dtype=bool).mean())
            tr.samples.append(smp)
            if t - tr.last_box_t <= c["visible_gap_s"]:
                tr.state, tr.hidden_since, tr.last_decay = "visible", None, None
            elif tr.state != "hidden":
                tr.state, tr.hidden_since = "hidden", t
            if t - tr.last_eval < self.c_ft["eval_every_s"]:
                continue
            tr.last_eval = t
            if tr.state == "hidden":
                self._hidden(tr, t)
            elif t - tr.confirmed_at >= self.c_ft["min_data_s"]:
                f = self._features(tr, t)
                if f is not None:
                    f.update({k: float(tr.context.get(k, 0.0)) for k in CTX_VARS})
                    if self.use_xm:
                        f["xac_minh"] = 0.5 if tr.xm is None else float(tr.xm)
                    tr.features = f
                    rs = "fire" if tr.cls == 0 or (self.mode == "ir" and f["loi_sang"] >= self.c_ft["ir_core_fire"]) else "smoke"
                    tr.rule_set = rs
                    tr.risk, tr.fired, tr.noise = self.engine.infer(f, rs, self.mode)
                    self._set_level_from_risk(tr, t)
                    top = ", ".join(f"{i}" for i, s, se in tr.fired if se > 0.05)[:40] or "-"
                    nz = (" | chặn " + ",".join(f"{i}:{s:.2f}" for i, s in tr.noise[:2])) if tr.noise else ""
                    tr.reason = f"{tr.risk:.0f}đ {top}{nz}"
            tr.max_level = max(tr.max_level, tr.level)
        self.prev_bright = bright
        self._merge()
        if self.context is not None:  # Tier 3: ngu canh dung o lan cham diem ke tiep (<= eval_every_s)
            self.context(t, frame, self.tracks)
        self.tracks = [tr for tr in self.tracks if not (tr.state == "closed" and t - tr.last_box_t > 10)]
        active = [tr for tr in self.tracks if tr.state in ("visible", "hidden")]
        level = max([tr.level for tr in active] + [AN_TOAN])
        if level == NGUY_HIEM and self.first["nguy_hiem"] is None:
            self.first["nguy_hiem"] = t
        if level >= NGHI_NGO and self.first["nghi_ngo"] is None:
            self.first["nghi_ngo"] = t
        # chot: Nguy hiem chot; Nghi ngo giu suspicious_hold_s
        if self.latched == NGUY_HIEM:
            pass
        elif level == NGUY_HIEM:
            self.latched, self.latched_at = NGUY_HIEM, t
        elif level == NGHI_NGO:
            self.latched, self.susp_until = NGHI_NGO, t + self.c_dc["suspicious_hold_s"]
        elif not (self.latched == NGHI_NGO and t <= self.susp_until):
            self.latched = level
        return Decision(t, level, self.latched, active, dict(self.first), self.mode)
