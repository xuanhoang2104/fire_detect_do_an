# Báo cáo kỹ thuật chi tiết — Bước 4 (CNN Tier 0) và Bước 5 (Quantize INT8, Ring buffer, Tuning)

> Nối tiếp `docs/08_technical_report.md` (Bước 0–3). Tài liệu này mô tả **kỹ thuật, cách cài
> đặt trong code và kết quả thực nghiệm** của Bước 4 và phần Bước 5 đã làm, tính đến
> **15/09/2026**.
>
> **Quy ước nguồn số liệu** (để không lẫn số thật với số dự kiến):
>
> | Ký hiệu | Nghĩa |
> |---|---|
> | ✅ | Số đo thật, lấy nguyên văn từ log/ảnh trong dự án (`wandb/*/output.log`, `logs/*/confusion_matrix.png`, kích thước file) |
> | 🔎 | Số tính lại từ dữ liệu thật ở trên (ví dụ precision tính từ confusion matrix), có ghi cách tính |
> | ⏳ | **Chưa có số liệu** — phải chạy lệnh tương ứng rồi điền vào, không được tự điền |
> | ☁️ | Đo trên máy cloud dùng để rà soát, **không phải máy dev** — chỉ để tham khảo xu hướng, không đưa vào bảng kết quả chính |

## Mục lục

- **Mục 0** — Vị trí của Bước 4–5 trong hệ thống
- **Mục T — Cơ sở kỹ thuật và toán học** (T1–T13): các nhánh cổ điển, tích chập, MobileNetV3,
  BatchNorm, Softmax, Cross-Entropy, Adam, chỉ số đánh giá, **lượng tử hoá INT8**, đo độ trễ,
  ring buffer, bài toán tuning
- **Mục 1** — Bước 4: dữ liệu, kiến trúc, huấn luyện, kết quả, phân tích
- **Mục 2** — Xuất ONNX
- **Mục 3** — Bước 5a: Quantize INT8 (code, kết quả, rủi ro)
- **Mục 4** — Bước 5b: Ring buffer
- **Mục 5** — Bước 5c: Tuning ngưỡng
- **Mục 6** — Đính chính và rủi ro · **Mục 7** — Việc cần làm · **Phụ lục A, B**

---

## 0. Vị trí của Bước 4–5 trong hệ thống

Tier 0 (Risk Gate) chạy trên **mọi khung hình**, 24/7, quyết định có "đánh thức" YOLO
(Tier 1) hay không. Mục tiêu: **recall ≈ 0.99**, chấp nhận báo nhầm. Tier 0 gồm 4 nhánh:

| Nhánh | File | Bước | Trạng thái |
|---|---|---|---|
| Chuyển động (frame differencing) | `edge_gate/frame_diff.py` | 3 | ✅ Đã chạy |
| Màu lửa YCbCr / màu khói HSV | `edge_gate/color_mask.py` | 3 | ✅ Đã chạy |
| Nhấp nháy thô | `edge_gate/coarse_flicker.py` | 3 | ✅ Đã chạy |
| **CNN nhẹ Fire/Smoke/Negative** | `edge_gate/tiny_cnn.py` | **4** | ✅ Đã train 2 kiến trúc |
| **Nén INT8** | `scripts/quantize_int8.py` | **5** | ✅ Đã đo cả 2 model (dynamic, dynamic per-channel, static); quyết định giữ FP32 |
| **Ring buffer** | `camera/ring_buffer.py` | **5** | ✅ Đã viết + 8/8 test đạt |
| **Tuning ngưỡng gate** | `scripts/tune_gate.py` | **5** | ⬜ Còn là stub (`NotImplementedError`) |

Bốn nhánh được gộp theo cách **"k trong n"** trong `EdgeGate.process()`: đếm số nhánh vượt
ngưỡng, so với `min_branches_triggered` (hiện = 1, tức OR). Nhánh CNN trả về
`cnn_score = P(fire) + P(smoke)` và so với `decision_threshold = 0.35` (đặt thấp để ưu tiên recall).

---

## T. Cơ sở kỹ thuật và toán học (dùng cho chương "Cơ sở lý thuyết" của báo cáo)

Phần này giải thích **toán học đằng sau từng thứ đang chạy trong code** Bước 3–5. Các ví dụ số
lấy trực tiếp từ model và config của dự án (có ghi nguồn), không phải số minh hoạ.

### T1. Nhắc lại toán học của 3 nhánh cổ điển (liên quan trực tiếp tới tuning ở Bước 5)

**Nhánh chuyển động** (`frame_diff.py`). Với ảnh xám `I_t` và `I_{t−1}` kích thước `H×W`:

```
D_t(x,y) = | I_t(x,y) − I_{t−1}(x,y) |
M_t(x,y) = 1  nếu D_t(x,y) > τ   (τ = threshold = 25)
motion_ratio = (1 / (H·W)) · Σ M_t(x,y)
Kích hoạt nếu motion_ratio ≥ 0.01
```

Ảnh xám theo chuẩn OpenCV: `Y = 0.299·R + 0.587·G + 0.114·B`.

**Nhánh màu** (`color_mask.py`). Đổi BGR sang YCrCb (chuẩn ITU-R BT.601, 8 bit):

```
Y  = 0.299R + 0.587G + 0.114B
Cr = (R − Y)·0.713 + 128
Cb = (B − Y)·0.564 + 128

Lửa:  Y ≥ 150  ∧  Cb ≤ 100  ∧  Cr ≥ 150      → pixel "giống lửa"
Khói: 80 ≤ V ≤ 220  ∧  S ≤ 60   (HSV, OpenCV: S,V ∈ [0,255])
Kích hoạt nếu tỉ lệ pixel lửa ≥ 0.01  hoặc  tỉ lệ pixel khói ≥ 0.02
```

Ý nghĩa: lửa sáng (Y cao), thiên đỏ (Cr cao), ít xanh lam (Cb thấp). Tách độ sáng Y khỏi màu
(Cb, Cr) làm luật ổn định hơn RGB khi ánh sáng thay đổi. Khói gần như không màu nên đặc trưng
là **độ bão hoà S thấp**.

**Nhánh nhấp nháy thô** (`coarse_flicker.py`). Giữ `N = 15` giá trị độ sáng trung bình
`b_i = mean(I_i)`. Đếm số lần đạo hàm rời rạc đổi dấu:

```
d_i = b_{i+1} − b_i                       (N − 1 = 14 giá trị)
c   = số lần sign(d_i) ≠ sign(d_{i+1})    (bỏ các d_i = 0)
T   = (N − 1) / fps = 14 / 10 = 1.4 giây
f   = c / (2·T)          (mỗi chu kỳ dao động có 2 lần đổi dấu)
Kích hoạt nếu 1 ≤ f ≤ 15 Hz
```

🔎 **Giới hạn toán học quan trọng khi tuning:** với 14 giá trị `d_i` thì `c ≤ 13`, nên
`f_max = 13 / (2·1.4) ≈ 4.64 Hz`; `f_min` khác 0 nhỏ nhất `= 1/2.8 ≈ 0.36 Hz`. Điều này khớp định
lý lấy mẫu Nyquist: ở 10 fps chỉ đo được tần số tới `fps/2 = 5 Hz`. Như vậy **cận trên 15 Hz
trong config không bao giờ đạt được** ở 10 fps; dải thực tế nhánh này quét được là 1–4.64 Hz.
Nếu muốn bắt nhấp nháy của lửa ở dải 5–15 Hz thì cần xử lý ≥ 30 fps.

**Quy tắc gộp "k trong n"** (`gate.py`), với `b_j ∈ {0,1}` là trạng thái 4 nhánh:

```
triggered = [ Σ_{j=1..4} b_j ≥ k ]        (hiện k = 1 → phép OR)
```

Với k = 1: `recall_gate ≥ max_j recall_j` (một nhánh bắt được là đủ), nhưng tỉ lệ đánh thức
cũng lớn nhất. Tăng k làm giảm cả hai — đó chính là đánh đổi cần tuning.

### T2. Tích chập (Convolution) — phép toán cốt lõi của CNN

Với đầu vào `X` có `C_in` kênh, bộ lọc `W` kích thước `C_out × C_in × K × K`, bias `b`:

```
Y[c, i, j] = b[c] + Σ_{m=1..C_in} Σ_{u,v} W[c, m, u, v] · X[m, i·s + u − p, j·s + v − p]

Kích thước đầu ra:   H_out = ⌊(H_in + 2p − K) / s⌋ + 1
Số tham số:          C_out · C_in · K² + C_out
Chi phí (Mult-Adds): C_out · C_in · K² · H_out · W_out
```

Với `K = 3, p = 1, s = 1` thì `H_out = H_in` (giữ nguyên kích thước) — đúng cấu hình của
`TinyCustomCNN`.

🔎 **Kiểm chứng số tham số `TinyCustomCNN` = 79.683** (khớp số in ra khi train):

| Lớp | Công thức | Tham số |
|---|---|---|
| Conv 3→16 | 16·3·9 + 16 | 448 |
| BN 16 | 2·16 (γ, β) | 32 |
| Conv 16→32 | 32·16·9 + 32 | 4.640 |
| BN 32 | 2·32 | 64 |
| Conv 32→64 | 64·32·9 + 64 | 18.496 |
| BN 64 | 2·64 | 128 |
| Conv 64→96 | 96·64·9 + 96 | 55.392 |
| BN 96 | 2·96 | 192 |
| Linear 96→3 | 96·3 + 3 | 291 |
| **Tổng** | | **79.683** |

**Chi phí tính toán** (🔎 tính từ file ONNX, tổng trọng số × số vị trí đầu ra của mọi Conv/Gemm):

| Model | Tham số | Mult-Adds / ảnh 96×96 |
|---|---|---|
| MobileNetV3-Small | 1,52 triệu | **≈ 11,1 triệu** |
| TinyCustomCNN | 0,08 triệu | **≈ 33,2 triệu** |

Model tự thiết kế ít tham số hơn 19 lần nhưng **tốn phép nhân gấp khoảng 3 lần**, vì nó chạy
tích chập 3×3 đầy đủ ngay ở độ phân giải cao (96×96 và 48×48: riêng 2 lớp đầu đã ≈ 14,6 triệu).
Đây là bằng chứng bằng số cho nhận định "ít tham số không có nghĩa là nhanh hơn". Tốc độ thực tế
còn phụ thuộc số lượng phép toán nhỏ và chi phí truy cập bộ nhớ, nên vẫn phải đo thật.

### T3. Depthwise separable convolution — vì sao MobileNet nhẹ

Tách một tích chập chuẩn thành 2 bước:

```
Depthwise:  mỗi kênh một bộ lọc K×K riêng     → C_in · K² tham số
Pointwise:  tích chập 1×1 trộn kênh           → C_in · C_out tham số

Tỉ lệ chi phí so với tích chập chuẩn:
  (C_in·K² + C_in·C_out) / (C_in·C_out·K²)  =  1/C_out + 1/K²
```

Với `K = 3` và `C_out` lớn, chi phí chỉ còn khoảng **1/8 – 1/9**. Trong ONNX, depthwise conv là
`Conv` có thuộc tính `group = C_in`.

### T4. Các khối còn lại trong MobileNetV3-Small

**Inverted residual với linear bottleneck:** `1×1 mở rộng → depthwise 3×3/5×5 → 1×1 thu hẹp
(không có hàm kích hoạt)`, có phép cộng tắt `y = x + F(x)` khi kích thước vào/ra bằng nhau
(6 nút `Add` trong đồ thị ONNX).

**Squeeze-and-Excitation (SE)** — "chú ý theo kênh":

```
z_c = (1 / (H·W)) · Σ_{i,j} X[c,i,j]                  (GlobalAveragePool)
s   = h_sigmoid( W₂ · ReLU( W₁ · z ) )                (2 lớp 1×1)
Y[c] = s_c · X[c]                                     (nút Mul)
```

Khớp với đồ thị ONNX: 9 `HardSigmoid` và 9 `Mul` (9 khối SE); 10 `GlobalAveragePool`
(9 của SE + 1 trước bộ phân loại).

**Hàm kích hoạt:**

```
ReLU(x)      = max(0, x)
ReLU6(x)     = min(max(0, x), 6)
h_sigmoid(x) = ReLU6(x + 3) / 6
h_swish(x)   = x · ReLU6(x + 3) / 6
```

`h_swish` xấp xỉ `swish(x) = x·σ(x)` nhưng chỉ dùng phép cộng, cắt ngưỡng và nhân — rẻ hơn và
dễ lượng tử hoá hơn hàm sigmoid thật.

### T5. Batch Normalization và việc "gộp BN vào Conv" khi xuất ONNX

Khi train, BN chuẩn hoá theo mini-batch; khi suy luận (`model.eval()`) dùng thống kê trượt `μ, σ²`:

```
BN(x) = γ · (x − μ) / √(σ² + ε) + β
```

Vì BN lúc suy luận chỉ là một phép affine theo từng kênh, nó được gộp vào Conv đứng trước:

```
W' = W · γ / √(σ² + ε)
b' = (b − μ) · γ / √(σ² + ε) + β
```

🔎 Đây là lý do đồ thị ONNX **không còn nút BatchNormalization** và số phần tử trọng số giảm:
`TinyCustomCNN` 79.683 → 79.267, chênh đúng **416 = 2·(16+32+64+96)** — chính là số tham số
`γ, β` của 4 lớp BN (bias `b'` thế chỗ bias cũ nên không tăng thêm).

### T6. Pooling, Softmax và điểm số của nhánh CNN

```
MaxPool 2×2:          Y[i,j] = max( X[2i..2i+1, 2j..2j+1] )      → giảm kích thước còn 1/2
GlobalAveragePool:    z_c = trung bình toàn bộ H×W của kênh c   → vector 96 chiều (TinyCustomCNN)
```

Nhờ GlobalAveragePool, mạng nhận được ảnh đầu vào có kích thước bất kỳ.

**Softmax** biến 3 logits `z = (z_fire, z_smoke, z_neg)` thành xác suất:

```
p_k = e^{z_k} / Σ_j e^{z_j}
```

Code dùng dạng ổn định số học `p_k = e^{z_k − max(z)} / Σ_j e^{z_j − max(z)}` (kết quả không đổi
vì nhân cả tử và mẫu với `e^{−max(z)}`, nhưng tránh tràn số khi logits lớn).

**Điểm của Tier 0:**

```
cnn_score = p_fire + p_smoke = 1 − p_negative
Kích hoạt nếu cnn_score ≥ 0.35   ⇔   p_negative ≤ 0.65
```

Tức là chỉ cần model **không chắc quá 65 %** rằng đây là nền thì đã đánh thức — ngưỡng thấp để
ưu tiên recall. So sánh logits trực tiếp với 0.35 sẽ sai vì logits không nằm trong [0, 1].

### T7. Hàm mất mát Cross-Entropy và thuật toán Adam

**Cross-Entropy** cho một mẫu có nhãn đúng `y`:

```
L = − log p_y = − z_y + log Σ_j e^{z_j}

Đạo hàm theo logits:   ∂L/∂z_k = p_k − 1[k = y]
```

Gradient đơn giản "xác suất dự đoán trừ nhãn one-hot": model càng tự tin sai thì gradient càng
lớn. Loss trên log là **trung bình theo mẫu**: `train_loss = Σ (L_i · batch_size) / N`.

Ví dụ trực giác: `L = 0.015` (train_loss cuối của Model A) tương ứng xác suất trung bình dành
cho lớp đúng khoảng `e^{−0.015} ≈ 0.985` (tính theo trung bình hình học).

**Adam** (tham số mặc định PyTorch: β₁ = 0.9, β₂ = 0.999, ε = 1e−8), với gradient `g_t`:

```
m_t = β₁·m_{t−1} + (1 − β₁)·g_t              (trung bình trượt của gradient — "quán tính")
v_t = β₂·v_{t−1} + (1 − β₂)·g_t²             (trung bình trượt của bình phương gradient)
m̂_t = m_t / (1 − β₁ᵗ),   v̂_t = v_t / (1 − β₂ᵗ)   (hiệu chỉnh lệch lúc đầu)
θ_t = θ_{t−1} − η · m̂_t / (√v̂_t + ε)
```

Mỗi tham số có bước cập nhật tự điều chỉnh theo độ lớn gradient của chính nó. Learning rate `η`:
1e−4 khi fine-tune MobileNetV3 (trọng số đã tốt, chỉ cần chỉnh nhẹ), 1e−3 khi train từ đầu.

Số bước cập nhật mỗi epoch: `⌈55.643 / 32⌉ = 1.739` bước → 30 epoch ≈ 52.170 bước.

### T8. Transfer learning và chuẩn hoá ImageNet

Model A bắt đầu từ trọng số đã học trên ImageNet (1,28 triệu ảnh, 1.000 lớp). Các lớp đầu đã
biết phát hiện cạnh, màu, kết cấu — những đặc trưng dùng chung cho mọi bài toán ảnh; chỉ lớp
cuối được thay mới (`Linear(1024 → 1000)` thành `Linear(1024 → 3)`). Vì mạng đã quen dữ liệu đầu vào theo phân phối ImageNet, ảnh
phải được chuẩn hoá cùng cách:

```
x̃_c = (x_c / 255 − μ_c) / σ_c,   μ = (0.485, 0.456, 0.406),  σ = (0.229, 0.224, 0.225)
```

Sau bước này mỗi kênh có trung bình ≈ 0 và độ lệch chuẩn ≈ 1 (trên ImageNet), giúp tối ưu ổn định.
Đây chính là lý do Model A hội tụ ở epoch 6 còn Model B cần ≥ 25 epoch (mục 1.6).

Lưu ý: Model B **cũng dùng chuẩn hoá ImageNet** (chung `preprocess_frame`) dù không pretrained —
không sai, chỉ là một phép chuẩn hoá cố định.

### T9. Chỉ số đánh giá

Với confusion matrix `C` (hàng = thực tế, cột = dự đoán):

```
Recall_k    = C[k,k] / Σ_j C[k,j]        — trong các mẫu thật lớp k, bắt được bao nhiêu
Precision_k = C[k,k] / Σ_i C[i,k]        — trong các lần đoán lớp k, đúng bao nhiêu
F1_k        = 2·P·R / (P + R)
Accuracy    = Σ_k C[k,k] / Σ C
```

**Ví dụ tính với số thật của Model A:**

```
Recall_smoke    = 1080 / (2 + 1080 + 31)   = 1080 / 1113 = 0.970
Precision_smoke = 1080 / (9 + 1080 + 29)   = 1080 / 1118 = 0.966
F1_smoke        = 2·0.966·0.970 / (0.966 + 0.970) = 0.968
Accuracy        = (1490 + 1080 + 2018) / 4673 = 0.982
```

**Vì sao không tối ưu accuracy:** accuracy bị lớp đông nhất (negative, 2.050/4.673 = 43,9 %)
chi phối; một model bỏ sót nhiều khói vẫn có thể có accuracy cao. Với Tier 0, chi phí bỏ sót
(không phát hiện cháy) lớn hơn nhiều so với chi phí báo nhầm (chạy YOLO thừa một lần), nên chỉ số
cần tối ưu là recall.

**Gộp về bài toán nhị phân của Tier 0** (dương = fire ∪ smoke):

```
TP = C[f,f] + C[f,s] + C[s,f] + C[s,s]      FN = C[f,n] + C[s,n]
FP = C[n,f] + C[n,s]                        TN = C[n,n]
Recall_bin = TP / (TP + FN),   FPR = FP / (FP + TN)

Model A: Recall_bin = 2581 / 2623 = 0.984,  FPR = 32 / 2050 = 0.0156
Model B: Recall_bin = 2526 / 2623 = 0.963,  FPR = 125 / 2050 = 0.0610
```

**Dấu hiệu overfitting (tiêu chí đọc biểu đồ):** `train_loss` tiếp tục giảm trong khi `val_loss`
ngừng giảm hoặc tăng. Model A: val_loss thấp nhất 0.0640 (epoch 9) → 0.1059 (epoch 30) trong khi
train_loss 0.0432 → 0.0150. Khoảng cách `val_loss − train_loss` tăng từ 0.021 lên 0.091.

### T10. Lượng tử hoá INT8 — toán học chi tiết

**(a) Lượng tử hoá bất đối xứng (asymmetric/affine)** — cách ONNX Runtime dùng cho UINT8:

```
r_min = min(0, min(r)),   r_max = max(0, max(r))      (luôn chứa số 0)
scale      s = (r_max − r_min) / (q_max − q_min)      (UINT8: q_min = 0, q_max = 255)
zero_point z = round(q_min − r_min / s)
Lượng tử hoá:   q = clamp(round(r / s) + z, 0, 255)
Giải lượng tử:  r̂ = (q − z) · s
```

Khoảng chứa số 0 để giá trị 0 thật (padding, đầu ra ReLU) được biểu diễn **chính xác** bằng `z`.

🔎 **Ví dụ với lớp Conv đầu tiên của model MobileNetV3 trong dự án** (tensor `onnx::Conv_402`,
kích thước 16×3×3×3):

```
min(w) = −24.188,   max(w) = 22.997
s = (22.997 − (−24.188)) / 255 = 0.185042
z = round(0 − (−24.188) / 0.185042) = round(130.72) = 131
```

Tính tay cho đúng **s = 0.18504214 và z = 131 — trùng khớp với giá trị lưu trong file
`tiny_cnn_mobilenet_int8.onnx`** (`onnx::Conv_402_scale`, `onnx::Conv_402_zero_point`).

**(b) Sai số lượng tử hoá.** Sai số làm tròn nằm trong `[−s/2, s/2]`; nếu xem là phân bố đều thì:

```
E[e²] = s² / 12    →    RMSE ≈ s / √12
```

🔎 Với lớp trên: lý thuyết `0.185 / √12 ≈ 0.053`; đo thật trên trọng số: RMSE = **0.043**
(thấp hơn vì phần lớn trọng số tập trung gần 0, không phân bố đều).

**(c) Per-tensor và per-channel — vì sao quan trọng với MobileNet.**

🔎 Lớp depthwise đầu tiên (`onnx::Conv_405`, 16×1×3×3): giá trị tuyệt đối lớn nhất của từng
kênh dao động từ **0.049 đến 23.05 (chênh 472 lần)**. Nếu dùng chung 1 scale cho cả tensor
(`s ≈ 0.178`), kênh nhỏ nhất chỉ trải trên `0.049 / 0.178 ≈ 0.27` bước lượng tử → **toàn bộ trọng
số của kênh đó bị làm tròn về zero_point, tức bị xoá thông tin**. Per-channel cho mỗi kênh một
scale riêng: `s_c = (r_max,c − r_min,c) / 255`, nên kênh nhỏ vẫn có đủ 255 mức.
`quantize_dynamic` hiện dùng per-tensor (mặc định `per_channel=False`). Thực nghiệm (mục 3.3–3.4)
cho thấy chỉ bật per-channel là chưa đủ: hai lớp đầu vẫn làm model hỏng.

**(d) Phép tích chập trên số nguyên.** Thay `r = s(q − z)` vào công thức tích chập:

```
y = Σ w·x + b
  ≈ s_w·s_x · Σ (q_w − z_w)(q_x − z_x) + b
          └────── phép tính INT (ConvInteger) ──────┘
```

Phần tổng chỉ gồm phép nhân và cộng số nguyên 8 bit (tích lũy vào INT32), CPU có tập lệnh
VNNI/AVX2 thực hiện rất nhanh. Sau đó:

- **Static (QDQ)**: đầu ra được lượng tử hoá lại bằng một hệ số cố định
  `M = s_w·s_x / s_y` (tính sẵn từ calibration) → cả chuỗi lớp có thể ở dạng số nguyên, runtime
  gộp được các phép toán.
- **Dynamic**: `s_x, z_x` của activation được tính **lại cho mỗi ảnh** bằng
  `DynamicQuantizeLinear` (tìm min/max của tensor → scale → làm tròn), sau đó kết quả INT32 được
  `Cast` về float và nhân lại với `s_w·s_x` (các nút `Mul`). 🔎 Đồ thị INT8 của dự án có đúng
  cấu trúc này: 54 `DynamicQuantizeLinear`, 52 `ConvInteger`, 54 `Cast`, số `Mul` tăng từ 9 lên 117.
  Mỗi lớp Conv phát sinh thêm vài phép toán và một lần quét min/max toàn tensor → với
  mạng có nhiều lớp nhỏ như MobileNet, chi phí phụ này có thể lớn hơn phần tiết kiệm.

**(e) Calibration cho static quantization.** Chạy model FP32 trên tập hiệu chuẩn, ghi lại phân
bố activation từng lớp, chọn `[r_min, r_max]` theo một trong các phương pháp:

| Phương pháp | Cách chọn khoảng | Ghi chú |
|---|---|---|
| MinMax | min/max quan sát được | Đơn giản, nhạy với giá trị ngoại lai |
| Entropy (KL) | Khoảng làm cực tiểu `KL(P ‖ Q)` giữa phân bố gốc và phân bố sau lượng tử | Chống ngoại lai tốt |
| Percentile | Cắt ở phân vị (vd 99.99 %) | Cân bằng giữa hai cách trên |

**(f) Tỉ lệ nén kích thước.** Lý thuyết: `32 / 8 = 4` lần (giảm 75 %). Thực tế MobileNetV3:
`6.093.343 / 1.693.030 = 3,60` lần (giảm 72,2 %), vì bias và scale vẫn là float32, có thêm
tensor zero-point và các nút mới trong đồ thị.

### T11. Đo độ trễ — thống kê cần biết

```
latency_mean = (1/n) · Σ t_i             (script dùng n = 100, sau 10 lần làm nóng)
Throughput   = 1000 / latency_ms         (khung hình/giây)
Ngân sách mỗi khung ở 10 fps = 1000 / 10 = 100 ms (cho TOÀN BỘ Tier 0, không riêng CNN)
Tăng tốc     = latency_FP32 / latency_INT8   (> 1 mới là nhanh hơn)
```

- **Làm nóng (warm-up):** lần chạy đầu tiên tốn thêm chi phí cấp phát bộ nhớ và khởi tạo
  kernel; nếu tính vào sẽ làm trung bình bị lệch.
- **Trung vị và p95** ổn định hơn trung bình khi có vài lần đo bị gián đoạn (hệ điều hành chen
  tiến trình khác). Nên báo cáo cả trung bình ± độ lệch chuẩn hoặc trung vị/p95.
- Đo với **batch = 1** vì hệ thống xử lý từng khung một, theo thời gian thực.

### T12. Ring buffer — độ phức tạp và bộ nhớ

`collections.deque` là danh sách liên kết hai đầu: `append` và `popleft` đều **O(1)**, nên chi
phí mỗi khung không phụ thuộc kích thước bộ đệm.

```
Điều kiện giữ khung:   t_i ≥ t_mới − T_pre            (T_pre = 4 s)
Số khung giữ lại:      N = min( ⌊T_pre · fps⌋ + 1 , max_frames )
                         = min(41, 150) = 41      (fps = 10, khớp test "còn 41 khung")
Bộ nhớ:                N · H · W · 3 byte
                         = 41 · 640 · 384 · 3 ≈ 30,2 MB   (trần 150 khung ≈ 110,6 MB)
Độ dài clip xuất ra:   T_pre + T_post = 4 + 6 = 10 s   → 101 khung ở 10 fps
```

### T13. Tuning ngưỡng — phát biểu dạng bài toán tối ưu có ràng buộc

Gọi `θ = (τ_motion, τ_fire, τ_smoke, τ_cnn, k)` là bộ ngưỡng. Trên tập video tuning:


```
Recall(θ)    = (số sự kiện cháy được gate kích hoạt) / (tổng số sự kiện cháy)
WakeRate(θ)  = (số lần đánh thức Tier 1 trên video không cháy) / (tổng số giờ video không cháy)

θ* = argmin_θ  WakeRate(θ)
     sao cho   Recall(θ) ≥ 0.99   và   WakeRate(θ) ≤ 12 lần/giờ
```

Tập các bộ θ không bị bộ nào khác vượt trội ở cả hai chỉ số tạo thành **biên Pareto**; đồ thị
Recall theo WakeRate chính là biên này. Cần định nghĩa trước "một lần đánh thức" (ví dụ một
chuỗi khung kích hoạt liên tiếp tính là 1 lần) để số liệu có nghĩa.

---

## 1. Bước 4 — Huấn luyện CNN nhẹ cho Tier 0

### 1.1 Bài toán và dữ liệu đầu vào

Tier 0 chỉ cần trả lời "khung hình này có đáng nghi không", nên CNN là bài toán **phân loại
3 lớp** trên ảnh nhỏ 96×96: `fire`, `smoke`, `negative`. Thứ tự lớp cố định trong
`CLASS_NAMES = ["fire", "smoke", "negative"]` (`tiny_cnn.py`), dùng chung cho train và suy luận.

Dữ liệu lấy từ tập đã gộp ở Bước 2 (`DATA/processed/final`, nhãn YOLO). Lớp
`FireSmokeCropDataset` (`scripts/train_tiny_cnn.py`) biến nhãn bbox thành mẫu phân loại:

| Loại mẫu | Cách tạo | Hàm |
|---|---|---|
| `fire` / `smoke` | Cắt đúng vùng bbox (đổi toạ độ YOLO chuẩn hoá sang pixel) | `_crop_box()` |
| `negative` (khó) | Cắt ô vuông cạnh `min(h,w)/3` ở vị trí **cách xa mọi bbox** ít nhất (nửa kích thước box + 0.05), thử tối đa 10 lần | `_crop_away_from_boxes()` |
| `negative` (nền) | Ảnh không có nhãn → cắt ngẫu nhiên ô cạnh `min(h,w)/2` | `_crop_random()` |

Lý do lấy negative ngay trong ảnh có lửa: nền "tường trống" quá dễ, model không học được ranh
giới khó (ví dụ góc bếp cạnh ngọn lửa). Mỗi ảnh sinh `negatives_per_image = 1` mẫu negative.

Tăng cường dữ liệu: chỉ **lật ngang ngẫu nhiên** (xác suất 0.5) khi train.

**Số mẫu thực tế** (✅ từ `wandb/*/files/config.yaml`):

| Tập | Số ảnh gốc | Số mẫu crop |
|---|---|---|
| Train | 24.621 (Indoor 3.500 + D-Fire 17.221 + Home-fire 3.900) | **55.643** |
| Valid | 2.050 (Indoor 750 + Home-fire 1.300) | **4.673** (fire 1.510 · smoke 1.113 · negative 2.050) |

🔎 Suy ra từ code: train có 24.621 mẫu negative (1 mẫu/ảnh) và 31.022 mẫu fire+smoke.
Lưu ý: D-Fire không có tập `valid` nên **tập valid không chứa ảnh D-Fire nào**.

### 1.2 Tiền xử lý dùng chung — tránh lỗi lệch train/inference

Hàm `preprocess_frame()` trong `src/firesmoke/edge_gate/tiny_cnn.py` được **cả script train
lẫn `TinyCnnGate` gọi chung**, để không có hai bản logic khác nhau:

1. `cv2.resize` về 96×96 (đọc từ `configs/cascade.yaml`)
2. BGR → RGB (OpenCV đọc BGR, model pretrained ImageNet dùng RGB)
3. Chia 255 về [0, 1]
4. Chuẩn hoá theo mean/std ImageNet: `(x − [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]`
5. Đổi trục HWC → CHW, kiểu `float32`

### 1.3 Hai kiến trúc được so sánh

| | Model A — MobileNetV3-Small | Model B — `TinyCustomCNN` |
|---|---|---|
| Script | `scripts/train_tiny_cnn.py` | `scripts/train_custom_cnn.py` |
| Khởi tạo | Pretrained ImageNet (`IMAGENET1K_V1`), fine-tune toàn bộ | Ngẫu nhiên, train từ đầu |
| Thay đổi đầu ra | `classifier[-1]` → `Linear(in_features, 3)` | `Linear(96, 3)` |
| Cấu trúc | Depthwise separable conv, inverted residual, Squeeze-and-Excitation, h-swish (chi tiết `docs/09`) | 4 khối `Conv3×3–BN–ReLU` (16→32→64→96 kênh), 3 `MaxPool2d(2)` (96→48→24→12), `AdaptiveAvgPool2d(1)` |
| Số tham số (PyTorch) | **1.520.931** ✅ | **79.683** ✅ (≈ 19 lần ít hơn) |
| Learning rate | 1e-4 (fine-tune, bước nhỏ) | 1e-3 (train từ đầu) |

Hai script dùng chung dataset, hàm tiền xử lý, hàm `evaluate()` và hàm vẽ biểu đồ — chỉ khác
kiến trúc (và learning rate phù hợp với kiểu train).

### 1.4 Quy trình huấn luyện

| Thành phần | Cài đặt |
|---|---|
| Hàm mất mát | `CrossEntropyLoss` (không đặt trọng số lớp) |
| Optimizer | Adam |
| Batch size / epoch | 32 / 30 |
| Thiết bị | NVIDIA GeForce RTX 5060 Laptop GPU (✅ wandb metadata), `num_workers = 0` |
| Thời gian chạy | Model A ≈ 7.544 s (~2 giờ 6 phút) · Model B ≈ 7.139 s (~1 giờ 59 phút) ✅ |
| Theo dõi | Weights & Biases, project `firesmoke-tiny-cnn` (run `nxjge2dk`, `bonojp8v`) |

**Tiêu chí lưu model:** sau mỗi epoch tính recall từng lớp trên tập valid; lưu `state_dict`
khi **trung bình recall(fire) và recall(smoke)** đạt mức cao nhất — không chọn theo loss hay
accuracy, vì với Tier 0 bỏ sót nguy hiểm hơn báo nhầm. Cuối cùng nạp lại model tốt nhất để
vẽ confusion matrix, đảm bảo hình khớp với model đã lưu.

### 1.5 Kết quả

**Diễn biến theo epoch** (✅ trích `output.log`):

| Epoch | A: train_loss | A: val_loss | A: R(fire) | A: R(smoke) | B: train_loss | B: val_loss | B: R(fire) | B: R(smoke) |
|---|---|---|---|---|---|---|---|---|
| 1 | 0.2477 | 0.1246 | 0.983 | 0.929 | 0.4948 | 0.4085 | 0.877 | 0.760 |
| 6 | 0.0602 | 0.0685 | 0.987 | **0.970** | 0.2591 | 0.2704 | 0.956 | 0.816 |
| 10 | 0.0380 | 0.0937 | 0.987 | 0.927 | 0.2205 | 0.2806 | 0.978 | 0.826 |
| 20 | 0.0205 | 0.0886 | 0.989 | 0.947 | 0.1739 | 0.1704 | 0.975 | 0.883 |
| 25 | 0.0169 | 0.0849 | 0.987 | 0.956 | 0.1634 | 0.1606 | **0.982** | **0.909** |
| 30 | 0.0150 | 0.1059 | 0.985 | 0.942 | 0.1506 | 0.1385 | 0.977 | 0.887 |

Model tốt nhất: **A ở epoch 6** (recall fire+smoke TB = 0.9786), **B ở epoch 25** (0.9457) ✅.
Biểu đồ đầy đủ: `logs/train_tiny_cnn/loss_recall_curve.png`, `logs/train_tiny_cnn_custom/loss_recall_curve.png`.

**Confusion matrix của model tốt nhất trên tập valid** (✅ đọc từ ảnh; hàng = thực tế, cột = dự đoán):

| Model A | fire | smoke | negative | | Model B | fire | smoke | negative |
|---|---|---|---|---|---|---|---|---|
| **fire** | 1490 | 9 | 11 | | **fire** | 1483 | 9 | 18 |
| **smoke** | 2 | 1080 | 31 | | **smoke** | 22 | 1012 | 79 |
| **negative** | 3 | 29 | 2018 | | **negative** | 23 | 102 | 1925 |

**Chỉ số từng lớp** (🔎 tính từ confusion matrix: Recall = đường chéo / tổng hàng, Precision = đường chéo / tổng cột):

| Lớp | A: Recall | A: Precision | B: Recall | B: Precision |
|---|---|---|---|---|
| fire | 0.987 | 0.997 | 0.982 | 0.971 |
| smoke | 0.970 | 0.966 | 0.909 | 0.901 |
| negative | 0.984 | 0.980 | 0.939 | 0.952 |

**Góc nhìn nhị phân của Tier 0** (🔎). Tier 0 gộp `P(fire)+P(smoke)`, nên nhầm fire↔smoke
không gây hại; lỗi thật sự là **fire/smoke → negative** (bỏ sót) và **negative → fire/smoke**
(đánh thức thừa). Tính theo argmax:

| | Model A | Model B |
|---|---|---|
| Bắt được (fire+smoke dự đoán là fire hoặc smoke) | 2581 / 2623 = **0.984** | 2526 / 2623 = **0.963** |
| Bỏ sót (→ negative) | 42 / 2623 = 1.60 % | 97 / 2623 = 3.70 % |
| Đánh thức thừa (negative → fire/smoke) | 32 / 2050 = 1.56 % | 125 / 2050 = 6.10 % |

Lưu ý: các số trên dùng **argmax**. Khi chạy thật, gate dùng ngưỡng `P(fire)+P(smoke) ≥ 0.35`
nên recall nhị phân có thể khác — ⏳ cần đo lại khi tuning (mục 4).

### 1.6 Phân tích

- **Model A hội tụ rất nhanh rồi overfit nhẹ.** `val_loss` thấp nhất 0.0640 ở epoch 9 (các epoch 5–9 nằm trong
  khoảng 0.064–0.072) rồi dao động tăng (0.106 ở epoch 30) trong khi `train_loss` tiếp tục giảm
  (0.015). Đây là hệ quả của transfer learning: đặc trưng ImageNet đã tốt, chỉ cần vài epoch để
  khớp với bài toán.
- **Model B chưa hội tụ.** `train_loss` và `val_loss` bám sát nhau và cùng giảm tới epoch 30
  (val_loss thấp nhất 0.1385 ở epoch 30) → chưa có dấu hiệu overfit, train thêm có thể cải
  thiện. So sánh ở 30 epoch vì vậy **chưa hoàn toàn công bằng** với Model B.
- **Smoke là lớp khó nhất ở cả hai model** (ranh giới mờ, dễ lẫn nền), và là nơi khoảng cách
  giữa hai model lớn nhất (0.970 so với 0.909) — gợi ý đặc trưng pretrained giúp nhiều nhất ở lớp
  mơ hồ.
- **Chưa đạt mục tiêu 0.99** cho recall từng lớp ở cả hai model; model A gần nhất (fire 0.987,
  nhị phân 0.984). Việc hạ ngưỡng 0.35 và kết hợp 3 nhánh cổ điển là cách để kéo recall của cả
  Tier 0 lên — cần kiểm chứng ở bước tuning.

---

## 2. Xuất ONNX (cầu nối Bước 4 → Bước 5)

Model `.pt` được xuất sang ONNX để chạy bằng ONNX Runtime trên CPU (nhẹ hơn khi triển khai,
không cần kéo PyTorch theo, và có sẵn công cụ quantize). Thông tin ✅ đọc trực tiếp từ file:

| File | Kích thước | Opset | Input → Output | Toán tử chính |
|---|---|---|---|---|
| `tiny_cnn_mobilenet_fp32.onnx` | 6.093.343 byte | 20 | `input [batch,3,96,96]` → `logits [batch,3]` | Conv ×52, HardSwish ×19, HardSigmoid ×9, Relu ×14, GlobalAveragePool ×10, Gemm ×2 |
| `tiny_cnn_custom_fp32.onnx` | 319.843 byte | 20 | như trên | Conv ×4, Relu ×4, MaxPool ×3, GlobalAveragePool ×1, Gemm ×1 |

- Trục batch là động (`batch`) nên dùng được cả khi suy luận 1 ảnh lẫn theo lô.
- Đồ thị không còn nút BatchNormalization: khi export ở chế độ `eval`, BN được **gộp vào Conv**
  → số phần tử trọng số ONNX (1.514.875 và 79.267) ít hơn số tham số PyTorch một chút.
- ⚠️ **Lệnh export không được lưu trong repo.** Tên input/output (`input`, `logits`) và trục
  động cho thấy đã dùng lệnh khác với lệnh gợi ý trong script. Nên lưu thành
  `scripts/export_onnx.py` để tái lập được.

---

## 3. Bước 5a — Lượng tử hoá INT8

### 3.1 Cơ sở lý thuyết

**Lượng tử hoá tuyến tính (affine):** ánh xạ số thực `r` sang số nguyên 8 bit `q`:

```
q = clamp( round(r / scale) + zero_point , qmin, qmax )
r ≈ (q − zero_point) × scale
scale = (r_max − r_min) / (qmax − qmin)
```

- UINT8: `[0, 255]`; INT8: `[−128, 127]`.
- **Per-tensor**: một cặp `(scale, zero_point)` cho cả tensor. **Per-channel**: mỗi kênh đầu ra
  của Conv một cặp riêng → chính xác hơn với CNN vì biên độ trọng số giữa các kênh chênh nhau
  nhiều (đặc biệt với depthwise conv của MobileNet).
- Lợi ích lý thuyết: trọng số 32 bit → 8 bit (nhỏ ≈ 4 lần); phép nhân số nguyên nhanh hơn
  trên CPU có tập lệnh hỗ trợ (ví dụ AVX-VNNI). Đánh đổi: sai số làm tròn → có thể giảm độ
  chính xác.

**Hai cách lượng tử hoá trong ONNX Runtime:**

| | Dynamic (`quantize_dynamic`) | Static (`quantize_static`) |
|---|---|---|
| Trọng số | Lượng tử hoá trước, lưu sẵn | Lượng tử hoá trước, lưu sẵn |
| Activation | Tính `scale/zero_point` **lúc chạy**, cho từng lần suy luận (`DynamicQuantizeLinear`) | Tính **một lần** từ tập hiệu chuẩn (calibration), lưu cố định |
| Cần dữ liệu hiệu chuẩn | Không | Có (vài trăm ảnh đại diện) |
| Phù hợp | RNN, Transformer (ONNX Runtime khuyến nghị) | **CNN** (ONNX Runtime khuyến nghị) |

### 3.2 Cài đặt — `scripts/quantize_int8.py`

Luồng xử lý (phiên bản hiện tại của script, có tham số `--method dynamic|static`):

1. **Chuẩn bị dữ liệu**: tái sử dụng `FireSmokeCropDataset` trên tập valid (`train=False`,
   không lật ảnh), `batch_size = 32`.
2. **Lượng tử hoá**:
   - `--method dynamic` (mặc định): `quantize_dynamic(model_input, model_output, weight_type=QuantType.QUInt8)`
     — không cần dữ liệu hiệu chuẩn.
   - `--method static`: lớp `CropCalibrationDataReader` lấy `--calib-samples` (mặc định 300)
     **ảnh crop thật từ tập train** (xáo trộn, batch 1) rồi gọi `quantize_static(...)` với tham
     số mặc định của ONNX Runtime (định dạng QDQ, INT8, per-tensor, hiệu chuẩn MinMax).
   - Tên file ra tự sinh bằng cách đổi `fp32` → `int8_<method>` (ví dụ `tiny_cnn_custom_int8_dynamic.onnx`).
3. **Đo tốc độ** — `benchmark_latency()`: `InferenceSession` với `CPUExecutionProvider`, đầu
   vào toàn số 0 kích thước `(1, 3, 96, 96)`, **10 lần làm nóng** (không tính), rồi đo **100 lần**
   bằng `time.perf_counter()` → ms/khung hình trung bình. Đầu vào zeros chỉ để đo tốc độ.
4. **Đo độ chính xác** — `evaluate_onnx()`: chạy toàn tập valid bằng ONNX Runtime, lấy argmax
   logits, tính recall từng lớp (cùng công thức với `evaluate()` lúc train).
5. **In bảng**: kích thước MB, ms/khung hình, recall 3 lớp cho FP32 và INT8; dòng "Thay đổi"
   gồm % kích thước, % thời gian và chênh lệch recall(fire+smoke) tính bằng điểm.
6. **Cảnh báo tự động**: nếu INT8 chậm hơn FP32, hoặc recall(fire+smoke) giảm quá 2 điểm.

Lệnh chạy:

```powershell
python scripts/quantize_int8.py --model models/edge_gate/tiny_cnn_mobilenet_fp32.onnx --method dynamic
python scripts/quantize_int8.py --model models/edge_gate/tiny_cnn_mobilenet_fp32.onnx --method static --calib-samples 300
python scripts/quantize_int8.py --model models/edge_gate/tiny_cnn_custom_fp32.onnx --method dynamic
```

### 3.3 Kết quả trên máy dev

✅ Số liệu do nhóm đo trên máy dev ngày 15/09/2026, ghi trong `docs/04_experiment_log.md`
(bảng "Quantize INT8"); kích thước đối chiếu với file thật trong `models/edge_gate/`:

| Model | Phiên bản | Kích thước (MB) | ms/khung hình (CPU) | Recall (fire+smoke) TB | Ghi chú |
|---|---|---|---|---|---|
| MobileNetV3-Small | FP32 | 6,09 | 0,40 | 0,978 | Mốc so sánh |
| MobileNetV3-Small | INT8 dynamic | 1,69 | 2,87 (+610 %) | **0,005** | Gần như luôn đoán "negative" |
| MobileNetV3-Small | INT8 dynamic + per-channel | 1,69 | 3,60 (+790 %) | **0,003** | Không khắc phục được |
| MobileNetV3-Small | INT8 static (300 ảnh hiệu chuẩn) | 1,72 | 0,72 (+78 %) | **0,005** | Nhanh hơn dynamic nhưng vẫn hỏng |
| TinyCustomCNN | FP32 | 0,32 | 0,15 | 0,946 | Mốc so sánh |
| TinyCustomCNN | INT8 dynamic | 0,09 | 0,58 (+276 %) | 0,944 (−0,2 điểm) | Lượng tử hoá thành công |

(Tỉ lệ % trong ngoặc lấy nguyên văn từ `docs/04`, tính trên số chưa làm tròn.)

**Kích thước** (✅ từ file): MobileNetV3 6.093.343 → 1.693.030 byte (**−72,2 %**, nhỏ đi 3,6 lần);
TinyCustomCNN 319.843 → 90.018 byte (**−71,9 %**). Không đạt đúng 4 lần vì bias và các hệ số
`scale` vẫn là float32, và đồ thị có thêm nút.

**Thay đổi trong đồ thị** (✅ đọc từ file INT8 dynamic của MobileNetV3): 52 `Conv` → 52
`ConvInteger`; 2 `Gemm` → 2 `MatMulInteger`; thêm 54 `DynamicQuantizeLinear`, 54 `Cast`,
52 `Reshape`; số `Mul` tăng từ 9 lên 117. Các nút `HardSwish`, `HardSigmoid` và `Mul` của khối
SE **vẫn giữ nguyên dạng float** — dynamic quantization chỉ lượng tử hoá Conv/MatMul.

Cần bổ sung vào báo cáo: tên CPU, số nhân, RAM, phiên bản `onnxruntime` của máy dev.

**Kết luận của nhóm** (trích `docs/04`): giữ **FP32 cho cả hai model** ở giai đoạn này, vì
(1) INT8 làm MobileNetV3 mất hoàn toàn độ chính xác; (2) INT8 làm **cả hai** model chậm đi.
Đây là một kết luận thực nghiệm hợp lệ.

**Diễn giải về tốc độ**: cả hai model đã rất nhanh ở dạng FP32 (≤ 0,4 ms/khung, tức ≤ 0,4 %
ngân sách 100 ms ở 10 fps), nên chi phí phụ của INT8 (lượng tử hoá activation lúc chạy, `Cast`,
`Mul` thêm — mục T10d) lớn hơn phần tính toán tiết kiệm được. Xu hướng này cũng thấy khi thử
trên máy cloud (☁️ Xeon 2 nhân, trung vị 300 lần đo): MobileNetV3 FP32 0,89 ms → INT8 dynamic
3,42 ms; TinyCustomCNN 0,40 ms → 0,98 ms. Hai máy khác nhau nhưng cùng chiều.

> Lưu ý: bảng mẫu trong docstring của `quantize_int8.py` (−75 %, −60 %, −1,2 %) chỉ là **ví dụ
> minh hoạ**, không phải kết quả.

### 3.4 Phân tích nguyên nhân MobileNetV3 hỏng khi lượng tử hoá

`docs/04` và `docs/10` nêu giả thuyết: do h-swish / h-sigmoid / khối SE khó lượng tử hoá. Khi rà
soát, thấy giả thuyết này **chưa giải thích được trường hợp dynamic**, vì bản dynamic **không hề
lượng tử hoá** các toán tử đó (mục 3.3). Để tìm nguyên nhân, đã làm thêm một thí nghiệm nhỏ trên
máy cloud (☁️), dùng đúng file ONNX của dự án và **28 crop thật** (14 fire, 14 smoke) từ 24 ảnh
chọn ngẫu nhiên trong tập valid:

**Bước 1 — Tái hiện lỗi.** Trên 28 crop, FP32 đoán đúng 28/28; file INT8 dynamic của dự án đoán
cả 28 là "negative"; file INT8 static của dự án đoán 26/28 là "negative". → Lỗi tái hiện được
trên máy khác, **không phụ thuộc CPU của máy dev**.

**Bước 2 — Độ nhạy từng lớp.** Lượng tử hoá (dynamic) **từng lớp một** trong 54 lớp Conv/Gemm,
giữ các lớp khác ở FP32, đo độ lệch logits so với FP32:

| Lớp được lượng tử hoá (chỉ riêng lớp đó) | Khoảng trọng số | Lệch logit lớn nhất | Dự đoán giống FP32 |
|---|---|---|---|
| `features.0` — Conv đầu tiên 16×3×3×3 | [−24,19 ; 23,00] | **17,45** | **11 %** |
| `features.1` — depthwise 3×3 đầu tiên (16 kênh) | [−22,32 ; 23,05] | **15,63** | **36 %** |
| `features.7` — depthwise 5×5 (120 kênh) | [−30,05 ; 26,43] | 5,87 | 93 % |
| Trung vị của cả 54 lớp | | 0,25 | |

Chỉ cần lượng tử hoá **riêng một** trong hai lớp đầu là model đã hỏng.

**Bước 3 — Bỏ qua các lớp nhạy** (`nodes_to_exclude`), lượng tử hoá phần còn lại:

| Cấu hình | Dự đoán đúng / 28 | Lệch logit lớn nhất | Kích thước |
|---|---|---|---|
| FP32 | 28 (100 %) | 0 | 6,09 MB |
| Dynamic, bỏ qua 2 lớp đầu | 25 (89,3 %) | 3,83 | 1,69 MB |
| Dynamic, bỏ qua 3 lớp trên | 26 (92,9 %) | 3,44 | 1,70 MB |
| Static QDQ per-channel (MinMax / Percentile / Entropy), bỏ qua 2 lớp đầu | 2–4 (7–14 %) | 16,2–18,5 | 1,87 MB |

**Nguyên nhân có bằng chứng:**

1. **Trọng số hai lớp đầu có biên độ bất thường.** Sau khi gộp BatchNorm vào Conv
   (`W' = W·γ/√(σ²+ε)`, mục T5), trọng số lên tới ±24; ở lớp depthwise, biên độ giữa các kênh
   chênh **472 lần** (mục T10c). Với 255 mức lượng tử, kênh nhỏ bị làm tròn gần như về 0.
2. **Activation có giá trị ngoại lai lớn ở đầu mạng.** Trên 28 crop, đầu ra Conv đầu tiên có
   giá trị tuyệt đối lớn nhất **138,2** trong khi phân vị 99,9 % chỉ **21,3**; sau HardSwish:
   **120,1** so với **13,5**. Một khoảng lượng tử bị kéo giãn theo giá trị ngoại lai sẽ làm phần
   lớn giá trị thông thường chỉ còn vài mức → mất thông tin ngay từ đầu, sai số lan xuống mọi lớp sau.
3. **Hai lớp đầu là nơi hỏng chính với dynamic**: loại chúng ra thì dự đoán phục hồi phần lớn
   (89–93 % trên mẫu nhỏ). Với static, bỏ qua hai lớp này **chưa đủ** (activation vẫn bị lượng tử
   hoá ở các điểm QDQ khác), nên cần phân tích tiếp nếu muốn dùng static.

**Giới hạn của thí nghiệm này (phải nêu khi trích dẫn):** chỉ 28 mẫu, không có mẫu negative, chạy
trên máy cloud, và bản static được hiệu chuẩn bằng chính 28 mẫu đó. Muốn đưa vào kết quả chính
phải chạy lại trên **toàn bộ tập valid** ở máy dev. Ngoài ra, ngay cả khi sửa được độ chính xác thì
bản dynamic **vẫn chậm hơn FP32** (☁️ ~3,4–3,5 ms so với ~0,9–1,0 ms), nên **quyết định giữ FP32
không thay đổi**; phát hiện này chủ yếu có giá trị ở phần giải thích nguyên nhân trong báo cáo.

Lệnh tương ứng để kiểm chứng trên máy dev (thêm tham số vào `quantize_dynamic`):

```python
quantize_dynamic(
    model_input=str(fp32_path), model_output=str(int8_path),
    weight_type=QuantType.QUInt8,
    nodes_to_exclude=[
        "/features/features.0/features.0.0/Conv",
        "/features/features.1/block/block.0/block.0.0/Conv",
    ],
)
```

### 3.5 Quyết định: giữ FP32 cho cả hai model ở giai đoạn này

**Quyết định:** không triển khai INT8 cho Tier 0. Cả MobileNetV3-Small lẫn TinyCustomCNN chạy
suy luận ở dạng **FP32** (`tiny_cnn_mobilenet_fp32.onnx`, `tiny_cnn_custom_fp32.onnx`).

**Nguyên nhân — theo đúng bằng chứng đã kiểm chứng ở mục 3.3–3.4, không dựa vào giả thuyết cũ:**

1. **MobileNetV3-Small không dùng được ở dạng INT8: mất hoàn toàn độ chính xác** (recall
   fire+smoke tụt từ 0.978 xuống 0.003–0.005), lặp lại giống nhau ở cả 3 cách đã thử (dynamic,
   dynamic+per-channel, static có hiệu chuẩn 300 ảnh thật) và **tái hiện được trên máy khác**
   (☁️, 28 crop độc lập). Nguyên nhân gốc **đã xác định bằng thực nghiệm độ nhạy từng lớp**
   (mục 3.4): không phải do h-swish/SE (dynamic không hề đụng tới các toán tử đó) mà do
   **2 lớp Conv đầu tiên** có biên độ trọng số bất thường sau khi gộp BatchNorm (chênh tới 472
   lần giữa các kênh depthwise) cộng với activation có giá trị ngoại lai rất lớn ngay đầu mạng
   — ép chung 1 khoảng lượng tử hoá 8-bit xoá mất gần hết thông tin hữu ích. Bỏ qua 2 lớp này
   khôi phục được phần lớn độ chính xác trên mẫu nhỏ (89–93%), nhưng đó là hướng đi cho thí
   nghiệm sau, **chưa áp dụng vào kết quả chính**.
2. **Ngay cả khi sửa được độ chính xác, INT8 vẫn không nhanh hơn** — cả hai model đều đã rất
   nhanh ở FP32 (≤0.40ms/khung hình, dưới 0.4% ngân sách 100ms ở 10fps), nên chi phí phụ của
   việc lượng tử hoá/giải lượng tử hoá lúc chạy (`DynamicQuantizeLinear`, `Cast`, `Mul` thêm —
   mục T10d) lớn hơn phần tính toán tiết kiệm được. TinyCustomCNN quantize **thành công về độ
   chính xác** (0.944 so với 0.946, chỉ giảm 0.2 điểm) nhưng vẫn **chậm hơn FP32** (0.58ms so
   với 0.15ms, +276%) — xác nhận đây là vấn đề tốc độ độc lập với việc quantize có "vỡ" hay
   không.
3. **Kết luận:** với ràng buộc của Tier 0 (đã dư ngân sách thời gian ở FP32, ưu tiên tuyệt đối
   là Recall), quantize INT8 **không mang lại lợi ích nào đo được** trên máy hiện tại — chỉ có
   rủi ro (với MobileNetV3-Small) hoặc cái giá phải trả bằng tốc độ (với cả hai model). Giữ
   FP32 là lựa chọn có căn cứ thực nghiệm, không phải bỏ cuộc giữa chừng.

**Việc này không đóng lại vĩnh viễn** — nếu sau này cần quantize thật (ví dụ đổi sang máy yếu
hơn nhiều, hoặc dùng phần cứng có tăng tốc INT8 chuyên dụng), hướng khả thi nhất là
Quantization-Aware Training (train lại có mô phỏng lượng tử hoá ngay trong lúc train) cho
MobileNetV3-Small, hoặc dùng thẳng TinyCustomCNN (đã quantize tốt) nếu chấp nhận đánh đổi
recall(smoke) thấp hơn — nhưng cả hai đều nằm ngoài phạm vi thời gian của đồ án hiện tại.

---

## 4. Bước 5b — Ring buffer (giữ video trước thời điểm cảnh báo)

### 4.1 Mục đích

Khi cảnh báo, người dùng cần xem **diễn biến trước đó** (cháy bắt đầu từ đâu). Không thể ghi
ngược thời gian, nên hệ thống phải **luôn giữ sẵn** vài giây gần nhất trong bộ nhớ.

### 4.2 Cài đặt — `src/firesmoke/camera/ring_buffer.py`

| Thành phần | Kỹ thuật |
|---|---|
| `RingBufferConfig` | `pre_trigger_sec = 4`, `post_trigger_sec = 6`, `max_frames = 150` (khớp `configs/camera.yaml`) |
| `RingBuffer.push()` | `deque(maxlen=max_frames)` chặn tràn bộ nhớ **theo số lượng**; sau mỗi lần thêm, `popleft()` các khung có `timestamp < t_mới − pre_trigger_sec` → giới hạn **theo thời gian**. Luôn lưu `frame.copy()` để tránh lỗi OpenCV tái sử dụng cùng vùng nhớ (mọi khung trong bộ đệm trỏ về một ảnh) |
| `get_pre_trigger_frames()`, `latest_frame()`, `clear()` | Lấy đoạn trước sự kiện, lấy khung mới nhất (ảnh gửi Zalo), xoá bộ đệm |
| `TriggeredClipRecorder` | `start()` chép đoạn pre-trigger tại thời điểm cảnh báo → `add_frame()` thêm khung sau cảnh báo (có `copy()`) → `is_complete()` khi `t − t_trigger ≥ post_trigger_sec` → `get_clip()` trả clip trước + sau theo đúng thứ tự thời gian |

### 4.3 Kiểm thử — `tests/test_ring_buffer.py`

Dùng khung giả 4×4×3, mỗi khung mang một giá trị riêng để truy vết. **Kết quả: 8/8 test đạt**
(☁️ chạy `pytest tests/test_ring_buffer.py -v` trên bản sao code ở máy cloud; nên chạy lại trên
máy dev và chụp màn hình cho báo cáo).

| Test | Kiểm tra |
|---|---|
| `test_giu_dung_khoang_thoi_gian_pre_trigger` | Đẩy 10 giây ở 10 fps → còn đúng 41 khung, từ t = 5,9 s đến 9,9 s (khung đúng tại mốc cắt vẫn được giữ vì điều kiện là `<`) |
| `test_khong_bi_alias_bo_nho` | Ghi đè cùng một mảng 5 lần → bộ đệm vẫn giữ `[0,1,2,3,4]`, không phải `[4,4,4,4,4]` |
| `test_gioi_han_theo_so_luong_max_frames` | `max_frames = 5` → chỉ giữ 5 khung dù cửa sổ thời gian rất rộng |
| `test_clip_bat_dau_tu_pre_trigger_ket_thuc_dung_post_trigger` | Cảnh báo tại giây 10 → clip bắt đầu ở **giây 6**, kết thúc ở **giây 16**, 101 khung — **đúng tiêu chí tự kiểm tra của Bước 5** |
| 4 test còn lại | Bộ đệm rỗng ban đầu, khung mới nhất, `clear()`, không alias ở cả đoạn trước và sau |

### 4.4 Bộ nhớ (🔎 tính toán)

Một khung 640×384×3 = 737.280 byte. Ở 10 fps × 4 giây, bộ đệm thực tế giữ 41 khung ≈ **30,2 MB** (công thức ở mục T12);
mức trần 150 khung ≈ **110,6 MB** (chỉ chạm tới khi fps tăng đột biến). Chấp nhận được với 1 camera.

Việc còn lại: ring buffer **chưa được nối vào pipeline** (`cascade/pipeline.py` còn là stub), và
việc ghi clip ra file ở luồng riêng chưa làm.

---

## 5. Bước 5c — Tuning ngưỡng Risk Gate

**Trạng thái: chưa làm.** `scripts/tune_gate.py` chỉ có docstring và `raise NotImplementedError`;
`DATA/tuning/` và các thư mục `DATA/hard_negatives/*` còn trống (chưa quay video). Các ngưỡng
trong `configs/cascade.yaml` vẫn là giá trị khởi điểm.

Thiết kế đã chốt trong docstring:

1. Tập video có nhãn (có lửa / không lửa), **tách riêng với tập đánh giá cuối ở Bước 10**.
2. Chạy gate **một lần**, lưu giá trị thô từng nhánh mỗi khung (`EdgeGateResult` đã có đủ
   `motion_ratio`, `fire_color_ratio`, `smoke_color_ratio`, `flicker_hz`, `cnn_score`) ra CSV.
3. Quét lưới ngưỡng trên CSV (nhanh hơn chạy lại video rất nhiều).
4. Lọc các bộ đạt recall ≥ 0,99 → chọn bộ có **số lần đánh thức/giờ thấp nhất**
   (ràng buộc cấu hình: ≤ 12 lần/giờ).
5. Vẽ đồ thị recall theo số lần đánh thức/giờ.

⏳ Bảng tuning và đồ thị: chưa có.

---

## 6. Những điểm cần đính chính và rủi ro phát hiện khi rà soát

| # | Vấn đề | Bằng chứng | Đề xuất |
|---|---|---|---|
| 1 | Số liệu Model A trong `docs/03`, `docs/04`, `docs/10` **lệch với confusion matrix**: ghi recall fire 0.989 / smoke 0.966 / negative 0.983, fire→negative 8, smoke→negative 33, precision fire 0.993 | Ma trận: fire 1490/1510 = 0.987, smoke 1080/1113 = 0.970, negative 0.984; fire→negative **11**, smoke→negative **31**; precision fire 0.997. Log epoch 6 cũng ghi fire 0.987 / smoke 0.970 | Sửa 3 file theo số trong bảng mục 1.5 |
| 2 | Số liệu Model B trong `docs/03`, `docs/04`, `docs/10` ghi recall fire 0.977 / smoke 0.887 cho "model đã lưu = epoch 25" | Đây là số của **epoch 30**. Epoch 25 (model đã lưu) và ma trận cho: fire 0.982 / smoke 0.909 / negative 0.939 | Sửa lại |
| 3 | `docs/10` viết hai model dùng "cùng seed ngẫu nhiên crop negative" | Code **không đặt seed**; `random.randint` được gọi mỗi lần `__getitem__` → mẫu negative ở tập valid khác nhau giữa các lần đánh giá (log epoch 6: negative 0.980, ma trận vẽ lại: 0.984) | Đặt seed / lưu sẵn toạ độ crop negative cho tập valid; sửa câu trong `docs/10` |
| 4 | Hệ quả của #3 với Bước 5: FP32 và INT8 được đánh giá trên **hai bộ negative khác nhau** | `evaluate_onnx()` gọi 2 lần qua cùng `DataLoader` | So sánh recall negative FP32 vs INT8 chỉ tin được sau khi sửa #3 (recall fire/smoke không bị ảnh hưởng vì crop bbox là cố định) |
| 5 | `configs/cascade.yaml` trỏ `weights_path: models/edge_gate/tiny_cnn_int8.onnx` — **file này không tồn tại** | File thật: `tiny_cnn_mobilenet_int8.onnx` | Sửa đường dẫn sau khi chốt model/phiên bản |
| 6 | Train trên **crop bbox**, nhưng `EdgeGate` đưa **cả khung hình** resize về 96×96 vào CNN | `gate.py`: `self._tiny_cnn.predict_score(frame_bgr)` | Recall trên crop không đại diện cho recall trên khung hình đầy đủ (lửa nhỏ sẽ bị thu nhỏ còn vài pixel). Phải đo lại trên video/khung hình thật khi tuning; cân nhắc chia ô (tiling) |
| 7 | Giả thuyết "h-swish/SE gây hỏng khi lượng tử hoá" trong `docs/04`, `docs/10` chưa khớp với trường hợp dynamic | Bản dynamic không lượng tử hoá HardSwish/HardSigmoid/Mul (mục 3.3); thí nghiệm độ nhạy chỉ ra 2 lớp Conv đầu (mục 3.4) | Sửa phần giải thích nguyên nhân; kiểm chứng `nodes_to_exclude` trên toàn tập valid |
| 8 | Lệnh xuất ONNX không có trong repo | Mục 2 | Thêm `scripts/export_onnx.py` |
| 9 | Tập valid không có ảnh D-Fire; các ảnh nền D-Fire gần như toàn ngoài trời | Mục 1.1, `docs/07` | Nêu trong phần hạn chế; video nhiễu tự quay là cần thiết |

---

## 7. Việc cần làm để đóng Milestone M1

- [x] Chạy `quantize_int8.py` cho cả hai model (dynamic, dynamic per-channel, static) và ghi vào `docs/04`
- [x] Ghi rõ quyết định giữ FP32 + nguyên nhân (đã kiểm chứng lại, không dùng giả thuyết h-swish/SE cũ) — mục 3.5
- [x] Ghi cấu hình CPU / RAM / phiên bản `onnxruntime` của máy dev cạnh bảng quantize — đã thêm vào `docs/04`: **AMD Ryzen 7 8745HX** (8 nhân/16 luồng), RAM 16 GB, `onnxruntime` 1.26.0, Python 3.12.3. ⚠️ Phát hiện thêm: CPU này (Zen 4) **có AVX-512 VNNI**, nên **không được đổ lỗi INT8 chậm cho "CPU thiếu VNNI"** — nguyên nhân thật là model quá nhỏ
- [x] Sửa #3 (seed / cố định crop negative tập valid) — đã thêm `FireSmokeCropDataset._rng_for()`: khi `train=False` dùng bộ sinh riêng gieo bằng `(eval_seed, idx)` nên mỗi mẫu luôn cắt đúng một chỗ; `train=True` vẫn ngẫu nhiên để giữ tác dụng tăng cường dữ liệu. Thêm cờ `--eval-seed`. Đã kiểm chứng: đọc 2 lần tập valid ra **giống hệt nhau**, tập train vẫn khác nhau
- [ ] (Tuỳ chọn) Kiểm chứng `nodes_to_exclude` cho 2 lớp đầu trên toàn tập valid (mục 3.4); sửa phần giải thích nguyên nhân (#7)
- [x] Chốt model Tier 0 và điền `docs/03_model_selection.md` mục A1, A3 — đã chọn **MobileNetV3-Small (FP32)**, ghi đủ lý do / đánh đổi / phương án dự phòng
- [x] Sửa `weights_path` trong `cascade.yaml` (#5) — trỏ đúng `tiny_cnn_mobilenet_fp32.onnx`, kèm comment giải thích lý do giữ FP32
- [x] Sửa số liệu sai ở `docs/03`, `docs/04`, `docs/10` (#1, #2) — đã sửa cả 3 file theo đúng confusion matrix: Model A fire 0.987 / smoke 0.970 / negative 0.984 (precision fire 0.997; fire→negative **11**, smoke→negative **31**); Model B lấy số của **epoch 25 đã lưu** (fire 0.982 / smoke 0.909 / negative 0.939) thay vì số epoch 30 in ra màn hình
- [x] Chạy `pytest tests/test_ring_buffer.py -v` trên máy dev — **8/8 test đạt** (0.08s), xác nhận không phải chỉ chạy trên máy cloud như bản nháp ban đầu
- [ ] Quay video tuning, viết `tune_gate.py`, xuất bảng tuning + đồ thị recall theo số lần đánh thức/giờ
- [x] Cập nhật `docs/07_project_status.md` — đã bổ sung trạng thái Bước 4, 5, 6 vào bảng tiến độ và viết lại mục "Việc tiếp theo" (16/09/2026). Kết luận mới: **quay video nhiễu giờ là đường găng thật sự**, đang chặn cả Bước 5 (tune_gate) lẫn Bước 10 (đánh giá cuối)

---

## Phụ lục A — Mã tham khảo: quantize static per-channel có tiền xử lý đồ thị

Script hiện tại gọi `quantize_static` với tham số mặc định (per-tensor, không tiền xử lý). Đoạn
dưới đây là cấu hình đầy đủ hơn (tiền xử lý đồ thị, per-channel). ☁️ Thử nghiệm ở mục 3.4 cho
thấy cấu hình này **vẫn làm MobileNetV3 hỏng**, kể cả khi bỏ qua 2 lớp đầu; đoạn mã được giữ lại
để tham khảo cho các thử nghiệm sau (ví dụ với TinyCustomCNN, hoặc kết hợp loại trừ thêm lớp).

```python
import random

from onnxruntime.quantization import (CalibrationDataReader, QuantFormat, QuantType,
                                      quantize_static)
from onnxruntime.quantization.shape_inference import quant_pre_process  # cần: pip install sympy


class CropCalibrationReader(CalibrationDataReader):
    """Lấy ~300 mẫu crop từ tập TRAIN (không dùng valid để tránh rò rỉ khi đánh giá)."""

    def __init__(self, dataset, n_samples=300, seed=0):
        rng = random.Random(seed)
        idx = rng.sample(range(len(dataset)), n_samples)
        self._it = iter({"input": dataset[i][0].unsqueeze(0).numpy()} for i in idx)

    def get_next(self):
        return next(self._it, None)


quant_pre_process(fp32_path, pre_path)                   # suy luận shape + tối ưu đồ thị
quantize_static(
    pre_path, int8_static_path,
    CropCalibrationReader(train_ds),
    quant_format=QuantFormat.QDQ,                          # dạng QuantizeLinear/DequantizeLinear
    activation_type=QuantType.QUInt8,
    weight_type=QuantType.QInt8,
    per_channel=True,                                      # quan trọng với depthwise conv
)
```

Sau đó đưa `int8_static_path` qua đúng `benchmark_latency()` và `evaluate_onnx()` để có thêm
một dòng "INT8 static" trong bảng mục 3.3.

## Phụ lục B — Nguồn số liệu trong báo cáo này

| Số liệu | File nguồn |
|---|---|
| Loss/recall theo epoch, epoch tốt nhất | `wandb/run-20260912_085130-nxjge2dk/files/output.log`, `wandb/run-20260912_111234-bonojp8v/files/output.log`, `wandb-summary.json` |
| Số mẫu, số tham số, GPU | `wandb/*/files/config.yaml` |
| Confusion matrix | `logs/train_tiny_cnn/confusion_matrix.png`, `logs/train_tiny_cnn_custom/confusion_matrix.png` |
| Kích thước, cấu trúc ONNX, thời điểm tạo file | `models/edge_gate/*.onnx` |
| Ring buffer | `src/firesmoke/camera/ring_buffer.py`, `tests/test_ring_buffer.py`, `configs/camera.yaml` |
| Kết quả quantize trên máy dev | `docs/04_experiment_log.md` (bảng "Quantize INT8"), `models/edge_gate/*int8*.onnx` |
| Thí nghiệm độ nhạy từng lớp (☁️) | Các file ONNX của dự án + 24 ảnh ngẫu nhiên trong `DATA/processed/final/valid` (28 crop) |
