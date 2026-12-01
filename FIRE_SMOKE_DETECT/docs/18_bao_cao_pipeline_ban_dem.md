# Báo cáo kỹ thuật — Pipeline dữ liệu ban đêm cho YOLO (Bước 6, Tier 1)

> Ghi lại quá trình xử lý lỗi **model YOLO gần như mù với ảnh hồng ngoại ban đêm**, từ lúc đo
> baseline (18/09/2026) đến khi dựng xong dữ liệu train ban đêm (30/09/2026). Viết đủ chi tiết để
> (1) chạy lại được từng bước, (2) dùng cho các mục "Dữ liệu", "Khó khăn & giải pháp" và
> "Hạn chế" trong báo cáo bảo vệ.
>
> Spec: `docs/superpowers/specs/2026-09-29-night-ir-pipeline-design.md`
> Số liệu baseline chi tiết: `docs/04_experiment_log.md`, mục "Baseline ban đêm".

---

## 0. Tóm tắt kết quả

| Hạng mục | Kết quả |
|---|---|
| Vấn đề | Model YOLO bắt được lửa/khói ở **0,910** khung hình ban ngày nhưng chỉ **0,240** ban đêm |
| Chẩn đoán | **Mù thật**, không phải thiếu tự tin: hạ ngưỡng conf xuống 0,05 vẫn chỉ đạt 0,437 |
| Hướng giải quyết | Train tiếp trên dữ liệu gộp: ảnh màu + **ảnh màu chuyển xám** + **ảnh hồng ngoại thật tự gán nhãn** |
| Ảnh xám (Yêu cầu 1) | **33.027 ảnh**, giữ nguyên nhãn, 0 lỗi |
| Ảnh hồng ngoại thật (Yêu cầu 2) | **365 khung** từ 4 video, gán nhãn trên Roboflow: **210 box lửa, 112 box khói, 149 ảnh nền** |
| Dữ liệu train đã dựng | **51.202 ảnh train**, 4.152 ảnh valid, 117 ảnh test hồng ngoại — **0 rò rỉ** giữa các tập |
| Mốc "trước" (model cũ) | Test màu mAP50 **0,812** · test xám recall(fire) **0,312** · **hồng ngoại thật recall(fire) 0,159**, recall(smoke) 0,083 |
| Code mới | 2 module + 3 script + sửa `train_yolo.py` + **41 test tự động đạt**; đã qua review độc lập (mục 10) |
| Trạng thái | Đã train 2 lần: `night_v1` (ảnh xám) và `night_v2` (ảnh giả lập hồng ngoại, spec `2026-10-01-irsim-design`). **Cả hai không vượt model cũ về lửa ban đêm** (học thuộc 2 video train) → **giữ model cũ làm Tier 1 chính**; cần video hồng ngoại đa dạng. Chi tiết: `docs/04`, Nhận định 8–15 |

---

## 1. Vấn đề: model hiện tại mù ban đêm

Camera EZVIZ CS-H1c tự chuyển sang chế độ hồng ngoại khi trời tối. Ảnh trả về là ảnh xám: ba
kênh màu gần như bằng nhau (`channel_gap ≈ 2,5`). Model YOLO baseline
(`runs/detect/yolov8n_640_ep50_aug-default-2`) chỉ được train trên ảnh màu ban ngày.

Đo bằng `scripts/eval_on_videos.py`, 1 khung/giây. Chỉ số: tỉ lệ khung hình model bắt được ít
nhất 1 box.

| Nhóm video | Số khung | conf > 0,05 | **conf > 0,25** (ngưỡng đang dùng) | conf > 0,50 |
|---|---|---|---|---|
| Ban ngày (10 video) | 487 | 0,957 | **0,910** | 0,782 |
| Ban đêm (4 video) | 183 | 0,437 | **0,240** | 0,098 |

Riêng lớp `fire` ở conf 0,25: ban ngày **0,895**, ban đêm **0,180**.

**Kết luận chẩn đoán:** kể cả ở ngưỡng dễ dãi nhất (0,05), hơn một nửa số khung ban đêm không
sinh ra box nào. Đây không phải vấn đề chọn ngưỡng. Model chưa từng thấy dạng ảnh này, nên
**bắt buộc phải bổ sung dữ liệu huấn luyện ban đêm**.

---

## 2. Chọn hướng giải quyết

### 2.1. Hai yêu cầu

| | Yêu cầu 1 | Yêu cầu 2 |
|---|---|---|
| Nguồn | 3 bộ dữ liệu công khai đã gán nhãn (D-Fire, Home-fire, Indoor Fire Smoke) | 4 video quay bằng chính camera EZVIZ ở chế độ hồng ngoại |
| Cách làm | Chuyển sang ảnh xám, **giữ nguyên nhãn** | Tự gán nhãn từng khung đã trích |
| Ưu điểm | Có ngay hàng chục nghìn ảnh có nhãn, không tốn công gán | Đúng camera thật, đúng điều kiện triển khai |
| Hạn chế | Ảnh xám **chỉ gần giống** hồng ngoại thật (thiếu nhiễu cảm biến, vùng tối ra rìa, lửa cháy trắng) | Chỉ 4 video, 1 bối cảnh |

Kết hợp hai nguồn để bù hạn chế cho nhau, rồi train tiếp từ model đã có.

### 2.2. Các phương án đã cân nhắc và loại bỏ

| Phương án | Lý do loại |
|---|---|
| **CycleGAN** (học chuyển ảnh màu → ảnh hồng ngoại) | Cần học từ ảnh hồng ngoại thật, nhưng chỉ có ~700 khung của **1 bối cảnh** → dễ "vẽ" bối cảnh đó vào mọi ảnh. GAN còn có thể tự thêm/xoá vùng sáng giống lửa, làm nhãn sai mà không báo lỗi |
| Train lại chỉ bằng ảnh xám (bỏ hẳn màu) | Bỏ mất manh mối mạnh nhất ban ngày (màu cam/đỏ của lửa) |
| Chỉ hạ ngưỡng conf | Đã đo: không đủ (mục 1) |
| Gán nhãn **mọi** frame video | 4 video có hơn 5.000 frame liền nhau gần như giống hệt — tốn công ~15 lần mà gần như không thêm thông tin. Chọn 0,5 giây/khung → 365 khung |

### 2.3. Kiểm chứng rủi ro trước khi viết code

Ảnh hồng ngoại thật (~196 ảnh train) đặt cạnh ~49.000 ảnh màu + xám chỉ chiếm **0,4%**, model sẽ
gần như bỏ qua. Cách xử lý: liệt kê ảnh hồng ngoại **lặp lại 10 lần** trong file danh sách `.txt`.

Rủi ro: nếu Ultralytics tự gộp các dòng trùng thì việc lặp vô tác dụng. **Đã thử trước:** file
`.txt` có 4 dòng (`a.jpg` lặp 3 lần + `b.jpg`) → Ultralytics tạo dataset **4 mẫu**. Ultralytics
giữ nguyên dòng lặp → không cần copy file.

---

## 3. Yêu cầu 1 — Chuyển xám 3 bộ dữ liệu (Task 1)

**Lệnh:** `python scripts/make_gray_dataset.py`
**Đầu vào:** `DATA/processed/final/` (không sửa gì) → **Đầu ra:** `DATA/processed/final_gray/`

| Tập | Ảnh (gốc → xám) | Nhãn (gốc → xám) | Lỗi | Thời gian |
|---|---|---|---|---|
| train | 24.621 → 24.621 | 24.621 → 24.621 | 0 | 244 s |
| valid | 2.050 → 2.050 | 2.050 → 2.050 | 0 | 24 s |
| test | 6.356 → 6.356 | 6.356 → 6.356 | 0 | 73 s |

| Nguồn | train | valid | test |
|---|---|---|---|
| D-Fire | 17.221 | — | 4.306 |
| Home-fire | 3.900 | 1.300 | 1.300 |
| Indoor Fire Smoke | 3.500 | 750 | 750 |

**Quyết định thiết kế:**
- **Ảnh xám nằm đúng tập của ảnh gốc.** Ảnh xám của một ảnh test mà lọt vào train là rò rỉ dữ liệu.
- **Tiền tố `gray__`** cho tên file: không trùng ảnh gốc, tách được theo nguồn khi đánh giá.
- **Ghi ảnh 1 kênh** (nhẹ hơn). Ultralytics đọc bằng `cv2.imread` mặc định nên tự nhân thành 3
  kênh bằng nhau — đúng dạng ảnh camera trả về ban đêm.
- **Chép nhãn trước, ghi ảnh sau:** nếu bị ngắt giữa chừng, lần chạy sau tự làm lại cả hai.

**Kiểm chứng:**
- 200 ảnh lấy ngẫu nhiên: tất cả là ảnh 1 kênh; file nhãn giống hệt nguồn **từng byte** (0/200 khác).
- Tổng box sau chuyển: **23.122 lửa, 18.348 khói** — khớp chính xác số đã đối chiếu ở Bước 2.
- 9.973 file nhãn rỗng là **ảnh nền** (không có lửa/khói) đã rỗng từ bộ gốc, không phải thiếu nhãn.
- Dung lượng: 4,8 GB.

⚠️ Dữ liệu tự quay ban ngày (`real_fire`, video nhiễu) **không** được chuyển xám vì chưa có nhãn
bbox — chuyển xám không tạo ra nhãn.

---

## 4. Yêu cầu 2 — Gán nhãn ảnh hồng ngoại thật

### 4.1. Chuẩn bị

365 khung đã được trích sẵn bằng `scripts/extract_frames.py` (0,5 giây/khung) vào
`DATA/interim/night_draft/`, kèm **bbox nháp** do model cũ vẽ ở conf 0,10:

| Video | Số khung | Có bbox nháp | Vai trò |
|---|---|---|---|
| `record_20260917_234337` | 114 | 14 | train |
| `record_20260917_234450` | 117 | 45 | **test** |
| `record_20260917_234559` | 82 | 50 | train |
| `record_20260917_234645` | 52 | 31 | valid |

**Chọn công cụ:** labelImg (bản mới nhất 1.8.6, năm 2021, đã ngừng phát triển) bị văng khi vẽ
box trên Python 3.10+ (máy dùng 3.12) → dùng **Roboflow**. Đóng gói sẵn file tải lên
`DATA/interim/night_draft_roboflow_upload.zip` gồm ảnh + nhãn nháp + `data.yaml` khai báo đúng
2 lớp, để 140 box nháp hiện sẵn và không phải gõ tên lớp.

### 4.2. Các bẫy trên Roboflow đã được lường trước

| Bẫy | Hậu quả nếu dính | Cách tránh |
|---|---|---|
| Tạo thêm lớp (`Fire`, `khoi`…) | Số thứ tự lớp lệch, lửa bị ghi thành khói | Chỉ chọn 2 lớp có sẵn |
| Quên **Mark Null** ảnh không có gì | Roboflow bỏ ảnh đó khỏi file xuất | Mọi ảnh không box đều Mark Null |
| Để mặc định **Resize** khi Generate | Ảnh 16:9 bị kéo méo | Xoá hết Preprocessing, Augmentation |
| Để Roboflow **chia train/valid/test** | Chia ngẫu nhiên theo ảnh → rò rỉ | Đưa hết vào Training Set, chia lại theo video ở máy |
| 140 ảnh có bbox nháp **đi thẳng vào Dataset**, bỏ qua hàng chờ gán nhãn | Box nháp sai lọt vào dữ liệu | Duyệt riêng 140 ảnh này trong mục Dataset |
| Dữ liệu ở gói miễn phí là **công khai** | Ảnh quay trong nhà (có người) ai cũng xem được | Người dùng đã được nhắc và tự quyết định |

### 4.3. Quan sát khi gán nhãn

- **Camera chuyển qua lại giữa chế độ màu và hồng ngoại ngay trong lúc quay.** Tỉ lệ khung
  hồng ngoại của 4 video lần lượt là 0,53 / 1,00 / 0,83 / 0,62 — nhiều khả năng do ánh sáng từ
  chính ngọn lửa. Video test `234450` là video duy nhất **100% hồng ngoại**.
- **Lửa trong ảnh hồng ngoại không có màu cam, chỉ là vùng trắng chói nhất ảnh.** Quy ước gán
  nhãn: chỉ khoanh vùng trắng chói (phần đang cháy), không khoanh cả vật đang cầm.
- **Nhiều khung cận cảnh áo người đứng sát camera** (video `234337`, đoạn f10–f155): gán **Mark
  Null**, không xoá — đây là ảnh âm hợp lệ, dạy model "áo trắng không phải khói".
- **Không được lọc bỏ hàng loạt ảnh màu:** trong số đó có khung chứa lửa nhỏ thật (ví dụ
  `234645_f000170` — người cầm vật đang cháy ánh đỏ) mà model cũ bỏ sót.
- Bối cảnh 4 video là **trong nhà** (quạt, ghế sofa, người ngồi) — đúng bối cảnh hộ gia đình
  mà hệ thống nhắm tới.

### 4.4. Kết quả gán nhãn

File xuất `DATA/interim/roboflow_export.zip` được kiểm tra chỉ đọc trước khi nhập:

| Kiểm tra | Kết quả |
|---|---|
| Số ảnh / số nhãn | 365 / 365 |
| Danh sách lớp | `['fire', 'smoke']` đúng thứ tự |
| Kích thước ảnh | 640×384, giống ảnh gốc (không bị Resize) |
| Ảnh Mark Null | **149** (trước khi gán là 225 ảnh không box → đã vẽ thêm box cho **76 ảnh** model cũ bỏ sót) |
| Box | **210 lửa, 112 khói** |

---

## 5. Công cụ xử lý dữ liệu hồng ngoại (Task 2)

Module `src/firesmoke/data/night.py` — "hộp đồ nghề" được script ở Task 3 gọi theo thứ tự:

| Bước | Hàm | Việc |
|---|---|---|
| ① Nhập nhãn | `original_stem` | Đổi tên file Roboflow về tên gốc (`…_f000005_jpg.rf.3b6c…` → `…_f000005`) |
| | `polygons_to_bboxes` | Đổi nhãn đa giác thành bbox bao quanh (xem mục 6.1) |
| | `import_roboflow_export` | Kiểm tra lớp, số ảnh, kích thước, định dạng — **chỉ ghi khi mọi thứ hợp lệ** |
| ② Kiểm tra | `validate_label_file`, `count_unreviewed`, `label_stats` | Định dạng nhãn; phát hiện nhãn chưa duyệt; thống kê |
| ③ Chia tập | `video_id_of`, `split_by_video` | Mọi khung của 1 video nằm trọn trong 1 tập |
| ④ Gộp | `build_list`, `write_image_list`, `write_data_yaml`, `label_path_for` | Dựng file `.txt` và `.yaml` cho Ultralytics |
| ⑤ Cho train đọc `.txt` | `count_split` | Đếm ảnh/nhãn của tập là thư mục hoặc file `.txt` (dùng ở Task 4) |

**Vì sao chia theo video mà không chia theo khung:** khung 101 vào train, khung 102 (gần như
giống hệt) vào test thì điểm số đẹp giả tạo — đúng cái bẫy đã tránh được với bộ Home-fire.

---

## 6. Nhập nhãn và dựng dữ liệu train (Task 3)

**Lệnh:** `python scripts/build_night_dataset.py --roboflow-zip DATA/interim/roboflow_export.zip`

### 6.1. Sự cố: nhãn đa giác

Lần nhập đầu **bị chặn, không ghi file nào**: 176 dòng nhãn có 19–37 số thay vì 5 số.

| Loại dòng trong file xuất | Số dòng |
|---|---|
| Bbox (5 số) | 146 |
| Đa giác hợp lệ (lớp + các cặp toạ độ trong [0, 1]) | 176 |
| Dòng hỏng | **0** |

**Nguyên nhân:** khi gán nhãn đã dùng công cụ đa giác / nút *Find Objects with AI*; Roboflow
xuất đúng dạng đa giác đó. **Xử lý:** thêm `polygons_to_bboxes` — lấy min/max các điểm thành
hình chữ nhật bao quanh, **đúng cách Ultralytics tự làm** (`segments2boxes`) khi train model phát
hiện vật thể. Dòng không phải bbox cũng không phải đa giác hợp lệ vẫn bị chặn như cũ.

**Kiểm chứng:** vẽ nhãn đã nhập lên ảnh `234450_f000145` — box `fire` nằm đúng đầu que giấy đang
cháy, box `smoke` nằm đúng vệt khói phía trên. Tổng box sau nhập: 210 lửa / 112 khói, khớp chính
xác file xuất.

### 6.2. Kết quả chia theo video

| Tập | Video | Ảnh | Box lửa | Box khói | Ảnh rỗng |
|---|---|---|---|---|---|
| train | 234337 | 114 | 47 | 31 | 62 |
| train | 234559 | 82 | 54 | 25 | 27 |
| valid | 234645 | 52 | 40 | 20 | 22 |
| **test** | **234450** | **117** | **69** | **36** | **38** |
| | **Tổng** | **365** | **210** | **112** | **149** |

### 6.3. Dữ liệu train đã dựng (`DATA/processed/night_v1/`)

| File | Nội dung | Số dòng |
|---|---|---|
| `train.txt` | 24.621 màu + 24.621 xám + 196 hồng ngoại × 10 | **51.202** (hồng ngoại 3,8%) |
| `valid.txt` | 2.050 màu + 2.050 xám + 52 hồng ngoại | 4.152 |
| `test_ir.txt` | Chỉ video `234450` | 117 |

Ghi chú vận hành: Ultralytics đặt file cache nhãn theo thư mục nhãn của ảnh **đầu tiên** sau khi sắp
xếp danh sách. Vì `DATA/interim/...` đứng trước `DATA/processed/...`, cả `train.txt`, `valid.txt`
và `test_ir.txt` đều dùng chung `DATA/interim/night_draft/labels.cache` → mỗi lần chạy sẽ quét lại
nhãn (tốn thêm vài phút). **Không làm sai kết quả** (cache có kiểm tra hash) — chấp nhận, không sửa.
| `data.yaml` | Dùng để train (test = tập test màu gốc, so được với baseline) | — |
| `test_color.yaml`, `test_gray.yaml`, `test_ir.yaml` | Dùng để đánh giá từng tập riêng | — |

### 6.4. Kiểm tra rò rỉ dữ liệu

| Kiểm tra | Kết quả |
|---|---|
| Khung của video test `234450` trong train / valid | 0 / 0 |
| Khung của video valid `234645` trong train | 0 |
| Ảnh test màu/xám trong train / valid | 0 / 0 |
| `test_ir.txt` chứa khung của video khác | 0 |

---

## 7. Cho `train_yolo.py` đọc được file danh sách `.txt` (Task 4)

`preflight_check` (bước kiểm tra dữ liệu trước khi train) chỉ nhận **thư mục** ảnh: gặp `train.txt`
là báo `NotADirectoryError` ngay (đã tái hiện bằng test trước khi sửa). Sửa: mỗi tập trong
`data.yaml` được đếm qua `count_split`, nhận cả thư mục lẫn file `.txt`. Nhánh thư mục giữ đúng
cách đếm cũ.

| Kiểm tra thật | Kết quả |
|---|---|
| Dataset mới `night_v1/data.yaml` | train **51.202** / val **4.152** / test **6.356** ảnh, ảnh nào cũng có nhãn |
| Dataset cũ `final/data.yaml` (hồi quy) | train 24.621 / val 2.050 / test 6.356 — **giống hệt trước khi sửa** |
| Test tự động | 58/58 đạt (36 test pipeline ban đêm + 22 test có sẵn của dự án) |

---

## 8. Mốc so sánh trước khi train (Task 5)

Script mới `scripts/eval_test_sets.py`: chạy mọi model × mọi tập test, in một bảng, lưu
`runs/eval/summary.json`. Model cũ `yolov8n_640_ep50_aug-default-2`:

| Tập test | Số ảnh (box) | mAP50 | Recall(fire) | Recall(smoke) |
|---|---|---|---|---|
| Test màu gốc | 6.356 | **0,812** | **0,690** | 0,768 |
| Test xám (cùng ảnh, chỉ bỏ màu) | 6.356 | 0,568 | 0,312 | 0,695 |
| **Hồng ngoại thật** (video test, nhãn tự gán) | 117 (69 fire + 36 smoke) | **0,121** | **0,159** | **0,083** |

**Kiểm chứng script:** số trên tập test màu trùng khớp chính xác baseline đã ghi trong
`docs/04_experiment_log.md` (0,812 / 0,690) → script tính giống `train_yolo.py`.

**Ba điều bảng này chứng minh:**
1. **Model dựa vào màu để nhận lửa** — chỉ bỏ màu là recall(fire) giảm hơn một nửa (0,690 → 0,312).
   Đây là lý do trực tiếp để thêm ảnh xám vào tập train.
2. **Khói gần như không phụ thuộc màu** (0,768 → 0,695 khi chuyển xám), **nhưng khói trong ảnh hồng
   ngoại thật lại gần như không được nhận ra** (0,083). Giả thuyết chưa kiểm chứng: ánh sáng hồng
   ngoại xuyên qua khói tốt hơn nên khói hiện mờ hơn. Hệ quả: ảnh xám không đủ cho khói ban đêm,
   365 khung hồng ngoại tự gán nhãn là không thay thế được.
3. **Ảnh xám chỉ gần giống hồng ngoại thật** — recall(fire) 0,312 trên ảnh xám so với 0,159 trên ảnh
   hồng ngoại thật.

---

## 9. Sự cố: wandb không hoạt động (đã xử lý 30/09/2026)

Kiểm tra trước khi train phát hiện `import wandb` lỗi hoàn toàn:
`ImportError: cannot import name 'Imports' from 'wandb.proto.wandb_telemetry_pb2'`.
Nếu train lúc này, `setup_wandb` bắt lỗi, in cảnh báo và train tiếp **không có log wandb nào**.

| | Nguyên nhân gốc | Bằng chứng |
|---|---|---|
| `import wandb` hỏng | Ngày **19/09/2026 08:16**, protobuf bị hạ xuống **4.25.3**; wandb 0.30.0 (cài 12/09) chỉ hỗ trợ protobuf **5/6/7** | File `wandb/proto/wandb_telemetry_pb2.py` chỉ có nhánh cho bản 5/6/7 → với bản 4 không import gì; `pip check` báo xung đột |
| Vì sao protobuf bị hạ | Gói duy nhất đòi protobuf < 5 là **mediapipe 0.10.13** (dự án khác, cài từ 03/2026); dự án này **không dùng** mediapipe | `pip check`, quét phụ thuộc, `grep` mã nguồn dự án |
| Lần train baseline không có số liệu tập test trên wandb | Lần train đó (16/09 00:28) chạy bằng code cũ, ghi vào phiên wandb đã bị Ultralytics đóng. Cách sửa (mở lại phiên bằng id) được thêm **sau đó** và đã thử tay thành công lúc 09:25 cùng ngày | Phiên 09:25 chỉ có đúng key `test_reopen_check`, `resumed: True` |

Kết luận: code ghi log wandb hiện tại đúng; vấn đề nằm ở **môi trường Python dùng chung** giữa
nhiều dự án — mediapipe cần protobuf < 5, wandb cần ≥ 5, không thể cùng hoạt động.

### Cách xử lý: môi trường Python riêng cho dự án (`.venv`)

Tạo `D:\fpt\do an\FIRE_SMOKE_DETECT\.venv` (đã có trong `.gitignore`), cài torch 2.11.0+cu128 từ
kho chính thức của PyTorch, rồi cài `requirements.txt` với **cùng phiên bản** như môi trường cũ
(ultralytics 8.4.147, wandb 0.30.0, numpy 2.4.2, opencv 4.13.0.92, onnxruntime 1.26.0…). protobuf
trong `.venv` là 7.36.2.

**Sự cố thứ hai phát hiện khi kiểm chứng:** trong `.venv`, `wandb.init` dừng ở bước khởi động tiến
trình nền. Thí nghiệm: cài lại → file `wandb/bin/wandb-core` có mặt → khi wandb chạy nó báo
`Access is denied` → file biến mất. Thủ phạm: **360 Total Security** (đang là phần mềm diệt virus
chính, Defender ở chế độ chờ) chặn và cách ly file chạy mới xuất hiện ở đường dẫn lạ. Người dùng đã
gỡ 360; hiện chỉ còn Windows Defender, `wandb-core` chạy bình thường.

| Kiểm chứng trong `.venv` | Kết quả |
|---|---|
| `pip check` | Không có xung đột phụ thuộc |
| GPU | CUDA hoạt động (RTX 5060) |
| Test tự động | 63/63 đạt |
| Đánh giá lại model cũ trên 3 tập test | **Giống hệt từng chữ số** môi trường cũ (0,812 / 0,568 / 0,121 mAP50) |
| Train thử 1 epoch, log wandb thật | Cùng 1 run: phiên train có log theo epoch; phiên mở lại có `test/mAP50`, `test/recall_fire`, `test/recall_smoke` + 4 ảnh biểu đồ |

⚠️ Từ nay chạy mọi script của dự án bằng `.venv\Scripts\python` — Python chung của máy vẫn còn
protobuf 4.25.3 nên wandb ở đó vẫn hỏng.

---

## 10. File đã tạo

| File | Loại |
|---|---|
| `src/firesmoke/data/gray.py` | Mới — chuyển xám 1 tập, giữ nguyên nhãn |
| `src/firesmoke/data/night.py` | Mới — nhập Roboflow, kiểm tra, chia theo video, dựng danh sách |
| `scripts/make_gray_dataset.py` | Mới — lệnh chạy Yêu cầu 1 |
| `scripts/build_night_dataset.py` | Mới — lệnh nhập nhãn + dựng dữ liệu train |
| `scripts/eval_test_sets.py` | Mới — đánh giá nhiều model × nhiều tập test, bảng trước/sau |
| `scripts/train_yolo.py` | **Sửa** `preflight_check` — nhận file `.txt` (mục 7) |
| `tests/test_night_pipeline.py` | Mới — **41 test, đạt 41/41** (không cần dữ liệu thật, không cần GPU) |
| `docs/04_experiment_log.md` | Thêm bảng mốc so sánh + nhận định 5–7 |
| `runs/eval/` | Kết quả đánh giá model cũ + `summary.json` |
| `docs/superpowers/specs/2026-09-29-night-ir-pipeline-design.md` | Mới — spec đã duyệt |
| `DATA/interim/night_draft/labels/classes.txt` | Mới — `fire`, `smoke` (cho công cụ gán nhãn) |
| `DATA/interim/night_draft/labels/*.txt` | **Ghi đè** bằng nhãn đã duyệt. Bản nhãn nháp cũ còn trong `night_draft_roboflow_upload.zip` |
| `DATA/processed/final_gray/` | Mới — 33.027 ảnh xám + nhãn (4,8 GB) |
| `DATA/processed/night_v1/` | Mới — 3 file danh sách + 4 file yaml |

File code có sẵn duy nhất bị sửa: `scripts/train_yolo.py` (hàm `preflight_check`, hàm
`summarize_metrics` và 1 dòng import).

### Review code (30/09/2026)

Một reviewer độc lập (không thấy lịch sử làm việc, chỉ đọc code + spec) kết luận: **không có lỗi
Critical, dữ liệu train đúng** — chia theo video không rò rỉ, đường dẫn nhãn khớp Ultralytics, lặp
ảnh hồng ngoại đúng 10 lần, preflight cũ không đổi. Từng điểm được kiểm chứng trước khi sửa:

| Điểm review | Kiểm chứng | Xử lý |
|---|---|---|
| `summarize_metrics` lấy recall theo **mã lớp**, trong khi Ultralytics chỉ trả số cho các lớp **có mặt** trong tập đánh giá (xếp theo `ap_class_index`) → lệch lớp khi tập test thiếu 1 lớp | Đúng — đọc mã nguồn Ultralytics 8.4.147. Không ảnh hưởng số đã đo vì cả 3 tập test đều đủ 2 lớp | Sửa tại gốc (dùng `ap_class_index`) + 2 test; chạy lại 3 tập: số **không đổi** |
| `eval_test_sets.py` crash khi in số rỗng, trước khi kịp ghi `summary.json` | Đúng | Ghi file trước, in `-` khi thiếu số |
| Ảnh hỏng trong export Roboflow gây `AttributeError` thay vì thông báo | Đúng | Báo `ValueError` rõ ràng + test |
| `cv2.imwrite` thất bại vẫn đếm là thành công | Đúng (lần chạy thật: 0 lỗi, đã đối chiếu số lượng) | Đếm vào `failed`, xoá nhãn vừa chép + test |
| Thư mục ảnh hồng ngoại rỗng / `--ir-repeat` ≤ 0 | Đúng | Chặn sớm với thông báo rõ |
| Dùng chung cache nhãn | Đúng, chỉ tốn thời gian | Ghi chú ở mục 6.3, không sửa |
| Test sửa `sys.path` toàn cục, biến thừa; thiếu test so với Ultralytics | Đúng | Sửa; thêm test so `label_path_for` với `img2label_paths` thật (đạt ngay) |
| `train_yolo.py` in "pretrained COCO" và ghi cột model thành đường dẫn khi fine-tune | Code cũ, không do thay đổi này | **Không sửa** — sửa tay dòng nhật ký sau khi train |
| *(gặp khi dùng thật)* `--resume` với tên chưa từng train: script **tạo run wandb rỗng và ghi `wandb_run_id.txt` trước**, rồi mới báo thiếu `last.pt` → thư mục bị chiếm tên, lần train thật sau đó bị Ultralytics đổi tên thành `<tên>-2` | Tái hiện được ngày 30/09 (run rỗng `yg44g5wt` trên project `firesmoke-yolo`) | Đưa kiểm tra `last.pt` lên trước khởi tạo wandb; kiểm chứng: 0 run wandb, 0 thư mục được tạo. Đã xoá thư mục thừa ở máy |
| *(gặp khi dùng thật)* **Mọi lần train đều bị đổi tên thành `<tên>-2`** (baseline `…aug-default-2`, ban đêm `yolov8n_night_v1-2`): `setup_wandb` tạo sẵn `runs/detect/<tên>` để ghi file mã wandb **trước** khi Ultralytics tạo thư mục → Ultralytics thấy trùng tên → `-2`; file mã nằm lạc ở thư mục cũ nên `--resume` không chạy được | Thư mục `<tên>` (không đuôi) chỉ chứa đúng 1 file `wandb_run_id.txt` ở cả 2 lần train | File mã wandb giờ được ghi qua callback `on_pretrain_routine_start` vào **đúng thư mục Ultralytics tạo** (`make_wandb_id_callback`) + 1 test. Kiểm chứng thật (wandb offline): train 3 epoch, dừng sau epoch 1 → thư mục đúng tên, có file mã; `--resume` nối đúng run cũ và chạy tiếp từ epoch 2 đến 3/3, không sinh `-2`. Đã chuyển file mã của 2 lần train cũ vào thư mục `-2` tương ứng và xoá 2 thư mục rỗng |

---

## 11. Việc còn lại

| # | Việc | Ghi chú |
|---|---|---|
| 1 | ~~Sửa môi trường để `import wandb` chạy được~~ | ✅ Xong 30/09 — dùng `.venv` (mục 9). **Mọi lệnh bên dưới chạy bằng `.venv\Scripts\python` thay cho `python`** |
| 2 | ~~Review toàn bộ code của pipeline~~ | ✅ Xong 30/09 (mục 10) |
| 3 | Train: `python scripts/train_yolo.py --model runs/detect/yolov8n_640_ep50_aug-default-2/weights/best.pt --data DATA/processed/night_v1/data.yaml --epochs 30 --patience 10 --aug default --name yolov8n_night_v1` | ~9 giờ (baseline: 50 epoch mất 7 giờ với nửa số ảnh). Chỉ đổi dữ liệu và điểm khởi đầu |
| 4 | Đánh giá **sau khi train xong**: `python scripts/eval_test_sets.py --weights runs/detect/yolov8n_640_ep50_aug-default-2/weights/best.pt runs/detect/yolov8n_night_v1/weights/best.pt --data DATA/processed/night_v1/test_color.yaml DATA/processed/night_v1/test_gray.yaml DATA/processed/night_v1/test_ir.yaml` | File `yolov8n_night_v1/weights/best.pt` chỉ có sau bước 3 |
| 5 | Tỉ lệ khung bắt được trên video test: `python scripts/eval_on_videos.py --videos DATA/positives/real_fire_night/record_20260917_234450.mp4 DATA/positives/real_fire --weights runs/detect/yolov8n_night_v1/weights/best.pt` | **Chỉ** video test, không chạy cả thư mục `real_fire_night` (2 video trong đó nằm trong tập train) |
| 6 | Điền bảng "sau" vào `docs/04` và báo cáo này | Theo tiêu chí mục 12 |

---

## 12. Tiêu chí thành công và hạn chế cần nêu trong báo cáo

| # | Tiêu chí | Mốc model cũ | Ngưỡng |
|---|---|---|---|
| S1 | Recall(fire) trên tập test màu gốc | 0,690 | Không giảm quá 0,02 (≥ 0,670) |
| S2 | Recall(fire) trên video hồng ngoại test (nhãn thật) | 0,159 | Tăng — **đây là con số chính** |
| S3 | Tỉ lệ khung bắt được trên video test | 0,186 | Tăng — chỉ để tham khảo |

**Hạn chế:**
1. **Tập test hồng ngoại chỉ có 1 video, 1 bối cảnh.** Chứng minh được hướng đi, chưa đủ để khẳng
   định cho mọi căn nhà.
2. **Ảnh xám ≠ ảnh hồng ngoại thật** (thiếu nhiễu cảm biến, vùng tối ra rìa, lửa cháy trắng). Nếu
   S2 cho thấy còn khoảng cách lớn thì mới cân nhắc giả lập hồng ngoại kỹ hơn.
3. **Chỉ số S3 bị kéo thấp một cách hệ thống:** video test có 38/117 khung không có lửa/khói (đã
   Mark Null), nhưng chỉ số "tỉ lệ khung bắt được" coi mọi khung đều có lửa. Vì vậy S2 (tính trên
   nhãn thật) mới là số đáng tin; mốc baseline S3 = 0,186 cũng mang cùng sai lệch này.
4. **Dữ liệu trên Roboflow ở chế độ công khai** (gói miễn phí).

---

## 13. Chạy lại từ đầu

```
python scripts/make_gray_dataset.py
python scripts/build_night_dataset.py --roboflow-zip DATA/interim/roboflow_export.zip
python -m pytest tests/test_night_pipeline.py -v
```

Cả hai script đều chạy lại được: `make_gray_dataset.py` bỏ qua ảnh đã chuyển; `build_night_dataset.py`
chỉ ghi lại file nhãn/danh sách, không đụng vào ảnh.
