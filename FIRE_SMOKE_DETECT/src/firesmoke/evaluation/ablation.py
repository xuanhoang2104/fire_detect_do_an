"""Ablation study: tat tung thanh phan de do muc dong gop cua no.

BUOC: 10

VI SAO BAT BUOC PHAI CO: hoi dong se hoi "sao phai lam phuc tap 3 tang the,
dung moi YOLO khong duoc a?". Ablation tra loi cau do bang SO LIEU chu khong bang lap luan:

    "Bo Tier 2, FPR voi nhang tang tu 2% len 45%."
    -> Chung minh Tier 2 la thanh phan thiet yeu, khong phai lam cho phuc tap.

Neu bo mot thanh phan ma ket qua KHONG doi -> thanh phan do that su thua,
nen cat di. Ablation vua de bao ve thiet ke, vua de phat hien phan thua.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class AblationVariant:
    """Mot cau hinh he thong da bi cat bot thanh phan."""

    name: str
    description: str
    disable_tier0: bool = False           # luon chay YOLO, khong loc truoc
    disable_tier2: bool = False           # tin thang YOLO, khong xac nhan theo thoi gian
    disable_flicker: bool = False         # bo dac trung nhap nhay
    disable_spread: bool = False          # bo dac trung lan rong
    disable_persistence: bool = False     # bo dac trung ben vung


# Cac phuong an nen chay. Bo sung neu ban muon kiem chung them gia thuyet nao.
DEFAULT_VARIANTS = [
    AblationVariant("full", "He thong day du 3 tang"),
    AblationVariant("no_tier0", "Bo Tier 0 - luon chay YOLO", disable_tier0=True),
    AblationVariant("no_tier2", "Bo Tier 2 - tin thang ket qua YOLO", disable_tier2=True),
    AblationVariant("no_flicker", "Bo dac trung nhap nhay", disable_flicker=True),
    AblationVariant("no_spread", "Bo dac trung lan rong", disable_spread=True),
    AblationVariant("no_persistence", "Bo dac trung ben vung", disable_persistence=True),
]


def run_ablation(variants: list[AblationVariant], eval_fn) -> dict[str, dict]:
    """Chay tap danh gia voi tung phuong an, tra ve bang ket qua so sanh.

    Args:
        eval_fn: ham nhan 1 AblationVariant, tra ve dict chi so
                 (chay lai run_evaluation voi pipeline da cau hinh theo variant do)

    ⚠️ MOI PHUONG AN PHAI DUNG DUNG MOT TAP DANH GIA va cung mot quy tac ket luan.
    Doi tap hoac doi quy tac giua cac lan chay thi bang so sanh mat y nghia hoan toan.

    ⚠️ CACH "TAT" MOT DAC TRUNG TRONG HE MO can suy nghi:
      - Xoa het cac luat co dung dac trung do? (bo luat thay doi han)
      - Hay dat gia tri dac trung do co dinh (vi du luon = 0)? (bo luat giu nguyen)
      Hai cach cho ket qua khac nhau. Chon mot cach, ghi ro trong bao cao,
      va ap dung nhat quan cho ca 3 dac trung.

    KET QUA CAN TRINH BAY thanh bang nhu sau:

        Phuong an        | Recall | FPR tong | FPR nhang | Ti le chay YOLO
        -----------------|--------|----------|-----------|----------------
        Day du (3 tang)  |        |          |           |
        Bo Tier 0        |        |          |           |
        Bo Tier 2        |        |          |           |
        Bo nhap nhay     |        |          |           |
        Bo lan rong      |        |          |           |
        Bo ben vung      |        |          |           |

    Doc bang: cot nao thay doi manh nhat khi bo thanh phan X, chinh la vai tro cua X.
    Vi du ky vong "Bo Tier 2" se lam cot FPR nhang tang vot -> dung nhu gia thuyet thiet ke.
    """
    raise NotImplementedError("TODO Buoc 10: chay tung phuong an va gom ket qua")
