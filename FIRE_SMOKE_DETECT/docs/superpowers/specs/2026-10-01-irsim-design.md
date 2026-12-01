# Spec — Giả lập ảnh hồng ngoại (IR-sim) cho YOLO ban đêm (hướng 1b)

- **Ngày:** 01/10/2026
- **Trạng thái:** chờ duyệt
- **Phạm vi:** Bước 6 (Tier 1 YOLO). Tiếp nối `2026-09-29-night-ir-pipeline-design.md`.

---

## 1. Vấn đề

Lần train `yolov8n_night_v1-2` (màu + **xám thường** + 196 khung hồng ngoại thật ×10) không cải thiện
được lửa ban đêm (`docs/04_experiment_log.md`, "Kết quả sau khi train ban đêm"):

| Đo trên | R(fire) |
|---|---|
| Khung hồng ngoại **đã học** (2 video train) | 0,802 |
| Video hồng ngoại **test** (chưa thấy) | **0,091** (model cũ 0,159) |

Model học thuộc 2 video train. Ảnh xám thường không bù được vì **lửa trong ảnh xám khác hẳn lửa hồng
ngoại thật**. Đo trực tiếp:

| Đặc điểm | Hồng ngoại thật (147 khung có lửa) | Xám thường (300 ảnh có lửa) |
|---|---|---|
| **Tỉ lệ điểm ảnh trắng chói (≥ 245) trong box lửa** — trung vị | **0,380** | **0,024** |
| Độ sáng trung bình trong box lửa | 187 | 135 |
| Nhiễu (độ lệch chuẩn phần cao tần, ảnh trừ ảnh làm mờ 5×5) | 13,4 | 6,1 |
| Độ sáng trung bình toàn ảnh | 100 | 76 |
| Độ sáng rìa / tâm | 0,85 | tuỳ cảnh |

**Ý tưởng:** biến 24,6k ảnh màu đã có nhãn thành ảnh **giống hồng ngoại thật** (lửa cháy trắng, nhiễu, tối
rìa) — nhãn giữ nguyên, dạy model đúng hình dạng lửa ban đêm mà không phụ thuộc 2 video.

## 2. Mục tiêu và tiêu chí thành công

| # | Tiêu chí | Ngưỡng |
|---|---|---|
| F1 | Ảnh giả lập khớp ảnh thật: 5 đặc điểm ở bảng mục 1, đo trên 300 ảnh mẫu | Trắng chói trong box lửa 0,25–0,50; sáng trong box 160–210; nhiễu 10–16 **đo ở 640 px** (kích thước YOLO train); sáng toàn ảnh 85–115; góc/tâm: xem điều chỉnh bên dưới |

**Điều chỉnh sau lần sinh thử thứ nhất (01/10/2026):**
- *Góc/tâm*: đo **cùng một cách** (4 góc so với vùng giữa) thì camera EZVIZ = 0,97 (gần như không tối rìa),
  khác số 0,85 ở bảng mục 1 (đo theo dải trên/dưới). Ảnh công khai **chưa biến đổi** đã có 0,88 do bố cục
  (lửa sáng ở giữa) → phần chênh không thuộc về biến đổi ảnh. Tiêu chí mới: phép tối rìa chỉ được làm giảm
  tỉ lệ này **không quá ~2%** so với ảnh gốc. Tối rìa giảm từ `U(0,75; 0,90)` xuống `U(0,92; 1,0)`.
- *Nhiễu*: lần thứ nhất đo ở 640 px chỉ 8,6 (thu nhỏ ảnh lớn làm mịn nhiễu). Sửa: nhân sigma với tỉ lệ thu
  nhỏ về 640 px, khoảng sigma `U(12, 19)` → đo trên 300 ảnh mẫu được 13,36 = ảnh thật (13,36).
| F2 | Người dùng xem ảnh giả lập đặt cạnh ảnh hồng ngoại thật và đồng ý "giống" | Duyệt bằng mắt **trước khi train** |
| S1 | R(fire) trên test màu gốc | ≥ 0,670 (như spec trước) |
| **S2** | **R(fire) trên video hồng ngoại test** | **> 0,159** (model cũ) — con số chính |
| S4 | Khoảng cách học thuộc: R(fire) khung hồng ngoại đã học − R(fire) test | Nhỏ hơn của `night_v1` (0,802 − 0,091 = 0,711) |

⚠️ Tập test hồng ngoại chỉ có 69 box lửa: chênh 0,07 ≈ 5 box. Báo cáo kèm số box, không kết luận từ chênh
lệch nhỏ.

## 3. Ngoài phạm vi

- Không đổi gì khác so với `night_v1` (số lần lặp ảnh hồng ngoại vẫn ×10, 30 epoch, cùng điểm khởi đầu,
  cùng imgsz/augmentation) — **chỉ thay ảnh xám bằng ảnh giả lập** (quy tắc "mỗi lần đổi một thứ").
  Giảm lặp ×10 → ×3 là thí nghiệm riêng sau đó.
- Không giả lập riêng cho khói (khói hồng ngoại hiện mờ hơn — chưa đo kỹ, để sau).
- CycleGAN (đã loại ở spec trước).

## 4. Biến đổi (`src/firesmoke/data/irsim.py`)

Hàm `to_ir_like(image_bgr, fire_boxes, rng) -> ảnh xám uint8`. Thứ tự (có lý do):

1. **Xám**: `cv2.COLOR_BGR2GRAY`.
2. **Độ sáng/tương phản toàn ảnh**: kéo độ sáng trung bình về `m ~ U(85, 115)`, nhân tương phản
   `c ~ U(0,7; 1,0)` quanh trung bình.
3. **Tối dần ra rìa**: nhân với mặt nạ tròn đồng tâm, 1 ở tâm → `v ~ U(0,75; 0,90)` ở góc.
4. **Nhiễu cảm biến**: cộng nhiễu Gauss `σ ~ U(8, 14)`, cắt về [0, 255].
5. **Lửa cháy trắng** (làm SAU nhiễu — vùng cháy trắng ở ảnh thật phẳng 255, không có nhiễu):
   trong mỗi box lửa:
   - Điểm ưu tiên = độ sáng xám + **60 nếu thuộc mặt nạ màu lửa YCbCr** (dùng lại
     `edge_gate.color_mask.fire_mask_ycbcr` với tham số trong `configs/cascade.yaml`).
   - Chọn tỉ lệ `f ~ U(0,25; 0,50)` điểm ảnh có điểm ưu tiên cao nhất làm **lõi lửa**.
   - Đẩy lõi lên 255, viền mềm bằng làm mờ Gauss mặt nạ lõi (quầng sáng).

   **Vì sao không chỉ dùng YCbCr** (đo trên 554 box lửa): mặt nạ YCbCr chỉ phủ trung vị **9,2%** box,
   **30% box gần như không có điểm nào** → không thể đạt mức 38% của ảnh thật. Kết hợp "sáng nhất +
   ưu tiên màu lửa" luôn chọn được đúng tỉ lệ `f`, và vẫn ưu tiên đúng điểm ảnh là lửa khi YCbCr có tín hiệu.
6. **Ngẫu nhiên lặp lại được**: `rng = numpy.random.default_rng(crc32(tên file))`.

Ảnh ghi ra 1 kênh (như `gray.py`). Ultralytics đọc thành 3 kênh bằng nhau — đúng dạng camera trả về.

## 5. Dữ liệu

- `DATA/processed/final_irsim/{train,valid,test}/{images,labels}`, tiền tố `irsim__`, nhãn chép nguyên.
  Sinh cả tập test (thêm ~1 phút) để **không phải sửa** `build_night_dataset.py` và có thêm số đo phụ
  "model học được ảnh giả lập chưa".
- **Tái sử dụng code**: tách vòng lặp của `gray.convert_split_to_gray` thành hàm chung
  `convert_split(src, dst, prefix, transform, overwrite)`; `convert_split_to_gray` giữ nguyên hành vi
  (5 test hiện có phải tiếp tục đạt). IR-sim cần đọc box lửa từ file nhãn nên `transform` nhận cả ảnh
  và nội dung nhãn.
- CLI: thêm `--mode gray|irsim` vào `scripts/make_gray_dataset.py` (mặc định `gray`, hành vi cũ không đổi).
- Dựng dữ liệu: `build_night_dataset.py --gray DATA/processed/final_irsim --out DATA/processed/night_v2`.
  ⚠️ Trong `night_v2`, file `test_gray.yaml` trỏ tới tập test **giả lập** (tên file giữ nguyên để không
  sửa script) — ghi rõ trong báo cáo.
- Dung lượng: ~5 GB thêm (ổ D còn > 400 GB).

## 6. Train

```
.venv\Scripts\python.exe scripts/train_yolo.py --model runs/detect/yolov8n_640_ep50_aug-default-2/weights/best.pt
    --data DATA/processed/night_v2/data.yaml --epochs 30 --patience 10 --aug default --name yolov8n_night_v2 --workers 2
```
Giống hệt lệnh `night_v1` trừ `--data` và `--name`. ~3,3 giờ.

## 7. Kiểm chứng

| Lúc | Kiểm chứng |
|---|---|
| Unit test (`tests/test_night_pipeline.py`) | Ảnh ra đúng kích thước, 1 kênh; nhãn giống từng byte; lõi lửa trong box có tỉ lệ 255 nằm trong [0,25; 0,50]; ngoài box không có vùng 255 do bước 5 tạo ra; cùng tên file → cùng ảnh; 5 test cũ của `gray` vẫn đạt |
| Sau khi sinh dữ liệu | **F1**: đo lại 5 đặc điểm trên 300 ảnh giả lập; số ảnh/nhãn mỗi tập khớp nguồn; 0 lỗi |
| Trước khi train | **F2**: ảnh ghép giả lập ↔ hồng ngoại thật cho người dùng xem |
| Sau khi train | `eval_test_sets.py` 3 model (cũ, `night_v1-2`, `night_v2`) × test màu/xám/hồng ngoại; R(fire) trên khung hồng ngoại đã học (S4); báo nhầm trên `red.mp4` và video nhiễu ban đêm khi có |

## 8. Rủi ro

| Rủi ro | Xử lý |
|---|---|
| Model học "đốm trắng chói = lửa" → **báo nhầm đèn ngủ/LED trong ảnh hồng ngoại tăng** | Đo khi có video nhiễu ban đêm (đã yêu cầu nhóm quay, `docs/13`); lớp lọc tiếp theo là Tier 2 |
| Ảnh giả lập vẫn chưa giống đủ (khoảng cách ảnh xám→thật chỉ thu hẹp một phần) | F1 + F2 trước khi train; nếu S2 không đạt thì nguyên nhân còn lại là dữ liệu hồng ngoại thật quá ít — chờ video mới |
| Box lửa D-Fire nhỏ/xa: chọn 25–50% điểm sáng nhất có thể tô trắng cả nền sáng trong box | Chấp nhận — box nhỏ thì "lõi" vẫn nằm trong box; F2 bằng mắt sẽ phát hiện nếu xấu |
| Recall màu tụt quá 0,02 | Tiêu chí S1 bắt được |

## 9. File thay đổi

| File | Loại |
|---|---|
| `src/firesmoke/data/irsim.py` | Mới |
| `src/firesmoke/data/gray.py` | Sửa — tách vòng lặp chung `convert_split` |
| `scripts/make_gray_dataset.py` | Sửa — thêm `--mode` |
| `tests/test_night_pipeline.py` | Thêm test |
| `docs/04_experiment_log.md`, `docs/18_bao_cao_pipeline_ban_dem.md` | Ghi kết quả |
