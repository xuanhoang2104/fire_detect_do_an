"""Cac chi so danh gia.

BUOC: 10

Y NGHIA THUC TE CUA TUNG CHI SO (hieu ky truoc khi tinh - hoi dong se hoi):

    TP (dung duong tinh) : co chay that, he thong bao  -> DUNG
    FN (sai am tinh)     : co chay that, he thong im   -> NGUY HIEM NHAT (chay nha)
    FP (sai duong tinh)  : khong chay, he thong bao    -> phien toai, mat long tin
    TN (dung am tinh)    : khong chay, he thong im     -> DUNG

    Recall = TP / (TP + FN)
        "Trong 100 dam chay that, bat duoc bao nhieu" -> chi so SONG CON cua do an

    FPR (ti le bao gia) = FP / (FP + TN)
        "Trong 100 tinh huong binh thuong, bao nham bao nhieu lan"
        -> chi so quyet dinh he thong co dung duoc trong nha that hay khong

    Precision = TP / (TP + FP)
        "Trong 100 lan bao, dung bao nhieu lan"
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class BinaryMetrics:
    """Ket qua danh gia nhi phan (co chay / khong chay)."""

    tp: int
    fp: int
    fn: int
    tn: int

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else 0.0

    @property
    def false_positive_rate(self) -> float:
        return self.fp / (self.fp + self.tn) if self.fp + self.tn else 0.0

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0


def compute_binary_metrics(y_true: list[int], y_pred: list[int]) -> BinaryMetrics:
    """Dem TP/FP/FN/TN. 1 = co chay/khoi that, 0 = khong.

    ⚠️ QUY UOC GOP 3 MUC VE NHI PHAN: "suspicious" tinh la bao (1) hay khong bao (0)?
    Hai cach cho 2 con so rat khac nhau. Hay bao cao CA HAI:
      - Coi suspicious = bao   -> recall cao hon, FPR cao hon
      - Coi suspicious = khong -> recall thap hon, FPR thap hon
    Va ghi ro quy uoc duoi moi bang so lieu. Bang so khong ghi quy uoc thi vo nghia,
    va hoi dong se hoi ngay.
    """
    if len(y_true) != len(y_pred):
        raise ValueError("y_true va y_pred phai cung do dai")
    pairs = list(zip(y_true, y_pred))
    return BinaryMetrics(tp=sum(t == 1 and p == 1 for t, p in pairs), fp=sum(t == 0 and p == 1 for t, p in pairs),
                         fn=sum(t == 1 and p == 0 for t, p in pairs), tn=sum(t == 0 and p == 0 for t, p in pairs))


def compute_fpr_by_category(
    y_true: list[int], y_pred: list[int], categories: list[str]
) -> dict[str, float]:
    """FPR rieng cho tung loai nhieu.

    ⭐ DAY LA BANG QUAN TRONG NHAT CUA DO AN. No tra loi truc tiep cau hoi
    "he thong co bi nhang ban tho lam bao dong gia khong" - dung muc tieu ban dat ra.

    Ket qua mong doi:
        {"incense_altar": 0.02, "red_led_light": 0.00, "sunlight_curtain": 0.05,
         "cooking_smoke": 0.15, "water_vapor": 0.10}

    Chi tinh tren cac mau co y_true == 0.

    ⚠️ Loai nao FPR cao thi dung giau - hay phan tich VI SAO va de xuat huong khac phuc.
    Vi du khoi bep thuong kho nhat vi no la khoi that, chi khac o boi canh.
    Mot bao cao chi ra duoc diem yeu va ly giai duoc nguyen nhan luon duoc danh gia
    cao hon bao cao chi toan so dep.
    """
    out: dict[str, list[int]] = {}
    for t, p, c in zip(y_true, y_pred, categories):
        if t == 0:
            out.setdefault(c, []).append(p)
    return {c: sum(v) / len(v) for c, v in out.items()}


def compute_cohens_kappa(labels_a: list[str], labels_b: list[str]) -> float:
    """Muc do dong thuan giua 2 nguoi gan nhan (hoac giua he thong va nguoi).

    VI SAO KHONG DUNG TI LE TRUNG KHOP DON GIAN: neu 90% doan video la "safe",
    hai nguoi cu doan bua "safe" cung trung nhau 90%. Kappa loai bo phan trung nhau
    do may rui, nen phan anh dung hon.

    THANG DOC KET QUA:
        < 0.20  rat kem      0.21-0.40 kem       0.41-0.60 trung binh
        0.61-0.80 tot        0.81-1.00 rat tot

    DUNG O 2 CHO trong do an:
      1. Giua BAN va MOT NGUOI KHAC cung gan nhan 3 muc (docs/02 muc 6).
         Kappa thap -> dinh nghia 3 muc cua ban chua du ro, phai viet lai dinh nghia
         roi gan nhan lai. Day la "annotation audit" trong GD4-W8.
      2. Giua HE THONG va NHAN CUA NGUOI -> do chat luong phan 3 muc cua he mo.

    GOI Y: sklearn.metrics.cohen_kappa_score (nho doi nhan chu sang so truoc).
    """
    if len(labels_a) != len(labels_b) or not labels_a:
        raise ValueError("2 danh sach nhan phai cung do dai va khong rong")
    n = len(labels_a)
    cats = sorted(set(labels_a) | set(labels_b))
    po = sum(a == b for a, b in zip(labels_a, labels_b)) / n
    pe = sum((labels_a.count(c) / n) * (labels_b.count(c) / n) for c in cats)
    return 1.0 if pe >= 1.0 else (po - pe) / (1 - pe)


def compute_cascade_efficiency(stats: dict) -> dict[str, float]:
    """Tinh muc tiet kiem tai nguyen nho kien truc phan tang.

    Args:
        stats: ket qua tu CascadePipeline.get_stats()

    Returns:
        {"wakeup_rate": ..., "yolo_run_rate": ..., "compute_saved_pct": ...}

    Cau ket luan mong muon co trong bao cao:
        "Nho Tier 0, he thong chi phai chay YOLO tren 3.2% so khung hinh,
         tiet kiem 96.8% chi phi tinh toan so voi chay YOLO lien tuc."

    ⚠️ De thuyet phuc hon nua, hay do THEM thoi gian thuc te: chay 10 phut video
    voi cascade day du va voi che do luon chay YOLO, so sanh thoi gian CPU tieu ton.
    Con so do an tuong hon nhieu so voi ti le phan tram thuan tuy.
    """
    n = stats.get("total_frames", 0)
    if not n:
        return {"wakeup_rate": 0.0, "yolo_run_rate": 0.0, "compute_saved_pct": 0.0}
    yolo = stats.get("tier1_runs", 0) / n
    return {"wakeup_rate": stats.get("tier0_triggers", 0) / n, "yolo_run_rate": yolo,
            "compute_saved_pct": round((1 - yolo) * 100, 4)}
