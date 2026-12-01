# Chọn model & lý do (bạn tự điền)

> **Nguyên tắc:** viết lý do **TRƯỚC** khi train, không phải train xong rồi mới chế lý do.
> Hội đồng phân biệt được hai kiểu này rất nhanh: lý do viết sau thường chỉ mô tả kết quả
> ("vì nó cho mAP cao nhất"), còn lý do viết trước có ràng buộc kỹ thuật rõ ràng.

Một lựa chọn model tốt luôn trả lời được 4 câu: **ràng buộc gì → ứng viên nào → chọn ai → kiểm chứng ra sao.**

---

## PHẦN A — Tier 0: CNN nhẹ (làm ở Bước 4)

### A1. Ràng buộc của bài toán này

Trả lời bằng số, không nói chung chung:

| Ràng buộc | Giá trị | Vì sao quan trọng |
|---|---|---|
| Phải xử lý bao nhiêu khung hình/giây? | 10 fps (`configs/camera.yaml: target_fps`) | Chạy liên tục 24/7 |
| Ngân sách thời gian cho 1 khung hình | ~100ms cho **cả 4 nhánh Tier 0 cộng lại** (10 fps). Đo thực tế: MobileNetV3-Small 0.40ms, CNN tự thiết kế 0.15ms — cả 2 đều dư sức, không phải điểm quyết định | Nếu Tier 0 chậm thì cả hệ thống nghẽn |
| Chạy trên CPU hay GPU? | CPU (máy đặt trong nhà, không đảm bảo có GPU) | Máy đặt trong nhà, có thể không có GPU |
| Kích thước ảnh đầu vào | 96×96 (`configs/cascade.yaml: tiny_cnn.input_size`) | Ảnh nhỏ → nhanh nhưng mất chi tiết |
| Chỉ số cần tối ưu | **Recall**, không phải accuracy | Tier 0 thà báo nhầm hơn bỏ sót |

### A2. Các ứng viên đã cân nhắc

| Ứng viên | Ưu | Nhược | Phù hợp? |
|---|---|---|---|
| MobileNetV3-Small | Rất nhẹ, tối ưu cho CPU/thiết bị nhúng | Độ chính xác thấp hơn model lớn | ✅ **Đã thử**: recall(fire+smoke)=0.979, hội tụ ở epoch 6/30. Xem `docs/10_tiny_cnn_comparison_report.md` |
| ShuffleNetV2 | Nhẹ, nhanh | Ít phổ biến hơn, ít tài liệu tiếng Việt | ✍️ (chưa thử) |
| EfficientNet-B0 | Chính xác cao | Nặng hơn đáng kể | ✍️ (chưa thử) |
| CNN tự thiết kế (3–4 lớp) | Tự chủ hoàn toàn, dễ giải thích trong báo cáo, nhẹ hơn 19 lần (79.683 tham số), **quantize INT8 được** (MobileNetV3 thì không) | Kém hơn MobileNetV3 ở mọi lớp (rõ nhất ở smoke: 0.909 so với 0.970); **chưa hội tụ xong ở epoch 30** — chưa rõ có bắt kịp nếu train thêm không | ✅ **Đã thử**: recall(fire+smoke)=0.946, chưa hội tụ ở epoch 30/30. Xem `docs/10_tiny_cnn_comparison_report.md` |
| Không dùng CNN, chỉ dùng luật cổ điển | Rẻ nhất | Recall có thể không đạt | ✍️ (đã có 3 nhánh cổ điển ở Bước 3, xem `docs/08_technical_report.md` mục 4) |

### A3. Quyết định

- **Model chọn:** **MobileNetV3-Small** (pretrained ImageNet, tinh chỉnh toàn bộ), chạy ở
  dạng **FP32** — không quantize INT8.

- **Lý do chính (bám vào ràng buộc ở A1):** Ràng buộc tốc độ (~100ms/khung hình cho cả 4
  nhánh Tier 0 ở 10fps) đã được **cả hai ứng viên đáp ứng dư sức** — 0,40ms so với 0,15ms,
  đều dưới 0,5% ngân sách — nên tốc độ **không phải yếu tố quyết định**. Vì chỉ số cần tối
  ưu của Tier 0 là **Recall** (bỏ sót nguy hiểm hơn báo nhầm), tiêu chí quyết định rơi về
  model nào bắt được nhiều lửa/khói hơn: MobileNetV3-Small đạt recall(fire+smoke) = 0,979
  so với 0,946, và hơn rõ nhất ở đúng lớp khó nhất là smoke (0,970 so với 0,909).

- **Điều đánh đổi khi chọn nó:**
  1. Nặng hơn ~19 lần (1.520.931 so với 79.683 tham số) — chấp nhận được vì vẫn dưới ngân
     sách thời gian rất xa.
  2. **Không quantize hậu-huấn-luyện được** — đã thử cả 3 cách (dynamic, dynamic+per-channel,
     static có hiệu chuẩn 300 ảnh thật), cả 3 đều làm model gần như luôn đoán "negative"
     (recall tụt còn ~0,005). Nguyên nhân đã truy được bằng thực nghiệm độ nhạy từng lớp:
     2 lớp Conv đầu có biên độ trọng số bất thường sau khi gộp BatchNorm + activation ngoại
     lai lớn (chi tiết: `docs/11_bao_cao_ky_thuat_buoc4_5.md` mục 3.4). Nghĩa là **mất hẳn
     phương án nén model** nếu sau này cần chạy trên máy yếu hơn nhiều.
  3. Đánh đổi này **hiện không gây thiệt hại thực tế**, vì đo thật cho thấy INT8 còn làm
     **chậm hơn** FP32 ở cả hai model (model quá nhỏ, chi phí quy đổi kiểu dữ liệu lúc chạy
     lớn hơn phần tính toán tiết kiệm được) — tức khả năng quantize của CNN tự thiết kế cũng
     là lợi thế không dùng tới được trên phần cứng hiện tại.

- **Nếu nó không đạt recall mục tiêu, phương án dự phòng:** dùng lại **CNN tự thiết kế đã
  train sẵn** (`models/edge_gate/tiny_cnn_custom.pt`) — không phải làm lại từ đầu. Vì model
  này **chưa hội tụ xong ở epoch 30** (train_loss và val_loss vẫn cùng giảm, chưa có dấu
  hiệu overfit), việc đầu tiên nên làm khi cần tới phương án này là **train thêm 60-100
  epoch** rồi đo lại, trước khi kết luận nó không đủ tốt. Ngoài ra Tier 0 còn 3 nhánh cổ
  điển chạy song song (chuyển động, màu, nhấp nháy) với cách gộp "k trong n" — hạ
  `min_branches_triggered` là cách nâng recall toàn tầng mà không phụ thuộc riêng nhánh CNN.

### A4. Cách kiểm chứng lựa chọn

- [x] Đo thời gian suy luận thực tế trên máy mình (ms/khung hình), so với ngân sách ở A1
      — MobileNetV3-Small: 0.40ms (FP32); CNN tự thiết kế: 0.15ms (FP32). Quantize INT8
      **không dùng được** cho MobileNetV3-Small (vỡ độ chính xác) và **không nhanh hơn**
      cho cả 2 model trên máy này — chi tiết: `docs/10_tiny_cnn_comparison_report.md` mục 5
- [x] Đo recall trên tập validation — MobileNetV3-Small đạt fire=0.987/smoke=0.970 (gần
      ngưỡng 0.99, smoke còn cách một khoảng); CNN tự thiết kế đạt fire=0.982/smoke=0.909.
      (Số của **model đã lưu**, đọc từ confusion matrix — không phải số in ra ở epoch cuối)
- [x] So sánh với ít nhất 1 ứng viên khác để chứng minh lựa chọn có căn cứ — đã so với
      CNN tự thiết kế train từ đầu, chi tiết đầy đủ ở `docs/10_tiny_cnn_comparison_report.md`

---

## PHẦN B — Tier 1: Model phát hiện đối tượng (làm ở Bước 6)

### B1. Vì sao là bài toán phát hiện (detection) chứ không phải phân loại (classification)?

✍️ *(Gợi ý suy nghĩ: Tier 2 cần biết diện tích vùng cháy để tính tốc độ lan rộng. Phân loại
chỉ trả lời "có/không", không cho biết vùng cháy ở đâu và to bao nhiêu.)*

### B2. Các ứng viên

| Ứng viên | Ưu | Nhược | Phù hợp? |
|---|---|---|---|
| YOLOv8-n | Nhanh nhất, nhẹ nhất | Kém chính xác nhất trong họ YOLOv8 | ✍️ |
| YOLOv8-s | Cân bằng tốc độ/chính xác | Nặng gấp ~3 lần bản n | ✍️ |
| YOLOv8-m trở lên | Chính xác cao | Quá nặng cho máy đặt trong nhà | ✍️ |
| Faster R-CNN | Chính xác cao | Chậm, khó chạy thời gian thực | ✍️ |
| SSD-MobileNet | Nhẹ | Kém với vật thể nhỏ (đám cháy mới bùng thường nhỏ) | ✍️ |

### B3. Quyết định

- **Model chọn:** ✍️
- **Lý do chính:** ✍️
- **Vì sao bản `n` mà không phải `s` (hoặc ngược lại):** ✍️
  *(Lưu ý: Tier 1 chỉ chạy khi được đánh thức, không chạy liên tục — ràng buộc tốc độ nhẹ hơn Tier 0.
  Điều này ảnh hưởng thế nào đến lựa chọn của bạn?)*
- **Dùng pretrained weights (COCO) hay train từ đầu:** ✍️ và vì sao

### B4. Siêu tham số dự kiến & lý do

| Tham số | Giá trị chọn ✍️ | Lý do ✍️ |
|---|---|---|
| Kích thước ảnh (imgsz) | | Ảnh lớn bắt được đám cháy nhỏ tốt hơn nhưng chậm hơn |
| Số epoch | | |
| Batch size | | Phụ thuộc VRAM của máy |
| Ngưỡng confidence khi suy luận | | Đặt thấp để ưu tiên recall vì đã có Tier 2 lọc? |

### B5. Kế hoạch thực nghiệm (ít nhất 2 lần train để có cái so sánh)

| Lần | Thay đổi gì so với lần trước | Giả thuyết muốn kiểm chứng |
|---|---|---|
| 1 | Baseline: yolov8n, tham số mặc định | Làm mốc |
| 2 | ✍️ | ✍️ |
| 3 | ✍️ | ✍️ |

---

## PHẦN C — Tier 2: Vì sao chọn logic mờ (làm ở Bước 8)

### C1. Các phương án xác nhận cảnh báo

| Phương án | Ưu | Nhược | Phù hợp? |
|---|---|---|---|
| Ngưỡng cứng (if-else) | Đơn giản nhất | Ranh giới cứng nhắc; 4.9 Hz và 5.1 Hz cho kết quả trái ngược | ✍️ |
| Logic mờ (Mamdani) | Giải thích được, nhúng được tri thức chuyên gia, không cần nhiều dữ liệu gán nhãn | Phải tự thiết kế hàm thành viên và luật | ✍️ |
| Gradient Boosted Tree | Tự học từ dữ liệu, thường chính xác cao | Cần nhiều dữ liệu gán nhãn 3 mức; khó giải thích hơn | ✍️ |
| LSTM / 3D-CNN trên chuỗi video | Học trực tiếp từ video, mạnh nhất | Cần rất nhiều dữ liệu video gán nhãn, nặng, hộp đen | ✍️ |

### C2. Quyết định & lý do

- **Chọn:** ✍️
- **Lý do:** ✍️
  *(Gợi ý ba trục lập luận: (1) lượng dữ liệu 3 mức bạn có được là bao nhiêu? (2) hệ thống an toàn
  có cần giải thích được quyết định không? (3) tri thức chuyên gia về động học lửa có sẵn không?)*

### C3. Kiểm chứng bằng thực nghiệm đối chứng (GĐ3-W6)

Đây là điểm cộng lớn: không chỉ nói "tôi chọn fuzzy", mà **chứng minh bằng số** qua so sánh với GBT.

| Phương pháp | Recall | FPR | Giải thích được? | Cần bao nhiêu dữ liệu train |
|---|---|---|---|---|
| Ngưỡng cứng | ✍️ | ✍️ | Có | 0 |
| Fuzzy (của bạn) | ✍️ | ✍️ | Có | 0 (dùng tri thức chuyên gia) |
| GBT | ✍️ | ✍️ | Hạn chế | ✍️ |

**Kết luận rút ra:** ✍️

*(Lưu ý trung thực: nếu GBT cho số liệu tốt hơn fuzzy, đừng giấu. Hãy lập luận theo hướng đánh đổi —
ví dụ GBT tốt hơn X% nhưng cần N mẫu gán nhãn và không giải thích được quyết định. Hội đồng đánh giá
cao sự trung thực và khả năng phân tích đánh đổi hơn là con số đẹp.)*
