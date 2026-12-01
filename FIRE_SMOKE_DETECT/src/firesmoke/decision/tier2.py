"""Tier 2: danh gia muc nguy hiem theo thoi gian bang logic mo - ghep S2 + S3 + S4.

BUOC: Tier 2 - S5 (thiet ke: docs/21_thiet_ke_tier2.md muc 3, 7)
DUNG TRONG APP: configs/app.yaml -> decision.backend: tier2 (boc them LatchingDecider: chot Nguy hiem)
DEMO: scripts/tier2_demo.py --stage tier2 | compare --video <duong dan>

MOI KHUNG:
    1. SceneState.update      - che do camera, do sang ca khung, vung sang, tong dien tich lua
    2. TrackAssociator.update - noi box thanh vet
    3. FeatureExtractor.observe - doi hinh dang, loi sang, moc dien tich, muc to len
MOI eval_interval_sec (0,5 s), voi moi vet da xac nhan va du 4 s du lieu:
    4. 4 dac trung -> chon bo luat (fire / smoke; vet smoke co loi sang o hong ngoai -> fire)
    5. logic mo -> diem 0..100 -> muc cua vet
    6. CHONG NHIEU: vet danh gia Nguy hiem phai giu LIEN TUC >= danger_confirm_sec (2 s) moi la Nguy hiem;
       trong luc cho = Nghi ngo. Vi sao: Nguy hiem bi CHOT (latch.py) -> 1 cua so nhieu = bao dong vinh vien.
    7. muc cua khung = vet nguy hiem nhat; ly do (tieng Viet) = dac trung + luat cua vet do
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass

import numpy as np

from firesmoke.decision.base import Decision, Level
from firesmoke.detection.yolo_detector import Detection
from firesmoke.fuzzy.inference import FuzzyInferenceEngine, rule_set_for_track
from firesmoke.temporal.features import FeatureExtractor, SceneState, TrackFeatures
from firesmoke.temporal.tracker import TrackAssociator

LEVEL_OF = {"safe": Level.SAFE, "suspicious": Level.SUSPICIOUS, "danger": Level.DANGER}
LEVEL_VN = {Level.SAFE: "An toàn", Level.SUSPICIOUS: "Nghi ngờ", Level.DANGER: "Nguy hiểm"}
TERM_VN = {
    "kich_thuoc": {"nho": "nhỏ", "vua": "cỡ vừa", "lon": "lớn"},
    "doi_hinh_dang": {"on_dinh": "hình dạng ổn định", "bien_dong": "hình dạng chập chờn"},
    "lon_len": {"khong": "không to lên", "dang_lon": "đang to lên"},
    "dao_dong_canh": {"thap": "ánh sáng phòng ổn định", "cao": "cả phòng sáng tối"},
}


@dataclass
class TrackVerdict:
    """Ket luan moi nhat cua 1 vet."""

    track_id: int
    level: Level
    score: float
    rule_set: str
    features: TrackFeatures
    rule_id: str
    memberships: dict
    pending_danger: bool = False   # logic mo noi Nguy hiem nhung chua du 2 s


class Tier2Judge:
    """Tu dac trung cua cac vet -> ket luan tung vet (buoc 4-6). Tach rieng de PHAT LAI tren dac trung da luu
    (scripts/tier2_tune.py, S7) bang DUNG code app dung.

    danger_confirm_scope:
        "track" - CUNG 1 vet phai bi danh gia Nguy hiem lien tuc >= danger_confirm s (S5)
        "frame" - trong khung luc nao cung co IT NHAT 1 vet bi danh gia Nguy hiem, lien tuc >= danger_confirm s
                  (S7: YOLO chap chon lam vet dut -> 'track' dem lai tu dau va bo sot, vd record_20260917_234337)
    """

    def __init__(self, engine: FuzzyInferenceEngine, core_threshold: float = 0.3, danger_confirm: float = 2.0,
                 scope: str = "track"):
        if scope not in ("track", "frame"):
            raise ValueError(f"danger_confirm_scope phai la 'track' hoac 'frame', nhan {scope!r}")
        self.engine = engine
        self.core_threshold = core_threshold
        self.danger_confirm = danger_confirm
        self.scope = scope
        self.reset()

    def reset(self) -> None:
        self.verdicts: dict[int, TrackVerdict] = {}
        self._danger_since: dict[int, float] = {}
        self._frame_danger_since: float | None = None

    def judge(self, t: float, items: list[tuple[int, str, TrackFeatures]]) -> None:
        """items: (id vet, lop YOLO, dac trung) cua MOI vet du dieu kien tai thoi diem t."""
        present = {tid for tid, _, _ in items}
        for tid in [k for k in self.verdicts if k not in present]:
            del self.verdicts[tid]
        for tid in [k for k in self._danger_since if k not in present]:
            del self._danger_since[tid]
        raw = []
        for tid, cls, f in items:
            rs = rule_set_for_track(cls, f.mode, f.loi_sang, self.core_threshold)
            res = self.engine.infer_detail({"kich_thuoc": f.kich_thuoc, "doi_hinh_dang": f.doi_hinh_dang,
                                            "lon_len": f.lon_len, "dao_dong_canh": f.dao_dong_canh},
                                           variant=f.mode, rule_set=rs)
            level = LEVEL_OF[res.label]   # vet khoi: chi len Nguy hiem qua luat co ket luan danger (K4)
            # ly do = luat manh nhat CO KET LUAN TRUNG muc logic mo (muc ra tu trong tam cua moi luat cong lai,
            # vd R1 an toan 0,6 + R2 nghi ngo 0,5 -> Nghi ngo: phai ghi R2, khong ghi R1)
            same = [fr for fr in res.fired if fr.rule.consequent == res.label]
            rid = (same or res.fired)[0].rule.id if res.fired else "-"
            raw.append(TrackVerdict(tid, level, res.score, rs, f, rid, res.memberships))
        # chong nhieu: Nguy hiem phai giu lien tuc >= danger_confirm s
        any_danger = any(v.level is Level.DANGER for v in raw)
        if any_danger:
            if self._frame_danger_since is None:
                self._frame_danger_since = t
        else:
            self._frame_danger_since = None
        for v in raw:
            if v.level is Level.DANGER:
                since = self._danger_since.setdefault(v.track_id, t)
                start = since if self.scope == "track" else self._frame_danger_since
                if t - start < self.danger_confirm - 1e-9:
                    v.level, v.pending_danger = Level.SUSPICIOUS, True
            else:
                self._danger_since.pop(v.track_id, None)
            self.verdicts[v.track_id] = v

    def confirm_elapsed(self, v: TrackVerdict, t: float) -> float:
        start = self._danger_since.get(v.track_id, t) if self.scope == "track" else (self._frame_danger_since or t)
        return t - start

    def worst(self) -> TrackVerdict | None:
        return max(self.verdicts.values(), key=lambda v: (v.level, v.score)) if self.verdicts else None


class Tier2Decider:
    def __init__(self, tier2_cfg: dict, fuzzy_cfg: dict):
        fcfg = tier2_cfg["features"]
        self.assoc = TrackAssociator(**tier2_cfg["tracker"])
        self.scene = SceneState(bright_threshold=fcfg["bright_threshold"], mode_vote_sec=fcfg["mode_vote_sec"],
                                jump_threshold=fcfg["jump_threshold"], transition_sec=fcfg["transition_sec"],
                                keep_sec=fcfg["scene_growth_sec"] + fcfg["window_sec"] + 5)
        self.fx = FeatureExtractor(**fcfg)
        self.judge = Tier2Judge(FuzzyInferenceEngine(fuzzy_cfg),
                                core_threshold=float(tier2_cfg.get("ir_smoke_as_fire_core", 0.3)),
                                danger_confirm=float(tier2_cfg.get("danger_confirm_sec", 2.0)),
                                scope=tier2_cfg.get("danger_confirm_scope", "track"))
        self.window_sec = float(fcfg["window_sec"])
        self.eval_interval = float(tier2_cfg.get("eval_interval_sec", 0.5))
        self.feature_log: list | None = None   # dat = [] de ghi lai dac trung moi lan danh gia (S7 phat lai)
        self.reset()

    @property
    def engine(self) -> FuzzyInferenceEngine:
        return self.judge.engine

    @engine.setter
    def engine(self, value) -> None:
        self.judge.engine = value

    @property
    def danger_confirm(self) -> float:
        return self.judge.danger_confirm

    def reset(self) -> None:
        self.assoc.reset()
        self.scene.reset()
        self.fx.reset()
        self.judge.reset()
        self._last_eval = -math.inf
        self._last_t: float | None = None
        self._level = Level.SAFE
        self._hits: deque = deque()   # (t, co lua, co khoi) - ti le khung co box trong cua so (hien thi)

    # ------------------------------------------------------------------ moi khung
    def update(self, timestamp: float, detections: list[Detection], frame: np.ndarray | None = None) -> Decision | None:
        if frame is None:
            raise ValueError("Tier2Decider can khung hinh (frame) - pipeline phai truyen frame vao update()")
        if self._last_t is not None and timestamp < self._last_t:
            self.reset()  # thoi gian chay lui = nguon moi
        self._last_t = timestamp

        self.scene.update(timestamp, frame, detections)
        tracks = self.assoc.update(timestamp, detections, frame.shape[:2])
        self.fx.observe(timestamp, tracks, self.scene)
        self._hits.append((timestamp, any(d.cls_name == "fire" for d in detections),
                           any(d.cls_name == "smoke" for d in detections)))
        while self._hits[0][0] <= timestamp - self.window_sec:
            self._hits.popleft()

        if timestamp - self._last_eval >= self.eval_interval - 1e-9:
            self._last_eval = timestamp
            self._evaluate(tracks, timestamp)
        return self._decision(tracks, timestamp)

    def _evaluate(self, tracks, t: float) -> None:
        items = []
        for tr in tracks:
            f = self.fx.compute(tr, self.scene, t) if tr.confirmed else None
            if f is not None:
                items.append((tr.id, tr.cls, f))
        if self.feature_log is not None:
            self.feature_log.append((t, items, any(tr.confirmed for tr in tracks)))
        self.judge.judge(t, items)

    def _decision(self, tracks, t: float) -> Decision | None:
        n = len(self._hits)
        fire_ratio = sum(h[1] for h in self._hits) / n
        smoke_ratio = sum(h[2] for h in self._hits) / n
        worst = self.judge.worst()
        if worst is not None:
            level, reason = worst.level, reason_text(worst, t, self.judge)
        elif any(tr.confirmed for tr in tracks):
            return None  # co vung lua/khoi nhung chua du 4 s du lieu - CHUA DU THONG TIN (khac "an toan")
        else:
            level, reason = Level.SAFE, "Không có vùng lửa/khói nào được theo dõi"
        changed = level != self._level
        self._level = level
        return Decision(level, fire_ratio, smoke_ratio, n, changed=changed, reason=reason)

    @property
    def verdicts(self) -> dict[int, TrackVerdict]:
        """Ket luan moi nhat cua tung vet (demo / app hien chi tiet)."""
        return dict(self.judge.verdicts)


def reason_text(v: TrackVerdict, t: float, judge: Tier2Judge) -> str:
    """Ly do bang tieng Viet (app, Telegram): dac trung + luat cua vet nguy hiem nhat."""
    f = v.features
    parts = []
    for var, fmt in (("kich_thuoc", f"{f.kich_thuoc:.1f}% khung"), ("doi_hinh_dang", f"{f.doi_hinh_dang:.2f}"),
                     ("lon_len", f"to ×{2 ** f.lon_len:.1f}"), ("dao_dong_canh", f"{f.dao_dong_canh:.1f}%")):
        m = v.memberships.get(var) or {}
        term = max(m, key=m.get) if m else None
        if term:
            parts.append(f"{TERM_VN[var][term]} ({fmt})")
    kind = "vùng lửa" if v.rule_set == "fire" else "khói"
    text = (f"{LEVEL_VN[v.level]} {v.score:.0f}/100 · vệt #{v.track_id} ({kind}, "
            f"{'hồng ngoại' if f.mode == 'ir' else 'màu'}): " + ", ".join(parts) + f" · luật {v.rule_id}")
    if v.pending_danger:
        text += f" · chờ xác nhận Nguy hiểm ({judge.confirm_elapsed(v, t):.1f}/{judge.danger_confirm:g} s)"
    return text
