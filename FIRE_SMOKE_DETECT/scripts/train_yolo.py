"""BUOC 6 - Train YOLOv8 cho Tier 1 (phat hien vung lua/khoi co bounding box).

    python scripts/train_yolo.py --epochs 50                      # baseline, tham so Ultralytics mac dinh
    python scripts/train_yolo.py --epochs 80 --aug fire           # augmentation chinh rieng cho lua/khoi
    python scripts/train_yolo.py --model yolov8s.pt --aug fire    # doi kien truc de so sanh
    python scripts/train_yolo.py --resume --name <ten_run_cu>     # chay tiep khi bi ngat giua chung

🎯 TRUOC KHI CHAY: mo docs/03_model_selection.md phan B, tra loi vi sao chon YOLOv8,
vi sao ban n hay s, vi sao dung pretrained. Viet TRUOC khi train.

=========================== VI SAO SCRIPT NAY DAI HON 5 DONG ===========================

Goi model.train() chi mat 5 dong. Nhung de con so dua vao bao cao co gia tri, can them:

  1. KIEM TRA TRUOC KHI CHAY (preflight)   - fail ngay trong 2 giay thay vi chet sau 20 phut
  2. AUGMENTATION DUNG VOI BAI TOAN LUA    - mac dinh cua Ultralytics khong biet "lua boc len tren"
  3. CHAY TIEP DUOC KHI BI NGAT (resume)   - da tung crash 1 lan vi het RAM
  4. DANH GIA TREN TAP TEST RIENG          - Ultralytics chi tu danh gia tren tap valid
  5. XUAT SO LIEU DANG MAY DOC DUOC (JSON) - de dan thang vao docs/04_experiment_log.md

========================= CHI SO NAO QUAN TRONG NHAT VOI DO AN =========================

⚠️ KHONG phai mAP. Voi he thong bao chay:

    Recall(fire)  = trong 100 dam chay that, model khoanh trung duoc bao nhieu  <- SONG CON
    Precision     = trong 100 lan bao co lua, dung bao nhieu                    <- it quan trong hon

Bo sot 1 dam chay that = he thong vo dung. Bao nham 1 lan = Tier 2 loc di, khong thiet hai gi.
Vi vay khi doc ket qua: nhin RECALL truoc, mAP sau. Va nhin o "fire -> background" trong
confusion matrix - do la so dam chay bi bo sot hoan toan.

Tier 1 cung khong chay mot minh: nguong suy luan conf_threshold trong configs/cascade.yaml
dat THAP (0.25) de uu tien recall, vi da co Tier 2 loc lai phia sau.

=============================== HAN CHE CAN NEU TRONG BAO CAO ===============================

- Tap valid KHONG co anh D-Fire (bo nay khong chia san tap valid) - xem docs/11 muc 6 #9.
- Anh nen cua D-Fire gan nhu toan ngoai troi, khong dai dien cho boi canh trong nha.
- mAP do tren tap test cong khai, KHONG phai tren video tu quay - so lieu that ve
  FPR theo tung loai nhieu chi co o Buoc 10.

SAU KHI TRAIN XONG, BAT BUOC XEM 4 THU (script tu in duong dan o cuoi):
    results.png · confusion_matrix.png · val_batch0_pred.jpg · metrics_summary.json
Cach doc chi tiet: xem phan dau docs/04_experiment_log.md.
"""

from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

import torch
import yaml
from dotenv import load_dotenv
from ultralytics import YOLO, settings

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from firesmoke.config import PROJECT_ROOT  # noqa: E402
from firesmoke.data.night import count_split  # noqa: E402

# Doc WANDB_API_KEY tu .env o thu muc goc (file nay KHONG commit len git).
# wandb.init() tu doc bien moi truong nay, khong can truyen key vao dau ca.
load_dotenv(PROJECT_ROOT / ".env")

# ============================================================================
# Bo tham so augmentation
# ============================================================================
# "default": giu nguyen mac dinh Ultralytics - dung lam MOC SO SANH (baseline).
# "fire"   : chinh rieng cho bai toan lua/khoi. Moi thay doi deu co ly do, khong chinh bua.
#            Can cu: docs/02_dataset_protocol.md muc 7 (bang "Tang cuong du lieu").
AUG_PRESETS: dict[str, dict[str, float | int]] = {
    "default": {},
    "fire": {
        # Mau la DAC TRUNG CHINH cua lua (cam/do). Doi mau manh se day model sang hoc
        # hinh dang thay vi mau -> giam kha nang phan biet. Giam so voi mac dinh 0.015.
        "hsv_h": 0.010,
        # Do bao hoa: giu vua phai. Lua that co do bao hoa cao, nhung camera dan dung
        # (nhat la ban dem) lam nhat mau di - can mot it bien thien de model chiu duoc.
        "hsv_s": 0.6,
        # Do sang: giu cao (mac dinh 0.4). Day la bien thien THUC TE nhat - cung mot
        # phong luc ban ngay, ban dem bat den, ban dem tat den khac nhau rat nhieu.
        "hsv_v": 0.4,
        # Xoay nhe: camera gan tuong co the bi lech vai do. Mac dinh Ultralytics la 0.
        "degrees": 10.0,
        # ⚠️ TUYET DOI GIU 0.0 - lua luon boc LEN TREN. Anh lat nguoc la phi vat ly,
        # day model hoc dac trung sai.
        "flipud": 0.0,
        # Lat ngang thi duoc: dam chay co the o ben trai hoac ben phai khung hinh.
        "fliplr": 0.5,
        # Mosaic ghep 4 anh -> tang da dang ngu canh, giup model bot phu thuoc vao nen.
        "mosaic": 1.0,
        # Tat mosaic o 10 epoch cuoi de model hoc tren anh that truoc khi ket thuc.
        "close_mosaic": 10,
    },
}


def preflight_check(data_path: Path) -> dict:
    """Kiem tra dataset TRUOC khi bat dau train, de fail ngay thay vi chet giua chung.

    Tra ve dict thong tin dataset (dung de ghi vao file metrics_summary.json).
    """
    if not data_path.exists():
        raise FileNotFoundError(
            f"Khong thay {data_path}\n"
            "Chay 'python scripts/prepare_data.py' (Buoc 2) de sinh data.yaml truoc."
        )

    cfg = yaml.safe_load(data_path.read_text(encoding="utf-8"))
    root = Path(cfg["path"])
    if not root.exists():
        raise FileNotFoundError(
            f"data.yaml tro toi thu muc khong ton tai: {root}\n"
            "Sua truong 'path' trong data.yaml, hoac chay lai scripts/prepare_data.py."
        )

    info: dict = {"data_yaml": str(data_path), "root": str(root),
                  "classes": cfg.get("names"), "splits": {}}

    print(f"Dataset : {root}")
    print(f"Lop     : {cfg.get('names')}  (nc = {cfg.get('nc')})")

    for split_key in ("train", "val", "test"):
        rel = cfg.get(split_key)
        if not rel:
            continue
        # rel la thu muc anh HOAC file .txt liet ke anh (du lieu ban dem dung .txt de lap anh)
        target = root / rel
        if not target.exists():
            if split_key == "test":
                print(f"  [bo qua] khong thay tap test: {target}")
                continue
            raise FileNotFoundError(f"Thieu du lieu bat buoc cho '{split_key}': {target}")

        n_images, n_labels = count_split(root, rel)
        info["splits"][split_key] = {"images": n_images, "labels": n_labels}
        print(f"  {split_key:<6} {n_images:>6} anh / {n_labels:>6} nhan")

        if n_images == 0:
            raise ValueError(f"Tap '{split_key}' khong co anh nao: {target}")
        if n_labels < n_images:
            print(f"  [canh bao] {split_key}: thieu {n_images - n_labels} file nhan "
                  "(anh thieu nhan bi Ultralytics coi la anh nen)")

    return info


def check_resources(workers: int, batch: int) -> None:
    """Canh bao som ve RAM/VRAM - da tung crash vi cai nay (docs/11 muc 7)."""
    if torch.cuda.is_available():
        props = torch.cuda.get_device_properties(0)
        print(f"GPU     : {props.name}  ({props.total_memory / 1e9:.1f} GB VRAM)")
    else:
        print("GPU     : KHONG CO - train tren CPU se rat lau (nhieu gio den vai ngay).")
        print("          Can nhac dung Google Colab (co GPU mien phi) cho buoc nay.")

    try:
        import psutil  # ultralytics da keo theo psutil, khong can cai them

        mem = psutil.virtual_memory()
        free_gb = mem.available / 1e9
        print(f"RAM     : con trong {free_gb:.1f} / {mem.total / 1e9:.1f} GB")
        # Moi worker giu vai anh da giai ma + mosaic ghep 4 anh -> ton RAM theo so worker.
        if free_gb < 6 and workers > 2:
            print(f"  [canh bao] RAM trong thap ma dang dung workers={workers}. "
                  "Neu gap loi 'Insufficient memory', chay lai voi --workers 2 "
                  f"hoac --batch {max(4, batch // 2)}.")
    except ImportError:
        pass


def _wandb_id_file(run_dir: Path) -> Path:
    return run_dir / "wandb_run_id.txt"


def make_wandb_id_callback(run_id: str):
    """Callback ghi wandb run id vao DUNG thu muc Ultralytics vua tao (trainer.save_dir).

    Khong duoc tao truoc thu muc runs/detect/<ten> de ghi id: Ultralytics thay ten da ton tai se
    tu doi thanh <ten>-2, va file id nam lac o thu muc cu -> --resume khong tim thay.
    """
    def _save(trainer) -> None:
        _wandb_id_file(Path(trainer.save_dir)).write_text(run_id, encoding="utf-8")
    return _save


def setup_wandb(enabled: bool, project: str, run_name: str, config: dict,
                 run_dir: Path | None = None, resume: bool = False):
    """Bat log len Weights & Biases cho qua trinh train YOLO.

    HAI VIEC PHAI LAM, thieu 1 trong 2 la khong co log:

      1. Bat setting 'wandb' cua Ultralytics (mac dinh TAT). Khi bat, Ultralytics tu
         log loss/mAP/precision/recall sau MOI epoch - day moi la phan gia tri nhat.
      2. Tu goi wandb.init() TRUOC khi train. Callback cua Ultralytics co dieu kien
         `if not wb.run` nen no se dung lai run nay. Neu khong tu init, Ultralytics
         lay ten project = duong dan luu ket qua -> thanh "D:-fpt-do an-..." tren wandb.

    ⚠️ TRUONG HOP --resume: neu goi wandb.init() nhu binh thuong, wandb se tao 1 RUN MOI
    hoan toan - duong cong loss/mAP tren dashboard bi CAT LAM DOI, khong noi tiep duoc.
    Cach xu ly: lan chay dau tien luu lai `run.id` vao file trong thu muc run (make_wandb_id_callback); lan --resume
    doc lai id do, truyen vao wandb.init(id=..., resume="allow") de wandb NOI TIEP dung
    vao cung 1 duong cong thay vi ve them 1 duong moi.

    ⚠️ Moi loi lien quan wandb deu bi nuot o day: mot ca train 3 tieng khong duoc
    chet chi vi mat mang hay chua dang nhap. Tra ve None thi train van chay binh thuong.
    """
    if not enabled:
        settings.update({"wandb": False})
        return None

    resume_id = None
    if resume and run_dir is not None:
        id_file = _wandb_id_file(run_dir)
        if id_file.exists():
            resume_id = id_file.read_text(encoding="utf-8").strip()
        else:
            print(f"[canh bao] --resume nhung khong thay {id_file} - "
                  "se tao run wandb MOI thay vi noi tiep run cu.")

    try:
        import wandb

        settings.update({"wandb": True})   # viec 1
        run = wandb.init(
            project=project, name=run_name, config=config,
            id=resume_id, resume="allow" if resume_id else None,
        )  # viec 2
        if resume_id:
            print(f"wandb   : NOI TIEP run cu '{run_name}' (id={resume_id})")
        else:
            # File id do make_wandb_id_callback ghi khi train bat dau, vao thu muc Ultralytics tao
            print(f"wandb   : dang log vao project '{project}', run '{run_name}'")
        return run
    except Exception as exc:  # noqa: BLE001 - co tinh bat rong, xem giai thich o docstring
        print(f"[canh bao] Khong bat duoc wandb ({type(exc).__name__}: {exc})")
        print("           Train van chay binh thuong, chi la khong co log tren wandb.")
        print("           Kiem tra: WANDB_API_KEY trong .env, hoac chay 'wandb login'.")
        settings.update({"wandb": False})
        return None


def log_final_to_wandb(run, results: dict, run_dir: Path) -> None:
    """Gui ket qua cuoi cung + anh bieu do len wandb (Ultralytics khong tu lam phan nay).

    Ultralytics chi log chi so theo epoch tren tap VALID. Ba thu duoi day phai tu gui:
      - Chi so tren tap TEST (tap Ultralytics khong dung toi)
      - results.png / confusion_matrix.png / val_batch0_pred.jpg

    ⚠️ ULTRALYTICS TU DONG RUN NGAY KHI model.train() KET THUC (callback noi bo
    on_train_end goi wandb.run.finish()) - TRUOC KHI ham nay duoc goi (danh gia tap
    test xay ra SAU train()). Ghi truc tiep vao doi tuong `run` (da dong) se bi
    wandb AM THAM BO QUA (khong loi, chi in canh bao "Run is finished..."). Da gap
    that: ket qua test bi mat khoi wandb du train thanh cong.

    Cach xu ly: MO LAI dung run do bang id (wandb.init(id=..., resume="must")) truoc
    khi ghi, roi tu dong lai. Ham nay tu quan ly ca viec dong run - noi goi KHONG
    can goi run.finish() rieng nua.
    """
    if run is None:
        return

    try:
        import wandb

        # "must" doi hoi trang thai cuc bo ma tien trinh moi nay khong co (da test
        # that va bi loi "run has not been initialized") - "allow" moi dung: no NOI
        # TIEP dung run neu id ton tai tren server, ma khong doi hoi gi them.
        run = wandb.init(id=run.id, resume="allow", project=run.project)

        # Dua len summary de bang so sanh cac run tren wandb hien duoc ngay cac so nay
        for split in ("val", "test"):
            if split not in results:
                continue
            run.summary[f"{split}/mAP50"] = results[split]["mAP50"]
            run.summary[f"{split}/mAP50-95"] = results[split]["mAP50_95"]
            run.summary[f"{split}/recall_mean"] = results[split]["recall_mean"]
            for cls_name, m in results[split]["per_class"].items():
                if m:
                    run.summary[f"{split}/recall_{cls_name}"] = m["recall"]
                    run.summary[f"{split}/precision_{cls_name}"] = m["precision"]

        images = {}
        for fname, key in (
            ("results.png", "curves/results"),
            ("confusion_matrix.png", "curves/confusion_matrix"),
            ("confusion_matrix_normalized.png", "curves/confusion_matrix_normalized"),
            ("val_batch0_pred.jpg", "predictions/val_batch0"),
        ):
            path = run_dir / fname
            if path.exists():
                images[key] = wandb.Image(str(path))
        if images:
            run.log(images)

        print(f"wandb   : da gui ket qua cuoi + {len(images)} anh len {run.url}")
        run.finish()
    except Exception as exc:  # noqa: BLE001
        print(f"[canh bao] Khong gui duoc ket qua cuoi len wandb: {exc}")


def _split_md_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _no_accents(text: str) -> str:
    """Bo dau tieng Viet + chu thuong, de ghep ten cot khong phu thuoc dau.

    Can thiet vi tieu de cot viet co dau ("Ngày", "Thư mục kết quả") - so sanh truc tiep
    voi chuoi khong dau se luon truot: "ngay" in "ngày" -> False.
    """
    decomposed = unicodedata.normalize("NFD", text.lower())
    stripped = "".join(c for c in decomposed if unicodedata.category(c) != "Mn")
    return stripped.replace("đ", "d")  # 'd' khong tach duoc bang NFD, phai doi tay


def append_to_experiment_log(results: dict, log_path: Path, heading_keyword: str = "Tier 1 YOLO") -> bool:
    """Ghi ket qua train vao bang nhat ky trong docs/04_experiment_log.md.

    CACH LAM AN TOAN (file nay ban cung sua bang tay, khong duoc lam hong):
      - Chi dong toi DUNG bang duoi tieu de chua `heading_keyword`, khong dung den phan khac.
      - Uu tien DIEN VAO DONG TRONG co san (dong chua co so lieu mAP50) - giong cach nguoi
        dung tu dien vao mau. Het dong trong moi them dong moi o cuoi bang.
      - Ghep o theo TEN COT doc tu dong tieu de, khong ghep theo vi tri - neu sau nay ban
        them/bot cot thi van ghi dung cho, khong lech bang.

    Tra ve True neu ghi duoc.
    """
    if not log_path.exists():
        print(f"[canh bao] Khong thay {log_path} - bo qua buoc ghi nhat ky.")
        return False

    lines = log_path.read_text(encoding="utf-8").splitlines()

    # --- Tim bang nam duoi tieu de ---
    heading_idx = next((i for i, l in enumerate(lines)
                        if l.startswith("#") and heading_keyword in l), None)
    if heading_idx is None:
        print(f"[canh bao] Khong tim thay muc '{heading_keyword}' trong {log_path.name}.")
        return False

    # Lay DUNG khoi bang lien tuc ngay duoi tieu de. Phai dung lai o dong dau tien khong
    # bat dau bang "|" - neu quet theo so dong co dinh se an sang ca bang cua MUC KE TIEP,
    # va dong moi bi chen nham vao bang khac (da gap loi nay khi test).
    table_idx: list[int] = []
    for i in range(heading_idx + 1, len(lines)):
        if lines[i].lstrip().startswith("|"):
            table_idx.append(i)
        elif table_idx:
            break
    if len(table_idx) < 3:  # can it nhat: tieu de + duong ke + 1 dong du lieu
        print(f"[canh bao] Khong doc duoc bang duoi muc '{heading_keyword}'.")
        return False

    headers = _split_md_row(lines[table_idx[0]])
    data_idx = table_idx[2:]

    # --- Chuan bi gia tri cho tung cot ---
    # Uu tien so lieu tap TEST (model chua tung nhin thay) - do moi la so dua vao bao cao.
    split_used = "test" if "test" in results else "val"
    m = results[split_used]
    cfg = results["config"]
    fire = m["per_class"].get("fire", {})

    note = (f"Tap {split_used}. recall(fire)={fire.get('recall', '?')}, "
            f"aug={cfg['aug_preset']}, seed={cfg['seed']}")
    if cfg.get("epochs_completed") and cfg["epochs_completed"] < cfg["epochs"]:
        note += f". Dung som o epoch {cfg['epochs_completed']}/{cfg['epochs']} (patience={cfg['patience']})"
    if results.get("wandb_url"):
        note += f". [wandb]({results['wandb_url']})"

    run_rel = Path(results["run_dir"])
    try:
        run_rel = run_rel.relative_to(PROJECT_ROOT)
    except ValueError:
        pass

    # Ghep theo TU KHOA trong ten cot (chu thuong, bo dau) thay vi theo vi tri
    values = {
        "model": cfg["model"].replace(".pt", ""),
        "imgsz": str(cfg["imgsz"]),
        "epoch": str(cfg.get("epochs_completed") or cfg["epochs"]),
        "map50": f"**{m['mAP50']:.3f}**",
        "recall": f"**{m['recall_mean']:.3f}**",
        "precision": f"{m['precision_mean']:.3f}",
        "thay": f"aug={cfg['aug_preset']}, batch={cfg['batch']}",
        "thu muc": f"`{run_rel}`",
        "nhan xet": note,
        "ngay": datetime.now().strftime("%d/%m/%Y"),
    }

    def cell_for(header: str, index_value: str) -> str:
        h = _no_accents(header)
        if h.strip() == "#":
            return index_value
        for key, val in values.items():
            if key in h:
                return val
        return ""

    # --- Tim dong trong de dien vao (dong chua co so lieu mAP50) ---
    map_col = next((i for i, h in enumerate(headers) if "map50" in _no_accents(h)), None)
    target_line = None
    row_number = len(data_idx) + 1
    for n, idx in enumerate(data_idx, start=1):
        cells = _split_md_row(lines[idx])
        if map_col is not None and map_col < len(cells) and not cells[map_col]:
            target_line, row_number = idx, (cells[0] or str(n))
            break

    new_row = "| " + " | ".join(cell_for(h, str(row_number)) for h in headers) + " |"

    if target_line is not None:
        lines[target_line] = new_row          # dien vao dong trong co san
    else:
        lines.insert(data_idx[-1] + 1, new_row)  # het dong trong -> them dong moi

    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return True


def summarize_metrics(metrics, class_names: list[str]) -> dict:
    """Rut cac chi so quan trong tu ket qua val() thanh dict de ghi JSON."""
    box = metrics.box
    # Ultralytics chi tra chi so cho cac lop CO MAT trong tap danh gia, xep theo ap_class_index -
    # lay box.r[i] theo ma lop se lech lop khi tap danh gia thieu 1 lop. Lop vang mat -> {}.
    per_class: dict[str, dict[str, float]] = {name: {} for name in class_names}
    for j, cls_id in enumerate(box.ap_class_index):
        per_class[class_names[int(cls_id)]] = {
            "precision": round(float(box.p[j]), 4),
            "recall": round(float(box.r[j]), 4),
            "mAP50": round(float(box.ap50[j]), 4),
            "mAP50_95": round(float(box.ap[j]), 4),
        }

    return {
        "mAP50": round(float(box.map50), 4),
        "mAP50_95": round(float(box.map), 4),
        "precision_mean": round(float(box.mp), 4),
        "recall_mean": round(float(box.mr), 4),
        "per_class": per_class,
    }


def print_metrics_table(title: str, summary: dict) -> None:
    print(f"\n{title}")
    print("-" * 64)
    print(f"{'Lop':<12} {'Recall':>9} {'Precision':>11} {'mAP50':>9} {'mAP50-95':>10}")
    for name, m in summary["per_class"].items():
        if m:
            print(f"{name:<12} {m['recall']:>9.3f} {m['precision']:>11.3f} "
                  f"{m['mAP50']:>9.3f} {m['mAP50_95']:>10.3f}")
    print("-" * 64)
    print(f"{'TRUNG BINH':<12} {summary['recall_mean']:>9.3f} "
          f"{summary['precision_mean']:>11.3f} {summary['mAP50']:>9.3f} "
          f"{summary['mAP50_95']:>10.3f}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Train YOLOv8 cho Tier 1 (phat hien lua/khoi)",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--data", default="data/processed/final/data.yaml")
    parser.add_argument("--model", default="yolov8n.pt",
                         help="Pretrained COCO de fine-tune: yolov8n.pt (nhanh) / yolov8s.pt (chinh xac hon)")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--imgsz", type=int, default=640,
                         help="960 bat dam chay nho tot hon nhung cham va ton VRAM hon")
    parser.add_argument("--batch", type=int, default=16,
                         help="Dat -1 de Ultralytics tu do VRAM va chon (AutoBatch)")
    parser.add_argument("--workers", type=int, default=4,
                         help="So tien trinh doc/giai ma anh. Mac dinh Ultralytics la 8 - da gay "
                              "OutOfMemory tren may 16GB RAM. Giam con 2 neu van loi bo nho.")
    parser.add_argument("--aug", choices=sorted(AUG_PRESETS), default="default",
                         help="'default' de lam moc so sanh; 'fire' da chinh rieng cho lua/khoi")
    parser.add_argument("--patience", type=int, default=20,
                         help="Dung som neu sau bay nhieu epoch khong cai thien (tiet kiem thoi gian)")
    parser.add_argument("--seed", type=int, default=0,
                         help="Co dinh de chay lai ra ket qua giong nhau - bat buoc khi so sanh 2 lan train")
    parser.add_argument("--name", default=None,
                         help="Ten lan chay. Mac dinh tu sinh theo model/imgsz/epochs/aug de tra cuu duoc sau nay")
    parser.add_argument("--resume", action="store_true",
                         help="Chay tiep tu last.pt cua --name (dung khi bi ngat giua chung)")
    parser.add_argument("--no-test", action="store_true",
                         help="Bo qua buoc danh gia tren tap test sau khi train")
    parser.add_argument("--wandb", dest="use_wandb", action="store_true", default=True,
                         help="Log loss/mAP/recall moi epoch len Weights & Biases")
    parser.add_argument("--no-wandb", dest="use_wandb", action="store_false",
                         help="Tat log wandb, chi in ra terminal")
    parser.add_argument("--no-doc-log", dest="log_to_docs", action="store_false", default=True,
                         help="Khong tu ghi ket qua vao docs/04_experiment_log.md")
    parser.add_argument("--wandb-project", default="firesmoke-yolo",
                         help="Tach rieng voi project 'firesmoke-tiny-cnn' cua Buoc 4 "
                              "vi chi so khac han nhau (mAP/bbox so voi recall phan loai)")
    args = parser.parse_args()

    data_path = PROJECT_ROOT / args.data
    run_name = args.name or (
        f"{Path(args.model).stem}_{args.imgsz}_ep{args.epochs}_aug-{args.aug}"
    )
    run_dir = PROJECT_ROOT / "runs" / "detect" / run_name

    # Kiem tra TRUOC khi khoi tao wandb: neu kiem tra sau, --resume sai ten van tao 1 run wandb rong
    # va ghi wandb_run_id.txt vao run_dir -> lan train that sau do bi Ultralytics doi ten thanh <ten>-2.
    last_ckpt = run_dir / "weights" / "last.pt"
    if args.resume and not last_ckpt.exists():
        raise SystemExit(
            f"Khong thay {last_ckpt} de chay tiep.\n"
            "--resume chi dung khi 1 lan train DA CHAY roi bi dung giua chung. Lan dau hay chay "
            "khong co --resume (dung --model <file .pt> de bat dau tu model da train)."
        )

    print("=" * 64)
    print(f"BUOC 6 - Train YOLO  |  {datetime.now():%Y-%m-%d %H:%M}")
    print("=" * 64)

    dataset_info = preflight_check(data_path)
    check_resources(args.workers, args.batch)

    print(f"Model   : {args.model} (pretrained COCO)")
    print(f"Aug     : {args.aug}"
          + (f"  -> {AUG_PRESETS[args.aug]}" if args.aug != "default" else " (mac dinh Ultralytics)"))
    print(f"Run     : {run_dir}")

    wandb_run = setup_wandb(
        enabled=args.use_wandb,
        project=args.wandb_project,
        run_name=run_name,
        config={
            "model": args.model, "epochs": args.epochs, "imgsz": args.imgsz,
            "batch": args.batch, "workers": args.workers, "aug_preset": args.aug,
            "patience": args.patience, "seed": args.seed,
            "augmentation": AUG_PRESETS[args.aug],
            "dataset": dataset_info["splits"],
        },
        run_dir=run_dir,
        resume=args.resume,
    )
    print("=" * 64 + "\n")

    # ---------------- Train ----------------
    if args.resume:
        print(f"Chay tiep tu {last_ckpt}\n")
        model = YOLO(str(last_ckpt))
        model.train(resume=True)
    else:
        model = YOLO(args.model)
        if wandb_run is not None:
            model.add_callback("on_pretrain_routine_start", make_wandb_id_callback(wandb_run.id))
        model.train(
            data=str(data_path),
            epochs=args.epochs,
            imgsz=args.imgsz,
            batch=args.batch,
            workers=args.workers,
            patience=args.patience,
            seed=args.seed,
            deterministic=True,
            project=str(PROJECT_ROOT / "runs" / "detect"),
            name=run_name,
            exist_ok=False,   # khong ghi de len lan chay cu - Ultralytics tu them hau to so
            plots=True,       # sinh results.png, confusion_matrix.png, val_batch*.jpg
            # cache=False (mac dinh): 33.000 anh giai ma ra RAM la hang chuc GB - khong cache duoc
            **AUG_PRESETS[args.aug],
        )

    # Ultralytics co the doi ten thu muc (them hau to so) neu ten da ton tai
    actual_dir = Path(model.trainer.save_dir)
    class_names = list(model.names.values())

    # So epoch THUC SU da chay - khac args.epochs khi patience dung som.
    # trainer.epoch dem tu 0 nen phai cong 1.
    epochs_completed = getattr(model.trainer, "epoch", None)
    epochs_completed = epochs_completed + 1 if epochs_completed is not None else None

    # ---------------- Danh gia ----------------
    print("\n" + "=" * 64)
    print("DANH GIA MODEL TOT NHAT (best.pt)")
    print("=" * 64)

    best_weights = actual_dir / "weights" / "best.pt"
    best_model = YOLO(str(best_weights))

    results: dict = {
        "run_name": actual_dir.name,
        "run_dir": str(actual_dir),
        "finished_at": datetime.now().isoformat(timespec="seconds"),
        "config": {
            "model": args.model, "epochs": args.epochs, "imgsz": args.imgsz,
            "batch": args.batch, "workers": args.workers, "aug_preset": args.aug,
            "patience": args.patience, "seed": args.seed,
            "epochs_completed": epochs_completed,
            "augmentation": AUG_PRESETS[args.aug],
        },
        "dataset": dataset_info,
        "weights": {"best": str(best_weights), "last": str(actual_dir / "weights" / "last.pt")},
    }

    val_metrics = best_model.val(data=str(data_path), split="val", imgsz=args.imgsz,
                                  workers=args.workers, verbose=False)
    results["val"] = summarize_metrics(val_metrics, class_names)
    print_metrics_table("KET QUA TREN TAP VALID (dung de chon model)", results["val"])

    # Tap test tach rieng - Ultralytics khong tu danh gia, phai goi tay.
    # Day moi la so lieu dua vao bao cao: model chua he nhin thay tap nay luc train.
    if not args.no_test and "test" in dataset_info["splits"]:
        test_metrics = best_model.val(data=str(data_path), split="test", imgsz=args.imgsz,
                                       workers=args.workers, verbose=False)
        results["test"] = summarize_metrics(test_metrics, class_names)
        print_metrics_table("KET QUA TREN TAP TEST (so lieu dua vao bao cao)", results["test"])

    # ---------------- Xuat file tong hop ----------------
    summary_path = actual_dir / "metrics_summary.json"
    summary_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    # wandb_run.url la thuoc tinh tinh, doc duoc ngay ca khi Ultralytics da tu dong
    # run nay roi - khong can run dang mo moi lay duoc URL.
    if wandb_run is not None:
        results["wandb_url"] = wandb_run.url
        summary_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    # Ham nay tu mo lai run (da bi Ultralytics dong) va tu dong lai - khong goi
    # wandb_run.finish() o day nua, se bi trung/thao tac tren run sai.
    log_final_to_wandb(wandb_run, results, actual_dir)

    # Ghi vao nhat ky thi nghiem SAU khi da co wandb_url, de dong nhat ky co ca link
    doc_log_path = PROJECT_ROOT / "docs" / "04_experiment_log.md"
    logged = False
    if args.log_to_docs:
        try:
            logged = append_to_experiment_log(results, doc_log_path)
        except Exception as exc:  # noqa: BLE001 - loi ghi nhat ky khong duoc lam hong ket qua train
            print(f"[canh bao] Khong ghi duoc nhat ky: {type(exc).__name__}: {exc}")

    print("\n" + "=" * 64)
    print("HOAN TAT")
    print("=" * 64)




    print(f"Thu muc ket qua : {actual_dir}")
    print(f"Model tot nhat  : {best_weights}")
    print(f"So lieu (JSON)  : {summary_path}")
    if wandb_run is not None:
        print(f"Bieu do wandb   : {results['wandb_url']}")
    if logged:
        print(f"Nhat ky         : da ghi 1 dong vao {doc_log_path.relative_to(PROJECT_ROOT)}")
        print("                  (kiem tra lai va tu them nhan xet dinh tinh vao cot cuoi)")
    print("\nBAT BUOC XEM 4 FILE SAU (khong doc so la khong biet model tot hay khong):")
    print(f"  1. {actual_dir / 'results.png'}")
    print("     -> train loss giam ma val loss tang = hoc thuoc long (overfit)")
    print(f"  2. {actual_dir / 'confusion_matrix.png'}")
    print("     -> o [fire, background] = so dam chay BI BO SOT. O quan trong nhat cua do an.")
    print(f"  3. {actual_dir / 'val_batch0_pred.jpg'}")
    print("     -> nhin bbox bang mat. So dep nhung bbox sai van xay ra.")
    print(f"  4. {summary_path}")
    print("     -> dan thang so lieu vao docs/04_experiment_log.md (bang 'Tier 1 YOLO - Buoc 6')")

    recall_fire = results.get("test", results["val"])["per_class"].get("fire", {}).get("recall")
    if recall_fire is not None and recall_fire < 0.9:
        print(f"\n[CANH BAO] Recall(fire) = {recall_fire:.3f} - thap voi he thong bao chay.")
        print("  Truoc khi tang epoch, hay mo val_batch0_pred.jpg xem dam chay nao bi bo sot:")
        print("  lua nho? ban dem? bi che khuat? Nguyen nhan quyet dinh cach sua "
              "(tang imgsz / doi model / bo sung du lieu), khong phai cu train lau hon.")


if __name__ == "__main__":
    main()
