import tempfile
from pathlib import Path

from pv2.data.ingest_videos import resolve_label
from pv2.data.leak_filter import filter_leaks
from pv2.data.manifest import FrameRecord
from pv2.data.regroup_split import source_of
from pv2.data.sources import apply_class_map, collect, label_path


def test_resolve_label_priority():
    root = Path("/raw/visifire")
    src = {"source": "visifire", "category_from": "parent", "category_prefix": "visifire/",
           "file_labels": {"CarLights*": "neg_clean"}, "folder_labels": {"SmokeClips/*": "pos"}}
    assert resolve_label(root / "SmokeClips" / "CarLights1.avi", root, src, {}) == ("neg_clean", "visifire/SmokeClips")
    assert resolve_label(root / "SmokeClips" / "sMoky.avi", root, src, {}) == ("pos", "visifire/SmokeClips")
    assert resolve_label(root / "Other" / "x.avi", root, src, {}) is None
    own = Path("/data/hard_negatives")
    assert resolve_label(own / "incense_altar" / "a.mp4", own, {"source": "s"},
                         {"incense_altar": "neg_smoke_like"}) == ("neg_smoke_like", "incense_altar")


def test_leak_filter_direct_match_only():
    ref = [0x0F0F0F0F0F0F0F0F]
    near = ref[0] ^ 0b111                    # lech 3 bit -> loai
    chain = near ^ (0b1111111 << 20)         # lech 7 bit so voi khung tren, 10 bit so voi ref -> giu
    recs = [FrameRecord(f"{i}.jpg", "src", "v", "unknown", "c", 0.0, 0, f"{h:016x}") for i, h in enumerate([near, chain])]
    kept, dropped = filter_leaks(recs, ref, max_dist=6)
    assert [r.frame_path for r in kept] == ["1.jpg"] and dropped["src"] == 1


def test_class_map_idempotent_and_backup():
    with tempfile.TemporaryDirectory() as d:
        lbl = Path(d) / "train" / "labels"
        lbl.mkdir(parents=True)
        (lbl / "a.txt").write_text("0 0.5 0.5 0.1 0.1\n1 0.2 0.2 0.1 0.1\n")
        assert apply_class_map([lbl], {0: 1, 1: 0}) == 1
        assert apply_class_map([lbl], {0: 1, 1: 0}) == 0          # chay lai khong dao nguoc
        assert (lbl / "a.txt").read_text().split("\n")[0].startswith("1 ")
        assert (Path(d) / "train" / "labels_orig" / "a.txt").read_text().startswith("0 ")
        assert apply_class_map([lbl], {0: 0, 1: 1}) == 0          # map dong nhat -> khong dong vao file


def test_collect_prefix_layout_and_label_path():
    with tempfile.TemporaryDirectory() as d:
        img = Path(d) / "home_fire" / "images"
        img.mkdir(parents=True)
        for n in ("train_1.jpg", "val_1.jpg", "test_1.jpg", "test_2.jpg"):
            (img / n).write_bytes(b"x")
        s = collect({"root": "home_fire", "layout": "prefix",
                     "splits": {"train": "train_", "valid": "val_", "test": "test_"}}, Path(d))
        assert [len(s[k]) for k in ("train", "valid", "test")] == [1, 1, 2]
        assert label_path(s["test"][0]) == Path(d) / "home_fire" / "labels" / "test_1.txt"


def test_source_of_from_raw_dir():
    assert source_of(Path("/x/firesmoke_data/raw/home_fire/images/test_1.jpg")) == "home_fire"
    assert source_of(Path("/x/dfire__a.jpg")) == "dfire"
