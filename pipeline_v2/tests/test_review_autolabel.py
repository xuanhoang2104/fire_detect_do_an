import csv
import importlib.util
import tempfile
from pathlib import Path

_p = Path(__file__).resolve().parents[1] / "scripts" / "data" / "review_autolabel.py"
_spec = importlib.util.spec_from_file_location("review_autolabel", _p)
ra = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ra)


def test_source_and_stratified_sample():
    paths = [f"frames/a__v/a__v__t{i}.jpg" for i in range(3)] + [f"frames/b__v/b__v__t{i}.jpg" for i in range(50)]
    assert ra.source_of(paths[0]) == "a" and ra.source_of("D-fire/img/x.jpg") == "img"
    s = ra.stratified_sample(paths, 10, seed=1)
    src = [ra.source_of(p) for p in s]
    assert len(s) == 10 and src.count("a") == 3 and src.count("b") == 7  # nguon nho lay het, phan con lai cho nguon lon
    assert s == ra.stratified_sample(paths, 10, seed=1)  # co dinh theo seed
    assert sorted(ra.stratified_sample(paths, 0)) == sorted(paths)


def test_read_yolo_and_verdicts_last_wins():
    d = Path(tempfile.mkdtemp())
    (d / "x.txt").write_text("0 0.5 0.5 0.2 0.4\n1 0.1 0.1 0.2 0.2 0.7\n\n", encoding="utf-8")
    b = ra.read_yolo(d / "x.txt")
    assert len(b) == 2 and b[0]["name"] == "fire" and abs(b[0]["x1"] - 0.4) < 1e-9 and abs(b[0]["y2"] - 0.7) < 1e-9
    assert b[1]["score"] == 0.7 and ra.read_yolo(None) == [] and ra.read_yolo(d / "khong_co.txt") == []
    q = [{"image": "i1", "label": "", "source": "s"}, {"image": "i2", "label": "", "source": "s"}]
    st = ra.State(q, d / "verdicts_A.csv", "A")
    st.vote(0, "bad", "thieu")
    st.vote(0, "good", "")
    st.vote(1, "bad", "box_thua")
    v = ra.load_verdicts(d / "verdicts_A.csv")
    assert v["i1"]["verdict"] == "good" and v["i2"]["reasons"] == "box_thua"
    assert ra.State(q, d / "verdicts_A.csv", "A").first_todo() == 1  # ca hai da duyet -> tro anh cuoi


def test_summarize_kappa_wilson():
    q = [{"image": f"i{k}", "source": "s1" if k < 4 else "s2", "classes": "fire" if k % 2 else ""} for k in range(8)]
    v = {f"i{k}": {"verdict": "good" if k < 6 else "bad", "reasons": "" if k < 6 else "thieu"} for k in range(8)}
    v["i0"]["verdict"] = "unsure"
    s = ra.summarize(q, v)
    assert s["tong"]["tat_ca"]["n"] == 7 and s["tong"]["tat_ca"]["good"] == 5
    assert s["theo_nguon"]["s1"]["ti_le_tot"] == 1.0 and s["theo_nguon"]["s2"]["good"] == 2
    assert s["ly_do_xau"] == {"thieu": 2}
    lo, hi = ra.wilson(5, 7)
    assert 0 < lo < 5 / 7 < hi < 1
    k, n = ra.kappa({"a": "good", "b": "bad", "c": "good"}, {"a": "good", "b": "bad", "c": "good", "d": "bad"})
    assert n == 3 and abs(k - 1.0) < 1e-9
    k2, _ = ra.kappa({"a": "good", "b": "bad"}, {"a": "bad", "b": "good"})
    assert k2 < 0
