# Spec — Pipeline dữ liệu ban đêm cho YOLO (Tier 1)

- **Ngày:** 29/09/2026
- **Trạng thái:** chờ duyệt
- **Phạm vi:** Bước 6 (Tier 1 YOLO) — sửa lỗi model mù với ảnh hồng ngoại

---

## 1. Vấn đề

Camera EZVIZ CS-H1c tự chuyển sang chế độ hồng ngoại ban đêm, cho ra ảnh xám (đo được
`channel_gap ≈ 2,5`). Model YOLO hiện tại (`runs/detect/yolov8n_640_ep50_aug-default-2/weights/best.pt`)
chỉ được train trên ảnh màu ban ngày, nên:

| Nhóm video | Tỉ lệ khung bắt được (conf ≥ 0,25) |
|---|---|
| Ban ngày (`real_fire`) | 0,910 |
| Ban đêm (`real_fire_night`) | **0,240** |

Hạ ngưỡng xuống conf 0,05 chỉ nâng tỉ lệ ban đêm lên 0,437 → model **mù thật**, không phải thiếu
tự tin. Không sửa được bằng chỉnh tham số, phải bổ sung dữ liệu train ban đêm.

## 2. Mục tiêu và tiêu chí thành công

Fine-tune model hiện tại trên dữ liệu gộp (màu + xám + hồng ngoại thật) sao cho:

| # | Tiêu chí | Ngưỡng |
|---|---|---|
| S1 | Recall(fire) trên tập test màu gốc | Không giảm quá **0,02** so với model cũ |
| S2 | Recall(fire) trên video hồng ngoại test (có nhãn thật) | **Tăng** so với model cũ (đo cả 2 trên cùng tập) |
| S3 | Tỉ lệ bắt được trên video hồng ngoại test (conf ≥ 0,25) | **Tăng** so với model cũ |

Không đặt ngưỡng tuyệt đối cho S2/S3: chưa có cơ sở để chọn con số, và tập test chỉ có 1 video.
Kết quả được báo cáo trung thực dưới dạng bảng trước/sau.

## 3. Ngoài phạm vi

- CycleGAN hoặc giả lập hồng ngoại nâng cao (nhiễu cảm biến, tối dần ra rìa, lửa cháy trắng).
  Chỉ cân nhắc lại nếu kết quả S2 cho thấy khoảng cách xám ↔ hồng ngoại thật vẫn lớn.
- Nhánh "vùng sáng bão hoà" cho Tier 0 ban đêm.
- Tier 2, đánh giá cuối (Bước 10).
- Đổi kiến trúc model, `imgsz`, hay augmentation — **chỉ đổi dữ liệu** để so sánh được với
  baseline (quy tắc "mỗi lần chỉ đổi một thứ" trong `docs/04_experiment_log.md`).

## 4. Tổng quan pipeline

```
YÊU CẦU 1                                   YÊU CẦU 2
DATA/processed/final (33.027 ảnh màu)        DATA/interim/night_draft (365 khung IR, bbox nháp)
        │                                            │
 [A] make_gray_dataset.py                    [B] Gán nhãn tay (người)
        │                                            │
 DATA/processed/final_gray                   DATA/interim/night_draft/labels (đã duyệt)
        │                                            │
        └───────────────┬────────────────────────────┘
                        │
               [C] build_night_dataset.py
                        │  chia IR theo video, dựng danh sách .txt, sinh các file yaml
                        ▼
               DATA/processed/night_v1/
                 train.txt  valid.txt
                 data.yaml              ← dùng để train
                 test_color.yaml  test_gray.yaml  test_ir.yaml   ← dùng để đánh giá
                        │
               [D] train_yolo.py --model <best.pt cũ> --data night_v1/data.yaml
                        │
               [E] eval_test_sets.py  +  eval_on_videos.py (chỉ video test)
                        │
               Bảng trước/sau → docs/04_experiment_log.md
```

## 5. Thành phần

### [A] `scripts/make_gray_dataset.py` — mới

**Làm gì:** đọc từng ảnh trong `DATA/processed/final/{train,valid,test}/images`, chuyển xám bằng
`cv2.cvtColor(..., cv2.COLOR_BGR2GRAY)`, ghi ra `DATA/processed/final_gray/{cùng tập}/images`;
copy nguyên file nhãn sang `.../labels`.

**Quyết định:**
- **Ảnh xám ở đúng tập của ảnh gốc.** Ảnh xám của ảnh test mà vào train là rò rỉ dữ liệu.
- **Tiền tố `gray__`** cho tên file: không trùng với ảnh gốc, và tách được theo nguồn khi đánh giá.
- **Ghi ảnh 1 kênh.** Nhẹ hơn ảnh 3 kênh; Ultralytics đọc bằng `cv2.imread` mặc định
  (`IMREAD_COLOR`) nên tự nhân thành 3 kênh bằng nhau — đúng dạng ảnh camera trả về ban đêm.
- **Giữ đuôi file gốc** (`.jpg`/`.png`).
- **Chạy lại được:** bỏ qua ảnh đã tồn tại ở đích; có `--overwrite` để làm lại.

**Chi phí:** ~5 GB ổ đĩa (ổ D còn 445 GB).

### [B] Gán nhãn 365 khung hồng ngoại — người làm

Dữ liệu sẵn có: `DATA/interim/night_draft/images` (365 ảnh, 0,5 giây/khung) và `labels`
(140 file có bbox nháp tạo ở conf 0,10, 225 file rỗng).

**Không gán mọi frame:** 4 video có hơn 5.000 frame, các frame liền nhau gần như giống hệt —
tốn công gấp ~15 lần mà gần như không thêm thông tin.

**Quy tắc bắt buộc:**

| Quy tắc | Lý do |
|---|---|
| `0` = fire, `1` = smoke | Khớp `DATA/processed/final/data.yaml` |
| Duyệt **cả 140 file có bbox nháp**, không chỉ 225 file rỗng | Bbox nháp ở conf 0,10 chắc chắn có box sai |
| Thấy khói thì gán `smoke` | Lớp smoke yếu nhất (0,082 ban đêm) |
| Không thấy lửa/khói → để file rỗng | Hợp lệ: dạy model "cảnh đêm không cháy" |
| Khoanh trọn vùng lửa nhìn thấy | Cùng quy ước với dữ liệu cũ |

Trong cùng một video có cả ảnh màu lẫn ảnh xám (camera tự chuyển chế độ do ánh sáng ngọn lửa).
Gán nhãn bình thường cho cả hai.

**Công cụ:** `labelImg` (định dạng YOLO). Nếu lỗi trên Python 3.12, dùng X-AnyLabeling.

### [C] `scripts/build_night_dataset.py` — mới

**1. Kiểm tra nhãn IR trước khi dựng** (dừng nếu sai định dạng, cảnh báo nếu nghi chưa duyệt):
- Mỗi dòng có đúng 5 số; lớp ∈ {0, 1}; toạ độ trong [0, 1] — **sai là dừng**.
- Đếm số file có ngày sửa **không muộn hơn** ngày trích khung → in cảnh báo "N file có thể chưa
  được duyệt". Chỉ cảnh báo, không chặn (công cụ gán nhãn có thể không ghi lại file khi không đổi).
- In thống kê: số box fire, số box smoke, số file rỗng — theo từng video.

**2. Chia ảnh IR theo video, không theo khung.** Mặc định (đổi được qua tham số):

| Tập | Video | Số khung (ước tính) | Lý do chọn |
|---|---|---|---|
| test | `record_20260917_234450` | ~118 | 100% khung là hồng ngoại — đại diện sát nhất cho ban đêm |
| valid | `record_20260917_234645` | ~52 | Video ngắn nhất |
| train | `234337` + `234559` | ~196 | Hai video còn lại |

**3. Dựng danh sách (file `.txt` liệt kê đường dẫn ảnh tuyệt đối):**

| File | Nội dung |
|---|---|
| `train.txt` | train màu (24.621) + train xám (24.621) + IR train × **10** |
| `valid.txt` | valid màu (2.050) + valid xám (2.050) + IR valid × 1 |

IR train được lặp 10 lần vì ~196 ảnh chỉ chiếm 0,4% nếu không lặp (~3,8% khi lặp).
Hệ số lặp là tham số `--ir-repeat`.

**4. Sinh file yaml** trong `DATA/processed/night_v1/`:

| File | train | val | test |
|---|---|---|---|
| `data.yaml` | `train.txt` | `valid.txt` | test màu gốc (để số test cuối train so được với baseline 0,812) |
| `test_color.yaml` | — | — | test màu gốc |
| `test_gray.yaml` | — | — | test xám |
| `test_ir.yaml` | — | — | danh sách IR test |

Ultralytics tìm nhãn bằng cách thay `/images/` thành `/labels/` trong đường dẫn ảnh, nên mọi
ảnh phải nằm trong thư mục tên `images` có thư mục `labels` song song. Cả `final`, `final_gray`
và `night_draft` đều đã đúng cấu trúc này.

### [D] Sửa `scripts/train_yolo.py` — thay đổi nhỏ

`preflight_check` hiện chỉ nhận thư mục (dòng 132–140: `images_dir.iterdir()`). Sửa để khi giá
trị của tập là file `.txt` thì: đọc danh sách, kiểm tra từng ảnh tồn tại, đếm ảnh có file nhãn
tương ứng. Nhánh thư mục giữ nguyên hành vi cũ.

**Lệnh train:**
```
python scripts/train_yolo.py --model runs/detect/yolov8n_640_ep50_aug-default-2/weights/best.pt \
    --data DATA/processed/night_v1/data.yaml --epochs 30 --patience 10 --aug default \
    --name yolov8n_night_v1
```
`imgsz`, `batch`, `aug` giữ như baseline — chỉ đổi dữ liệu và điểm khởi đầu.

### [E] Đánh giá

**`scripts/eval_test_sets.py` — mới.** Nhận nhiều `--weights` và nhiều `--data`, chạy
`model.val(split="test")` cho mọi cặp, in một bảng: mAP50, recall(fire), recall(smoke) cho từng
(model × tập test). Dùng để so model cũ với model mới trên cùng các tập.

**`scripts/eval_on_videos.py` — dùng lại, chỉ truyền video test.** ⚠️ Không chạy trên cả thư
mục `real_fire_night`, vì 2 trong 4 video đã nằm trong tập train → con số sẽ đẹp giả tạo.

**Bảng kết quả cần điền:**

| Tập test | Số ảnh | Model cũ | Model mới | Tiêu chí |
|---|---|---|---|---|
| Test màu gốc | 6.356 | | | S1 |
| Test xám | 6.356 | | | tham khảo |
| IR thật (video test, có nhãn) | ~118 | | | S2 |
| Tỉ lệ bắt được — video IR test | ~59 | | | S3 |
| Tỉ lệ bắt được — 10 video ngày | 487 | 0,910 | | tham khảo |

## 6. Rủi ro

| Rủi ro | Cách phát hiện / xử lý |
|---|---|
| Ultralytics gộp các dòng trùng trong `train.txt` → không lặp được ảnh IR | Kiểm tra số ảnh Ultralytics báo khi quét tập train phải bằng tổng số dòng. Nếu gộp: copy ảnh IR thành nhiều bản có tên khác |
| File cache nhãn của Ultralytics ghi đè `train/labels.cache` cũ | Cache có kiểm tra hash nên chỉ tốn thời gian quét lại, không sai kết quả |
| Train lâu gần gấp đôi (tập train tăng từ 24,6k lên ~51k) | Giảm epoch còn 30 vì bắt đầu từ model đã học; `patience 10` |
| Recall ban ngày tụt | Tiêu chí S1 bắt được. Xử lý: giảm tỉ lệ ảnh xám trong train |
| Tập test IR chỉ 1 video, 1 bối cảnh | Không xử lý được bằng code — ghi rõ là hạn chế trong báo cáo |
| Nhãn IR sai hoặc chưa duyệt | Kiểm tra định dạng ở [C] + cảnh báo file chưa sửa |

## 7. Kiểm thử

- `make_gray_dataset.py`: test tự động với ảnh tạo sẵn — ảnh đầu ra là 1 kênh, cùng kích thước;
  nhãn giống hệt từng byte; đúng tập; chạy lần 2 không ghi lại.
- `build_night_dataset.py`: test chia theo video (không khung nào của video test lọt sang train);
  test số dòng `train.txt` = màu + xám + IR train × hệ số lặp; test bắt nhãn sai định dạng.
- `train_yolo.py` preflight: test cả nhánh thư mục (hành vi cũ không đổi) và nhánh `.txt`.
- Chạy thật: preflight trên `night_v1/data.yaml` báo đúng số ảnh trước khi train.

## 8. File thay đổi

| File | Loại |
|---|---|
| `scripts/make_gray_dataset.py` | Mới |
| `scripts/build_night_dataset.py` | Mới |
| `scripts/eval_test_sets.py` | Mới |
| `scripts/train_yolo.py` | Sửa `preflight_check` |
| `tests/test_night_pipeline.py` | Mới |
| `docs/04_experiment_log.md` | Ghi kết quả sau khi train |

Dữ liệu sinh ra (`DATA/processed/final_gray/`, `DATA/processed/night_v1/`) là dữ liệu của dự
án, không phải file tạm — không xoá ở bước dọn dẹp.
