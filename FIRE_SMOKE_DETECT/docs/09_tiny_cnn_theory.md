# Cơ sở lý thuyết: MobileNetV3-Small cho nhánh CNN của Tier 0

> Tài liệu này giải thích **kiến trúc, toán học, và lý do kỹ thuật** đằng sau model dùng trong
> `src/firesmoke/edge_gate/tiny_cnn.py` và `scripts/train_tiny_cnn.py`. Mục tiêu: khi bảo vệ,
> bạn trả lời được không chỉ "dùng model gì" mà cả "vì sao nó hoạt động", không phải học thuộc
> tên lớp trong code.

---

## 1. Vị trí trong hệ thống

Nhánh CNN là 1 trong 4 nhánh của Tier 0 (`EdgeGate`, xem `src/firesmoke/edge_gate/gate.py`).
Ba nhánh còn lại (chuyển động, màu sắc, nhấp nháy) là luật cổ điển viết tay — không học từ dữ
liệu. Nhánh CNN bổ sung góc nhìn mà 3 nhánh kia không có: **hình dạng và kết cấu** (texture)
của vùng ảnh, thứ mà một hàm so sánh ngưỡng đơn giản không nắm bắt được.

```
ảnh 96×96  →  MobileNetV3-Small (đã tinh chỉnh)  →  3 lớp (fire, smoke, negative)
                                                  →  softmax  →  gộp fire+smoke = 1 điểm 0-1
```

---

## 2. Vì sao chọn MobileNetV3-Small — bài toán tối ưu đằng sau

MobileNetV3 (Howard et al., 2019, *"Searching for MobileNetV3"*) là kết quả của **tìm kiếm
kiến trúc tự động** (Neural Architecture Search — NAS) kết hợp tinh chỉnh thủ công, với mục
tiêu tối ưu đồng thời độ chính xác **và** độ trễ thực đo trên thiết bị di động (không chỉ đếm
FLOPs như nhiều kiến trúc trước). Đây đúng ràng buộc của Tier 0: chạy CPU liên tục, không có
ngân sách để dùng model lớn.

Bản "Small" (so với "Large") giảm số kênh và số khối để tối ưu cho thiết bị có ngân sách tính
toán thấp — khớp với vai trò của nó ở đây: chỉ là 1 trong 4 nhánh chạy trên **mọi khung hình**,
không được phép nặng.

---

## 3. Ba khối kiến trúc cốt lõi — và toán học đằng sau

### 3.1 Depthwise Separable Convolution — lý do MobileNet "nhẹ"

Convolution chuẩn với đầu vào có `Cin` kênh, đầu ra `Cout` kênh, kernel `K×K`, ảnh `H×W`, có
chi phí tính toán:

```
Chi_phi_chuan = H · W · Cin · Cout · K²
```

Depthwise Separable Convolution tách phép tính này thành **2 bước**:

1. **Depthwise convolution**: mỗi kênh đầu vào chập riêng với 1 kernel `K×K` của chính nó
   (không trộn kênh) — chi phí `H · W · Cin · K²`.
2. **Pointwise convolution**: convolution `1×1` để trộn thông tin giữa các kênh — chi phí
   `H · W · Cin · Cout`.

```
Chi_phi_tach = H · W · Cin · K² + H · W · Cin · Cout
Ti_le_giam   = Chi_phi_tach / Chi_phi_chuan ≈ 1/Cout + 1/K²
```

Với `K=3` (kernel phổ biến nhất) và `Cout` lớn (vài chục đến vài trăm), tỉ lệ này xấp xỉ
**1/9 đến 1/8** — đây là nguồn gốc chính khiến họ MobileNet nhẹ hơn CNN chuẩn cùng độ sâu
8-9 lần, không phải do "cắt bớt lớp" một cách tuỳ tiện.

### 3.2 Inverted Residual Block với Linear Bottleneck

Khối residual truyền thống (ResNet) nén số kênh xuống thấp rồi mới xử lý ("wide → narrow →
wide"). MobileNetV2/V3 làm **ngược lại**:

```
đầu vào (hẹp) → 1×1 conv MỞ RỘNG kênh → depthwise 3×3 → 1×1 conv NÉN kênh lại → cộng residual
```

Lý do "mở rộng trước": các phép biến đổi phi tuyến (activation) mất thông tin nếu thực hiện
trên không gian đặc trưng đã bị nén xuống chiều thấp. Mở rộng kênh tạm thời trước khi áp dụng
activation giữ được nhiều thông tin hơn, rồi mới nén lại ở đầu ra (**linear bottleneck** —
lớp nén cuối **không** dùng activation phi tuyến, để tránh phá huỷ thông tin đã học được).

### 3.3 Squeeze-and-Excitation (SE) — "attention" theo kênh

Chèn giữa các khối, một nhánh phụ **học trọng số quan trọng cho từng kênh đặc trưng** thay vì
đối xử mọi kênh như nhau:

```
1. Squeeze : Global Average Pooling  → mỗi kênh co thành 1 số duy nhất (trung bình toàn ảnh)
2. Excite  : qua 2 lớp fully-connected (nén rồi mở rộng) + sigmoid → trọng số 0-1 cho mỗi kênh
3. Scale   : nhân trọng số đó trở lại vào từng kênh của đặc trưng gốc
```

Về bản chất, đây là 1 dạng cơ chế **attention** đơn giản: mạng tự học "kênh đặc trưng nào (ví
dụ kênh phản ứng mạnh với màu cam, kênh phản ứng với kết cấu gồ ghề) đáng tin cậy hơn cho ảnh
hiện tại", rồi khuếch đại kênh đó, giảm trọng số kênh ít liên quan.

### 3.4 Hàm kích hoạt h-swish

```
swish(x)   = x · sigmoid(x)                                (chính xác nhưng chậm trên CPU)
h-swish(x) = x · ReLU6(x + 3) / 6                           (xấp xỉ tuyến tính từng đoạn, nhanh hơn nhiều)
```

`h-swish` xấp xỉ hình dạng của `swish` (mượt hơn ReLU, cho gradient khác 0 với `x` âm) nhưng
chỉ dùng phép cộng/nhân/so sánh — rẻ hơn đáng kể so với hàm mũ trong `sigmoid` thật, quan
trọng khi mục tiêu là chạy nhanh trên CPU không có phần cứng tăng tốc hàm mũ.

---

## 4. Học chuyển giao (Transfer Learning) — vì sao dùng pretrained ImageNet

`scripts/train_tiny_cnn.py` — hàm `build_model()` nạp trọng số đã huấn luyện sẵn trên
ImageNet (1.28 triệu ảnh, 1000 lớp), rồi **thay lớp phân loại cuối cùng** thành 3 lớp
(fire/smoke/negative) và **tinh chỉnh toàn bộ mạng** (không đóng băng lớp nào) trên dữ liệu
của đồ án.

**Cơ sở toán học của việc này:** các lớp convolution đầu của một CNN đã học được các đặc
trưng thị giác **tổng quát** (biên cạnh, góc, vân màu, kết cấu cơ bản) mà hầu như bài toán thị
giác nào cũng dùng được — đây là giả thuyết "feature reuse" đã được kiểm chứng thực nghiệm
rộng rãi. Thay vì khởi tạo ngẫu nhiên và học lại toàn bộ đặc trưng đó từ đầu (cần rất nhiều dữ
liệu và epoch), model bắt đầu từ một điểm trong không gian tham số **đã gần lời giải tốt**,
nên hội tụ nhanh hơn nhiều với tập dữ liệu vài nghìn ảnh crop của đồ án.

> ⚠️ **Đánh đổi đã chấp nhận:** MobileNetV3 được pretrain ở độ phân giải 224×224, nhưng Tier 0
> dùng ảnh 96×96 (`configs/cascade.yaml`, để giữ chi phí suy luận thấp). Kiến trúc vẫn chạy
> đúng về mặt kích thước (nhờ `AdaptiveAvgPool2d` ở cuối mạng không phụ thuộc kích thước đầu
> vào cố định), nhưng đặc trưng học được ở độ phân giải thấp hơn có thể kém phong phú hơn so
> với dùng đúng 224×224. Đây là điểm cần đo đạc thực nghiệm (so sánh recall) và ghi vào
> `docs/03_model_selection.md`, không phải giả định suông.

---

## 5. Các phép toán khác dùng trong pipeline huấn luyện/suy luận

### 5.1 Chuẩn hoá đầu vào (`preprocess_frame()`)

```
pixel_chuan_hoa = (pixel/255 − mean_ImageNet) / std_ImageNet
mean = [0.485, 0.456, 0.406]     std = [0.229, 0.224, 0.225]   (theo từng kênh R, G, B)
```

**Vì sao dùng đúng con số này chứ không phải chuẩn hoá 0-1 đơn thuần:** trọng số pretrained
được học với phân bố dữ liệu đầu vào đã qua phép chuẩn hoá này. Đưa vào phân bố khác (ví dụ
chỉ chia 255) khiến các lớp đầu của mạng nhận tín hiệu lệch hẳn so với lúc train gốc, làm hỏng
toàn bộ lợi ích của transfer learning dù kiến trúc và trọng số không đổi.

### 5.2 Global/Adaptive Average Pooling

```
GAP(feature_map) = (1 / (H·W)) · Σ_{i,j} feature_map[i, j]
```

Thay vì "làm phẳng" (flatten) toàn bộ bản đồ đặc trưng không gian rồi đưa vào lớp fully-
connected khổng lồ (rất nhiều tham số, dễ overfit), lấy trung bình không gian của mỗi kênh
thành 1 số duy nhất. Ưu điểm phụ: mạng chấp nhận **ảnh đầu vào kích thước bất kỳ** (đây là lý
do input 96×96 thay vì 224×224 vẫn chạy được mà không cần sửa kiến trúc).

### 5.3 Softmax (`TinyCnnGate.predict_score()`)

```
softmax(z_i) = exp(z_i) / Σ_j exp(z_j)
```

Đổi 3 giá trị logits thô (có thể âm, không giới hạn) của model thành 3 xác suất dương, tổng
bằng 1. Trong code trừ đi `max(z)` trước khi lấy `exp` (`exp(z_i − max(z))`) — về mặt toán học
kết quả không đổi (chia tử và mẫu cho cùng `exp(max(z))`), nhưng **tránh tràn số** (`exp` của
số lớn có thể vượt quá giới hạn biểu diễn dấu phẩy động).

Xác suất "đáng báo động" của Tier 0 = `P(fire) + P(smoke)` — cộng vì đây là 2 sự kiện loại
trừ lẫn nhau trong không gian 3 lớp (softmax đảm bảo `P(fire)+P(smoke)+P(negative)=1`), nên
xác suất "là fire hoặc smoke" đúng bằng tổng 2 xác suất thành phần.

### 5.4 Cross-Entropy Loss (hàm mất mát khi train)

```
L = − log( p_model(lớp_đúng) )
```

Với nhãn đúng là một trong 3 lớp, hàm mất mát chỉ phạt dựa trên xác suất mà model gán cho
đúng lớp đó: xác suất càng gần 1 thì `−log(p)` càng gần 0 (phạt nhẹ); xác suất càng gần 0 thì
`−log(p)` tiến tới vô cực (phạt rất nặng) — cơ chế này đẩy mạnh gradient để sửa những dự đoán
sai một cách tự tin (rất tự tin nhưng sai là trường hợp tệ nhất, bị phạt nặng nhất).

### 5.5 Adam optimizer (thuật toán cập nhật trọng số)

Thay vì cập nhật trọng số bằng đúng 1 tốc độ học cố định cho mọi tham số như Gradient Descent
cơ bản, Adam duy trì 2 ước lượng động cho mỗi tham số:

```
m_t = β₁·m_{t-1} + (1−β₁)·g_t        (trung bình động của gradient — "đà" - giống momentum)
v_t = β₂·v_{t-1} + (1−β₂)·g_t²       (trung bình động của bình phương gradient — quy mô)
θ_t = θ_{t-1} − lr · m̂_t / (√v̂_t + ε)
```

Ý nghĩa thực tiễn: tham số có gradient dao động mạnh, không ổn định sẽ tự động được cập nhật
"thận trọng" hơn (bước nhỏ hơn), trong khi tham số có gradient ổn định được cập nhật dứt
khoát hơn — đây là lý do Adam thường hội tụ nhanh và ổn định hơn Gradient Descent thường,
đặc biệt hữu ích khi tinh chỉnh (fine-tune) một model đã có sẵn trọng số tốt như ở đây.

---

## 6. Vì sao đánh giá bằng Recall, không phải Accuracy

```
Recall(lớp c) = TP_c / (TP_c + FN_c) = số mẫu lớp c đoán đúng / tổng số mẫu thật sự thuộc lớp c
Accuracy      = tổng số mẫu đoán đúng / tổng số mẫu
```

Nếu tập dữ liệu có 90% Negative và 10% fire/smoke, một model **luôn đoán Negative** vẫn đạt
Accuracy 90% nhưng Recall(fire) = Recall(smoke) = 0% — vô dụng hoàn toàn cho bài toán cảnh
báo cháy. `scripts/train_tiny_cnn.py` lưu model theo `recall(fire)+recall(smoke)` tốt nhất,
không phải loss thấp nhất hay accuracy cao nhất, đúng với mục tiêu Tier 0: **thà báo nhầm còn
hơn bỏ sót** (`docs/00_START_HERE.md` Bước 4).

---

## 7. Bước kế tiếp liên quan — lượng tử hoá INT8 (Bước 5, sơ lược)

Sau khi train xong (file này), model được xuất sang ONNX rồi lượng tử hoá ở Bước 5
(`scripts/quantize_int8.py`, còn là khung chờ). Ý tưởng toán học cốt lõi của lượng tử hoá
tuyến tính (linear quantization):

```
gia_tri_int8 = round(gia_tri_thuc / scale) + zero_point
```

Trong đó `scale` và `zero_point` được tính từ khoảng giá trị thực tế (min/max) quan sát được
trên một tập dữ liệu hiệu chuẩn (calibration set). Phép tính nhân ma trận trên số nguyên 8-bit
nhanh hơn đáng kể so với số thực dấu phẩy động 32-bit trên CPU không có phần cứng tăng tốc
riêng — đánh đổi là mất một phần độ chính xác do làm tròn, cần đo lại recall sau lượng tử hoá
để xác nhận mức giảm chấp nhận được.

---

## 8. Tài liệu tham khảo

- Howard, A. et al. (2019). *Searching for MobileNetV3.* ICCV 2019.
- Sandler, M. et al. (2018). *MobileNetV2: Inverted Residuals and Linear Bottlenecks.* CVPR 2018.
- Hu, J. et al. (2018). *Squeeze-and-Excitation Networks.* CVPR 2018.
- Kingma, D. & Ba, J. (2015). *Adam: A Method for Stochastic Optimization.* ICLR 2015.
