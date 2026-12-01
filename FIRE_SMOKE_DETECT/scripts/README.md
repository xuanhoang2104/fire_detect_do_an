# scripts/ — các lệnh chạy theo từng bước

Chạy theo đúng thứ tự trong `docs/00_START_HERE.md`. Mỗi script ứng với một bước.

| Bước | Script | Mục đích |
|---|---|---|
| 1 | `inspect_dataset.py` | Vẽ bbox lên ảnh — xác minh class_map, xuất hình cho báo cáo (3 chế độ, xem dưới) |
| 1 | `download_datasets.py` | Tải 3 dataset còn lại từ GitHub |
| 2 | `prepare_data.py` | Chuyển đổi → gộp → chia train/val/test |
| 3 | `run_edge_gate.py` | Chạy thử Tier 0 lên video, xem trực quan nhánh nào kích hoạt |
| 4 | `train_tiny_cnn.py` | Train CNN nhẹ cho Tier 0 |
| 5 | `quantize_int8.py` | Chuyển sang INT8 + đo tốc độ trước/sau |
| 5 | `tune_gate.py` | Quét ngưỡng, tìm bộ đạt recall ≈ 0.99 |
| 6 | `train_yolo.py` | Train YOLOv8 |
| 6 | `eval_yolo.py` | Đánh giá YOLO trên test set, xuất ảnh dự đoán sai |
| 7 | `extract_temporal_features.py` | In 3 đặc trưng thời gian trên video → lập bảng so sánh |
| 8 | `benchmark_fuzzy_vs_gbt.py` | So sánh hệ mờ với cây quyết định tăng cường |
| 9 | `test_camera.py` | Kiểm tra kết nối RTSP (chạy trước khi ghép pipeline) |
| 9 | `run_pipeline.py` | Chạy hệ thống hoàn chỉnh |
| 9 | `run_dashboard.py` | Mở dashboard giám sát |
| 10 | `evaluate.py` | Chạy đánh giá + ablation, xuất bảng cho báo cáo |

## `inspect_dataset.py` — 3 chế độ

```powershell
# 1. Xem mẫu — tách riêng ảnh chỉ có lớp 0 / chỉ lớp 1 / cả hai
#    Dùng để XÁC MINH class_map: box lớp 0 trùm lửa hay khói?
python scripts/inspect_dataset.py --dataset indoor_fire_smoke

# 2. Vẽ TOÀN BỘ ảnh, giữ nguyên cấu trúc split
#    Kết quả: logs/inspect/<bộ>/all/{train,valid,test}/
python scripts/inspect_dataset.py --dataset indoor_fire_smoke --all

# 3. Ghép lưới ảnh mẫu thành 1 file — dán thẳng vào báo cáo
python scripts/inspect_dataset.py --dataset indoor_fire_smoke --grid 12
```

Tuỳ chọn thêm: `--split test` (chỉ một split), `--n 20` (số ảnh mỗi nhóm), `--seed 7` (đổi
bộ ảnh được chọn ngẫu nhiên), `--out <thư mục>`.

Màu box: **đỏ = lớp 0**, **xanh cyan = lớp 1**. Tên lớp lấy từ `class_map` trong
`configs/datasets.yaml` — nếu box vẽ ra ngược với chữ hiển thị thì `class_map` sai, phải sửa
config chứ không sửa script.

## Quy ước chung

- Mọi script đọc tham số từ `configs/*.yaml`, không hard-code số.
- Script chỉ làm nhiệm vụ *điều phối*: đọc config → gọi hàm trong `src/firesmoke/` → in kết quả.
  Logic thuật toán nằm trong `src/`, không viết trong `scripts/` (để còn dùng lại và viết test được).
- Dùng `argparse` cho tham số dòng lệnh, luôn có `--help` rõ ràng.
