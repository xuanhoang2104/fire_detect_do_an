from pathlib import Path

from pv2.data.label_clean import clean_label_path, clean_rows, jpeg_truncated, make_img2label
from pv2.data.leak_filter import near_dup_mask

SWAP = {0: 1, 1: 0}  # D-Fire: 0=smoke, 1=fire -> 0=fire, 1=smoke


def test_class_map_swaps_dfire_ids():
    rows, why = clean_rows(["0 0.5 0.5 0.2 0.2", "1 0.3 0.3 0.1 0.1"], SWAP, 640, 480)
    assert [r[0] for r in rows] == [1, 0]
    assert not why


def test_bad_lines_are_dropped_with_reason():
    lines = ["0 0.5 0.5", "x 0.5 0.5 0.1 0.1", "0 nan 0.5 0.1 0.1", "7 0.5 0.5 0.1 0.1",
             "0 1.5 0.5 0.2 0.2", "0 0.5 0.5 0.001 0.2"]
    rows, why = clean_rows(lines, {}, 640, 480)
    assert rows == []
    assert why == {"sai_dinh_dang": 3, "lop_la": 1, "ngoai_anh": 1, "qua_nho": 1}


def test_overflowing_box_is_clipped_and_duplicates_removed():
    rows, why = clean_rows(["0 0.95 0.5 0.2 0.2", "0 0.95 0.5 0.2 0.2", "1 0.95 0.5 0.2 0.2"], {}, 640, 480)
    assert len(rows) == 2 and why["trung"] == 1 and why["da_clip"] == 3  # clip truoc, roi moi xet trung
    c, cx, cy, w, h = rows[0]
    assert abs((cx + w / 2) - 1.0) < 1e-9 and abs(w - 0.15) < 1e-9


def test_label_key_is_unique_when_file_names_collide():
    a = Path("G:/d/firesmoke_data/raw/deepquest/DS/Train/Fire/image_1.jpg")
    b = Path("G:/d/firesmoke_data/raw/deepquest/DS/Train/Neutral/image_1.jpg")
    f = Path("G:/d/firesmoke_data/work/frames/kmu__flame01/kmu__flame01__t00001.00.jpg")
    assert clean_label_path(a, "R", "train") != clean_label_path(b, "R", "train")
    assert clean_label_path(a, "R", "train") == Path("R/train/deepquest/DS__Train__Fire__image_1.txt")
    assert clean_label_path(f, "R", "train") == Path("R/train/frames/kmu__flame01__kmu__flame01__t00001.00.txt")


def test_label_mapping_uses_split_and_source_folder(tmp_path=Path("C:/x")):
    img = Path("G:/d/firesmoke_data/raw/D-fire/train/images/AoF00001.jpg")
    want = tmp_path / "valid" / "D-fire" / "train__images__AoF00001.txt"  # D-Fire valid tach tu thu muc train
    assert clean_label_path(img, tmp_path, "valid") == want
    f = make_img2label(lambda p: clean_label_path(p, tmp_path, "valid"),
                       lambda p, label_dir="labels", suffix=".txt": ["orig"])
    assert f([img]) == [str(want)]
    assert f([img], label_dir="masks", suffix=".png") == ["orig"]


def test_truncated_jpeg_detected():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        ok, cut = Path(d) / "a.jpg", Path(d) / "b.jpg"
        ok.write_bytes(b"\xff\xd8abc\xff\xd9")
        cut.write_bytes(b"\xff\xd8abc")
        assert not jpeg_truncated(ok) and jpeg_truncated(cut)


def test_near_dup_mask_direct_match_only():
    a = 0x0F0F0F0F0F0F0F0F
    assert near_dup_mask([a, a ^ 0b111, ~a & (2**64 - 1)], [a], max_dist=6) == [True, True, False]
