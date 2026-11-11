"""Chay toan bo tap danh gia qua cascade va tong hop ket qua.

BUOC: 10
CHAY QUA: scripts/evaluate.py

"ONFIRE-style" nghia la danh gia theo tung TANG chu khong chi ket qua cuoi:
biet duoc moi tang bo sot bao nhieu, giu lai bao nhieu. Nho vay khi ket qua chua dat
ban biet phai sua tang nao, thay vi chi biet "he thong chua tot".
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class EvalSample:
    """Mot doan video trong tap danh gia."""

    video_path: Path
    is_positive: bool     # co chay that khong
    category: str         # "real_fire" | "incense_altar" | "red_led_light" | ...
    expected_level: str   # nhan 3 muc do nguoi gan: "safe" | "suspicious" | "danger"


def load_eval_manifest(manifest_path: str | Path) -> list[EvalSample]:
    """Doc danh sach video danh gia tu file CSV.

    Dinh dang de xuat (data/eval/manifest.csv):
        video_path,is_positive,category,expected_level
        data/positives/real_fire/fire_01.mp4,1,real_fire,danger
        data/hard_negatives/incense_altar/nhang_01.mp4,0,incense_altar,safe

    ⚠️ Tap danh gia PHAI TACH BIET hoan toan voi du lieu da dung de tuning nguong.
    Neu ban tuning nguong Tier 0 tren chinh nhung video nay roi lai bao cao ket qua
    tren chung, con so se dep gia tao. Hay quay rieng: mot bo de tuning (Buoc 5),
    mot bo chi dung duy nhat cho danh gia cuoi (Buoc 10), va khong dung bo sau
    de chinh bat ky tham so nao.
    """
    raise NotImplementedError("TODO Buoc 10: doc manifest CSV")


@dataclass
class EvalReport:
    """Ket qua danh gia day du."""

    overall: dict            # recall, FPR, precision toan he thong
    tier0_only: dict         # ket qua neu chi dung Tier 0 (de so sanh)
    fpr_by_category: dict    # ⭐ bang quan trong nhat
    cascade_efficiency: dict # muc tiet kiem tai nguyen
    kappa_3level: float      # dong thuan 3 muc voi nhan cua nguoi
    per_video: list[dict]    # ket qua tung video - de truy nguoc truong hop sai


def run_evaluation(samples: list[EvalSample], pipeline_factory) -> EvalReport:
    """Chay tung video qua pipeline day du, thu thap ket qua.

    Args:
        pipeline_factory: ham khong tham so, moi lan goi tra ve mot CascadePipeline MOI.

    ⚠️ VI SAO CAN PIPELINE MOI CHO MOI VIDEO (khong dung lai 1 cai):
    Pipeline giu trang thai - khung hinh truoc do, cua so truot, bo dem lien tiep.
    Dung lai pipeline cu thi trang thai cuoi video A se lan sang dau video B,
    tao ra chuyen dong gia va ket qua sai. Loi nay khong bao loi gi ca,
    chi lam so lieu sai lech - rat kho phat hien khi doc bao cao.
    Neu khong tao moi duoc thi bat buoc phai goi pipeline.reset() truoc moi video.

    QUY TAC KET LUAN CHO 1 VIDEO (ban tu chon va ghi vao bao cao):
      - Chi can 1 khung hinh bao "danger" -> ca video tinh la co phat hien?
        (nhay nhat, recall cao nhat, nhung 1 khung hinh nhieu cung tinh la bao)
      - Can N khung hinh lien tiep? (on dinh hon, nhung cham hon)
      - Hay dua tren khoang thoi gian giu trang thai canh bao?
      Khong co dap an duy nhat. Chon roi ghi ro quy uoc - va giu nguyen quy uoc do
      cho MOI phuong an khi so sanh (ablation), neu khong bang so sanh se khong cong bang.

    NEN GHI LAI CA `per_video` de con quay lai xem cu the video nao bi sai
    va xem lai video do bang mat. Chinh nhung truong hop sai nay lam nen phan
    "phan tich loi" trong bao cao - phan the hien nang luc phan tich ro nhat.
    """
    raise NotImplementedError("TODO Buoc 10: chay tap danh gia")


def save_report(report: EvalReport, out_dir: str | Path) -> None:
    """Xuat ket qua ra file de dua vao bao cao.

    Nen xuat:
      - JSON (day du so lieu, de xu ly lai sau)
      - CSV cac bang chinh (de mo bang Excel, chinh sua roi dan vao Word)
      - Bieu do PNG (matplotlib) - bang FPR theo tung loai nhieu rat hop de ve bieu do cot

    Nho ghi ca ngay chay va cau hinh da dung. Sau 2 tuan ban se khong nho
    file ket qua nay ung voi bo tham so nao.
    """
    raise NotImplementedError("TODO Buoc 10: xuat ket qua")
