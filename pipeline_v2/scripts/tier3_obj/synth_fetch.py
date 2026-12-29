"""Tai mo hinh 3D Objaverse (allenai/objaverse, nhan LVIS) cho cac lop YEU cua Tier 3 -> public/objaverse/glbs/<lop_vi>/<uid>.glb.
Toi da --cap mo hinh/lop, bo file > 40 MB. Ghi synth/models.json [{uid, vi, lvis, path}]. 18/10/2026."""
import gzip
import json
import os
import random
import sys

from huggingface_hub import HfApi, hf_hub_download

sys.stdout.reconfigure(encoding="utf-8")
PUB = "E:/firesmoke_obj/public/objaverse"
LVIS2VI = {"candle": "nến", "candle_holder": "chân nến", "oil_lamp": "đèn dầu", "lantern": "đèn trang trí",
           "router_(computer_equipment)": "bộ phát wifi", "table_lamp": "đèn bàn", "pot": "nồi", "saucepan": "nồi",
           "wall_socket": "ổ cắm"}


LVIS2VI_2 = {"curtain": "rèm cửa", "sofa": "sofa", "armchair": "sofa", "bed": "giường", "mattress": "nệm", "pillow": "gối",
             "cushion": "gối", "blanket": "chăn", "newspaper": "giấy", "carton": "thùng carton", "box": "thùng carton",
             "trash_can": "thùng rác", "plastic_bag": "túi nilon", "flower_arrangement": "hoa", "table": "bàn", "desk": "bàn",
             "coffee_table": "bàn", "chair": "ghế", "stool": "ghế", "cabinet": "tủ", "wardrobe": "tủ", "fan": "quạt điện",
             "television_set": "TV", "laptop_computer": "laptop", "lamp": "đèn", "frying_pan": "chảo", "wok": "chảo",
             "tray": "khay kim loại", "kettle": "bình nước", "teakettle": "bình nước", "water_bottle": "bình nước",
             "person": "người", "stove": "bếp gas", "hotplate": "bếp điện"}


def main():
    cap = int(sys.argv[1]) if len(sys.argv) > 1 else 50
    global LVIS2VI
    if len(sys.argv) > 2 and sys.argv[2] == "v2":
        LVIS2VI = LVIS2VI_2
    lvis = json.load(gzip.open(f"{PUB}/lvis-annotations.json.gz"))
    paths = json.load(gzip.open(f"{PUB}/object-paths.json.gz"))
    rng = random.Random(0)
    per_vi, out = {}, []
    api = HfApi()
    for name, vi in LVIS2VI.items():
        uids = list(lvis.get(name, []))
        rng.shuffle(uids)
        for uid in uids:
            if per_vi.get(vi, 0) >= cap or uid not in paths:
                continue
            rp = paths[uid]
            try:
                info = api.get_paths_info("allenai/objaverse", [rp], repo_type="dataset")[0]
                if (info.size or 0) > 40e6:
                    continue
                p = hf_hub_download("allenai/objaverse", rp, repo_type="dataset", local_dir=f"{PUB}/dl", token=False)
            except Exception as e:  # noqa: BLE001
                print("loi", uid, e)
                continue
            out.append({"uid": uid, "vi": vi, "lvis": name, "path": p.replace("\\", "/")})
            per_vi[vi] = per_vi.get(vi, 0) + 1
        print(name, "->", vi, per_vi.get(vi, 0), flush=True)
    os.makedirs("E:/firesmoke_obj/synth", exist_ok=True)
    fn = "models_v2.json" if len(sys.argv) > 2 else "models.json"
    json.dump(out, open(f"E:/firesmoke_obj/synth/{fn}", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("XONG", len(out), "mo hinh", per_vi)


if __name__ == "__main__":
    main()
