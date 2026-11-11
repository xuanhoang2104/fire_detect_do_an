"""TIER 2b - He mo (fuzzy logic): tu 3 dac trung thoi gian -> An toan / Nghi ngo / Nguy hiem.

VI SAO DUNG LOGIC MO thay vi if-else:
    Voi if-else, 4.9 Hz va 5.1 Hz cho ket qua trai nguoc han nhau du gan nhu giong nhau.
    Logic mo cho phep mot gia tri thuoc ve nhieu tap cung luc voi muc do khac nhau
    (5 Hz co the "trung binh 60%" va "cao 40%"), nen quyet dinh muot hon va on dinh hon.

VI SAO DUNG LOGIC MO thay vi hoc sau:
    (1) Giai thich duoc: moi canh bao truy nguoc ve luat cu the -> quan trong voi he thong an toan.
    (2) Khong can nhieu du lieu gan nhan 3 muc (thu ma do an nay rat kho co du).
    (3) Nhung dieu ta biet ve dong hoc lua la tri thuc chuyen gia san co, nhung vao luat duoc luon.

Buoc 8 trong docs/00_START_HERE.md
Thiet ke ham thanh vien va luat: configs/fuzzy_rules.yaml
"""
