"""Lop train cho detector do vat Tier 3: CUNG THU TU voi vocabulary trong configs/tier3_context.yaml. Ten tieng Anh dung lam loi
nhac khoi tao dau phan lop YOLOE (get_text_pe). Anh xa sang ten lop OpenImages V7 / LVIS v1."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from objlib import vocab  # noqa: E402

EN = {"bàn thờ": "altar", "nến": "candle", "chân nến": "candle holder", "lư hương": "incense burner", "nhang": "incense stick",
      "đèn dầu": "oil lamp", "bếp gas": "gas stove", "bếp điện": "induction cooker", "rèm cửa": "curtain", "sofa": "sofa",
      "giường": "bed", "nệm": "mattress", "gối": "pillow", "chăn": "blanket", "quần áo": "clothes", "giấy": "paper",
      "thùng carton": "cardboard box", "thùng rác": "trash bin", "túi nilon": "plastic bag", "hoa": "flowers", "bàn": "table",
      "ghế": "chair", "tủ": "cabinet", "thảm": "rug", "cửa": "door", "ổ cắm": "power outlet", "dây điện": "electric cable",
      "quạt điện": "electric fan", "TV": "television", "laptop": "laptop", "bộ phát wifi": "wifi router", "đèn bàn": "desk lamp",
      "đèn": "lamp", "đèn trang trí": "lotus lamp", "nồi": "cooking pot", "chảo": "frying pan", "khay kim loại": "metal tray",
      "đĩa trái cây": "fruit plate", "bình nước": "kettle", "người": "person"}
CLASSES = [(vi, EN[vi]) for vi, cat, prompts in vocab()]
assert len(CLASSES) == len(EN), "tu vung config da doi -> cap nhat EN"

OI_MAP = {"nến": ["Candle"], "bếp gas": ["Gas stove"], "rèm cửa": ["Curtain"], "sofa": ["Couch", "Studio couch", "Sofa bed"],
          "giường": ["Bed"], "gối": ["Pillow"], "thùng carton": ["Box"], "thùng rác": ["Waste container"],
          "túi nilon": ["Plastic bag"], "hoa": ["Flower"],
          "bàn": ["Table", "Coffee table", "Desk", "Kitchen & dining room table"], "ghế": ["Chair", "Stool"],
          "tủ": ["Cabinetry", "Cupboard", "Wardrobe", "Shelf", "Filing cabinet"], "cửa": ["Door"],
          "ổ cắm": ["Power plugs and sockets"], "quạt điện": ["Mechanical fan", "Ceiling fan"], "TV": ["Television"],
          "laptop": ["Laptop"], "đèn": ["Lamp"], "đèn trang trí": ["Lantern"], "chảo": ["Frying pan", "Wok"],
          "khay kim loại": ["Serving tray"], "bình nước": ["Kettle"], "người": ["Person"]}
LVIS_MAP = {"nến": ["candle"], "chân nến": ["candle_holder"], "đèn dầu": ["oil_lamp"], "bếp gas": ["stove"],
            "bếp điện": ["hotplate"], "rèm cửa": ["curtain", "shower_curtain"], "sofa": ["sofa", "sofa_bed"],
            "giường": ["bed", "bunk_bed"], "nệm": ["mattress"], "gối": ["pillow", "cushion"], "chăn": ["blanket"],
            "giấy": ["newspaper"], "thùng carton": ["carton", "box"], "thùng rác": ["trash_can"], "túi nilon": ["plastic_bag"],
            "hoa": ["flower_arrangement"], "bàn": ["table", "coffee_table", "desk", "dining_table", "kitchen_table"],
            "ghế": ["chair", "armchair", "stool", "folding_chair", "rocking_chair", "highchair", "step_stool"],
            "tủ": ["cabinet", "cupboard", "wardrobe", "file_cabinet"], "thảm": ["runner_(carpet)", "doormat"],
            "ổ cắm": ["wall_socket"], "quạt điện": ["fan"], "TV": ["television_set"], "laptop": ["laptop_computer"],
            "bộ phát wifi": ["router_(computer_equipment)"], "đèn bàn": ["table_lamp"], "đèn": ["lamp"],
            "đèn trang trí": ["lantern"], "nồi": ["pot", "saucepan"], "chảo": ["frying_pan", "wok"], "khay kim loại": ["tray"],
            "bình nước": ["kettle", "teakettle", "water_bottle"], "người": ["person"]}
