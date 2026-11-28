"""Test Tier 2 ket hop (pv2/tier2/hybrid.py, docs/30) bang chuoi khung + box gia (biet truoc dap an)."""
import numpy as np

from firesmoke.common.boxes import Det
from firesmoke.tier2.hybrid import NGHI_NGO, NGUY_HIEM, THEO_DOI, FuzzyEngine, HybridTier2, load_cfg

W, H, FPS = 640, 360, 10


def _frame(rng, box=None, jitter=False, glow=None, base=60):
    f = np.full((H, W, 3), base, np.uint8)
    if box is not None:
        x1, y1, x2, y2 = int(box[0] * W), int(box[1] * H), int(box[2] * W), int(box[3] * H)
        if jitter:  # ngon lua: vung sang doi hinh moi khung
            m = rng.random((y2 - y1, x2 - x1)) > 0.45
            f[y1:y2, x1:x2][m] = 255
        else:       # vat sang dung yen (LED, nen)
            f[y1:y2, x1:x2] = 255
    if glow is not None:  # anh lua hat len TUONG QUANH vi tri cu (cuc bo — ca khung doi thi la "chuyen canh", bi bo qua)
        ys, xs = slice(int(0.2 * H), int(0.95 * H)), slice(int(0.25 * W), int(0.75 * W))
        f[ys, xs] = np.clip(f[ys, xs].astype(int) + glow, 0, 255).astype(np.uint8)
    return f


def _fg(box=None):
    m = np.zeros((180, 320), bool)
    if box is not None:
        m[int(box[1] * 180):int(box[3] * 180), int(box[0] * 320):int(box[2] * 320)] = True
    return m


def test_static_bright_blob_stays_watch():
    """LED/nen: nho, dung yen, khong tien canh -> chi Theo doi, khong bao gio Nghi ngo."""
    rng = np.random.default_rng(0)
    cfg = load_cfg()
    t2 = HybridTier2(cfg)
    box = (0.45, 0.45, 0.53, 0.55)  # ~0,8% khung
    score = max(0.35, cfg["track"]["open_fire"] + 0.05)  # luon tren nguong mo vet (goi EXT_v8n mo tu 0.5)
    levels = []
    for i in range(30 * FPS):
        d = t2.update(i / FPS, _frame(rng, box), [Det(0, *box, score)], _fg(None))
        levels.append(d.level)
    assert max(levels) == THEO_DOI, max(levels)
    assert d.latched == THEO_DOI


def test_growing_flickering_fire_reaches_danger():
    rng = np.random.default_rng(1)
    t2 = HybridTier2(load_cfg())
    for i in range(20 * FPS):
        s = 0.06 + 0.25 * i / (20 * FPS)  # canh box lon dan: ~0,4% -> ~10% khung
        box = (0.5 - s / 2, 0.6 - s, 0.5 + s / 2, 0.6)
        d = t2.update(i / FPS, _frame(rng, box, jitter=True), [Det(0, *box, 0.7)], _fg(box))
    assert d.latched == NGUY_HIEM
    assert d.first["nguy_hiem"] is not None and d.first["nguy_hiem"] < 15


def _fire_then_hidden(glow: bool):
    rng = np.random.default_rng(2)
    t2 = HybridTier2(load_cfg())
    box = (0.4, 0.4, 0.6, 0.7)  # ~6% khung, bien dong
    for i in range(10 * FPS):
        t2.update(i / FPS, _frame(rng, box, jitter=True), [Det(0, *box, 0.7)], _fg(box))
    out = []
    for i in range(10 * FPS, 22 * FPS):
        g = int(20 * np.sin(i * 1.7)) if glow else None  # anh lua chap chon tren tuong, khong con box
        out.append(t2.update(i / FPS, _frame(rng, None, glow=g), [], _fg(None)))
    return out


def test_hidden_fire_with_glow_keeps_danger():
    out = _fire_then_hidden(glow=True)
    assert all(d.level == NGUY_HIEM for d in out[-30:]), [d.level for d in out[-30:]]


def test_hidden_fire_without_evidence_decays():
    out = _fire_then_hidden(glow=False)
    assert out[-1].level < NGUY_HIEM
    assert out[-1].latched == NGUY_HIEM  # muc camera van CHOT (nguoi phai xac nhan)


def test_inhibition_blocks_danger_rules():
    cfg = load_cfg()
    eng = FuzzyEngine(cfg["fuzzy"], cfg["decision"]["fallback_risk"])
    x = {"kich_thuoc": 5.0, "doi_hinh_dang": 0.5, "lon_len": 2.0, "dao_dong_canh": 2.0, "diem_yolo": 0.05,
         "tien_canh": 0.5, "tuoi": 5.0}
    risk_blocked, fired, noise = eng.infer(x, "fire", "mau")
    risk_open, _, _ = eng.infer({**x, "diem_yolo": 0.7}, "fire", "mau")
    assert noise and noise[0][0] == "N1"
    assert risk_blocked <= cfg["decision"]["watch_max"] < cfg["decision"]["danger_min"] < risk_open


def _color_rule_cfg():
    cfg = load_cfg()
    cfg["fuzzy"]["rules_noise"] += [
        {"id": "N5", "if": {"mau_lua": "khong"}, "chi_mau": True, "bo_luat": "fire"},
        {"id": "N6", "if": {"mau_khoi": "khong"}, "chi_mau": True, "bo_luat": "smoke"}]
    return cfg


def _run_fire(cfg, color):
    """Lua lon dan + nhap nhay. color=None: khung XAM (IR, 3 kenh bang nhau); (B,G,R): ngon lua co mau do."""
    rng = np.random.default_rng(1)
    t2 = HybridTier2(cfg)
    for i in range(20 * FPS):
        s = 0.06 + 0.25 * i / (20 * FPS)
        box = (0.5 - s / 2, 0.6 - s, 0.5 + s / 2, 0.6)
        f = _frame(rng, box, jitter=True)
        if color is not None:
            f[(f == 255).all(axis=2)] = color
            f[:, :, 0] = np.clip(f[:, :, 0].astype(int) - 20, 0, 255)  # nen hoi lech mau -> khung ANH MAU (khong phai IR)
        d = t2.update(i / FPS, f, [Det(0, *box, 0.7)], _fg(box))
    return d, t2


def test_color_rule_off_in_ir_mode():
    """Khung IR (xam): luat mau KHONG chay -> ket qua giong het khi khong co luat mau (khong hai camera hong ngoai)."""
    d0, _ = _run_fire(load_cfg(), None)
    d1, t2 = _run_fire(_color_rule_cfg(), None)
    assert d1.mode == "ir"
    assert d0.latched == d1.latched == NGUY_HIEM and d0.first == d1.first
    assert all("mau_lua" not in tr.features for tr in t2.tracks)


def test_color_rule_keeps_real_fire_in_color_mode():
    d, t2 = _run_fire(_color_rule_cfg(), (0, 120, 255))  # cam do (BGR)
    assert d.mode == "mau" and d.latched == NGUY_HIEM
    assert max(tr.features.get("mau_lua", 0) for tr in t2.tracks) > 0.3


def test_color_rule_blocks_white_light_in_color_mode():
    """Den TRANG nhap nhay lon dan o camera mau: dang hinh giong lua nhung khong co mau lua -> N5 chan."""
    d0, _ = _run_fire(load_cfg(), (255, 255, 255))
    d1, t2 = _run_fire(_color_rule_cfg(), (255, 255, 255))
    assert d0.mode == d1.mode == "mau"
    assert d0.latched == NGUY_HIEM and d1.latched < NGUY_HIEM
    assert any(n[0] == "N5" for tr in t2.tracks for n in tr.noise)


def test_context_never_lowers_risk():
    """Video 03/02 (giay chay, IR) giay 14,4: R8 -> 81d; them 'lua tren giay' (C2 -> nghi_ngo) khong duoc keo xuong 66d."""
    cfg = load_cfg()
    eng = FuzzyEngine(cfg["fuzzy"], cfg["decision"]["fallback_risk"])
    x = {"kich_thuoc": 14.85, "doi_hinh_dang": 0.024, "lon_len": 0.005, "dao_dong_canh": 2.21, "diem_yolo": 0.839,
         "tien_canh": 0.061, "tuoi": 13.3, "loi_sang": 0.815}
    base, _, _ = eng.infer(x, "fire", "ir")
    for ctx in ({"bat_thuong": 1.0}, {"lan": 1.0}, {"bat_thuong": 0.5, "lan": 0.5}, {"vuot_nguon": 1.0}):
        risk, fired, _ = eng.infer({**x, **ctx}, "fire", "ir")
        assert risk >= base - 1e-6, (ctx, risk, base, fired)
    assert base > cfg["decision"]["danger_min"]


def _xm_cfg():
    """Cau hinh goi V7a (AUTO2 18/11, build_deploy T2_SUB/T2_RULES): bien xac_minh (bo xac minh A), N2 chi uc che khi A < 0,9,
    N7 (A noi KHONG phai lua) uc che, R13 (A chac la lua + vet ben >= 5 s) -> nguy_hiem."""
    cfg = load_cfg(); fz = cfg["fuzzy"]
    if "xac_minh" in fz["inputs"]:  # goi da build voi bo xac minh (V7a / V6r2 / GScV8b): dung nguyen cau hinh cua goi
        return cfg
    fz["inputs"]["xac_minh"] = {"khong": [0, 0, 0.30, 0.45], "khong_chac": [0, 0, 0.8, 0.9], "co13": [0.8, 0.9, 1, 1]}
    fz["inputs"]["tuoi"]["ben13"] = [2.5, 5, 100000, 100000]
    n2 = [r for r in fz["rules_noise"] if r["id"] == "N2"][0]; n2["if"] = {**n2["if"], "xac_minh": "khong_chac"}
    fz["rules_noise"].append({"id": "N7", "if": {"xac_minh": "khong"}})
    fz["rules_fire"].append({"id": "R13", "if": {"xac_minh": "co13", "tuoi": "ben13"}, "then": "nguy_hiem"})
    return cfg


def test_verifier_gates_static_source_rule():
    """Lua giai doan dau trong 'tinh' (N2 uc che 1,00): A trung tinh 0,5 -> van uc che; A 0,97 + vet 10 s -> Nguy hiem (R13);
    A 0,1 -> N7 chan ca vet lon bien dong."""
    cfg = _xm_cfg()
    eng = FuzzyEngine(cfg["fuzzy"], cfg["decision"]["fallback_risk"])
    x = {"kich_thuoc": 5.0, "doi_hinh_dang": 0.05, "lon_len": 0.2, "dao_dong_canh": 0.5, "diem_yolo": 0.7,
         "tien_canh": 0.02, "tuoi": 10.0}
    neutral, _, noise = eng.infer({**x, "xac_minh": 0.5}, "fire", "mau")
    assert any(n[0] == "N2" for n in noise) and neutral <= cfg["decision"]["watch_max"]
    sure, fired, _ = eng.infer({**x, "xac_minh": 0.97}, "fire", "mau")
    assert sure > cfg["decision"]["danger_min"], (sure, fired)
    big = {**x, "kich_thuoc": 15.0, "doi_hinh_dang": 0.5, "tien_canh": 0.5}
    no, _, noise = eng.infer({**big, "xac_minh": 0.1}, "fire", "mau")
    assert any(n[0] == "N7" for n in noise) and no <= cfg["decision"]["watch_max"]


def test_verifier_missing_score_is_neutral():
    """Khong co Tier 3 / chua cham diem: xac_minh = 0,5 -> lua lon dan bien dong van len Nguy hiem (khong bi N7 chan)."""
    rng = np.random.default_rng(1)
    t2 = HybridTier2(_xm_cfg())
    assert t2.use_xm
    for i in range(20 * FPS):
        s = 0.06 + 0.25 * i / (20 * FPS)
        box = (0.5 - s / 2, 0.6 - s, 0.5 + s / 2, 0.6)
        d = t2.update(i / FPS, _frame(rng, box, jitter=True), [Det(0, *box, 0.7)], _fg(box))
    assert d.latched == NGUY_HIEM


def test_membership_per_mode_any_variable():
    """IR10 (20/11): bien nao co khoi con `mau` + `ir` thi dung ham thuoc theo che do (khong chi doi_hinh_dang).
    Vd xac_minh.co_vua: anh mau can A >= ~0,9, IR giu 0,6 -> A 0,73 kich hoat luat o IR, khong o anh mau."""
    cfg = load_cfg()
    fz = cfg["fuzzy"]
    xm = fz["inputs"].get("xac_minh", {})
    xm = {k: v for k, v in xm.get("mau", xm).items() if k != "co_vua"}  # giu cac tap luat cua goi dang dung (vd co13 cho R13)
    fz["inputs"]["xac_minh"] = {"mau": {**xm, "co_vua": [0.8, 0.9, 1, 1]}, "ir": {**xm, "co_vua": [0.5, 0.6, 1, 1]}}
    fz["rules_fire"] = fz["rules_fire"] + [{"id": "CT", "if": {"xac_minh": "co_vua"}, "then": "nguy_hiem"}]
    eng = FuzzyEngine(fz, cfg["decision"]["fallback_risk"])
    assert eng._params("xac_minh", "co_vua", "mau") == [0.8, 0.9, 1, 1]
    assert eng._params("xac_minh", "co_vua", "ir") == [0.5, 0.6, 1, 1]
    assert eng._params("doi_hinh_dang", "on_dinh", "ir") == cfg["fuzzy"]["inputs"]["doi_hinh_dang"]["ir"]["on_dinh"]
    x = {"xac_minh": 0.73}
    _, fired_mau, _ = eng.infer(x, "fire", "mau")
    _, fired_ir, _ = eng.infer(x, "fire", "ir")
    assert "CT" not in [f[0] for f in fired_mau] and "CT" in [f[0] for f in fired_ir]


def test_inputs_above_last_corner_keep_outer_term():
    """27/11 (nhan xet giang vien): gia tri vuot goc lon nhat (lon_len > 10, dao_dong_canh > 100 %) bi kep ve goc do,
    nen tap ngoai cung (vai phai) van = 1 thay vi roi ve 0 o moi tap."""
    cfg = load_cfg()
    eng = FuzzyEngine(cfg["fuzzy"], cfg["decision"]["fallback_risk"])
    for var, outer, inner in (("lon_len", "dang_lon", "khong"), ("dao_dong_canh", "cao", "thap")):
        hi = max(p for term in cfg["fuzzy"]["inputs"][var].values() for p in term)
        for x in (hi, hi * 1.2, hi * 1000):
            assert eng._strength({var: outer}, {var: x}, "mau") == 1.0
            assert eng._strength({var: inner}, {var: x}, "mau") == 0.0
    # gia tri trong khoang khong doi
    assert abs(eng._strength({"lon_len": "dang_lon"}, {"lon_len": 1.15}, "mau") - 0.5) < 1e-9


def test_chan_max_min_matches_numpy():
    """27/11 (tang toc, AUTO2 PROTOCOL Bo sung 27/11): max/min theo truc mau bang OpenCV giong het numpy tung diem anh."""
    import numpy as np

    from firesmoke.tier2.hybrid import _chan_max_min
    rng = np.random.default_rng(0)
    for shape in ((480, 640, 3), (1138, 640, 3), (7, 5, 3)):
        img = rng.integers(0, 256, shape, dtype=np.uint8)
        mx, mn = _chan_max_min(img)
        assert mx.dtype == np.uint8 and np.array_equal(mx, img.max(axis=2)) and np.array_equal(mn, img.min(axis=2))
    four = rng.integers(0, 256, (6, 4, 4), dtype=np.uint8)   # khac 3 kenh -> duong numpy
    assert np.array_equal(_chan_max_min(four)[0], four.max(axis=2))
