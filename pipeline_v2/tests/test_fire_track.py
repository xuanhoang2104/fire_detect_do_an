from pv2.common.boxes import Det
from pv2.tier2.fire_track import TrackCfg, continuity, run_tracker


def _f(score, x=0.4):
    return [Det(0, x, 0.4, x + 0.1, 0.5, score)]


def test_low_scores_keep_confirmed_track_alive():
    # 2 box cao xac nhan, sau do chi con box thap trung vi tri (lua bi che) -> van bao
    frames = [(0.0, _f(0.6)), (0.25, _f(0.5))] + [(0.5 + 0.25 * i, _f(0.08)) for i in range(20)]
    out = run_tracker(frames, TrackCfg())
    assert all(on for _, on, _ in out[1:])


def test_isolated_low_scores_never_alarm():
    frames = [(0.25 * i, _f(0.1)) for i in range(40)]  # chi box thap, khong ai mo track
    assert not any(on for _, on, _ in run_tracker(frames, TrackCfg()))


def test_single_high_spike_not_confirmed():
    frames = [(0.0, _f(0.9))] + [(0.25 * i, []) for i in range(1, 20)]
    assert not any(on for _, on, _ in run_tracker(frames, TrackCfg()))


def test_hold_bridges_full_occlusion_then_expires():
    cfg = TrackCfg(hold_s=3.0)
    frames = [(0.0, _f(0.6)), (0.25, _f(0.6))] + [(0.25 + 0.5 * i, []) for i in range(1, 12)]
    out = {round(t, 2): on for t, on, _ in run_tracker(frames, cfg)}
    assert out[2.75] and not out[3.75]


def test_low_score_elsewhere_does_not_extend():
    frames = [(0.0, _f(0.6)), (0.25, _f(0.6))] + [(0.25 + 0.5 * i, _f(0.1, x=0.0)) for i in range(1, 12)]
    out = {round(t, 2): on for t, on, _ in run_tracker(frames, TrackCfg(hold_s=2.0))}
    assert not out[3.25]  # box thap o cho khac khong giu track


def test_continuity_metrics():
    s = [(0.0, False), (1.0, True), (2.0, True), (3.0, False), (4.0, False), (5.0, True)]
    m = continuity(s, 1.0, 5.0)
    assert m["bao_dau_s"] == 1.0 and abs(m["ti_le"] - 0.6) < 1e-9 and m["mat_dai_nhat_s"] == 2.0


def test_pick_detector_rule():
    import importlib.util
    from pathlib import Path
    p = Path(__file__).resolve().parents[1] / "scripts" / "tier2" / "17_pick_detector.py"
    spec = importlib.util.spec_from_file_location("pick17", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    b = lambda lt, fp: {"lien_tuc_TB": lt, "bao_nham_am_ti_le": fp}
    f1, f2 = {"name": "F1", "best": b(0.999, 0.001)}, {"name": "F2", "best": b(0.997, 0.0005)}
    assert m.pick([f1, f2])["name"] == "F2"           # ngang lien tuc -> it bao nham hon
    f2["best"] = b(0.98, 0.0)
    assert m.pick([f1, f2])["name"] == "F1"           # lien tuc kem ro -> giu F1
    f2["best"] = None
    assert m.pick([f1, f2])["name"] == "F1"           # F2 khong dat rang buoc
    assert m.pick([{"name": "F2", "best": None}]) is None


def test_tier1_video_recall_metrics_and_pick():
    from pv2.tier1.video_recall import first_detect, frame_hits, operating_point, pick, summarize
    f = lambda t, *scores: {"t": t, "dets": [[0, s, 0, 0, 1, 1] for s in scores]}
    pos = [f(0, 0.9), f(1), f(2, 0.1), f(3, 0.4), f(4, 0.05)]           # doan lua 1-4: 4 khung
    assert frame_hits(pos, 0.1, [(1, 4)]) == (2, 4)
    assert first_detect(pos, 0.3, 1.0) == 2.0 and first_detect(pos, 0.95, 1.0) is None
    neg = [f(t, 0.2 if t < 2 else 0.0) for t in range(10)]               # 20% khung co box 0.2
    assert operating_point({0.1: 0.2, 0.25: 0.0, 0.5: 0.0}, 0.01) == 0.25
    s = summarize({"v": (pos, [(1, 4)])}, {"n": neg}, 0.01, thresholds=(0.1, 0.25, 0.5))
    assert s["nguong_lam_viec"] == 0.25 and abs(s["recall_at_budget"] - 0.25) < 1e-9
    c = lambda n, m, r, fp: {"name": n, "map50": m, "recall_at_budget": r, "bao_nham_at_budget": fp}
    assert pick([c("F1", .728, .50, .009), c("F2", .726, .70, .009)], .723)["name"] == "F2"
    assert pick([c("F1", .728, .50, .009), c("R", .708, .90, .009)], .723)["name"] == "F1"   # truot mAP
    assert pick([c("F1", .728, .700, .009), c("F2", .726, .705, .004)], .723)["name"] == "F2"  # ngang -> it nham


def test_review_occ_select_quota_and_gap():
    import importlib.util
    from pathlib import Path
    p = Path(__file__).resolve().parents[1] / "scripts" / "data" / "make_review_occ.py"
    spec = importlib.util.spec_from_file_location("mro", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.stratum(0.0) == "khong_thay" and m.stratum(0.1) == "kho" and m.stratum(0.5) == "de"
    pool = {"kho": [("a", t * 0.25, 0.1) for t in range(400)],      # 100 s, 4 khung/s
            "de": [("b", t * 0.25, 0.5) for t in range(400)], "khong_thay": [("c", 1.0, 0.0)]}
    out = m.select(pool, 40, 2.0, 0)
    assert len(out) == 40
    for v in "abc":
        ts = sorted(t for vv, t, _, _ in out if vv == v)
        assert all(b - a >= 2.0 for a, b in zip(ts, ts[1:]))       # cach nhau >= 2 s
    assert sum(1 for o in out if o[3] == "khong_thay") == 1          # thieu -> bu bang tang khac


def test_interval_agreement_kappa_and_merge(tmp_path=None):
    import importlib.util
    import json
    import tempfile
    from pathlib import Path
    p = Path(__file__).resolve().parents[1] / "scripts" / "data" / "interval_agreement.py"
    spec = importlib.util.spec_from_file_location("ia", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.kappa([("L", "L"), ("N", "N")]) == 1.0
    assert abs(m.kappa([("L", "N"), ("N", "L")]) + 1.0) < 1e-9
    assert m.to_spans({0: "N", 1: "L", 2: "L", 3: "K", 4: "S", 5: "L"}, "LK") == [[1, 4], [5, 6]]
    d = Path(tempfile.mkdtemp())
    h = "video,bat_dau_s,ket_thuc_s,nhan,ghi_chu\n"
    (d / "a.csv").write_text(h + "v,0,2,N,\nv,2,10,L,\n", encoding="utf-8")
    (d / "b.csv").write_text(h + "v,0,3,N,\nv,3,10,L,\n", encoding="utf-8")   # lech moc 1 s
    (d / "c.csv").write_text(h + "v,2,3,L,\n", encoding="utf-8")              # phan xu giay 2
    import sys
    sys.argv = ["x", "--a", str(d / "a.csv"), "--b", str(d / "b.csv"), "--c", str(d / "c.csv"), "--out", str(d)]
    m.main()
    r = json.loads((d / "agreement.json").read_text(encoding="utf-8"))
    assert r["theo_video"]["v"]["lech_moc_s"] == 1 and r["tong"]["giay_bat_dong"] == 0
    assert json.loads((d / "gt_intervals.json").read_text(encoding="utf-8"))["v"]["fire"] == [[2, 10]]
