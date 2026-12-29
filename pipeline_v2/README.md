# Pipeline v2 — cascade 3 tầng + học từ dữ liệu không có bbox

Tài liệu đầy đủ: [`docs/18_nghien_cuu_phuong_phap_thay_the.md`](../docs/18_nghien_cuu_phuong_phap_thay_the.md)
(vì sao chọn từng phương pháp, nguồn tham khảo) và [`docs/19_pipeline_v2.md`](../docs/19_pipeline_v2.md)
(cách chạy, ma trận thí nghiệm, cách ghép vào repo `src/firesmoke`).

## Cài đặt

```powershell
pip install -r requirements.txt
```

Sửa `configs/pipeline_v2.yaml → paths.repo_data` thành thư mục `data/` của repo cũ.

## Chạy thử trên dữ liệu tổng hợp (không cần GPU, không cần model)

```powershell
python scripts/run_tests.py                                   # hoặc: pytest tests
python scripts/data/00_make_synthetic.py
$C = "work_synth/pipeline_synth.yaml"
python scripts/data/01_ingest.py --config $C --report-ir
python scripts/data/02_regroup_split.py --config $C --check-leak
python scripts/tier1/03_autolabel.py --config $C --teacher color
python scripts/tier1/04_make_pseudo_ir.py --config $C
python scripts/tier1/05_train.py --exp configs/experiments/C1_imgsz960.yaml --dry-run
python scripts/tier1/06_self_training.py --config $C --rounds 1 --teacher color --dry-run
python scripts/cascade/07_log_videos.py --config $C --detector color
python scripts/tier2/08_tier2_compare.py --config $C
python scripts/tier1/09_eval_detector.py --config $C --teacher color --reviewed work_synth/work/review
python scripts/tier0/10_train_two_frame.py --config $C --epochs 3
python scripts/tier0/11_gate_report.py --config $C
```

Số liệu trên dữ liệu tổng hợp **không có ý nghĩa** — chỉ chứng minh code chạy đúng định dạng.

## Cấu trúc

Code chia theo **tầng**: thư viện ở `pv2/<tầng>/`, lệnh chạy ở `scripts/<tầng>/` (số thứ tự trong tên file
= thứ tự chạy). Mỗi script tự thêm gốc `pipeline_v2/` vào `sys.path`, nên chạy được từ thư mục bất kỳ.

```
pipeline_v2/
├── pv2/
│   ├── data/            Xử lý dữ liệu   nguồn có bbox, trích khung video, pHash, cờ IR, manifest, chia tập, lọc rò rỉ
│   ├── tier0/           Tầng 0          cổng biên MOG2 + màu + nháy (mog2_gate), CNN 2 khung
│   ├── tier1/           Tầng 1          train YOLO theo thí nghiệm, giả-IR, self-training, AP50 tách nhóm
│   │   └── autolabel/                   teacher, WBF, SAM 2, ràng buộc nhãn mức video, chọn khung cho người duyệt
│   ├── tier2/           Tầng 2          đặc trưng thời gian, TPT/AVT, fuzzy, GBT, MIL, chỉ số ONFIRE
│   ├── cascade/         Ghép tầng       chạy Tầng 0 + Tầng 1 trên video, ghi log từng khung cho Tầng 2
│   ├── common/          boxes (Det, YOLO txt)
│   ├── config.py        đọc YAML, đường dẫn tuyệt đối
│   └── cli.py           dùng chung cho script: UTF-8 console, get_config, P
├── scripts/
│   ├── data/            dl_datasets, 00_make_synthetic, 01_ingest, 02_regroup_split, prepare_labeled,
│   │                    clean_labeled (xử lý lại bộ có bbox, không sửa raw), inspect_sources
│   ├── tier0/           10_train_two_frame, 11_gate_report
│   ├── tier1/           03_autolabel, 04_make_pseudo_ir, 05_train, 06_self_training, 09_eval_detector,
│   │                    12_autolabel_trial (đo độ chính xác auto-bbox trên DeepQuestAI)
│   ├── tier2/           08_tier2_compare
│   ├── cascade/         07_log_videos
│   └── run_tests.py
├── configs/             pipeline_v2.yaml (mẫu), pipeline_real.yaml (máy này), experiments/ (C0–C4n, T)
└── tests/
```

| Thư mục | Giai đoạn (docs/19) | Nội dung |
|---|---|---|
| `pv2/data` | A | Trích khung video, pHash khử trùng lặp, cờ IR, manifest, chia tập theo video, tách valid D-Fire |
| `pv2/tier1/autolabel` | B | Teacher YOLO / Grounding DINO, SAM 2 lan truyền, WBF, ràng buộc nhãn mức video, chọn khung cho người duyệt |
| `pv2/tier1` | C, F | Wrapper Ultralytics theo YAML thí nghiệm, self-training nhiều vòng, giả-IR, AP50 tách theo nhóm |
| `pv2/tier0` | D | Tier 0 v2 (MOG2 + IR + trễ hai ngưỡng), CNN 2 khung |
| `pv2/cascade` | — | Chạy Tier 0 + Tier 1 trên video, ghi log từng khung |
| `pv2/tier2` | E, F | Đặc trưng thời gian, TPT/AVT, fuzzy Mamdani, GBT, MIL, so sánh có CV theo video, chỉ số ONFIRE |
