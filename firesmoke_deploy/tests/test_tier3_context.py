"""Test Tier 3 ngu canh (pv2/tier3/context.py, docs/31): quan he hinh hoc + anh huong len Tier 2 (khong can detector)."""
import numpy as np

from firesmoke.common.boxes import Det
from firesmoke.tier2.hybrid import NGHI_NGO, NGUY_HIEM, HybridTier2, load_cfg
from firesmoke.tier3.context import Obj, context_vars, describe, fuse_label, load_cfg as load_ctx

G = load_ctx()


def _o(name, cat, box, s=0.5):
    return Obj(name, cat, Det(0, *box, s), s, 0.0, 0.0)


def test_geometry_roles():
    g, w = G["geometry"], G["weight"]
    candle = _o("nến", "nguon_hop_le", (0.50, 0.50, 0.52, 0.58))
    flame = Det(0, 0.505, 0.47, 0.515, 0.51, 0.6)
    c = context_vars(flame, [candle], g, w)
    assert c["hop_le"] > 0.9 and c["bat_thuong"] == 0 and c["vat_chay"][0] == "nến"
    curtain = _o("rèm cửa", "de_chay_cao", (0.10, 0.05, 0.30, 0.80))
    on = context_vars(Det(0, 0.15, 0.40, 0.25, 0.55, 0.6), [curtain], g, w)
    assert on["bat_thuong"] == 1.0 and on["vat_chay"][0] == "rèm cửa" and "RÈM CỬA" in describe(on)
    near = context_vars(Det(0, 0.33, 0.50, 0.38, 0.56, 0.6), [curtain], g, w)
    assert near["bat_thuong"] == 0 and near["lan"] > 0.4 and near["vat_gan"][0] == "rèm cửa"
    cabinet = _o("tủ", "de_chay_vua", (0.40, 0.45, 0.65, 0.90))  # nen DAT TREN tu: khong phai "tu dang chay"
    on_cab = context_vars(flame, [candle, cabinet], g, w)
    assert on_cab["hop_le"] > 0.9 and on_cab["bat_thuong"] == 0 and on_cab["vat_chay"][0] == "nến"
    stove = _o("bếp gas", "nguon_hop_le", (0.45, 0.60, 0.55, 0.66))
    big = context_vars(Det(0, 0.30, 0.20, 0.70, 0.66, 0.8), [stove], g, w)
    assert big["vuot_nguon"] > 0.5 and big["hop_le"] == 0


def _run(ctx: dict | None, grow: bool, stable: bool, secs=20, fps=10, seed=0, score=0.5, xm=None):
    rng = np.random.default_rng(seed)

    def fake_context(t, frame, tracks):  # Tier 3 gia: gan ngu canh co dinh cho vet da tung >= Nghi ngo
        for tr in tracks:
            if ctx is not None and tr.max_level >= NGHI_NGO:
                tr.context = ctx
                if xm is not None:  # diem bo xac minh A gia (chi co tac dung khi cau hinh co bien xac_minh)
                    tr.xm = xm

    t2 = HybridTier2(load_cfg(), context=fake_context)
    W, H = 640, 360
    d = None
    for i in range(secs * fps):
        s = (0.05 + 0.25 * i / (secs * fps)) if grow else 0.08
        box = (0.5 - s / 2, 0.6 - s, 0.5 + s / 2, 0.6)
        f = np.full((H, W, 3), 60, np.uint8)
        x1, y1, x2, y2 = int(box[0] * W), int(box[1] * H), int(box[2] * W), int(box[3] * H)
        if stable:
            f[y1:y2, x1:x2] = 255
        else:
            f[y1:y2, x1:x2][rng.random((y2 - y1, x2 - x1)) > 0.45] = 255
        fg = np.zeros((180, 320), bool)
        fg[int(box[1] * 180):int(box[3] * 180), int(box[0] * 320):int(box[2] * 320)] = True
        d = t2.update(i / fps, f, [Det(0, *box, score)], fg)
    return d


def test_flammable_context_raises_small_flicker_to_danger():
    # diem YOLO 0,2 < nguong 'kha' cua R12 (ban V6r2): test nay kiem luat ngu canh C, khong kiem R12
    base = _run(None, grow=False, stable=False, score=0.2)
    assert base.latched == NGHI_NGO  # lua nho chap chon: R2 -> Nghi ngo
    on = {"bat_thuong": 1.0, "hop_le": 0.0, "lan": 0.0, "vuot_nguon": 0.0}
    gated = any("xac_minh" in r["if"] for r in load_cfg()["fuzzy"]["rules_fire"] if r["id"] in ("C2b", "C3b"))
    if not gated:
        assert _run(on, grow=False, stable=False, score=0.2).latched == NGUY_HIEM
    else:  # goi GScV8b (Gb, AUTO2 19/11): C2b/C3b can bo xac minh A -> ngu canh + A trung tinh chi Nghi ngo; A chac -> Nguy hiem
        assert _run(on, grow=False, stable=False, score=0.2).latched == NGHI_NGO
        assert _run(on, grow=False, stable=False, score=0.2, xm=0.95).latched == NGUY_HIEM


def test_allowed_source_never_blocks_growing_fire():
    d = _run({"hop_le": 1.0, "bat_thuong": 0.0, "lan": 0.0, "vuot_nguon": 0.0}, grow=True, stable=False, seed=1)
    assert d.latched == NGUY_HIEM


def _p(**kw):
    """Xac suat CLIP gia: ten -> p, phan con lai chia deu cho 'khac'."""
    p = {k.replace("_", " "): v for k, v in kw.items()}
    p["khác"] = max(0.0, 1.0 - sum(p.values()))
    return p


def test_fuse_label_cases_from_validation():
    """Cac ca do that 15/10 (docs/31 muc 7) voi CLIP ViT-L/14 tren anh cat."""
    v = G["verify"]
    cat_of = {e["vi"]: e["cat"] for e in G["vocabulary"]}
    cat_of["khác"] = "trung_lap"
    # den ban tim bi goi "ghe" 0.55 -> CLIP "den ban" 0.94: doi, thanh trung lap (khong con 'de chay vua')
    r = fuse_label("ghế", "de_chay_vua", 0.55, _p(đèn_bàn=0.94, đèn=0.03, ghế=0.01), cat_of, v)
    assert r[0] == "đèn bàn" and r[1] == "trung_lap" and r[3] == "doi"
    # bo phat wifi bi goi "laptop" 0.73 -> CLIP 0.89
    assert fuse_label("laptop", "dien", 0.73, _p(bộ_phát_wifi=0.89, laptop=0.02), cat_of, v)[0] == "bộ phát wifi"
    # ban tho co bo hoa lon phia truoc: CLIP 'hoa' 0.76 nhung con 'ban tho' 0.15 -> GIU ban tho
    r = fuse_label("bàn thờ", "nguon_hop_le", 0.75, _p(hoa=0.76, bàn_thờ=0.15), cat_of, v)
    assert r[:2] == ("bàn thờ", "nguon_hop_le") and r[3] == "giu"
    # ban tho cham do bi goi "quan ao" 0.43, CLIP 'ban tho' 0.47 < 0.60: KHONG doi sang nguon (co the chan bao dong) nhung nhan
    # sai bi ha diem -> rot min_score 'de chay cao' (khong con "lua tren quan ao")
    r = fuse_label("quần áo", "de_chay_cao", 0.43, _p(bàn_thờ=0.47, lư_hương=0.26, nhang=0.09, quần_áo=0.02), cat_of, v)
    assert r[1] != "nguon_hop_le" and r[3] == "nghi" and r[2] < G["geometry"]["min_score"]["de_chay_cao"]
    # 03/07 noi giay dang chay: CLIP 'nen' 0.49 -> KHONG thanh nguon hop le; noi 0.64 da chac -> giu nguyen diem
    r = fuse_label("nồi", "kho_chay", 0.64, _p(nến=0.49, nồi=0.05, giấy=0.2), cat_of, v)
    assert r == ("nồi", "kho_chay", 0.64, "giu")
    # nguon chac chan (ban tho 0.98 tren box detector goi "hoa") -> doi
    assert fuse_label("hoa", "de_chay_cao", 0.59, _p(bàn_thờ=0.98), cat_of, v)[:2] == ("bàn thờ", "nguon_hop_le")
    # LED hoa sen IR bi goi "hoa" 0.41 -> CLIP 'den trang tri' 0.91 -> mat vai tro de chay
    assert fuse_label("hoa", "de_chay_cao", 0.41, _p(đèn_trang_trí=0.91, hoa=0.07), cat_of, v)[1] == "trung_lap"
    # hoa that: giu
    assert fuse_label("hoa", "de_chay_cao", 0.68, _p(hoa=0.95, bàn_thờ=0.04), cat_of, v)[3] == "giu"
