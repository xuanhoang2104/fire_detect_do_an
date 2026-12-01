# Báo cáo so sánh 2 kiến trúc CNN cho Tier 0 (Bước 4)

> Mục đích: trả lời câu hỏi bắt buộc ở `docs/03_model_selection.md` mục A4 — *"so sánh với
> ít nhất 1 ứng viên khác để chứng minh lựa chọn có căn cứ"*. Hai model dưới đây train trên
> **cùng dữ liệu, cùng số epoch, cùng cách đánh giá** (chỉ đổi kiến trúc + learning rate phù
> hợp với từng kiểu train) — đúng nguyên tắc "mỗi lần chỉ đổi một thứ".

---

## 1. Cấu hình thử nghiệm

| | Model A — MobileNetV3-Small | Model B — CNN tự thiết kế |
|---|---|---|
| File train | `scripts/train_tiny_cnn.py` | `scripts/train_custom_cnn.py` |
| Nguồn gốc | Pretrained ImageNet, tinh chỉnh toàn bộ | Train từ đầu, khởi tạo ngẫu nhiên |
| Số tham số | **1.520.931** | **79.683** (nhẹ hơn ~19 lần) |
| Learning rate | 1e-4 (tinh chỉnh — bước nhỏ) | 1e-3 (train từ đầu — bước lớn hơn) |
| Epoch | 30 | 30 |
| Dữ liệu train/valid | 55.643 mẫu crop / 4.673 mẫu crop (từ 24.621 / 2.050 ảnh) | như Model A |
| wandb run | [`sparkling-water-1`](https://wandb.ai/hoangnguyen21042004-fpt-university/firesmoke-tiny-cnn/runs/nxjge2dk) | [`custom_cnn`](https://wandb.ai/hoangnguyen21042004-fpt-university/firesmoke-tiny-cnn/runs/bonojp8v) |

> ⚠️ **Hạn chế cần nêu khi trích dẫn bảng này:** mẫu `negative` được cắt **ngẫu nhiên không
> đặt seed** (`random.randint` gọi mỗi lần `__getitem__` trong `FireSmokeCropDataset`), nên
> hai model **không** được đánh giá trên đúng cùng một bộ ảnh negative. Mẫu `fire`/`smoke`
> thì cố định (cắt theo bbox) nên **so sánh recall(fire)/recall(smoke) vẫn hợp lệ**; riêng
> recall(negative) chỉ nên đọc ở mức xu hướng, không so sánh chi ly từng phần trăm.
> (Đã sửa trong code — xem `--eval-seed` của `train_tiny_cnn.py`; các số trong bảng này là
> của các lần train **trước** khi sửa.)

---

## 2. Kết quả tổng hợp

| Chỉ số (model tốt nhất theo recall fire+smoke) | MobileNetV3-Small | CNN tự thiết kế | Chênh lệch |
|---|---|---|---|
| **Epoch đạt tốt nhất** | 6 / 30 | 25 / 30 | MobileNetV3 hội tụ nhanh hơn **~4 lần** |
| **Recall(fire)** | 0.987 | 0.982 | Gần như ngang nhau (+0.5 điểm) |
| **Recall(smoke)** | 0.970 | 0.909 | MobileNetV3 hơn hẳn **+6.1 điểm** |
| **Recall(negative)** | 0.984 | 0.939 | MobileNetV3 hơn **+4.5 điểm** |
| **Recall(fire+smoke) trung bình** | **0.979** | **0.946** | MobileNetV3 hơn +3.3 điểm |
| train_loss cuối (epoch 30) | 0.015 | 0.151 | CNN tự thiết kế chưa hội tụ sâu bằng |
| val_loss cuối (epoch 30) | 0.106 (dao động, đang overfit nhẹ) | 0.139 (vẫn giảm đều) | Hai kiểu vấn đề khác nhau — xem mục 3 |
| Số tham số | 1.520.931 | 79.683 | CNN tự thiết kế nhẹ hơn **19 lần** |
| Tốc độ suy luận FP32 (ms/khung hình) | **0.40** | 0.15 | CNN tự thiết kế nhanh hơn ~2.7 lần |
| Quantize INT8 — kết quả | **Vỡ hoàn toàn** (recall 0.005, đã thử cả dynamic/static) | Thành công (recall gần như không đổi: 0.944 so với 0.946) | Xem mục 5 — phát hiện mới, kiến trúc quyết định khả năng quantize, không phải kích thước |

**Confusion matrix (tập valid, model tốt nhất mỗi bên):**

|  | MobileNetV3-Small | CNN tự thiết kế |
|---|---|---|
| Ảnh | `logs/train_tiny_cnn/confusion_matrix.png` | `logs/train_tiny_cnn_custom/confusion_matrix.png` |
| Fire → Negative (bỏ sót) | 11 / 1510 | 18 / 1510 |
| Smoke → Negative (bỏ sót) | 31 / 1113 | 79 / 1113 |

---

## 3. Phân tích — vì sao 2 model cho 2 kiểu đường cong khác hẳn nhau

### 3.1 MobileNetV3-Small: hội tụ rất nhanh, rồi overfit nhẹ

`val_loss` giảm nhanh trong 5 epoch đầu rồi **đi ngang và dao động tăng nhẹ** trong khi
`train_loss` tiếp tục giảm sâu (0.015 ở epoch 30) — dấu hiệu kinh điển của overfitting. Model
tốt nhất rơi vào **epoch 6**, rất sớm. Đây là hệ quả trực tiếp của transfer learning: model
đã có sẵn đặc trưng thị giác tốt từ ImageNet, chỉ cần vài epoch để "khớp" đặc trưng đó với bài
toán fire/smoke/negative — học thêm nữa chỉ làm nó thuộc lòng chi tiết nhiễu của tập train.

### 3.2 CNN tự thiết kế: học chậm, chưa có dấu hiệu overfit

`train_loss` và `val_loss` bám sát nhau suốt 30 epoch, cả hai cùng giảm — **hoàn toàn ngược
lại** với Model A. Đây là dấu hiệu model **chưa học xong**, không phải đang overfit: không có
đặc trưng pretrained làm điểm khởi đầu, model phải tự học từ đầu mọi thứ (biên cạnh, màu sắc,
kết cấu) chỉ từ vài chục nghìn ảnh crop — cần nhiều epoch hơn để hội tụ. Recall(smoke) vẫn còn
dao động mạnh (đồ thị `logs/train_tiny_cnn_custom/loss_recall_curve.png`) ở epoch 30, gợi ý
**train thêm epoch (thử 60-100) nhiều khả năng sẽ cải thiện thêm** — khác với MobileNetV3 nơi
train thêm chỉ khiến overfit nặng hơn.

### 3.3 Lớp `smoke` là điểm yếu chung của cả 2 model — nhưng CNN nhỏ yếu hơn rõ rệt

Cả 2 model đều có recall(smoke) thấp hơn hẳn recall(fire)/recall(negative), xác nhận lại phát
hiện từ lần train đầu: khói có ranh giới mờ, dễ lẫn với nền — đây là đặc điểm của **dữ liệu**,
không phải riêng 1 kiến trúc. Nhưng khoảng cách giữa 2 model ở đúng lớp khó nhất này là lớn
nhất (0.970 so với 0.909) — gợi ý đặc trưng pretrained từ ImageNet giúp ích nhiều nhất chính
ở lớp mơ hồ nhất, nơi CNN tự học từ đầu với ít dữ liệu khó nắm bắt được đặc trưng tinh tế.

---

## 4. Kết luận (dữ liệu — quyết định cuối cùng bạn tự viết vào `docs/03_model_selection.md` A3)

- **Về độ chính xác tại 30 epoch**: MobileNetV3-Small vượt trội rõ ràng, đặc biệt ở lớp khói.
- **Về kích thước**: CNN tự thiết kế nhẹ hơn 19 lần — nhưng chưa biết điều này có đổi thành
  tốc độ suy luận thực tế nhanh hơn hay không (số tham số ít không tự động nghĩa là suy luận
  nhanh hơn — phụ thuộc cả kiến trúc phép tính, chỉ đo thật ở Bước 5 mới kết luận được).
- **Về tiềm năng cải thiện thêm**: CNN tự thiết kế **chưa hội tụ xong** ở epoch 30 — so sánh
  hiện tại có thể chưa công bằng hoàn toàn nếu không thử train dài hơn (ví dụ 80-100 epoch)
  trước khi kết luận nó "kém hơn".

**Câu hỏi còn bỏ ngỏ, cần tự quyết định và ghi lý do:** có đáng train CNN tự thiết kế thêm
epoch để xem nó có bắt kịp MobileNetV3 không, hay dừng ở đây vì chênh lệch độ chính xác đã đủ
rõ để chọn MobileNetV3-Small ngay cả khi nó nặng hơn? Đây chính là "đánh đổi" cần viết vào
mục A3 — không có câu trả lời đúng/sai tuyệt đối, quan trọng là lập luận có dẫn chứng bằng số
ở trên.

---

## 5. Cập nhật sau Bước 5 — quantize INT8 làm đảo ngược một phần kết luận trên

Sau khi đo tốc độ + quantize thật (`scripts/quantize_int8.py`), phát hiện thêm 1 yếu tố quan
trọng **không thấy được nếu chỉ nhìn recall lúc train**:

| | MobileNetV3-Small | CNN tự thiết kế |
|---|---|---|
| ms/khung hình (FP32) | 0.40 | 0.15 |
| Quantize INT8 (dynamic) | **Vỡ hoàn toàn** — recall(fire+smoke) tụt còn 0.005 | Recall gần như không đổi (0.944 so với 0.946) |
| Quantize INT8 (static, hiệu chuẩn 300 ảnh thật) | Vẫn vỡ (recall 0.005) | Chưa cần thử — dynamic đã đủ tốt |
| Tốc độ sau quantize | Không áp dụng (không dùng được) | Chậm hơn FP32 (0.58ms so với 0.15ms) |

**Phát hiện:** MobileNetV3-Small **không quantize hậu-huấn-luyện được** bằng ONNX Runtime — đã
thử cả 3 cách (dynamic, dynamic+per-channel, static có hiệu chuẩn thật), cả 3 đều làm model
gần như luôn đoán "negative". Nghi vấn nguyên nhân: kiến trúc dùng nhiều h-swish/h-sigmoid và
khối Squeeze-and-Excitation — các toán tử này khó quantize hậu-huấn-luyện, thường cần
Quantization-Aware Training (train lại có mô phỏng quantize ngay trong lúc train) mới xử lý
tốt, việc này nằm ngoài phạm vi thời gian của đồ án. CNN tự thiết kế (chỉ Conv/BN/ReLU thuần)
quantize thành công gần như không mất gì — xác nhận đây là vấn đề kiến trúc, không phải lỗi
quy trình (cùng 1 script, cùng cách gọi, cho 2 kết quả khác hẳn nhau).

**Bất ngờ thứ hai:** quantize INT8 **không làm nhanh hơn** ở cả 2 model — ngược lại còn chậm
hơn (CNN tự thiết kế: 0.15ms → 0.58ms). Cả 2 model đã rất nhỏ/nhanh ở dạng FP32, nên chi phí
chuyển đổi kiểu dữ liệu lúc suy luận (`DynamicQuantizeLinear`) lớn hơn phần tính toán tiết
kiệm được — quantize chỉ có lợi rõ rệt với model đủ lớn để phần tính toán chiếm ưu thế so với
chi phí chuyển đổi.

**Kết luận cập nhật:** dù MobileNetV3-Small có recall cao hơn ở dạng FP32, nó **không triển
khai được ở dạng INT8** trên công cụ hiện có — đây là điểm cộng thêm cho CNN tự thiết kế trong
mục A3, và nên đưa vào lập luận cuối cùng: không chỉ so độ chính xác, mà còn phải so **khả
năng triển khai thực tế** theo đúng ràng buộc "Tier 0 chạy CPU liên tục 24/7" đã đặt ra từ đầu.
Cả 2 model, ở giai đoạn này, nên **giữ nguyên FP32** — quantize không mang lại lợi ích trên máy
hiện tại, đây là kết luận thực nghiệm hợp lệ để ghi vào báo cáo, không phải bỏ cuộc giữa chừng.
