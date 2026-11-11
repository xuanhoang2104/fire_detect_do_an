"""Test cho pipeline du lieu ban dem (spec 2026-09-29-night-ir-pipeline-design).

    pytest tests/test_night_pipeline.py -v

Dung anh/nhan tu tao trong thu muc tam - khong can dataset that, khong can GPU.
"""

from __future__ import annotations

import os
import zipfile
from pathlib import Path

import cv2
import numpy as np
import pytest
import yaml

from firesmoke.data.gray import GRAY_PREFIX, convert_split_to_gray
from firesmoke.data.night import (
    build_list,
    count_split,
    count_unreviewed,
    import_roboflow_export,
    label_path_for,
    label_stats,
    original_stem,
    split_by_video,
    validate_label_file,
    video_id_of,
    write_data_yaml,
    write_image_list,
)


def _make_split(root: Path, names_with_labels: dict[str, str | None], ext: str = ".png") -> Path:
    """Tao 1 tap kieu YOLO: root/images/<ten><ext> + root/labels/<ten>.txt (None = khong co nhan)."""
    (root / "images").mkdir(parents=True)
    (root / "labels").mkdir(parents=True)
    for i, (stem, label) in enumerate(names_with_labels.items()):
        img = np.zeros((20, 30, 3), np.uint8)
        img[..., 0] = 10 + i
        img[..., 1] = 100
        img[..., 2] = 200
        cv2.imwrite(str(root / "images" / f"{stem}{ext}"), img)
        if label is not None:
            (root / "labels" / f"{stem}.txt").write_text(label, encoding="utf-8")
    return root


class TestConvertSplitToGray:
    def test_anh_xam_1_kenh_cung_kich_thuoc(self, tmp_path):
        src = _make_split(tmp_path / "src", {"a": "0 0.5 0.5 0.2 0.2\n"})
        counts = convert_split_to_gray(src, tmp_path / "dst")

        out = cv2.imread(str(tmp_path / "dst" / "images" / f"{GRAY_PREFIX}a.png"), cv2.IMREAD_UNCHANGED)
        assert out.ndim == 2
        assert out.shape == (20, 30)
        expected = cv2.cvtColor(cv2.imread(str(src / "images" / "a.png")), cv2.COLOR_BGR2GRAY)
        assert np.array_equal(out, expected)
        assert counts == {"converted": 1, "skipped": 0, "failed": 0, "labels": 1}

    def test_nhan_giu_nguyen_tung_byte(self, tmp_path):
        label = "1 0.123456 0.5 0.25 0.75\n0 0.1 0.2 0.3 0.4\n"
        src = _make_split(tmp_path / "src", {"a": label})
        convert_split_to_gray(src, tmp_path / "dst")
        copied = tmp_path / "dst" / "labels" / f"{GRAY_PREFIX}a.txt"
        assert copied.read_bytes() == (src / "labels" / "a.txt").read_bytes()

    def test_anh_khong_nhan_thi_khong_tao_nhan(self, tmp_path):
        src = _make_split(tmp_path / "src", {"nen": None})
        counts = convert_split_to_gray(src, tmp_path / "dst")
        assert counts["labels"] == 0
        assert list((tmp_path / "dst" / "labels").iterdir()) == []

    def test_chay_lan_2_bo_qua_overwrite_thi_lam_lai(self, tmp_path):
        src = _make_split(tmp_path / "src", {"a": "", "b": ""})
        convert_split_to_gray(src, tmp_path / "dst")
        assert convert_split_to_gray(src, tmp_path / "dst")["skipped"] == 2
        assert convert_split_to_gray(src, tmp_path / "dst", overwrite=True)["converted"] == 2

    def test_bao_tien_do(self, tmp_path):
        src = _make_split(tmp_path / "src", {f"a{i}": "" for i in range(5)})
        calls = []
        convert_split_to_gray(src, tmp_path / "dst", progress=lambda done, total: calls.append((done, total)),
                              progress_every=2)
        assert calls == [(2, 5), (4, 5), (5, 5)]

    def test_anh_hong_dem_failed_khong_crash(self, tmp_path):
        src = _make_split(tmp_path / "src", {"a": ""})
        (src / "images" / "hong.jpg").write_bytes(b"khong phai anh")
        counts = convert_split_to_gray(src, tmp_path / "dst")
        assert counts["failed"] == 1
        assert counts["converted"] == 1


class TestValidateLabelFile:
    def _check(self, tmp_path, text):
        path = tmp_path / "x.txt"
        path.write_text(text, encoding="utf-8")
        return validate_label_file(path)

    def test_hop_le_ke_ca_dong_trong(self, tmp_path):
        assert self._check(tmp_path, "0 0.5 0.5 0.2 0.2\n1 0.1 0.1 0.1 0.1\n\n") == []

    def test_file_rong_hop_le(self, tmp_path):
        assert self._check(tmp_path, "") == []

    @pytest.mark.parametrize("text", [
        "0 0.5 0.5 0.2\n",          # thieu 1 so
        "2 0.5 0.5 0.2 0.2\n",      # lop khong ton tai
        "-1 0.5 0.5 0.2 0.2\n",     # lop am
        "0 0.5 1.5 0.2 0.2\n",      # toa do > 1
        "fire 0.5 0.5 0.2 0.2\n",   # khong phai so
    ])
    def test_sai_dinh_dang(self, tmp_path, text):
        assert len(self._check(tmp_path, text)) == 1


def test_label_stats(tmp_path):
    (tmp_path / "a.txt").write_text("0 .5 .5 .1 .1\n1 .5 .5 .1 .1\n0 .2 .2 .1 .1\n", encoding="utf-8")
    (tmp_path / "b.txt").write_text("", encoding="utf-8")
    assert label_stats([tmp_path / "a.txt", tmp_path / "b.txt"]) == {
        "files": 2, "fire": 2, "smoke": 1, "empty": 1}


def test_video_id_of():
    assert video_id_of(Path("record_20260917_234450_f000118.jpg")) == "record_20260917_234450"
    with pytest.raises(ValueError):
        video_id_of(Path("anh_bat_ky.jpg"))


class TestSplitByVideo:
    IMGS = [Path(f"{v}_f{i:06d}.jpg") for v in ("vA", "vB", "vC", "vD") for i in (0, 15)]

    def test_khong_khung_nao_cua_video_test_lot_vao_train(self):
        s = split_by_video(self.IMGS, test_videos={"vB"}, valid_videos={"vD"})
        assert {video_id_of(p) for p in s["test"]} == {"vB"}
        assert {video_id_of(p) for p in s["valid"]} == {"vD"}
        assert {video_id_of(p) for p in s["train"]} == {"vA", "vC"}
        assert sum(len(v) for v in s.values()) == len(self.IMGS)

    def test_video_khong_ton_tai(self):
        with pytest.raises(ValueError):
            split_by_video(self.IMGS, test_videos={"vX"}, valid_videos={"vD"})

    def test_trung_test_va_valid(self):
        with pytest.raises(ValueError):
            split_by_video(self.IMGS, test_videos={"vB"}, valid_videos={"vB"})


def test_label_path_for_chi_thay_thu_muc_images_cuoi():
    p = Path("D:/x/images/train/images/a.jpg")
    assert label_path_for(p) == Path("D:/x/images/train/labels/a.txt")


class TestCountSplit:
    def test_nhanh_thu_muc(self, tmp_path):
        _make_split(tmp_path / "train", {"a": "0 0.5 0.5 0.1 0.1\n", "b": None})
        assert count_split(tmp_path, "train/images") == (2, 1)

    def test_nhanh_txt_tinh_ca_dong_lap(self, tmp_path):
        split = _make_split(tmp_path / "s", {"a": "0 0.5 0.5 0.1 0.1\n", "b": None})
        a, b = split / "images" / "a.png", split / "images" / "b.png"
        write_image_list(tmp_path / "list.txt", [a, a, a, b])
        assert count_split(tmp_path, "list.txt") == (4, 3)

    def test_txt_tro_toi_anh_khong_ton_tai(self, tmp_path):
        write_image_list(tmp_path / "list.txt", [tmp_path / "images" / "mat.png"])
        with pytest.raises(FileNotFoundError):
            count_split(tmp_path, "list.txt")


def test_count_unreviewed(tmp_path):
    split = _make_split(tmp_path / "d", {"v_f000000": "", "v_f000001": "", "v_f000002": ""}, ext=".jpg")
    newest = max(p.stat().st_mtime for p in (split / "images").iterdir())
    later = newest + 3600
    os.utime(split / "labels" / "v_f000001.txt", (later, later))
    assert count_unreviewed(split / "images", split / "labels") == 2


def test_build_list_lap_anh_ir(tmp_path):
    color = _make_split(tmp_path / "c", {"a": "", "b": ""})
    gray = _make_split(tmp_path / "g", {"gray__a": "", "gray__b": ""})
    ir = [Path("x_f000000.jpg"), Path("x_f000001.jpg")]
    out = build_list(color / "images", gray / "images", ir, ir_repeat=3)
    assert len(out) == 2 + 2 + 2 * 3
    assert out.count(Path("x_f000000.jpg")) == 3


def test_write_data_yaml(tmp_path):
    write_data_yaml(tmp_path / "d.yaml", tmp_path, train="train.txt", val="valid.txt",
                    test="D:/abs/test/images")
    cfg = yaml.safe_load((tmp_path / "d.yaml").read_text(encoding="utf-8"))
    assert cfg["train"] == "train.txt"
    assert cfg["val"] == "valid.txt"
    assert cfg["test"] == "D:/abs/test/images"
    assert cfg["names"] == ["fire", "smoke"]
    assert cfg["nc"] == 2
    assert Path(cfg["path"]) == tmp_path.resolve()


# ---------------- Nhap nhan tu file export cua Roboflow ----------------

def test_original_stem():
    assert original_stem("record_20260917_234450_f000005_jpg.rf.3b6c0f3f8c8a9e2d") == \
        "record_20260917_234450_f000005"
    assert original_stem("a_png.rf.ABC123") == "a"
    assert original_stem("record_x_f000001") == "record_x_f000001"


def _make_roboflow_zip(zip_path: Path, names: list[str],
                       entries: dict[str, tuple[str | None, tuple[int, int], str]]) -> None:
    """Gia lap file export YOLOv8 cua Roboflow.

    entries: ten_goc -> (noi dung nhan hoac None = khong co file nhan, (rong, cao), tap).
    Roboflow doi ten file thanh <ten_goc>_jpg.rf.<ma bam>.jpg khi xuat.
    """
    with zipfile.ZipFile(zip_path, "w") as z:
        z.writestr("data.yaml", yaml.safe_dump({"nc": len(names), "names": names}))
        for stem, (label, (w, h), split) in entries.items():
            rf_stem = f"{stem}_jpg.rf.0123abcdef"
            _, buf = cv2.imencode(".jpg", np.zeros((h, w, 3), np.uint8))
            z.writestr(f"{split}/images/{rf_stem}.jpg", buf.tobytes())
            if label is not None:
                z.writestr(f"{split}/labels/{rf_stem}.txt", label)


class TestImportRoboflowExport:
    STEMS = ["v_f000000", "v_f000005", "v_f000010"]
    DRAFT = "0 0.5 0.5 0.9 0.9\n"

    def _night(self, tmp_path):
        return _make_split(tmp_path / "night", {s: self.DRAFT for s in self.STEMS}, ext=".jpg")

    def _all_null(self, size=(30, 20)):
        return {s: ("", size, "train") for s in self.STEMS}

    def _assert_untouched(self, night):
        for s in self.STEMS:
            assert (night / "labels" / f"{s}.txt").read_text(encoding="utf-8") == self.DRAFT

    def test_ghi_de_nhan_nhap_bang_nhan_da_duyet(self, tmp_path):
        night = self._night(tmp_path)
        z = tmp_path / "export.zip"
        _make_roboflow_zip(z, ["fire", "smoke"], {
            "v_f000000": ("1 0.2 0.3 0.1 0.1\n", (30, 20), "train"),
            "v_f000005": ("", (30, 20), "valid"),       # Mark Null
            "v_f000010": (None, (30, 20), "test"),      # Roboflow khong xuat file nhan
        })
        result = import_roboflow_export(z, night / "images", night / "labels")
        assert result == {"written": 3, "empty": 2}
        assert (night / "labels" / "v_f000000.txt").read_text(encoding="utf-8") == "1 0.2 0.3 0.1 0.1\n"
        assert (night / "labels" / "v_f000005.txt").read_text(encoding="utf-8") == ""
        assert (night / "labels" / "v_f000010.txt").read_text(encoding="utf-8") == ""

    @pytest.mark.parametrize("names", [["smoke", "fire"], ["fire", "smoke", "Fire"], ["fire"]])
    def test_sai_ten_hoac_thu_tu_lop_thi_dung(self, tmp_path, names):
        night = self._night(tmp_path)
        z = tmp_path / "export.zip"
        _make_roboflow_zip(z, names, self._all_null())
        with pytest.raises(ValueError, match="lop"):
            import_roboflow_export(z, night / "images", night / "labels")
        self._assert_untouched(night)

    def test_thieu_anh_thi_dung(self, tmp_path):
        night = self._night(tmp_path)
        z = tmp_path / "export.zip"
        entries = self._all_null()
        del entries["v_f000010"]
        _make_roboflow_zip(z, ["fire", "smoke"], entries)
        with pytest.raises(ValueError, match="thieu"):
            import_roboflow_export(z, night / "images", night / "labels")
        self._assert_untouched(night)

    def test_anh_bi_resize_thi_dung(self, tmp_path):
        night = self._night(tmp_path)
        z = tmp_path / "export.zip"
        _make_roboflow_zip(z, ["fire", "smoke"], self._all_null(size=(640, 640)))
        with pytest.raises(ValueError, match="kich thuoc"):
            import_roboflow_export(z, night / "images", night / "labels")
        self._assert_untouched(night)

    def test_nhan_sai_dinh_dang_thi_dung(self, tmp_path):
        night = self._night(tmp_path)
        z = tmp_path / "export.zip"
        entries = self._all_null()
        entries["v_f000000"] = ("5 0.1 0.1 0.1 0.1\n", (30, 20), "train")
        _make_roboflow_zip(z, ["fire", "smoke"], entries)
        with pytest.raises(ValueError, match="dinh dang"):
            import_roboflow_export(z, night / "images", night / "labels")
        self._assert_untouched(night)

    def test_da_giac_doi_thanh_bbox_bao_quanh(self, tmp_path):
        """Roboflow xuat nhan ve bang cong cu da giac / Find Objects with AI dang da giac."""
        night = self._night(tmp_path)
        z = tmp_path / "export.zip"
        entries = self._all_null()
        entries["v_f000000"] = (
            "0 0.2 0.3 0.6 0.3 0.6 0.7 0.2 0.7\n"   # hinh vuong -> x 0.2..0.6, y 0.3..0.7
            "1 0.1 0.1 0.2 0.2 0.3 0.1\n"           # tam giac   -> x 0.1..0.3, y 0.1..0.2
            "0 0.5 0.5 0.1 0.1\n",                  # bbox san co giu nguyen
            (30, 20), "train")
        _make_roboflow_zip(z, ["fire", "smoke"], entries)
        import_roboflow_export(z, night / "images", night / "labels")

        text = (night / "labels" / "v_f000000.txt").read_text(encoding="utf-8")
        rows = [[float(v) for v in line.split()] for line in text.splitlines()]
        assert rows[0] == pytest.approx([0, 0.4, 0.5, 0.4, 0.4])
        assert rows[1] == pytest.approx([1, 0.2, 0.15, 0.2, 0.1])
        assert rows[2] == pytest.approx([0, 0.5, 0.5, 0.1, 0.1])
        assert validate_label_file(night / "labels" / "v_f000000.txt") == []

    def test_dong_6_so_khong_phai_bbox_cung_khong_phai_da_giac(self, tmp_path):
        night = self._night(tmp_path)
        z = tmp_path / "export.zip"
        entries = self._all_null()
        entries["v_f000000"] = ("0 0.1 0.2 0.3 0.4 0.5\n", (30, 20), "train")
        _make_roboflow_zip(z, ["fire", "smoke"], entries)
        with pytest.raises(ValueError, match="dinh dang"):
            import_roboflow_export(z, night / "images", night / "labels")
        self._assert_untouched(night)

    def test_anh_trung_ten_goc_thi_dung(self, tmp_path):
        night = self._night(tmp_path)
        z = tmp_path / "export.zip"
        _make_roboflow_zip(z, ["fire", "smoke"], self._all_null())
        _, buf = cv2.imencode(".jpg", np.zeros((20, 30, 3), np.uint8))
        with zipfile.ZipFile(z, "a") as zf:  # tai len 2 lan -> cung ten goc, khac ma bam
            zf.writestr("valid/images/v_f000000_jpg.rf.ffff9999.jpg", buf.tobytes())
        with pytest.raises(ValueError, match="trung"):
            import_roboflow_export(z, night / "images", night / "labels")
        self._assert_untouched(night)


SCRIPTS_DIR = str(Path(__file__).resolve().parents[1] / "scripts")


# ---------------- Gia lap anh hong ngoai (spec 2026-10-01-irsim-design) ----------------

class TestIrSim:
    H, W = 120, 160
    BOX = (0.5, 0.5, 0.25, 0.3)  # cx, cy, w, h (chuan hoa) -> x 60..100, y 42..78

    def _image(self, value=60):
        img = np.full((self.H, self.W, 3), value, np.uint8)
        # vung "lua" mau cam trong box de mat na YCbCr co tin hieu
        img[50:70, 70:90] = (0, 140, 255)
        return img

    def _box_px(self):
        cx, cy, w, h = self.BOX
        return (int((cx - w / 2) * self.W), int((cy - h / 2) * self.H),
                int((cx + w / 2) * self.W), int((cy + h / 2) * self.H))

    def test_anh_xam_1_kenh_cung_kich_thuoc(self):
        from firesmoke.data.irsim import to_ir_like
        out = to_ir_like(self._image(), [self.BOX], np.random.default_rng(0))
        assert out.dtype == np.uint8
        assert out.shape == (self.H, self.W)

    def test_loi_lua_trang_chay_dung_ti_le(self):
        from firesmoke.data.irsim import to_ir_like
        x1, y1, x2, y2 = self._box_px()
        for seed in range(5):
            out = to_ir_like(self._image(), [self.BOX], np.random.default_rng(seed))
            frac = (out[y1:y2, x1:x2] == 255).mean()
            assert 0.25 <= frac <= 0.55, (seed, frac)

    def test_ngoai_box_khong_bi_to_trang(self):
        from firesmoke.data.irsim import to_ir_like
        x1, y1, x2, y2 = self._box_px()
        out = to_ir_like(self._image(), [self.BOX], np.random.default_rng(1))
        far = np.ones_like(out, dtype=bool)
        far[max(0, y1 - 12):y2 + 12, max(0, x1 - 12):x2 + 12] = False
        assert (out[far] == 255).sum() == 0

    def test_khong_co_box_lua_thi_khong_co_vung_trang(self):
        from firesmoke.data.irsim import to_ir_like
        out = to_ir_like(self._image(), [], np.random.default_rng(2))
        assert (out == 255).sum() == 0

    def test_chi_lay_box_lop_fire(self):
        from firesmoke.data.irsim import fire_boxes_from_label
        text = "0 0.5 0.5 0.2 0.2\n1 0.3 0.3 0.1 0.1\n\n0 0.1 0.2 0.05 0.05\n"
        assert fire_boxes_from_label(text) == [(0.5, 0.5, 0.2, 0.2), (0.1, 0.2, 0.05, 0.05)]

    def test_cung_ten_file_cung_anh_khac_ten_khac_anh(self):
        from firesmoke.data.irsim import irsim_transform
        img, lbl = self._image(), "0 0.5 0.5 0.25 0.3\n"
        a = irsim_transform(img, lbl, "dfire__a.jpg")
        b = irsim_transform(img, lbl, "dfire__a.jpg")
        c = irsim_transform(img, lbl, "dfire__b.jpg")
        assert np.array_equal(a, b)
        assert not np.array_equal(a, c)

    def test_nhieu_sau_khi_thu_ve_640_khong_phu_thuoc_kich_thuoc_goc(self):
        """YOLO thu anh ve 640 px - nhieu phai du manh o kich thuoc do du anh goc lon hay nho."""
        from firesmoke.data.irsim import to_ir_like

        def hp_std_at_640(width):
            img = np.full((width * 3 // 5, width, 3), 60, np.uint8)
            out = to_ir_like(img, [], np.random.default_rng(3))
            out = cv2.resize(out, (640, 384), interpolation=cv2.INTER_AREA).astype(np.float32)
            return np.std(out - cv2.GaussianBlur(out, (5, 5), 0))

        small, large = hp_std_at_640(640), hp_std_at_640(1600)
        assert 0.75 <= large / small <= 1.33, (small, large)

    def test_goc_gan_bang_tam_nhu_camera_that(self):
        """Do that (cung cach do): goc/tam cua camera EZVIZ = 0.97 - toi ria rat nhe."""
        from firesmoke.data.irsim import to_ir_like
        img = np.full((384, 640, 3), 120, np.uint8)
        ratios = []
        for seed in range(10):
            out = to_ir_like(img, [], np.random.default_rng(seed)).astype(np.float32)
            corners = np.concatenate([out[:64, :106].ravel(), out[:64, -106:].ravel(),
                                      out[-64:, :106].ravel(), out[-64:, -106:].ravel()])
            ratios.append(corners.mean() / out[96:288, 160:480].mean())
        assert 0.93 <= np.median(ratios) <= 1.0, ratios

    def test_convert_split_irsim_giu_nhan(self, tmp_path):
        from firesmoke.data.irsim import IRSIM_PREFIX, convert_split_to_irsim
        label = "0 0.5 0.5 0.25 0.3\n1 0.2 0.2 0.1 0.1\n"
        src = _make_split(tmp_path / "src", {"a": label, "nen": None})
        counts = convert_split_to_irsim(src, tmp_path / "dst")
        assert counts == {"converted": 2, "skipped": 0, "failed": 0, "labels": 1}
        out = cv2.imread(str(tmp_path / "dst" / "images" / f"{IRSIM_PREFIX}a.png"), cv2.IMREAD_UNCHANGED)
        assert out.ndim == 2
        assert (tmp_path / "dst" / "labels" / f"{IRSIM_PREFIX}a.txt").read_bytes() == \
            (src / "labels" / "a.txt").read_bytes()


def test_gray_imwrite_that_bai_dem_failed(tmp_path, monkeypatch):
    import firesmoke.data.gray as gray_mod
    src = _make_split(tmp_path / "src", {"a": "0 0.5 0.5 0.1 0.1\n"})
    monkeypatch.setattr(gray_mod.cv2, "imwrite", lambda *a, **k: False)
    counts = convert_split_to_gray(src, tmp_path / "dst")
    assert counts == {"converted": 0, "skipped": 0, "failed": 1, "labels": 0}
    assert list((tmp_path / "dst" / "labels").iterdir()) == []  # khong de lai nhan mo coi


def test_label_path_for_giong_ultralytics():
    from ultralytics.data.utils import img2label_paths
    paths = [r"D:\fpt\do an\X\DATA\interim\night_draft\images\record_1_f000005.jpg",
             r"D:\fpt\do an\X\DATA\processed\final_gray\train\images\gray__dfire__a.png",
             r"D:\x\images\train\images\a.jpg"]
    for p in paths:
        assert label_path_for(Path(p)) == Path(img2label_paths([p])[0])


def test_import_anh_hong_trong_export_bao_valueerror(tmp_path):
    night = _make_split(tmp_path / "night", {"v_f000000": ""}, ext=".jpg")
    z = tmp_path / "export.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("data.yaml", yaml.safe_dump({"nc": 2, "names": ["fire", "smoke"]}))
        zf.writestr("train/images/v_f000000_jpg.rf.abc.jpg", b"khong phai anh")
    with pytest.raises(ValueError, match="doc"):
        import_roboflow_export(z, night / "images", night / "labels")


class TestSummarizeMetrics:
    """Ultralytics chi tra chi so cho cac lop CO MAT trong tap danh gia, theo thu tu ap_class_index."""

    def _metrics(self, present: list[int]):
        from types import SimpleNamespace
        n = len(present)
        box = SimpleNamespace(
            p=np.linspace(0.5, 0.6, n), r=np.array([0.11, 0.22][:n]),
            ap50=np.full(n, 0.3), ap=np.full(n, 0.2), ap_class_index=np.array(present),
            map50=0.3, map=0.2, mp=0.5, mr=0.4)
        return SimpleNamespace(box=box)

    def test_du_2_lop(self, monkeypatch):
        monkeypatch.syspath_prepend(SCRIPTS_DIR)
        from train_yolo import summarize_metrics
        s = summarize_metrics(self._metrics([0, 1]), ["fire", "smoke"])
        assert s["per_class"]["fire"]["recall"] == 0.11
        assert s["per_class"]["smoke"]["recall"] == 0.22

    def test_chi_co_smoke_khong_gan_nham_cho_fire(self, monkeypatch):
        monkeypatch.syspath_prepend(SCRIPTS_DIR)
        from train_yolo import summarize_metrics
        s = summarize_metrics(self._metrics([1]), ["fire", "smoke"])
        assert s["per_class"]["fire"] == {}
        assert s["per_class"]["smoke"]["recall"] == 0.11


def test_wandb_id_ghi_vao_dung_thu_muc_ultralytics_tao(tmp_path, monkeypatch):
    """Ultralytics co the doi ten thu muc (them -2); file id phai nam o thu muc THAT de --resume tim duoc."""
    from types import SimpleNamespace
    monkeypatch.syspath_prepend(SCRIPTS_DIR)
    from train_yolo import _wandb_id_file, make_wandb_id_callback

    save_dir = tmp_path / "runs" / "detect" / "ten_run-2"
    save_dir.mkdir(parents=True)
    make_wandb_id_callback("abc123")(SimpleNamespace(save_dir=str(save_dir)))
    assert _wandb_id_file(save_dir).read_text(encoding="utf-8") == "abc123"
    assert not (tmp_path / "runs" / "detect" / "ten_run").exists()


class TestPreflightCheck:
    def test_nhanh_txt_va_nhanh_thu_muc(self, tmp_path, monkeypatch):
        monkeypatch.syspath_prepend(SCRIPTS_DIR)
        from train_yolo import preflight_check

        split = _make_split(tmp_path / "train", {"a": "0 0.5 0.5 0.1 0.1\n", "b": "1 0.5 0.5 0.1 0.1\n"})
        write_image_list(tmp_path / "train.txt", [split / "images" / "a.png"] * 5)
        write_data_yaml(tmp_path / "data.yaml", tmp_path, train="train.txt", val="train/images",
                        test="khong_co/images")

        info = preflight_check(tmp_path / "data.yaml")
        assert info["splits"]["train"] == {"images": 5, "labels": 5}
        assert info["splits"]["val"] == {"images": 2, "labels": 2}
        assert "test" not in info["splits"]
