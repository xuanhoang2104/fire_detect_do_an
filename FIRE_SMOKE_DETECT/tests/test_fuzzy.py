"""Test cho he mo (Buoc 8).

    pytest tests/test_fuzzy.py -v

CACH DUNG: cac test nay mo ta cac KICH BAN DA BIET TRUOC DAP AN.
Viet luat trong configs/fuzzy_rules.yaml cho den khi tat ca deu pass.

⚠️ Khi test fail, hay sua HAM THANH VIEN hoac THEM LUAT.
Dung sua decision_thresholds de "ep" ket qua ra dung - lam vay la dieu chinh
thang do thay vi sua nguyen nhan, va se lam hong cac kich ban khac.

⚠️ Cac gia tri dau vao duoi day dua tren gia dinh chung ve dong hoc lua.
SAU KHI DO SO LIEU THAT o Buoc 7, hay quay lai CAP NHAT cac con so nay
cho khop voi thuc te ban do duoc. Test phai phan anh du lieu that cua ban,
khong phai con so gia dinh.
"""

from __future__ import annotations

import pytest

from firesmoke.config import load_config
from firesmoke.fuzzy.inference import FuzzyInferenceEngine


@pytest.fixture
def engine() -> FuzzyInferenceEngine:
    return FuzzyInferenceEngine(load_config("fuzzy_rules"))


class TestKichBanRoRang:
    """Cac tinh huong ma dap an la hien nhien - phai dung 100%."""

    def test_lua_that_dang_lan_rong(self, engine):
        """Nhap nhay manh + lan rong nhanh + ben vung -> NGUY HIEM."""
        _, label = engine.infer(
            {"flicker_freq_hz": 10.0, "spread_rate": 0.7, "persistence": 0.95}
        )
        assert label == "danger"

    def test_khong_co_gi(self, engine):
        """Khong nhap nhay + khong lan rong + khong ben vung -> AN TOAN."""
        _, label = engine.infer(
            {"flicker_freq_hz": 0.2, "spread_rate": 0.0, "persistence": 0.05}
        )
        assert label == "safe"


class TestNguonNhieuDacThu:
    """⭐ Cac test QUAN TRONG NHAT: day chinh la muc tieu cua ca do an.

    Neu cac test nay pass tren du lieu THAT (khong chi tren so gia dinh),
    ban da giai quyet duoc bai toan dat ra ban dau.
    """

    def test_nhang_ban_tho(self, engine):
        """Nhang: chay lien tuc (persistence cao) nhung khong nhap nhay, khong lan rong.

        ⚠️ Day la kich ban kho nhat va cung la kich ban chac chan bi hoi khi bao ve.
        """
        _, label = engine.infer(
            {"flicker_freq_hz": 0.5, "spread_rate": 0.01, "persistence": 0.92}
        )
        assert label == "safe"

    def test_den_led_do(self, engine):
        """Den LED: hoan toan tinh, khong dao dong."""
        _, label = engine.infer(
            {"flicker_freq_hz": 0.0, "spread_rate": 0.0, "persistence": 1.0}
        )
        assert label == "safe"

    def test_nang_qua_rem(self, engine):
        """Nang qua rem: thay doi rat cham, khong lan rong theo kieu chay.

        ⚠️ CAP NHAT so lieu nay sau khi do that o Buoc 7 - nang qua rem co the
        cho ket qua khac han gia dinh, nhat la khi rem bay theo gio.
        """
        _, label = engine.infer(
            {"flicker_freq_hz": 0.3, "spread_rate": 0.05, "persistence": 0.7}
        )
        assert label == "safe"


class TestKichBanRanhGioi:
    """Cac tinh huong lung chung - nen ra 'suspicious' chu khong nhay han sang 2 dau."""

    def test_nhap_nhay_nhung_chua_lan_rong(self, engine):
        """Co the la lua vua bung (chua kip lan), cung co the la anh sang phan chieu.

        Chua du can cu de ket luan nguy hiem, nhung cung khong nen bo qua.
        """
        _, label = engine.infer(
            {"flicker_freq_hz": 8.0, "spread_rate": 0.05, "persistence": 0.5}
        )
        assert label in ("suspicious", "danger")

    def test_khoi_bep_nau_an(self, engine):
        """Khoi bep: khoi that nhung khong phai chay.

        ⚠️ Day la truong hop kho nhat trong tat ca cac loai nhieu, vi ban chat
        no DUNG LA khoi. Phan biet duoc hay khong phu thuoc vao boi canh
        va dong hoc. Ket qua "suspicious" la chap nhan duoc va hop ly -
        thong bao cho chu nha kiem tra, khong ngat gas.

        Neu he thong cua ban cho ra "safe" cho khoi bep, hay can nhac: khoi bep
        that su co the tro thanh chay that (quen tat bep). Bao "suspicious"
        an toan hon "safe".
        """
        score, label = engine.infer(
            {"flicker_freq_hz": 1.5, "spread_rate": 0.3, "persistence": 0.8}
        )
        assert label in ("safe", "suspicious")


class TestTruongHopDacBiet:
    def test_khong_luat_nao_kich_hoat(self, engine):
        """Dau vao la (vd tat ca deu 0) ma khong luat nao phu.

        Khong duoc nem loi chia cho 0. Phai tra ve mot ket qua co y nghia
        va nen ghi log de ban biet bo luat con lo hong.
        """
        score, label = engine.infer(
            {"flicker_freq_hz": 0.0, "spread_rate": 0.0, "persistence": 0.0}
        )
        assert label in ("safe", "suspicious", "danger")
        assert 0 <= score <= 100

    def test_gia_tri_vuot_mien(self, engine):
        """Tan so do duoc 25 Hz nhung mien chi den 20 -> khong duoc bao loi."""
        score, label = engine.infer(
            {"flicker_freq_hz": 25.0, "spread_rate": 1.5, "persistence": 1.0}
        )
        assert label in ("safe", "suspicious", "danger")
