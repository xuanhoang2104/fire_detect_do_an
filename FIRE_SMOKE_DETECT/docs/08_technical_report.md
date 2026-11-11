# Báo cáo kỹ thuật chi tiết — Bước 0 đến Bước 3

> Tài liệu này mô tả **kỹ thuật, cách cài đặt và kết quả thực nghiệm thật** của các bước đã
> hoàn thành, viết theo văn phong báo cáo để dùng trực tiếp hoặc chỉnh sửa nhẹ khi viết báo
> cáo tốt nghiệp. Khác với `07_project_status.md` (ảnh chụp trạng thái ngắn gọn), file này đi
> sâu vào **vì sao chọn kỹ thuật đó, cài đặt ra sao, và số liệu thực nghiệm cụ thể**.

---

## 0. Phạm vi và bối cảnh

Hệ thống cảnh báo cháy/khói dùng camera IP dân dụng (EZVIZ CS-H1c, giao thức RTSP), toàn bộ xử
lý AI chạy trên một máy chủ cục bộ đặt trong nhà — không dùng chip AI trên camera, không gửi
dữ liệu lên cloud. Kiến trúc gồm 3 tầng xử lý theo nguyên tắc "đánh thức dần" (wake-up
cascade), chi tiết đầy đủ ở `docs/01_architecture.md`:

- **Tier 0** — bộ lọc rủi ro cực rẻ, chạy trên mọi khung hình, mục tiêu recall ≈ 0.99.
- **Tier 1** — YOLOv8 phát hiện vùng lửa/khói, chỉ chạy khi Tier 0 đánh thức.
- **Tier 2** — trích đặc trưng thời gian (tốc độ lan rộng, tần số nhấp nháy, độ bền vững) rồi
  suy luận mờ (Mamdani) ra 1 trong 3 mức: Safe / Suspicious / Danger.

Tài liệu này trình bày các bước **đã hoàn thành và kiểm chứng bằng dữ liệu thật**: Bước 0
(môi trường), Bước 1 (khảo sát dữ liệu), Bước 2 (pipeline chuẩn bị dữ liệu), Bước 3 (Tier 0).

---

## 1. Bước 0 — Môi trường phát triển

### 1.1 Cấu hình đã kiểm chứng

| Thành phần | Phiên bản | Ghi chú |
|---|---|---|
| Python | 3.12.3 | |
| PyTorch | 2.11.0+cu128 | Hỗ trợ kiến trúc GPU `sm_120` (Blackwell) |
| GPU | NVIDIA RTX 5060 Laptop | |
| Ultralytics | 8.4.147 | |
| OpenCV, NumPy | đã cài | Dùng xuyên suốt Tier 0 |

### 1.2 Vì sao kiểm tra GPU bằng phép tính thật, không chỉ `torch.cuda.is_available()`

Kiến trúc GPU Blackwell (`sm_120`) rất mới tại thời điểm thực hiện đồ án. Một số phiên bản
PyTorch cũ báo `cuda.is_available() == True` nhưng **thất bại khi thực sự tính toán** trên
kiến trúc quá mới (thiếu kernel biên dịch sẵn cho `sm_120`). Cách kiểm chứng đáng tin cậy hơn
là chạy trực tiếp một phép nhân ma trận trên GPU và xác nhận kết quả trả về đúng, không chỉ
đọc cờ boolean.

### 1.3 Thiết lập package ở dạng editable

Toàn bộ mã nguồn nằm trong `src/firesmoke/`. Để mọi module import lẫn nhau bằng đường dẫn
tuyệt đối (`from firesmoke.edge_gate... import ...`) mà không cần chèn `sys.path` thủ công ở
mọi nơi, dự án cài package bằng:

```powershell
pip install -e .
```

**Lỗi thực tế đã gặp:** quên bước này gây `ModuleNotFoundError: No module named 'firesmoke'`
khi chạy bất kỳ script test nào import trực tiếp từ package — không phải lỗi logic, chỉ là
thiếu bước cài đặt môi trường.

### 1.4 Đọc cấu hình độc lập với thư mục làm việc

Mọi ngưỡng số (threshold) được tách hoàn toàn khỏi code, đặt trong `configs/*.yaml`. Hàm
`load_config()` (`src/firesmoke/config.py`) tính đường dẫn tuyệt đối dựa trên vị trí file
`config.py` (`PROJECT_ROOT = Path(__file__).resolve().parents[2]`), nên đọc đúng file cấu
hình bất kể lệnh được chạy từ thư mục nào — khác với việc tự `open("configs/...")` bằng
đường dẫn tương đối, vốn phụ thuộc vào thư mục đang đứng (`cwd`) lúc gõ lệnh.

**Lỗi thực tế đã gặp:** một script test tự viết dùng
`open("configs/cascade.yaml")`, chạy đúng khi đứng trong `FIRE_SMOKE_DETECT/` nhưng báo
`FileNotFoundError` khi chạy từ thư mục cha — sửa bằng cách đổi sang
`load_config("cascade")`.

---

## 2. Bước 1 — Khảo sát và xác minh dữ liệu

### 2.1 Bộ dữ liệu sử dụng

| Bộ | Ảnh | Box fire | Box smoke | Ảnh nền | Bối cảnh |
|---|---|---|---|---|---|
| Indoor Fire Smoke (Zenodo) | 5.000 | 3.592 | 3.343 | 0 | Trong nhà |
| Home-fire | 6.500 | 4.838 | 3.140 | 135 | Trong nhà, cháy sớm |
| D-Fire | 21.527 | 14.692 | 11.865 | 9.838 | Thiên ngoài trời |
| **Tổng** | **33.027** | **23.122** | **18.348** | **9.973** | |

MS-FSDB (bộ dữ liệu thứ 4 dự kiến ban đầu) đã loại khỏi phạm vi: dữ liệu chỉ tải được qua
Google Drive và bị chặn tải bằng lệnh, trong khi 3 bộ trên đã đủ dữ liệu cho phạm vi đồ án.
Quyết định này ghi tại `configs/datasets.yaml` (`ms_fsdb.status: LOAI_BO`).

### 2.2 Định dạng nhãn

Cả 3 bộ dùng chung định dạng YOLO: mỗi ảnh có 1 file `.txt` cùng tên, mỗi dòng
`<mã_lớp> <x_tâm> <y_tâm> <rộng> <cao>`, toạ độ chuẩn hoá về [0,1]. File nhãn rỗng hợp lệ,
nghĩa là ảnh nền (không có đối tượng).

### 2.3 Phát hiện quan trọng: D-Fire đánh mã lớp ngược

Indoor Fire Smoke và Home-fire dùng `0 = fire, 1 = smoke`. **D-Fire dùng ngược lại:
`0 = smoke, 1 = fire`.**

**Phương pháp xác minh (2 cách độc lập, không chỉ tin vào giả định):**

1. **Đối chiếu số liệu**: đếm số ảnh chỉ chứa duy nhất 1 lớp trong bộ D-Fire, so với con số
   "only smoke" / "only fire" mà tài liệu gốc của tác giả công bố — khớp chính xác khi giả
   định lớp 0 = smoke.
2. **Kiểm tra trực quan**: viết công cụ vẽ khung bao lên ảnh (`scripts/inspect_dataset.py`),
   xem ảnh có cả 2 lớp cùng lúc — khung lớp 0 luôn trùm cột khói, khung lớp 1 luôn trùm lõi
   lửa bên trong.

**Vì sao đây là lỗi nguy hiểm:** nếu gộp thẳng dữ liệu mà không đổi mã lớp, toàn bộ 21.527
ảnh D-Fire sẽ dạy mô hình học **lửa thành khói và ngược lại**, mà quá trình train không báo
lỗi gì cả — chỉ số liệu kém đi một cách khó lý giải. Sửa bằng cách đổi mã lớp về hệ thống
nhất trong bước xử lý dữ liệu tiếp theo (Bước 2).

### 2.4 Công cụ trực quan hoá nhãn

`scripts/inspect_dataset.py` tô màu theo **tên lớp** (`fire` → đỏ, `smoke` → xanh) thay vì
theo **mã số**, vì mã số mang ý nghĩa khác nhau giữa các bộ (do phát hiện ở mục 2.3) — tô
theo mã số sẽ khiến cùng một màu biểu diễn 2 khái niệm khác nhau tuỳ theo bộ dữ liệu đang
xem, dễ gây nhầm lẫn khi đối chiếu.

---

## 3. Bước 2 — Pipeline chuẩn bị dữ liệu

Bốn file phối hợp qua 2 giai đoạn: **chuyển đổi** (đổi mã lớp theo từng nguồn) rồi **gộp**
(chuẩn hoá tên tập, ghép ảnh, sinh cấu hình cho YOLO).

### 3.1 `src/firesmoke/data/convert.py` — Chuyển đổi

**Xử lý:** đọc nhãn gốc của từng nguồn, đổi mã lớp về hệ thống nhất (`fire=0, smoke=1`) theo
`class_map` đã xác minh ở Bước 1, ghi ra `data/interim/<nguồn>/<split_gốc>/`.

**Kỹ thuật:**
- Đọc nhãn theo dòng, tách chuỗi lấy phần tử đầu (mã lớp cũ), tra bằng `dict` sang tên lớp
  rồi ánh xạ ngược sang chỉ số mới. Bốn số toạ độ phía sau giữ nguyên văn, không làm tròn lại.
- Xử lý 2 kiểu cấu trúc thư mục khác nhau bằng 2 hàm sinh (`generator`, dùng `yield`) riêng
  biệt, không tải toàn bộ danh sách ảnh vào bộ nhớ cùng lúc:
  - `split_folders`: `<root>/<split>/images/` + `<root>/<split>/labels/` (Indoor Fire Smoke,
    D-Fire).
  - `flat_split_in_filename`: `<root>/images/` + `<root>/labels/`, tên split nằm trong tiền
    tố tên file, ví dụ `train_1.jpg`, `val_1.jpg` (Home-fire).

**Hàm chính:** `remap_label_file()` (xử lý 1 file nhãn), `convert_source()` (xử lý trọn 1
nguồn).

**Lệnh chạy:** `python scripts/prepare_data.py --only convert`

**Kết quả thực tế:**
```
indoor_fire_smoke      5000 anh  (test=750, train=3500, valid=750)
dfire                 21527 anh  (test=4306, train=17221)
home_fire              6500 anh  (test=1300, train=3900, val=1300)
```

### 3.2 `src/firesmoke/data/merge.py` — Gộp nguồn

**Xử lý:** gộp 3 nguồn đã chuyển đổi thành 1 cấu trúc `train/valid/test` duy nhất, chuẩn hoá
tên tập khác nhau giữa các nguồn.

**Kỹ thuật:**
- Bảng ánh xạ tên: `{"train": "train", "valid": "valid", "val": "valid", "test": "test"}`.
- Mỗi ảnh đổi tên thêm tiền tố nguồn (`dfire__ten_anh.jpg`) — tránh ghi đè khi 2 nguồn trùng
  tên file, đồng thời giúp truy vết ảnh sai về đúng nguồn khi phân tích lỗi sau này.
- Copy bằng `shutil.copy2` (giữ nguyên metadata file gốc).

**Hàm chính:** `merge_sources()`, `add_background_images()`.

**Lệnh chạy:** `python scripts/prepare_data.py --only merge`

**Kết quả thực tế:**
```
dfire/test              4306   dfire/train            17221
home_fire/test          1300   home_fire/train         3900   home_fire/valid   1300
indoor_fire_smoke/test   750   indoor_fire_smoke/train 3500   indoor_fire_smoke/valid 750

Tong so anh sau khi gop: 33027
Box lop 0 (fire):  23122
Box lop 1 (smoke): 18348
```

### 3.3 `src/firesmoke/data/split.py` — Sinh cấu hình cho YOLO

**Xử lý:** sinh file `data.yaml` đúng định dạng Ultralytics cần để train.

**Kỹ thuật:** ghi đường dẫn `path` dạng **tuyệt đối** — lỗi phổ biến khi dùng đường dẫn
tương đối là Ultralytics tìm nhầm thư mục làm việc lúc train, báo "dataset not found".

**Hàm chính:** `write_data_yaml()`. Có sẵn thêm `split_dataset()` — chia lại toàn bộ ảnh theo
tỉ lệ mới bằng `random.Random(seed).shuffle()`, nhưng **không được gọi mặc định** (xem mục
3.5 — quyết định thiết kế quan trọng).

### 3.4 `src/firesmoke/data/stats.py` — Kiểm tra chất lượng

**Xử lý:** kiểm tra rò rỉ dữ liệu — một ảnh có bị lặp ở 2 tập khác nhau không (sẽ khiến điểm
test cao giả tạo vì mô hình đã "nhìn thấy đáp án" lúc train).

**Kỹ thuật:** phép giao `set` giữa tên file (không đuôi) của từng cặp tập — `set A ∩ set B`
rỗng là đạt.

**Hàm chính:** `check_split_leakage()`.

**Kết quả thực tế:**
```
[ok] Khong trung ten file giua cac split
```

**Hạn chế đã biết:** hàm này chỉ bắt được trùng tên file **tuyệt đối**, không phát hiện được
2 khung hình gần giống hệt nhau (trích từ cùng video gốc) nhưng mang tên khác nhau — xem mục
3.5.

### 3.5 Quyết định thiết kế: không chia lại dữ liệu từ đầu theo video

**Kế hoạch ban đầu:** gộp toàn bộ ảnh của 3 nguồn rồi chia lại theo tỉ lệ 70/15/15, nhóm theo
video gốc để đảm bảo các khung hình của cùng 1 video luôn nằm cùng 1 tập (tránh rò rỉ dữ
liệu — một khung hình gần giống hệt xuất hiện ở cả train và test).

**Phát hiện khi cài đặt:** kiểm tra tên file của cả 3 nguồn, không tìm được metadata đáng tin
cậy để gom nhóm theo video gốc:
- Indoor Fire Smoke: tên dạng Roboflow `xxx_jpg.rf.<hash>.jpg` — hash ngẫu nhiên, không mang
  thông tin nhóm.
- Home-fire: tên dạng `train_1.jpg`, `test_958.jpg` — số thứ tự tuần tự; tài liệu tác giả nói
  ảnh trích từ khoảng 400 video nhưng **không cung cấp bảng ánh xạ** ảnh nào thuộc video nào.
- D-Fire: tên dạng `AoF04296.jpg`, `PublicDataset00123.jpg` — tiền tố gợi ý nguồn con khác
  nhau nhưng không phải ID video.

**Quyết định:** giữ nguyên tỉ lệ chia của từng nguồn gốc (thực hiện qua `merge.py`) thay vì
chủ động xáo trộn ngẫu nhiên. Lý do: tin tưởng cách chia của tác giả dataset gốc (nhiều khả
năng họ đã xử lý việc chống rò rỉ nội bộ) ít rủi ro hơn là tự tạo ra rủi ro mới bằng random
shuffle không kiểm soát được nhóm video.

**Đây là hạn chế cần nêu thẳng trong báo cáo, không phải bỏ sót** — nếu hội đồng hỏi "làm
sao đảm bảo không rò rỉ dữ liệu", câu trả lời trung thực là: đã kiểm tra trùng tên file tuyệt
đối (đạt), nhưng không kiểm tra được trùng lặp gần đúng giữa các khung hình do thiếu metadata
nguồn.

---

## 4. Bước 3 — Tier 0: Risk Gate cổ điển

Bốn file, ba nhánh xử lý ảnh cổ điển (không cần huấn luyện) cộng lại thành một quyết định duy
nhất: có đáng đánh thức Tier 1 (YOLO) không. Mục tiêu tối ưu là **Recall cao**, chấp nhận báo
nhầm nhiều — nhang bàn thờ vẫn phải kích hoạt gate, việc lọc báo nhầm là nhiệm vụ của Tier 2.

### 4.1 `src/firesmoke/edge_gate/frame_diff.py` — Nhánh chuyển động

**Ý tưởng:** lửa luôn chuyển động; nếu 2 khung hình liên tiếp gần như giống hệt nhau (phòng
trống, không ai ở nhà) thì chắc chắn không có gì đáng xét.

**Kỹ thuật:**
1. Đổi ảnh màu (BGR, 3 kênh) sang ảnh xám (1 kênh) bằng `cv2.cvtColor(..., COLOR_BGR2GRAY)`
   — chỉ cần biết độ sáng có đổi không, không cần thông tin màu, giảm 1/3 khối lượng tính.
2. Lấy trị tuyệt đối của hiệu số 2 ảnh xám (`cv2.absdiff`) — dùng `absdiff` thay vì trừ
   thường vì kiểu dữ liệu ảnh là `uint8` (0-255, không âm), trừ thường có thể tràn số.
3. Nhị phân hoá bằng ngưỡng lệch sáng tối thiểu (`cv2.threshold`, mặc định `threshold=25`) —
   lọc bỏ dao động nhỏ do nhiễu cảm biến (đặc biệt rõ với camera dân dụng thiếu sáng).
4. Đếm tỉ lệ điểm ảnh đã đổi trên tổng số điểm ảnh (`cv2.countNonZero(mask) / mask.size`).

**Hàm chính:** `to_gray()`, `compute_motion_ratio()`.

**Kết quả thực tế** (webcam, ngồi yên):
```
motion_ratio = 0.0002, 0.0006, 0.0011, 0.0000  (dao động nhiễu, dưới ngưỡng 0.01)
```

### 4.2 `src/firesmoke/edge_gate/color_mask.py` — Nhánh màu sắc

**Ý tưởng:** dùng không gian màu **tách riêng độ sáng khỏi thông tin màu**, để luật màu ổn
định hơn trước ánh sáng môi trường thay đổi (khác với RGB, nơi màu và sáng trộn lẫn).

**Luật màu lửa — không gian YCbCr:**
- `Y` (độ sáng) cao, `Cb` (lệch xanh dương) thấp, `Cr` (lệch đỏ) cao — đặc trưng "rất sáng,
  thiên đỏ/cam".
- **Bẫy kỹ thuật đã ghi chú:** `cv2.cvtColor(..., cv2.COLOR_BGR2YCrCb)` trả về thứ tự kênh
  **Y, Cr, Cb** (không phải Y, Cb, Cr như tên gọi thường nói) — tách kênh sai thứ tự cho ra
  mặt nạ sai hoàn toàn mà không báo lỗi gì.

**Luật màu khói — không gian HSV:**
- Khói gần như không màu (xám/trắng) → đặc trưng chính là **độ bão hoà thấp** (kênh `S`), độ
  sáng ở mức trung bình (`v_min ≤ V ≤ v_max`), không dùng kênh `H` (sắc màu).

**Kỹ thuật chung:** tách kênh bằng `cv2.split()`, so sánh ngưỡng bằng phép toán mảng NumPy
(`&` theo từng điểm ảnh, không dùng `and` vì `and` chỉ nhận 1 giá trị boolean).

**Hàm chính:** `fire_mask_ycbcr()`, `smoke_mask_hsv()`, `mask_area_ratio()`.

**Phát hiện thực nghiệm quan trọng — luật màu thất bại trên ảnh cháy sáng ban đêm:**

Ảnh `dfire__AoF00001.jpg` (rừng, ban đêm) có nhãn xác nhận **fire** tại toạ độ pixel
(163,396)–(314,487) — tính tay từ toạ độ YOLO chuẩn hoá và khớp đúng vùng sáng trong ảnh gốc.
Nhưng `fire_mask_ycbcr()` trả về `fire ratio ≈ 0.0009%` — gần như 0 — đúng tại vùng đó.

Nguyên nhân: đốm lửa bị camera chụp **cháy sáng (overexposed)** ban đêm, ngả trắng/xanh-trắng
gần trung tính, mất hết thông tin màu cam/đỏ vì cảm biến bão hoà. **Đây không phải lỗi code**
— nhãn đúng, luật màu cũng đúng theo định nghĩa; bản thân dữ liệu màu đầu vào tại đúng điểm
đó đã hỏng trước khi tới thuật toán. Khi thử lại với ảnh lửa ban ngày đủ sáng
(`dfire__PublicDataset*.jpg`), luật màu hoạt động đúng — xác nhận code không có lỗi cài đặt.

Đây là bằng chứng thực nghiệm trực tiếp (không phải suy luận) cho lý do Tier 0 cần nhiều
nhánh độc lập chạy song song, khớp với hạn chế camera dân dụng đã phân tích ở
`docs/06_literature_review.md` (Ahn et al. 2023).

**Kết quả thực tế thứ hai** (video bếp, ban ngày, ánh sáng đủ):
```
fire ratio  ~ 0.03-0.07   (ổn định, khoanh đúng vùng ngọn lửa trong ảnh)
smoke ratio ~ 0.23-0.47   (cao bất thường — xem ghi chú bên dưới)
```

**Ghi chú quan trọng khi phân tích ảnh trực quan:** trên video bếp, mặt nạ khói sáng lên gần
như toàn bộ nửa dưới khung hình — tủ bếp trắng, chậu inox, người mặc áo sáng màu đều bị tính
là "giống khói" vì độ bão hoà màu thấp. **Đây là hạn chế đã dự đoán trước** (ghi trong
docstring `smoke_mask_hsv()`): nhánh này báo nhầm rất nhiều với các bề mặt xám/trắng trung
tính, chấp nhận được vì Tier 0 ưu tiên recall, quyết định cuối cùng không chỉ dựa vào 1 nhánh.

### 4.3 `src/firesmoke/edge_gate/coarse_flicker.py` — Nhánh nhấp nháy thô

**Ý tưởng:** lửa thật làm độ sáng dao động lên xuống liên tục; đèn LED gần như đứng yên. Đây
là ước lượng **thô, rẻ**, khác với phép đo FFT chính xác ở Tier 2 (Bước 7) — triết lý phân
tầng: ước lượng rẻ trước, tính chính xác sau khi đã có nghi ngờ.

**Kỹ thuật:**
1. Giữ N giá trị độ sáng trung bình gần nhất bằng `collections.deque(maxlen=window_frames)`
   — tự động đẩy giá trị cũ ra khi đầy.
2. Tính đạo hàm rời rạc giữa các giá trị liên tiếp (`np.diff`).
3. Lọc bỏ đoạn có đạo hàm = 0 (độ sáng đứng yên hoàn toàn, không tính là đổi chiều — tránh
   nhiễu làm sai kết quả).
4. Đếm số lần dấu đạo hàm đổi liền kề (`signs[:-1] != signs[1:]`) — mỗi lần đổi dấu là 1 đỉnh
   hoặc 1 đáy.
5. Quy đổi ra Hz: 1 chu kỳ dao động đầy đủ có 2 lần đổi dấu, nên
   `tần_số = số_lần_đổi_dấu / (2 × thời_gian_đã_trải_qua)`.

**Hàm chính:** `CoarseFlickerDetector.update()`, `.reset()`.

**Kết quả thực tế** (video bếp có lửa): `flicker_hz` dao động 0.71–3.57 Hz suốt video — nằm
trong khoảng nhấp nháy đặc trưng của lửa đã cấu hình (`min_freq_hz=1, max_freq_hz=15` — riêng
0.71Hz có lúc dưới ngưỡng, khiến nhánh này không kích hoạt tại một vài khung hình lẻ, không
ảnh hưởng vì các nhánh khác vẫn kích hoạt).

### 4.4 `src/firesmoke/edge_gate/gate.py` — Tổng hợp quyết định

**Xử lý:** gộp 3 nhánh trên (và chừa sẵn chỗ cho nhánh CNN nhẹ của Bước 4, hiện `tiny_cnn=None`)
thành một quyết định duy nhất.

**Kỹ thuật:**
- Đọc **toàn bộ** ngưỡng từ `configs/cascade.yaml`, không có số nào viết cứng trong code —
  cho phép tuning ở Bước 5 chỉ bằng cách sửa file cấu hình.
- Cách gộp "**k trong n**": đếm số nhánh vượt ngưỡng riêng (`branches_triggered`), so với
  `min_branches_triggered` (hiện đặt = 1, tương đương OR — bất kỳ nhánh nào kích hoạt là đủ).
- Lưu lại **giá trị thô** của từng nhánh trong `EdgeGateResult` (không chỉ True/False) — cần
  thiết cho việc tuning ngưỡng ở Bước 5 và phân tích lỗi sau này.
- `self._prev_gray` cập nhật ở **cuối** hàm `process()`, sau khi đã dùng xong khung hình
  trước — đặt nhầm lên đầu sẽ khiến khung hình tự so với chính nó.

**Hàm chính:** `EdgeGate.__init__()`, `.process()`, `.reset()`.

**Kết quả thực tế** (video bếp có lửa, 510 khung hình):
```
Tong: 510 khung hinh, kich hoat 510 (100.0%)
branches=3 o hau het khung hinh (chuyen dong + mau + nhap nhay dong thoi kich hoat)
```

Đạt đúng tiêu chí tự kiểm tra của Bước 3: *"Video có lửa thật → gate phải kích hoạt gần như
liên tục."*

### 4.5 Công cụ chạy thử và trực quan hoá — `scripts/run_edge_gate.py`

**Chức năng:**
- Đọc video/webcam qua `cv2.VideoCapture`, chạy `EdgeGate.process()` trên từng khung hình,
  in số liệu chi tiết (motion, fire, smoke ratio, flicker Hz, số nhánh kích hoạt).
- Cờ `--show`: hiển thị lưới 4 ô (ảnh gốc + trạng thái kích hoạt | mặt nạ chuyển động; mặt nạ
  màu lửa | mặt nạ màu khói).
- Phím `s` lúc đang xem: lưu ảnh lưới 4 ô hiện tại vào `logs/edge_gate/`, dùng làm hình minh
  hoạ trực tiếp cho báo cáo.
- Cuối video in tổng kết tỉ lệ % khung hình kích hoạt — số liệu chính cần so sánh giữa các
  loại video (lửa thật / tường trống / nhang...) theo yêu cầu "Ghi vào báo cáo" của Bước 3.

**Lệnh chạy:**
```powershell
python scripts/run_edge_gate.py --video <đường_dẫn_hoặc_0> --show
```

---

## 5. Tổng hợp phát hiện kỹ thuật quan trọng

| # | Phát hiện | Vì sao ảnh hưởng thiết kế |
|---|---|---|
| 1 | D-Fire đánh mã lớp ngược (0=smoke, 1=fire) | Không đổi lại sẽ dạy mô hình học sai hoàn toàn lửa/khói trên 21.527 ảnh |
| 2 | Bộ Zenodo không có ảnh nền nào | Một mình nó không dạy được "cái gì không phải lửa" |
| 3 | Ảnh gán nhãn "smoke" cho hơi nước/khói nhang | Không phải lỗi — bằng chứng ủng hộ kiến trúc 3 tầng (Tier 1 định vị, Tier 2 phán xét) |
| 4 | Không có metadata nhóm video đáng tin cậy trong cả 3 nguồn | Buộc phải giữ nguyên split gốc thay vì chia lại — hạn chế cần nêu rõ |
| 5 | Luật màu lửa thất bại trên ảnh cháy sáng ban đêm | Bằng chứng thực nghiệm cho lý do Tier 0 cần nhiều nhánh độc lập |
| 6 | Nhánh màu khói báo nhầm nhiều với bề mặt trắng/xám | Đúng thiết kế (ưu tiên recall), không phải lỗi cần sửa |

---

## 6. Hạn chế đã biết (cần nêu chủ động khi bảo vệ)

1. **Rò rỉ dữ liệu tiềm ẩn:** `check_split_leakage()` chỉ phát hiện trùng tên file tuyệt đối,
   không phát hiện được khung hình gần giống hệt nhau trích từ cùng video nhưng khác tên.
2. **Giả định camera cố định:** `frame_diff.py` giả định camera không rung/xoay; nếu camera
   bị xê dịch, toàn bộ khung hình sẽ "thay đổi" và nhánh chuyển động báo động liên tục.
3. **Luật màu phụ thuộc chất lượng cảm biến:** camera dân dụng chụp cháy sáng (overexposed)
   hoặc điều kiện thiếu sáng làm mất tín hiệu màu — đã minh chứng bằng thực nghiệm ở mục 4.2.
4. **Ước lượng nhấp nháy thô kém chính xác theo thiết kế:** `coarse_flicker.py` chỉ đếm đổi
   dấu đơn giản, nhạy với nhiễu — độ chính xác thật sự để lại cho Tier 2 (FFT, Bước 7).
5. **Nhánh CNN (Bước 4) chưa cài đặt:** `tiny_cnn.py` vẫn là khung chờ, `EdgeGate` hiện chạy
   đúng với 3/4 nhánh (`tiny_cnn=None`).

---

## 7. Kết luận và bước tiếp theo

Bước 0-3 đã hoàn thành với dữ liệu và kết quả thực nghiệm thật, không chỉ dừng ở thiết kế lý
thuyết. Tier 0 chạy end-to-end đúng như tiêu chí đề ra: kích hoạt gần như tuyệt đối với video
lửa thật, dao động nhiễu thấp với cảnh tĩnh.

**Việc tiếp theo (thứ tự ưu tiên):**
1. Cài `ultralytics`, train YOLOv8n trên `data/processed/final/data.yaml` (Bước 4/6).
2. Viết nhánh CNN nhẹ (`tiny_cnn.py`) sau khi có model, rồi tuning ngưỡng Tier 0 bằng dữ liệu
   thật (Bước 5) thay vì dùng giá trị khởi điểm trong `cascade.yaml`.
3. Quay video nhiễu tại nhà (nhang, đèn LED, nắng rèm, khói bếp, hơi nước) — đóng góp riêng
   của đồ án, chưa có bộ dữ liệu công khai nào thay thế được.
4. Xác minh khả năng dùng Zalo OA.
