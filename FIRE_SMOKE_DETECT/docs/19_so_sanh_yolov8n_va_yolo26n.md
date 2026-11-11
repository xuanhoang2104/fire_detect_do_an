# Báo cáo so sánh model — YOLOv8n (dự án) và YOLO26n T_26n (`best(c).pt`)

- **Ngày đo:** 13/10/2026
- **Mục đích:** chọn model Tier 1 để dùng tiếp: model của dự án (`yolov8n_night_v2`) hay model YOLO26n
  `weights/best(c).pt` (run `T_26n`, dữ liệu F5).
- **Cách đo:** cả 3 model chạy trên **cùng một bộ test**, cùng `imgsz=640`, cùng hàm tính chỉ số
  (`summarize_metrics` trong `scripts/train_yolo.py`), Ultralytics 8.4.147 trong `.venv`.

---

## 0. Kết luận

**Dùng tiếp `yolov8n_night_v2`.** Model T_26n kém hơn trên gần như mọi tập test, kể cả tập test "sạch"
(đã bỏ ảnh gần trùng tập train của dự án). Nó cũng không nhanh hơn trên CPU. Ở những chỗ T_26n nhỉnh
hơn (recall lửa trên video hồng ngoại), chênh lệch chỉ khoảng 3–5 box nên không đủ để kết luận.

| | `yolov8n_night_v2` | `best(c).pt` (T_26n) |
|---|---|---|
| mAP50 test màu đầy đủ | **0,809** | 0,657 |
| mAP50 test màu "sạch" | **0,759** | 0,714 |
| mAP50 ảnh xám | **0,650** | 0,567 |
| mAP50 hồng ngoại thật | **0,150** | 0,100 |
| Thời gian suy luận CPU (1 ảnh, 640 px) | **24,0 ms** | 26,3 ms |

---

## 1. Ba model được so sánh

| Model | Kiến trúc | Tham số | Khởi đầu từ | Dữ liệu train | Epoch |
|---|---|---|---|---|---|
| `yolov8n_cu` (mốc tham chiếu) | YOLOv8n | 3,01 M | `yolov8n.pt` (COCO) | `final` — ảnh màu (24.621) | 50 |
| `yolov8n_night_v2` | YOLOv8n | 3,01 M | `yolov8n_cu` | `night_v2` — màu + giả lập hồng ngoại + hồng ngoại thật (51.202) | 30 |
| `best(c).pt` — **T_26n** | YOLO26n | 2,50 M | `yolo26n.pt` (COCO) | **F5** (không có trên máy) | 60 |

Thông tin T_26n đọc từ metadata bên trong file `.pt`: `train_args.name = T_26n`, `data = …/firesmoke_data/work/lists/f5/data.yaml`,
`batch = 32`, `seed = 42`, lưu ngày 13/10/2026 bằng Ultralytics 8.4.170. Hai lớp `fire`, `smoke` cùng thứ tự với
dự án, nên **không cần đổi mã lớp**.

`weights/yolo26n.pt` chỉ là trọng số gốc COCO (80 lớp, chưa học lửa/khói) — **không phải model để so sánh**.

⚠️ **Không so số valid giữa hai bên.** Biểu đồ train của T_26n ghi mAP50 valid **0,736**; của `night_v2` là
**0,897**. Hai số này đo trên hai tập valid khác nhau (F5 và `night_v2`), nên không so sánh trực tiếp được.
Bảng dưới đây mới là so sánh công bằng.

---

## 2. Kết quả trên cùng bộ test

Recall ở đây là recall của Ultralytics, tính tại ngưỡng conf cho F1 cao nhất — cùng cách tính với các số
đã ghi trong `docs/04_experiment_log.md`.

### 2.1. Ảnh màu (tập test `final`, 6.356 ảnh)

| Tập | Model | mAP50 | mAP50-95 | Precision | Recall | R(fire) | R(smoke) |
|---|---|---|---|---|---|---|---|
| **Đầy đủ** (6.356 ảnh) | yolov8n_cu | **0,812** | **0,482** | **0,816** | **0,729** | **0,690** | 0,768 |
| | night_v2 | 0,809 | 0,480 | 0,811 | 0,728 | 0,686 | **0,770** |
| | T_26n | 0,657 | 0,366 | 0,760 | 0,584 | 0,628 | 0,540 |
| **"Sạch"** (2.895 ảnh) | yolov8n_cu | **0,759** | 0,440 | **0,783** | 0,679 | 0,620 | 0,739 |
| | night_v2 | **0,759** | **0,441** | 0,773 | **0,689** | **0,628** | **0,750** |
| | T_26n | 0,714 | 0,410 | 0,772 | 0,655 | 0,606 | 0,705 |

**Tập "sạch"** là phần ảnh test **không có ảnh gần trùng** nào trong tập train `final` (khoảng cách
dHash 64 bit > 4). Tập này được tạo vì mục 4 phát hiện các tập train/valid/test gốc có ảnh gần trùng
nhau: điểm của hai model dự án trên tập đầy đủ bị thổi phồng một phần, còn T_26n (train trên dữ liệu
khác) thì không được lợi thế đó. **Đây là con số so sánh công bằng nhất giữa hai bên:** `night_v2` vẫn
hơn T_26n **4,5 điểm mAP50**.

### 2.2. Tách theo nguồn ảnh (tập test đầy đủ)

| Nguồn (số ảnh) | Model | mAP50 | R(fire) | R(smoke) |
|---|---|---|---|---|
| D-Fire (4.306) | yolov8n_cu | **0,770** | 0,623 | 0,774 |
| | night_v2 | 0,766 | **0,625** | **0,777** |
| | T_26n | 0,695 | 0,614 | 0,637 |
| Home-fire (1.300) | yolov8n_cu | **0,890** | **0,856** | **0,782** |
| | night_v2 | 0,889 | 0,851 | 0,778 |
| | T_26n | 0,710 | 0,742 | 0,505 |
| Indoor Fire Smoke (750) | yolov8n_cu | **0,857** | **0,837** | 0,719 |
| | night_v2 | **0,857** | 0,813 | **0,735** |
| | T_26n | **0,374** | 0,577 | **0,178** |

T_26n tụt rất mạnh ở **Indoor Fire Smoke**, chủ yếu ở lớp khói (recall 0,178). Đây là nguồn ảnh **trong
nhà** — đúng bối cảnh hộ gia đình mà hệ thống nhắm tới. Nguyên nhân có thể (chưa kiểm chứng được vì không có
dữ liệu F5): F5 không chứa bộ này, hoặc gán nhãn "khói" theo quy ước khác. Bộ Indoor Fire Smoke gán cả hơi
nước và khói nhang là "smoke" (`docs/02_dataset_protocol.md`, mục 4b).

### 2.3. Ban đêm

| Tập | Model | mAP50 | Precision | R(fire) | R(smoke) |
|---|---|---|---|---|---|
| **Xám** (6.356 ảnh test chuyển xám) | yolov8n_cu | 0,568 | 0,720 | 0,312 | 0,695 |
| | night_v2 | **0,650** | **0,749** | 0,426 | **0,744** |
| | T_26n | 0,567 | 0,692 | **0,521** | 0,510 |
| **Hồng ngoại thật** (video `234450`, 117 khung, 69 box lửa + 36 box khói) | yolov8n_cu | 0,121 | 0,384 | 0,159 | 0,083 |
| | night_v2 | **0,150** | 0,295 | 0,114 | **0,278** |
| | T_26n | 0,100 | **0,441** | **0,188** | 0,056 |

- **Ảnh xám:** T_26n bắt lửa tốt hơn (0,521 so với 0,426), nhưng khói kém hơn hẳn (0,510 so với 0,744),
  nên mAP50 chung thấp hơn.
- **Hồng ngoại thật:** cả ba model đều yếu (mAP50 ≤ 0,15). Chênh lệch recall lửa (0,188 / 0,159 / 0,114)
  tương ứng khoảng **13 / 11 / 8 box trên 69**, quá ít để kết luận model nào hơn. `night_v2` là model duy nhất
  bắt được khói hồng ngoại ở mức đáng kể (0,278 ≈ 10/36 box).

---

## 3. Tốc độ (CPU)

Đo trên CPU của máy dev, 1 ảnh/lượt, 640 px, lấy trung vị của 200 ảnh test (sau 10 ảnh khởi động).

| Model | Tham số | Tiền xử lý | **Suy luận** | Hậu xử lý |
|---|---|---|---|---|
| yolov8n_cu | 3,01 M | 1,4 ms | **23,6 ms** | 0,5 ms |
| night_v2 | 3,01 M | 1,3 ms | **24,0 ms** | 0,5 ms |
| T_26n | 2,50 M | 1,4 ms | **26,3 ms** | 0,5 ms |

YOLO26n có ít tham số hơn 17%, nhưng **trên máy này không nhanh hơn** (chậm hơn khoảng 10%). Lợi thế
"bỏ NMS" của YOLO26 cũng không thể hiện ra, vì hậu xử lý của YOLOv8n vốn chỉ tốn 0,5 ms. Tốc độ trên
thiết bị đích (Raspberry Pi / ONNX / INT8) chưa đo.

---

## 4. Hạn chế của phép so sánh

1. **Không có dữ liệu F5** (đường dẫn gốc nằm trên Google Drive `G:`, máy này chưa gắn). Vì vậy không kiểm
   tra được F5 có chứa ảnh của tập test dự án hay không. Nếu có, điểm của T_26n đang bị **thổi phồng**, tức
   khoảng cách thật còn lớn hơn bảng trên.
2. **Ảnh gần trùng giữa các tập train/valid/test gốc.** Đo bằng dHash: khoảng 24–26% ảnh valid và 16–26%
   ảnh test có ảnh khớp tuyệt đối (d = 0) trong train. Đã kiểm tra bằng mắt: phần lớn là cùng một ảnh
   hoặc khung liên tiếp của cùng một video. Nguyên nhân là các bộ dữ liệu gốc được tác giả chia ngẫu nhiên
   theo ảnh. Mục 2.1 đã xử lý bằng tập "sạch", nhưng số valid trong quá trình train của dự án vẫn bị ảnh hưởng.
3. **So sánh hai model chứ không phải hai kiến trúc.** T_26n khác dự án đồng thời ở kiến trúc, dữ liệu,
   số epoch và batch. Kết quả **không** chứng minh "YOLO26n kém YOLOv8n". Muốn so kiến trúc thì phải train
   YOLO26n từ `weights/yolo26n.pt` trên đúng dữ liệu `night_v2`, cùng cấu hình.
4. **Tập hồng ngoại thật quá nhỏ** (1 video, 69 box lửa) — chênh 0,07 recall chỉ ≈ 5 box.

---

## 5. Đề xuất

| # | Việc | Lý do |
|---|---|---|
| 1 | **Giữ `yolov8n_night_v2` làm model Tier 1** | Tốt nhất hoặc ngang bằng tốt nhất trên mọi tập test có ý nghĩa, nhanh hơn T_26n trên CPU |
| 2 | Nếu muốn dùng YOLO26: train YOLO26n từ `yolo26n.pt` trên `night_v2`, cùng `imgsz`/`epochs`/augmentation | Cách duy nhất để so kiến trúc một cách công bằng |
| 3 | Báo cáo số của tập test "sạch" bên cạnh số tập test đầy đủ | Số tập đầy đủ bị thổi phồng do ảnh gần trùng (mục 4.2) |
| 4 | Lấy được danh sách ảnh F5 thì chạy lại kiểm tra trùng ảnh F5 ↔ tập test dự án | Xác định T_26n có bị lợi do rò rỉ hay không |

---

## 6. Chạy lại

Script dùng một lần, đặt ngoài dự án nên không còn lưu lại. Muốn chạy lại thì làm như sau:
- Dùng `scripts/eval_test_sets.py --weights <3 file .pt> --data <các file yaml>` cho các tập test màu, xám và hồng ngoại.
  Lưu ý: script này **ghi đè** `runs/eval/summary.json`.
- Tập test "sạch": giữ lại các ảnh test có khoảng cách dHash (8×9, 64 bit) tới mọi ảnh train `final` lớn hơn 4.
  Kết quả: 2.895 / 6.356 ảnh.
- Kiểm chứng script: số của `yolov8n_cu` trùng khớp từng chữ số với mốc đã ghi trong `docs/04` và
  `runs/eval/summary.json` (0,812 / 0,690 màu; 0,568 xám; 0,121 hồng ngoại).
