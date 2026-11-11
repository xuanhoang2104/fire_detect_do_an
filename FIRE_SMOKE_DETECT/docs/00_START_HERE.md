# BẮT ĐẦU TỪ ĐÂY — Lộ trình 10 bước

Tài liệu này trả lời câu hỏi "tôi phải làm gì trước, làm gì sau".
Mỗi bước có 5 mục cố định:

- **Mục tiêu** — làm xong bước này thì hệ thống có thêm gì
- **File cần viết** — mở file nào, điền hàm nào
- **Cách chạy** — lệnh cụ thể
- **Tự kiểm tra** — dấu hiệu chứng minh bạn làm ĐÚNG (đừng qua bước sau nếu chưa đạt)
- **Ghi vào báo cáo** — số liệu/hình ảnh cần lưu lại ngay, đừng để cuối khóa mới đi tìm

Nguyên tắc xuyên suốt: **mỗi bước phải chạy được và kiểm chứng được trước khi sang bước kế tiếp.**
Đừng viết hết code rồi mới chạy — sẽ không biết lỗi nằm ở đâu.

> 📍 **Đang làm đến đâu rồi?** Xem `docs/07_project_status.md` — ảnh chụp trạng thái tại một
> thời điểm (khác với file này, vốn là hướng dẫn cố định không đổi theo thời gian). Cập nhật
> file đó mỗi khi xong việc lớn, dùng thẳng làm nguyên liệu viết báo cáo tiến độ khi bảo vệ.

---

## ❓ "Tôi không thấy bước nào gửi model vào camera để test realtime?"

**Đúng, không có — và đó là chủ ý, không phải thiếu sót.**

EZVIZ CS-H1c là camera dân dụng: nó chỉ quay video và phát ra ngoài qua RTSP, **không nhận cài
đặt model AI lên đó**. Đây chính là yêu cầu gốc của đồ án: "không cần AI chip trên camera,
xử lý toàn bộ bằng AI trên một máy tính/server cục bộ đặt trong nhà". Vậy nên không tồn tại
thao tác "đẩy model đã nén vào camera" trong bất kỳ bước nào — làm vậy đi ngược lại kiến trúc.

Việc bạn hình dung gộp thành 1 bước thực ra là **2 việc tách biệt**, nằm ở 2 bước khác nhau:

| Việc | Nén model chạy ở đâu | Vị trí |
|---|---|---|
| **Nén model** (FP32 → INT8) | Trên máy tính/server của bạn — không đụng đến camera | **Bước 5** |
| **Kết nối camera thật, test realtime** | Server nhận video từ camera qua RTSP rồi xử lý, không gửi gì ngược lại camera | **Bước 9** |

Nói cách khác: camera → RTSP → server (chạy model đã nén ở Bước 5) → kết quả. Model luôn luôn
nằm trên server, dù đã nén hay chưa nén.

## ❓ "Vậy test realtime trên máy tính hoặc webcam thì sao?"

**Làm được, và nên làm TRƯỚC khi đụng vào camera EZVIZ thật.** `cv2.VideoCapture` (thư viện
OpenCV) nhận cả 3 loại nguồn theo cùng một cách — webcam, file video, và luồng RTSP —
nên `RtspClient` trong `src/firesmoke/camera/rtsp_client.py` dùng chung 1 class cho cả 3,
chỉ khác giá trị `source` truyền vào:

| `source` | Ý nghĩa | Khi nào dùng |
|---|---|---|
| `0` (số nguyên) | Webcam laptop/USB mặc định | **Test trước tiên** — không cần mạng, không cần mật khẩu |
| `"data/video_test/nhang_01.mp4"` | File video có sẵn | Test lặp lại được — chạy đi chạy lại đúng 1 cảnh để so sánh |
| `"rtsp://admin:...@ip:554/H.264"` | Camera EZVIZ thật | **Test cuối cùng**, sau khi mọi thứ đã chạy ổn với webcam |

⭐ **Thứ tự khuyến nghị: webcam → file video → camera RTSP thật.** Lý do: nếu bạn ghép thẳng
camera thật vào pipeline mà không chạy được, bạn sẽ không biết lỗi nằm ở logic đọc khung hình
hay ở kết nối RTSP (mạng/mật khẩu/đường dẫn). Test bằng webcam trước loại bỏ hẳn nhóm lỗi RTSP
— nếu webcam chạy tốt mà RTSP không chạy, chắc chắn lỗi nằm ở phần kết nối, không phải code.

Đổi nguồn không cần sửa code, chỉ cần đổi `source` trong `configs/camera.yaml` hoặc dùng cờ
dòng lệnh có sẵn trong `scripts/test_camera.py` và `scripts/run_pipeline.py`:

```powershell
python scripts/test_camera.py --webcam            # webcam laptop
python scripts/test_camera.py --video data/video_test/nhang_01.mp4
python scripts/test_camera.py --rtsp              # camera EZVIZ that (dung source trong config)

python scripts/run_pipeline.py --webcam           # chay ca he thong bang webcam
```

Xem chi tiết ở **Bước 9** bên dưới — thứ tự webcam trước RTSP đã được lồng sẵn vào đó.

---

## Bước 0 — Dựng môi trường & làm quen công cụ

**Mục tiêu:** máy chạy được OpenCV + Ultralytics + scikit-fuzzy; bạn tận mắt thấy YOLO hoạt động.

**File cần viết:** chưa cần viết gì.

**Cách chạy:**
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install -e .

# Chạy thử YOLO pretrained trên 1 ảnh bất kỳ để hiểu output trông thế nào
python -c "from ultralytics import YOLO; m=YOLO('yolov8n.pt'); r=m.predict('https://ultralytics.com/images/bus.jpg', save=True); print(r[0].boxes)"
```

**Tự kiểm tra:**
- `python -c "import torch; print(torch.cuda.is_available())"` → biết mình train bằng GPU hay CPU.
  In ra `False` vẫn làm được nhưng train YOLO sẽ rất chậm → cân nhắc Google Colab cho bước 6.
- Mở ảnh trong `runs/detect/predict/` thấy có bbox → công cụ OK.

**Ghi vào báo cáo:** cấu hình máy (CPU/GPU/RAM), phiên bản thư viện. Phần "Môi trường thực nghiệm"
của báo cáo cần con số này, và nó cũng là dữ liệu cho mục *[GĐ1-W2] Benchmark môi trường dev*.

---

## Bước 1 — Khảo sát 4 dataset (GĐ1-W2)

**Mục tiêu:** biết chính xác mình đang có dữ liệu gì, bao nhiêu ảnh, nhãn nào là fire nhãn nào là smoke.

> ⚠️ Việc quan trọng nhất ở bước này: `data/raw/indoor_fire_smoke/data.yaml` ghi `names: ['0','1']`
> — KHÔNG cho biết lớp 0 là fire hay smoke. Bạn phải tự mở ảnh + nhãn ra xem để xác định.
> Map sai ở đây thì toàn bộ kết quả train về sau đều sai.

**File cần viết:**
- `scripts/inspect_dataset.py` — đếm ảnh/nhãn mỗi split, thống kê số box mỗi lớp, vẽ thử bbox lên vài ảnh
- `configs/datasets.yaml` — điền `class_map` đúng sau khi đã xác định bằng mắt

**Cách chạy:**
```powershell
python scripts/inspect_dataset.py --dataset indoor_fire_smoke --show 5
```

**Tự kiểm tra:**
- Số ảnh đếm được khớp với số file thật trong thư mục `images/`.
- Mở 5 ảnh có vẽ bbox: box lớp "fire" phải trùm lên ngọn lửa, "smoke" trùm lên khói. Nếu ngược → sửa `class_map`.
- Mọi ảnh đều có file `.txt` tương ứng (nếu thiếu → dataset lỗi, phải xử lý).

**Ghi vào báo cáo:** bảng thống kê 4 dataset (số ảnh train/val/test, số box fire, số box smoke,
độ phân giải, trong nhà hay ngoài trời). Đây chính là mục *[GĐ1-W2] Xác định dataset và protocol*.

---

## Bước 2 — Gộp dataset & chia train/val/test (GĐ2-W3)

**Mục tiêu:** từ 4 nguồn rời rạc → 1 dataset thống nhất, nhãn thống nhất, chia theo 1 seed cố định.

**File cần viết:**
- `src/firesmoke/data/convert.py` — đọc nhãn gốc, đổi class id theo `class_map`, ghi ra `data/interim/`
- `src/firesmoke/data/merge.py` — gộp nhiều nguồn về `data/processed/merged/`
- `src/firesmoke/data/split.py` — chia train/val/test theo tỉ lệ trong config, sinh `data.yaml`
- `scripts/prepare_data.py` — gọi 3 bước trên theo thứ tự

**Cách chạy:**
```powershell
python scripts/prepare_data.py --sources indoor_fire_smoke dfire home_fire
```

**Tự kiểm tra:**
- Tổng ảnh train + val + test = tổng ảnh đầu vào (không mất, không nhân đôi).
- Không có ảnh nào xuất hiện ở 2 split khác nhau (rò rỉ dữ liệu → kết quả test ảo).
  Cách kiểm: so sánh tập tên file giữa các split, giao nhau phải rỗng.
- Class id trong file nhãn chỉ còn `0` và `1`, không còn id lạ.

**Ghi vào báo cáo:** tỉ lệ chia, seed, số ảnh mỗi lớp sau khi gộp, và **quyết định xử lý mất cân bằng lớp**
(nếu smoke nhiều gấp 3 lần fire thì bạn làm gì?). Hội đồng rất hay hỏi câu này.

---

## Bước 3 — Risk Gate cổ điển: Tier 0 (GĐ2-W3)

**Mục tiêu:** bộ lọc siêu rẻ chạy trên mọi khung hình, quyết định "có đáng gọi YOLO không".

Đây là phần **không cần train**, thuần xử lý ảnh — làm trước để bạn quen với dữ liệu video.

**File cần viết (theo đúng thứ tự này):**
1. `src/firesmoke/edge_gate/frame_diff.py` — phát hiện chuyển động giữa 2 khung hình
2. `src/firesmoke/edge_gate/color_mask.py` — mask màu lửa (YCbCr) và màu khói (HSV)
3. `src/firesmoke/edge_gate/coarse_flicker.py` — đếm dao động độ sáng thô
4. `src/firesmoke/edge_gate/gate.py` — gộp 3 nhánh trên thành 1 quyết định

**Cách chạy:**
```powershell
# Chạy gate lên 1 video và xem trực quan nhánh nào đang kích hoạt
python scripts/run_edge_gate.py --video data/hard_negatives/incense_altar/nhang_01.mp4 --show
```

**Tự kiểm tra:** đây là bước dễ tự lừa mình nhất, nên kiểm bằng video đối chứng:
- Video có lửa thật (đốt nến/giấy trong chậu, quay an toàn) → gate phải kích hoạt gần như liên tục.
- Video quay tường trống, không có gì chuyển động → gate gần như không kích hoạt.
- Video nhang bàn thờ → gate **vẫn sẽ kích hoạt** (màu đỏ + có chuyển động). Điều đó là **bình thường và đúng thiết kế**:
  Tier 0 chấp nhận báo nhầm, nhiệm vụ lọc nhang là của Tier 2. Đừng cố sửa Tier 0 để loại nhang.

**Ghi vào báo cáo:** ảnh chụp mask màu trên vài khung hình (rất "ăn ảnh" trong báo cáo),
và tỉ lệ khung hình kích hoạt trên từng loại video.

---

## Bước 4 — Chọn & train CNN nhẹ cho Tier 0 (GĐ2-W3)

**Mục tiêu:** thêm 1 nhánh học máy vào Tier 0, phân loại ảnh nhỏ: Fire / Smoke / Negative.

> 🎯 **Đây là bước "chọn model" đầu tiên — phần bạn muốn tự làm.**
> Trước khi code, hãy mở `docs/03_model_selection.md` và trả lời các câu hỏi trong đó.
> Viết lý do chọn TRƯỚC khi train, không phải sau khi có kết quả rồi mới chế lý do.

**File cần viết:**
- `docs/03_model_selection.md` — phần "Tier 0 CNN": bạn chọn kiến trúc nào, vì sao
- `src/firesmoke/edge_gate/tiny_cnn.py` — class inference
- `scripts/train_tiny_cnn.py` — vòng lặp train

**Tự kiểm tra:**
- Loss train giảm đều; nếu loss không giảm → learning rate hoặc dữ liệu có vấn đề, dừng lại sửa.
- **Recall của lớp fire/smoke phải rất cao (~0.99), precision thấp chấp nhận được.**
  Vì Tier 0 thà báo nhầm còn hơn bỏ sót. Nếu bạn đang tối ưu accuracy → sai hướng, phải tối ưu recall.
- Thử model trên vài ảnh nhang/đèn LED: nó sẽ báo nhầm → ghi nhận, đó là dữ liệu cho ablation study sau này.

**Ghi vào báo cáo:** biểu đồ loss/accuracy theo epoch, confusion matrix, và **giải thích vì sao chọn ngưỡng thấp**.

---

## Bước 5 — Quantize INT8, ring buffer, tuning gate (GĐ2-W4) → **Milestone M1**

**Mục tiêu:** Tier 0 đủ nhẹ để chạy liên tục 24/7, và giữ được đoạn video *trước* thời điểm cảnh báo.

**File cần viết:**
- `scripts/quantize_int8.py` — chuyển model FP32 → INT8, đo tốc độ/kích thước trước–sau
- `src/firesmoke/camera/ring_buffer.py` — bộ đệm vòng giữ 3–5 giây gần nhất
- `scripts/tune_gate.py` — quét ngưỡng, tìm bộ ngưỡng đạt recall ≈ 0.99

**Tự kiểm tra:**
- INT8 phải **nhanh hơn và nhẹ hơn** FP32; nếu chậm hơn → quantize sai hoặc máy không hỗ trợ.
- Độ chính xác sau INT8 giảm không quá vài %; giảm mạnh → cần quantize có hiệu chuẩn (calibration).
- Ring buffer: kích hoạt cảnh báo ở giây thứ 10, clip xuất ra phải bắt đầu từ khoảng giây thứ 6.
- Bảng tuning: mỗi dòng 1 bộ ngưỡng → recall, tỉ lệ đánh thức/giờ. Chọn dòng đạt recall mục tiêu
  với số lần đánh thức thấp nhất.

**Ghi vào báo cáo:** bảng FP32 vs INT8 (ms/khung hình, MB, accuracy) + đường cong recall theo ngưỡng.
**Đây là Milestone M1 — chốt lại, đóng gói, đừng sửa nữa.**

---

## Bước 6 — Chọn & train YOLOv8 cho Tier 1 (GĐ3-W5)

**Mục tiêu:** định vị chính xác vùng lửa/khói bằng bounding box.

> 🎯 **Bước "chọn model" thứ hai.** Mở lại `docs/03_model_selection.md`, phần "Tier 1 YOLO":
> vì sao YOLOv8 mà không phải model khác? vì sao bản `n` hay `s`? Trả lời trước khi train.

**File cần viết:**
- `scripts/train_yolo.py` — gọi Ultralytics train, tham số đọc từ config
- `scripts/eval_yolo.py` — đánh giá trên test set, xuất confusion matrix + ảnh dự đoán sai
- `src/firesmoke/detection/yolo_detector.py` — class inference dùng cho pipeline

**Cách đọc kết quả train (phần bạn muốn tự làm — đây là chỗ cần hiểu sâu nhất):**

Sau khi train xong, Ultralytics tạo `runs/detect/train/`. Cần đọc:

| File | Ý nghĩa | Dấu hiệu xấu |
|---|---|---|
| `results.png` | Đường cong loss & metric theo epoch | Val loss tăng trong khi train loss giảm → **overfitting** |
| `confusion_matrix.png` | Lớp nào bị nhầm thành lớp nào | Nhiều fire bị đoán thành background → **đang bỏ sót**, nguy hiểm nhất với đồ án này |
| `results.csv` | Số liệu thô từng epoch | — |
| `val_batch*_pred.jpg` | Dự đoán trực quan | Box lệch/thừa → xem lại nhãn |

Hai chỉ số then chốt và ý nghĩa thực tế với đồ án:
- **Recall** = trong 100 đám cháy thật, model bắt được bao nhiêu. **Đây là chỉ số sống còn.**
- **Precision** = trong 100 lần báo, bao nhiêu lần đúng. Thấp cũng được, vì Tier 2 sẽ lọc tiếp.
- **mAP50** = chỉ số tổng hợp để so sánh các lần train với nhau.

**Tự kiểm tra:**
- Chạy model lên ảnh test và **tự mắt xem** vài chục ảnh, đừng chỉ tin con số.
- Chạy lên ảnh nhang/đèn LED: đếm xem báo nhầm bao nhiêu → con số này chính là lý do tồn tại của Tier 2.

**Ghi vào báo cáo:** so sánh ít nhất 2 lần train (ví dụ yolov8n vs yolov8s, hoặc có/không augmentation)
thành 1 bảng. Một đồ án chỉ có duy nhất 1 lần train sẽ bị hỏi "sao biết đây là lựa chọn tốt?".

---

## Bước 7 — Trích xuất đặc trưng thời gian (GĐ3-W5)

**Mục tiêu:** biến chuỗi phát hiện của YOLO qua nhiều khung hình thành 3 con số mô tả *động học*.

Đây là phần cốt lõi để phân biệt lửa thật với nhang/đèn LED — thứ mà ảnh tĩnh không làm được.

**File cần viết:**
- `src/firesmoke/temporal/window.py` — cửa sổ trượt lưu lịch sử phát hiện
- `src/firesmoke/temporal/features.py` — 3 đặc trưng:
  - `flicker_freq` — tần số nhấp nháy trội trong dải 1–15 Hz (dùng FFT)
  - `spread_rate` — tốc độ tăng diện tích vùng phát hiện
  - `persistence` — tỉ lệ khung hình có phát hiện trong cửa sổ

**Tự kiểm tra (bắt buộc làm, nếu không sẽ không biết mình tính đúng hay sai):**
- Tạo tín hiệu nhân tạo hình sin 5 Hz → hàm tính flicker phải trả về ≈ 5. Đây là test trong `tests/test_temporal.py`.
- Chạy trên video thật rồi in 3 con số ra màn hình, **quan sát bằng mắt**:

| Nguồn | flicker | spread | persistence |
|---|---|---|---|
| Lửa thật đang cháy lan | cao | cao | cao |
| Nhang bàn thờ | rất thấp | ≈ 0 | cao |
| Đèn LED đỏ | ≈ 0 | 0 | cao |
| Nắng qua rèm | thấp | thấp | thay đổi |

Nếu số liệu thật của bạn KHÔNG giống bảng này → dừng lại, sửa cách tính, đừng sang bước 8.
**Bảng này chính là bằng chứng thuyết phục nhất trong buổi bảo vệ.**

---

## Bước 8 — Hệ mờ (Fuzzy) phân 3 mức (GĐ3-W6) → **Milestone M2**

**Mục tiêu:** từ 3 con số ở bước 7 → An toàn / Nghi ngờ / Nguy hiểm.

**File cần viết:**
- `configs/fuzzy_rules.yaml` — bạn tự thiết kế hàm thành viên và luật (file hiện chỉ có khung trống + ví dụ)
- `src/firesmoke/fuzzy/membership.py` — dựng hàm thành viên từ config
- `src/firesmoke/fuzzy/rules.py` — nạp luật, tính độ kích hoạt
- `src/firesmoke/fuzzy/inference.py` — suy diễn Mamdani + giải mờ
- `scripts/benchmark_fuzzy_vs_gbt.py` — so sánh với cây quyết định tăng cường (GĐ3-W6)

**Tự kiểm tra:** viết test cho các kịch bản đã biết trước đáp án (xem `tests/test_fuzzy.py`):
- flicker cao + spread cao + persistence cao → phải ra `danger`
- flicker ≈ 0 + spread ≈ 0 + persistence cao (nhang) → phải ra `safe`
- Nếu chưa ra đúng: chỉnh hàm thành viên hoặc thêm luật, **không** chỉnh ngưỡng cuối để "ép" kết quả.

**Ghi vào báo cáo:** đồ thị các hàm thành viên, bảng luật, và **lý do chọn fuzzy thay vì học máy**:
fuzzy giải thích được từng quyết định (quan trọng với hệ thống an toàn), không cần nhiều dữ liệu gán nhãn 3 mức,
và cho phép nhúng tri thức chuyên gia. So sánh với GBT để chứng minh lựa chọn có căn cứ.

**Đây là Milestone M2.**

---

## Bước 9 — Ghép hệ thống end-to-end (GĐ4-W7)

**Mục tiêu:** camera (webcam trước, EZVIZ thật sau) → cảnh báo Zalo thật.

**File cần viết (theo thứ tự, chạy thử sau mỗi file):**
1. `src/firesmoke/camera/rtsp_client.py` → chạy `scripts/test_camera.py --webcam` xem có hiện hình không
   (⭐ dùng webcam trước — không cần mạng/mật khẩu, loại bỏ hẳn nhóm lỗi RTSP khi debug logic đọc khung hình)
2. `src/firesmoke/cascade/pipeline.py` → nối Tier 0 → 1 → 2, chạy thử bằng
   `scripts/run_pipeline.py --webcam` (đưa tay qua webcam mô phỏng chuyển động thay lửa thật)
3. `src/firesmoke/alert/zalo_client.py` → gửi thử 1 tin nhắn tay trước khi ghép vào pipeline
4. `src/firesmoke/alert/actuator.py` → để chế độ mô phỏng (in ra màn hình) nếu chưa có phần cứng
5. `src/firesmoke/server/api.py` + `web/dashboard/` → dashboard xem log
6. **Cuối cùng mới chuyển sang camera EZVIZ thật**: đổi `source` trong `configs/camera.local.yaml`
   thành đường dẫn `rtsp://...`, chạy lại đúng `scripts/test_camera.py --rtsp` rồi
   `scripts/run_pipeline.py` (không cờ) — nếu bước 1–5 đã chạy tốt với webcam mà bước này lỗi,
   lỗi chắc chắn nằm ở kết nối RTSP (mạng/mật khẩu/đường dẫn), không phải ở logic pipeline.

**Tự kiểm tra:**
- Với webcam: đưa tay qua ống kính mô phỏng chuyển động → Tier 0 phải kích hoạt, xem log có
  chạy tiếp lên Tier 1/2 không. Đây là cách kiểm tra pipeline mà **không cần đốt lửa thật**.
- Đo **độ trễ end-to-end**: từ lúc khung hình có lửa → lúc điện thoại rung. Ghi lại con số này.
- Với camera RTSP thật: rút mạng camera giữa chừng → hệ thống phải tự kết nối lại, không được sập.
  (Webcam/file video không cần test này — không có khái niệm "mất kết nối" như RTSP.)
- Test khi Zalo lỗi (điền token sai) → phải chạy nhánh dự phòng, không được crash cả hệ thống.

**Ghi vào báo cáo:** sơ đồ tuần tự (sequence diagram) + bảng đo độ trễ từng chặng
(Tier 0 bao nhiêu ms, Tier 1 bao nhiêu ms, gửi Zalo bao nhiêu ms). Nếu benchmark cả webcam
lẫn camera EZVIZ, so sánh độ phân giải/fps thực tế của 2 nguồn — đây là số liệu tốt cho
mục "giới hạn hệ thống" trong báo cáo (webcam laptop thường tốt hơn camera IP giá rẻ).

---

## Bước 10 — Đánh giá & báo cáo (GĐ4-W8) → **Milestone M3**

**Mục tiêu:** số liệu chứng minh hệ thống đạt 2 mục tiêu đối nghịch.

**File cần viết:**
- `src/firesmoke/evaluation/metrics.py` — recall, FPR, Cohen's kappa, tỉ lệ đánh thức
- `src/firesmoke/evaluation/onfire_eval.py` — chạy toàn bộ tập đánh giá qua cascade
- `src/firesmoke/evaluation/ablation.py` — tắt từng tầng/từng đặc trưng để đo mức đóng góp

**Bộ đánh giá cần có (tự quay tại nhà):** mỗi loại tối thiểu 5 video —
lửa thật · nhang bàn thờ · đèn LED đỏ · nắng qua rèm · khói bếp · hơi nước.

**Các bảng bắt buộc có trong báo cáo:**

1. **Recall & FPR tổng thể** — có đạt recall ≥ 95–98% không?
2. **FPR theo từng loại nhiễu** — nhang bao nhiêu %, LED bao nhiêu %... (đây là điểm nhấn của đồ án)
3. **Ablation** — bỏ Tier 2 thì FPR tăng bao nhiêu lần? Bỏ đặc trưng flicker thì sao?
   Bảng này chứng minh mỗi thành phần đều **cần thiết**, không thừa.
4. **Tiết kiệm tài nguyên** — nhờ Tier 0, chỉ x% khung hình phải chạy YOLO.
5. **Cohen's kappa** — mức đồng thuận giữa hệ thống và người gán nhãn về 3 mức cảnh báo.

**Đây là Milestone M3.** Sau đó đóng băng code, viết báo cáo theo `docs/05_report_outline.md`.

---

## Bảng tra nhanh: nhiệm vụ trong kế hoạch ↔ bước

| Nhiệm vụ (kế hoạch của bạn) | Bước |
|---|---|
| GĐ1-W1 Kick-off, kiến trúc, literature review, feasibility Zalo | Bước 0 + đọc `docs/01_architecture.md` |
| GĐ1-W2 Dataset & protocol, annotation 3 mức, benchmark môi trường | Bước 1 + `docs/02_dataset_protocol.md` |
| GĐ2-W3 Tiền xử lý & augmentation | Bước 2 |
| GĐ2-W3 Frame differencing, YCbCr + coarse flicker | Bước 3 |
| GĐ2-W3 Baseline CNN Fire/Smoke/Negative | Bước 4 |
| GĐ2-W4 INT8, ring buffer, tuning gate, **M1** | Bước 5 |
| GĐ3-W5 Dataset bbox, train YOLOv8 | Bước 6 |
| GĐ3-W5 Temporal feature, flicker energy 1–15Hz | Bước 7 |
| GĐ3-W6 Membership functions, rule base, fuzzy vs GBT, **M2** | Bước 8 |
| GĐ4-W7 Pipeline, Zalo, dashboard, đo độ trễ | Bước 9 |
| GĐ4-W8 Evaluation, ablation, kappa, bandwidth, **M3** | Bước 10 |

---

## Lời khuyên cuối

1. **Ghi nhật ký thí nghiệm ngay từ bước 4** (`docs/04_experiment_log.md`). Mỗi lần train ghi 1 dòng.
   Đến tuần thứ 8 bạn sẽ không nhớ nổi lần train nào cho kết quả nào.
2. **Lưu ảnh chụp màn hình khi vừa chạy được**, đừng đợi cuối khóa dựng lại — thường sẽ không dựng lại được.
3. **Không sửa nhiều thứ cùng lúc.** Mỗi lần đổi đúng 1 tham số rồi đo lại, mới biết cái gì gây ra thay đổi.
4. Khi bí một bước, quay lại đọc phần "Tự kiểm tra" của bước trước — lỗi thường nằm ở đó chứ không phải ở bước hiện tại.
