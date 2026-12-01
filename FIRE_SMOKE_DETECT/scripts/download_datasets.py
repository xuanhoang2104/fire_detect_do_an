"""BUOC 1 - Tai 3 dataset con lai tu GitHub.

    python scripts/download_datasets.py --sources dfire home_fire
    # (ca 3 nguon nay da duoc tai tay roi - script chi con dung khi can tai lai tren may moi.
    #  ms_fsdb da bi loai khoi ke hoach, xem configs/datasets.yaml)

Zenodo Indoor Fire Smoke da co san trong data/raw/indoor_fire_smoke/, khong can tai lai.

GOI Y:
    subprocess.run(["git", "clone", "--depth", "1", url, dest])
    --depth 1 chi lay ban moi nhat, khong tai toan bo lich su -> nhanh va nhe hon nhieu.

⚠️ SAU KHI TAI XONG, VIEC BAT BUOC PHAI LAM:
    Moi repo dat ten lop va thu tu KHAC NHAU. Phai mo data.yaml (hoac README) cua tung repo,
    kiem tra thu tu lop that, roi cap nhat class_map trong configs/datasets.yaml.
    Dung tin cac gia tri phong doan dang co san trong file cau hinh.

⚠️ Mot so repo khong chua anh truc tiep ma chi co script tai ve, hoac dung Git LFS.
Neu clone xong thay thu muc anh rong hoac cac file anh chi vai KB -> do la con tro LFS,
can chay `git lfs pull`. Neu repo yeu cau tai thu cong tu Google Drive/Baidu
thi ghi lai vao docs/02_dataset_protocol.md de nho.

⚠️ KIEM TRA GIAY PHEP (license) cua tung dataset va ghi vao bao cao.
Mot so dataset chi cho phep dung cho muc dich nghien cuu/hoc thuat.
Do an tot nghiep thuoc dien nay, nhung van phai trich dan nguon day du.
"""

from __future__ import annotations


def main() -> None:
    raise NotImplementedError("TODO Buoc 1: clone cac repo dataset")


if __name__ == "__main__":
    main()
