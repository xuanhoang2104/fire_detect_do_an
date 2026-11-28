# Nhật ký thí nghiệm

> Ghi **ngay sau mỗi lần train**, đừng để cuối khóa. Đến tuần 8 bạn sẽ không nhớ nổi
> lần train nào cho kết quả nào, và cũng không dựng lại được biểu đồ đã mất.

Quy tắc vàng: **mỗi lần chỉ đổi MỘT thứ**. Đổi 3 thứ cùng lúc thì không biết thứ nào tạo ra thay đổi.

---

## Cách đọc kết quả train YOLO (đọc trước khi ghi bảng dưới)

Sau khi train, Ultralytics tạo thư mục `runs/detect/train*/`. Cần xem 4 thứ:

**1. `results.png` — đường cong theo epoch**
- `train/box_loss`, `train/cls_loss` giảm dần → model đang học.
- `val/box_loss` giảm rồi **quay đầu tăng** trong khi train loss vẫn giảm → **overfitting**:
  model học thuộc lòng tập train. Xử lý: thêm dữ liệu, tăng augmentation, hoặc dừng sớm hơn.
- Cả hai đều không giảm → learning rate sai, hoặc dữ liệu/nhãn có vấn đề.

**2. `confusion_matrix_normalized.png` — nhầm lẫn ở đâu**
- Cột `background` × hàng `fire`: tỉ lệ đám cháy bị **bỏ sót**. **Với đồ án này đây là ô quan trọng nhất.**
- fire ↔ smoke nhầm lẫn lẫn nhau: thường do nhãn gốc không nhất quán giữa các dataset.

**3. Bảng metric cuối cùng in ra console**

| Chỉ số | Ý nghĩa thực tế |
|---|---|
| Precision | Trong 100 lần model báo có lửa, bao nhiêu lần đúng |
| **Recall** | Trong 100 đám cháy thật, model bắt được bao nhiêu — **chỉ số sống còn của đồ án** |
| mAP50 | Điểm tổng hợp, dùng để so sánh các lần train với nhau |
| mAP50-95 | Khắt khe hơn về độ khớp của bbox; thấp hơn mAP50 là bình thường |

**4. `val_batch0_pred.jpg` — nhìn bằng mắt**
Con số có thể đẹp nhưng bbox vẫn sai. Luôn xem ảnh dự đoán thật trước khi kết luận.

---

## Bảng nhật ký — Tier 0 CNN (Bước 4)

| # | Ngày | Model | Thay đổi so với lần trước | Recall | Precision | ms/khung hình | Nhận xét |
|---|---|---|---|---|---|---|---|
| 1 | 12/09/2026 | MobileNetV3-Small (pretrained ImageNet), 96×96, 30 epoch | baseline — crop bbox làm fire/smoke, crop vùng cách xa bbox + ảnh nền D-Fire làm negative | fire **0.987** / smoke **0.970** / negative **0.984** (model đã lưu = epoch 6, không phải epoch cuối) | fire 0.997 / smoke 0.966 / negative 0.980 (tính từ confusion matrix, `logs/train_tiny_cnn/confusion_matrix.png`) | 0.40 ms/khung hình (FP32, ONNX Runtime CPU — đo ở Bước 5) | `val_loss` bắt đầu dao động/tăng nhẹ từ epoch ~6 trong khi `train_loss` vẫn giảm → **overfitting nhẹ** — đúng lý do model tốt nhất rơi vào epoch 6/30, không phải epoch cuối. Lớp `smoke` yếu và nhiễu hơn hẳn `fire`/`negative` (recall dao động 0.92-0.97 suốt quá trình train) — khớp confusion matrix: 31/1113 ảnh smoke bị đoán nhầm thành negative. Xem biểu đồ đầy đủ: `logs/train_tiny_cnn/loss_recall_curve.png`. Log wandb: https://wandb.ai/hoangnguyen21042004-fpt-university/firesmoke-tiny-cnn/runs/nxjge2dk |
| 2 | 12/09/2026 | CNN tự thiết kế (`TinyCustomCNN`, 4 khối Conv-BN-ReLU, train từ đầu), 96×96, 30 epoch, lr=1e-3 | Đổi kiến trúc so với dòng 1 (cùng dữ liệu, cùng epoch) — 79.683 tham số so với 1.520.931 (nhẹ hơn ~19 lần) | fire **0.982** / smoke **0.909** / negative **0.939** (model đã lưu = epoch 25/30) | fire 0.971 / smoke 0.901 / negative 0.952 (tính từ confusion matrix `logs/train_tiny_cnn_custom/confusion_matrix.png`) | 0.15 ms/khung hình (FP32, ONNX Runtime CPU — đo ở Bước 5) | **Kém hơn MobileNetV3-Small** ở mọi lớp, rõ nhất ở smoke (0.909 so với 0.970). Nhưng khác kiểu đường cong hẳn: `train_loss`/`val_loss` bám sát nhau, cả 2 vẫn giảm ở epoch 30 → **chưa hội tụ xong** (ngược với dòng 1 đã overfit từ epoch 6) — train thêm epoch có thể cải thiện thêm, chưa kết luận vội. ⚠️ Lưu ý đọc số: 0.977/0.887 in ra ở epoch 30 là số của **epoch cuối**, không phải của model đã lưu (epoch 25) — số trong bảng này lấy từ confusion matrix của model đã lưu. Xem phân tích đầy đủ: `docs/10_tiny_cnn_comparison_report.md`. Log wandb: https://wandb.ai/hoangnguyen21042004-fpt-university/firesmoke-tiny-cnn/runs/bonojp8v |
| 3 | | | | | | | |

## Bảng nhật ký — Tier 1 YOLO (Bước 6)

| # | Ngày | Model | imgsz | epochs | Thay đổi | mAP50 | Recall | Precision | Thư mục kết quả | Nhận xét |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 16/09/2026 | yolov8n | 640 | 50 | aug=default, batch=16 | **0.812** | **0.729** | 0.816 | `runs\detect\yolov8n_640_ep50_aug-default-2` | Tập test. Recall(fire)=0.690 **thấp bất thường** — chênh 18,4 điểm so với valid (0.874). Đã xác định nguyên nhân bằng đánh giá tách theo nguồn (xem phân tích lỗi bên dưới): không phải model yếu, mà do D-Fire (68% tập test) kéo tụt trung bình. [wandb](https://wandb.ai/hoangnguyen21042004-fpt-university/firesmoke-yolo/runs/3zdqa9su) |
| 2 | 30/09/2026 | yolov8n — fine-tune từ dòng #1 | 640 | 30 | **Chỉ đổi dữ liệu**: màu + xám + 196 khung hồng ngoại thật ×10 (`DATA/processed/night_v1`), batch=16, workers=2 | **0.810** | **0.719** | 0.828 | `runs\detect\yolov8n_night_v1-2` | Tập test màu: recall(fire) 0.690→0.674 (−0,016, **đạt** S1). Ảnh xám tăng mạnh nhưng **hồng ngoại thật không tăng — model học thuộc 2 video train** (xem mục "Kết quả sau khi train ban đêm" bên dưới). [wandb](https://wandb.ai/hoangnguyen21042004-fpt-university/firesmoke-yolo/runs/dix78atx) |
| 3 | 02/10/2026 | runs/detect/yolov8n_640_ep50_aug-default-2/weights/best | 640 | 30 | aug=default, batch=16 | **0.809** | **0.728** | 0.811 | `runs\detect\yolov8n_night_v2` | Tap test. recall(fire)=0.6861, aug=default, seed=0. [wandb](https://wandb.ai/hoangnguyen21042004-fpt-university/firesmoke-yolo/runs/6n38djo5) |

### Phân tích lỗi: recall(fire) thấp trên tập test — do phân bố nguồn, không phải model yếu

**Quan sát ban đầu:** recall(fire) trên valid = 0.874 nhưng trên test chỉ 0.690 (chênh 18,4 điểm) — quá lớn để là nhiễu ngẫu nhiên, cần tìm nguyên nhân trước khi thử sửa bất cứ tham số nào (đúng nguyên tắc "chẩn đoán trước khi đổi tham số").

**Giả thuyết:** D-Fire là nguồn **duy nhất không có tập valid riêng** (chỉ có train/test) — nghĩa là suốt quá trình train, việc chọn checkpoint "tốt nhất" theo valid **không hề nhìn thấy** kiểu ảnh của D-Fire (ngoài trời, cháy rừng, nhiều ảnh ban đêm/cháy sáng — đã phát hiện ở Bước 3).

**Kiểm chứng bằng số liệu thật** — chạy `best.pt` riêng trên từng nhóm nguồn của tập test (nhóm theo tiền tố tên file `data/processed/final/test/images/`):

| Nguồn | Số ảnh (tỉ trọng) | Recall(fire) | Recall(smoke) | mAP50 |
|---|---|---|---|---|
| **D-Fire** | 4.306 (**68%**) | **0.623** | 0.774 | 0.770 |
| Home-fire | 1.300 (20%) | 0.856 | 0.782 | 0.890 |
| Indoor Fire Smoke | 750 (12%) | 0.837 | 0.719 | 0.856 |

**Kết luận:** giả thuyết đúng. Recall(fire) của D-Fire (0.623) thấp hơn hẳn 2 nguồn còn lại (~0.84-0.86); vì D-Fire chiếm 68% tập test, nó một mình kéo trung bình chung xuống 0.690. Đáng chú ý: recall(smoke) **đồng đều** giữa 3 nguồn (0.719-0.782) — vấn đề chỉ nằm ở lửa trên ảnh D-Fire, không phải model yếu toàn diện.

**Ý nghĩa:** đây là hạn chế về **thiết kế chia tập dữ liệu** (đã ghi nhận từ Bước 2 — D-Fire không chia sẵn valid, buộc phải giữ nguyên split gốc để tránh rò rỉ dữ liệu, xem `docs/02_dataset_protocol.md`), không phải model học sai hay code lỗi. Hướng khắc phục ưu tiên: tăng `imgsz` (lửa trong D-Fire thường nhỏ/xa) trước khi cân nhắc trích một phần D-Fire làm valid riêng.

### Baseline ban đêm (đo TRƯỚC khi train lại) — model hiện tại gần như mù với ảnh hồng ngoại

**Mục đích:** có con số "trước" để chứng minh hiệu quả của lần train bổ sung dữ liệu đêm. Đo bằng
`scripts/eval_on_videos.py` trên video tự quay (chưa có nhãn bbox), lấy 1 khung/giây.

**Chỉ số đo:** tỉ lệ khung hình model bắt được **ít nhất 1 box** (fire hoặc smoke). Với video mà
lửa cháy xuyên suốt, đây là ước lượng recall đủ dùng để so sánh trước/sau. ⚠️ Giả định phải nêu
trong báo cáo: coi như lửa hiện diện ở mọi khung hình của video `real_fire*`.

| Nhóm | Số khung | Tỉ lệ ảnh hồng ngoại | conf>0.05 | conf>0.10 | **conf>0.25** | conf>0.50 |
|---|---|---|---|---|---|---|
| `real_fire` (ban ngày) | 487 | 0% | 0,957 | 0,949 | **0,910** | 0,782 |
| `real_fire_night` (ban đêm) | 183 | 74% | 0,437 | 0,361 | **0,240** | 0,098 |

Tách riêng theo lớp ở ngưỡng triển khai conf=0.25 (`configs/cascade.yaml`):

| Nhóm | Recall(fire) ước lượng | Recall(smoke) ước lượng | Conf trung bình khi bắt được |
|---|---|---|---|
| Ban ngày | **0,895** | 0,388 | 0,655 |
| Ban đêm | **0,180** | 0,082 | 0,474 |

**Nhận định 1 — đây là mù thật, không phải thiếu tự tin.** Hạ ngưỡng từ 0.25 xuống 0.05 chỉ nâng
tỉ lệ bắt được ban đêm từ 0,240 lên 0,437 — tức **hơn một nửa số khung hình ban đêm không sinh ra
box nào kể cả ở ngưỡng dễ dãi nhất**. Kết luận: không thể sửa bằng cách chỉnh ngưỡng conf, **bắt
buộc phải bổ sung dữ liệu huấn luyện ban đêm**.

**Nhận định 2 — camera chuyển qua lại giữa chế độ màu và hồng ngoại ngay trong lúc quay.** Tỉ lệ
ảnh hồng ngoại của 4 video lần lượt là 0,53 / 1,00 / 0,83 / 0,62 — không video nào thuần một chế
độ (trừ video thứ 2). Nhiều khả năng ánh sáng từ chính ngọn lửa đủ mạnh để camera tự chuyển về
chế độ màu rồi lại quay lại hồng ngoại. Cần lưu ý khi gán nhãn: trong cùng 1 video có cả 2 loại ảnh.

**Nhận định 3 — có 1 video ban ngày cũng yếu bất thường.** `dot_lua_ban_ngay.mp4` chỉ đạt 0,236
trong khi 9 video ban ngày còn lại đạt 0,96–1,00. Khớp với điểm yếu đã biết từ chẩn đoán D-Fire
(lửa nhỏ/ở xa). Đáng mở video này xem lại — nếu đúng là lửa nhỏ/xa thì đây là bằng chứng thứ hai
cho hướng tăng `imgsz` lên 960.

**Nhận định 4 — lớp `smoke` yếu ở cả hai điều kiện** (0,388 ban ngày / 0,082 ban đêm), thấp hơn
hẳn lớp `fire`. Với hệ cảnh báo cháy thì khói là tín hiệu sớm hơn lửa, nên đây là hạn chế cần nêu
rõ trong báo cáo.

### Mốc so sánh cho pipeline ban đêm — model cũ trên 3 tập test (đo 30/09/2026)

Spec `docs/superpowers/specs/2026-09-29-night-ir-pipeline-design.md`, chi tiết `docs/18_bao_cao_pipeline_ban_dem.md`.
Đo bằng `scripts/eval_test_sets.py` với model cũ `yolov8n_640_ep50_aug-default-2` (kết quả lưu
`runs/eval/summary.json`). Recall là recall của Ultralytics, cùng cách tính với dòng YOLO #1 ở trên.

| Tập test | Số ảnh (box) | mAP50 | Recall(fire) | Recall(smoke) |
|---|---|---|---|---|
| Test màu gốc | 6.356 | **0,812** | **0,690** | 0,768 |
| Test xám (cùng ảnh, chỉ bỏ màu) | 6.356 | 0,568 | 0,312 | 0,695 |
| **Hồng ngoại thật** — video test `record_20260917_234450`, nhãn tự gán | 117 (69 fire + 36 smoke) | **0,121** | **0,159** | **0,083** |

Kiểm chứng script: số trên tập test màu **trùng khớp chính xác** dòng YOLO #1 (mAP50 0,812, recall(fire)
0,690) → script đánh giá tính giống `train_yolo.py`, các số trên tập xám/hồng ngoại đáng tin.

**Nhận định 5 — model dựa vào màu để nhận lửa.** Chỉ bỏ màu (cùng ảnh, cùng nhãn) là recall(fire) giảm
hơn một nửa, 0,690 → 0,312. Bằng chứng trực tiếp cho việc thêm ảnh xám vào tập train.

**Nhận định 6 — khói gần như không phụ thuộc màu, nhưng khói trong ảnh hồng ngoại thật thì khác.**
Chuyển xám chỉ làm recall(smoke) giảm nhẹ (0,768 → 0,695) vì khói vốn đã xám; nhưng trên ảnh hồng
ngoại thật recall(smoke) chỉ còn 0,083. Giả thuyết (chưa kiểm chứng): ánh sáng hồng ngoại bước sóng
dài xuyên qua khói tốt hơn nên khói hiện mờ hơn. Hệ quả: ảnh xám **không đủ** để cải thiện khói ban
đêm — ảnh hồng ngoại thật tự gán nhãn là không thay thế được.

**Nhận định 7 — ảnh xám chỉ gần giống hồng ngoại thật:** recall(fire) 0,312 trên ảnh xám so với 0,159
trên hồng ngoại thật.

**Tiêu chí sau khi train lại** (spec mục 2): S1 — recall(fire) trên test màu không giảm quá 0,02
(tức ≥ 0,670); S2 — recall(fire) trên tập hồng ngoại thật > 0,159 (con số chính); S3 — tỉ lệ khung
bắt được trên video test > 0,186 (chỉ tham khảo: 38/117 khung của video này không có lửa/khói nên
chỉ số S3 luôn bị kéo thấp).

### Kết quả sau khi train ban đêm (`yolov8n_night_v1-2`, 30/09/2026)

Đo bằng `scripts/eval_test_sets.py`, cùng 3 tập test, cùng cách tính:

| Tập test | mAP50 cũ → mới | Recall(fire) cũ → mới | Recall(smoke) cũ → mới | Tiêu chí |
|---|---|---|---|---|
| Test màu gốc (6.356) | 0,812 → 0,810 | 0,690 → **0,674** | 0,768 → 0,764 | S1 **đạt** (giảm 0,016 < 0,02) |
| Test xám (6.356) | 0,568 → **0,768** | 0,312 → **0,622** | 0,695 → 0,766 | Tăng gấp đôi |
| **Hồng ngoại thật** (117 khung, 69 box lửa) | 0,121 → 0,108 | 0,159 → **0,091** | 0,083 → 0,222 | S2 **trượt** |
| Tỉ lệ khung có box lửa, video test (conf ≥ 0,25, 0,5 s/khung) | — | 0,197 → **0,026** | 0,051 → 0,077 | S3 **trượt** |

**Chẩn đoán (đo, không đoán):**

| Câu hỏi | Phép đo | Kết quả | Kết luận |
|---|---|---|---|
| Model thấy lửa nhưng khoanh lệch nhãn? | Tỉ lệ khung có box lửa bất kể vị trí | 0,197 → 0,026 | **Không** — model mới thật sự bắt ít lửa hơn |
| Tập train thiếu lửa hồng ngoại (box toàn nằm ở khung màu)? | Đếm box lửa theo chế độ ảnh | Train: **72 box trên khung hồng ngoại** (63 khung) + 29 trên khung màu; test: 69 | **Không** — đủ tương đương tập test |
| Model học thuộc 2 video train? | Đánh giá trên chính khung hồng ngoại đã học | R(fire) **0,802**, mAP50 0,868 (model cũ: 0,327 / 0,191) | **Có** — 0,802 trên khung đã học so với 0,091 trên video mới |
| Lửa ở video test khác lửa ở train? | Diện tích box lửa (trung vị) | Train 3,45% ảnh; test **1,24%** | Lửa test **nhỏ hơn ~3 lần** — góp phần làm khó thêm |

**Nhận định 8 — nguyên nhân gốc là dữ liệu hồng ngoại quá ít và quá đồng nhất.** 196 khung từ 2 video
cùng một bối cảnh, lặp 10 lần × 30 epoch (mỗi khung được xem ~300 lần) → model nhớ đúng cảnh đó thay vì
học khái niệm "lửa trong ảnh hồng ngoại". Ảnh xám không bù được: lửa trong ảnh xám vẫn giữ hình dạng và
kết cấu, còn lửa hồng ngoại thật là một vùng trắng cháy sáng gần như không có kết cấu.

**Nhận định 9 — tập test hồng ngoại quá nhỏ để đo chính xác:** 69 box lửa, 1 video. Kết luận "học thuộc"
vẫn chắc chắn (0,802 so với 0,091 là chênh lệch quá lớn), nhưng chênh 0,159 → 0,091 chỉ tương ứng khoảng
5 box — không đủ để khẳng định model mới **kém hơn** model cũ trên hồng ngoại, chỉ khẳng định **không tốt
hơn**.

### Báo nhầm với đèn LED đỏ (video đầu tiên của nhóm `red_led_light`, 01/10/2026)

Video `DATA/hard_negatives/red_led_light/red.mp4`: 41 giây, 848×480, **ảnh màu** (0/21 khung hồng
ngoại — quay bằng thiết bị khác, không phải camera EZVIZ), phòng tối chỉ có đèn LED đỏ. Không có
lửa/khói nên mọi khung có box `fire` là **báo nhầm**. Đo bằng `scripts/eval_on_videos.py`, 0,5 s/khung (82 khung):

| Model | Khung có box `fire` (conf ≥ 0,25) | Conf trung bình khi báo |
|---|---|---|
| Cũ `yolov8n_640_ep50_aug-default-2` | **0,878** | 0,400 |
| Mới `yolov8n_night_v1-2` | **0,793** | 0,410 |

**Nhận định 10 — YOLO một mình không phân biệt được đèn LED đỏ với lửa:** gần 80–88% khung bị báo
nhầm ở cả hai model. Train ban đêm **không làm tăng** báo nhầm ở trường hợp này (rủi ro đã lo trước
không xảy ra), nhưng cũng không giảm đáng kể. Đây là bằng chứng trực tiếp cho vai trò của Tier 2: đèn
LED sáng **ổn định, không lan rộng, không dao động** — chỉ phân biệt được theo thời gian, không theo
từng khung.

⚠️ Video này là ảnh màu. Trong phòng tối, camera EZVIZ sẽ chuyển sang hồng ngoại và đèn đỏ hiện thành
**điểm trắng sáng** — một trường hợp khác, chưa đo. Cần quay thêm đèn LED đỏ **bằng chính camera EZVIZ**.

### Có nên hạ ngưỡng conf riêng cho lớp khói? — Không (đo 01/10/2026)

Bối cảnh: khi xem video, model bắt lửa tốt trên ảnh màu nhưng hay bỏ sót khói. Thử hạ ngưỡng **riêng
cho lớp `smoke`** (lửa giữ 0,25). Model `yolov8n_night_v1-2`. Recall/precision ghép box tham lam theo
conf giảm dần, IoU ≥ 0,5.

| Ngưỡng smoke | Test màu công khai: recall | precision | Hồng ngoại test: recall (36 box) |
|---|---|---|---|
| 0,05 | 0,887 | 0,468 | 0,194 |
| 0,10 | 0,861 | 0,592 | 0,167 |
| 0,15 | 0,840 | 0,677 | 0,139 |
| 0,20 | 0,819 | 0,738 | 0,139 |
| **0,25 (hiện tại)** | **0,803** | **0,779** | **0,139** |

Tỉ lệ khung (0,5 s/khung) có box khói trên video tự quay — với video lửa là bắt được, với video nhiễu là
báo nhầm:

| Nhóm | Số khung | 0,05 | 0,15 | **0,25** |
|---|---|---|---|---|
| Lửa ban ngày (10 video) | 970 | 0,684 | 0,564 | **0,435** |
| Nắng qua rèm | 117 | 0,812 | 0,615 | **0,419** |
| Nhang | 192 | 0,630 | 0,536 | **0,474** |
| Khói bếp | 131 | 0,221 | 0,115 | **0,046** |
| Hơi nước | 170 | 0 | 0 | **0** |
| Đèn LED đỏ | 82 | 0 | 0 | **0** (nhưng 79% khung bị báo là *lửa*, xem trên) |

**Nhận định 11 — giữ ngưỡng 0,25.** Hạ xuống 0,15 chỉ thêm 3,7 điểm recall khói nhưng mất 10 điểm
precision; trên video tự quay, báo nhầm với **nắng qua rèm tăng nhanh hơn** (+20 điểm) số khói thật bắt
thêm (+13 điểm). Ban đêm gần như không đổi. Khớp với cảnh báo của Ahn et al. (2023): ép tầng phát hiện
bắt khói mỏng làm tăng báo nhầm. Khói mỏng/chập chờn giao cho **Tier 2** (cộng dồn theo thời gian).

**Nhận định 12 — điều Tier 2 cần xử lý (từ cùng bảng):** ở ngưỡng hiện tại, nắng qua rèm bị nhận là
khói ở **42%** khung và nhang ở **47%**; đèn LED đỏ bị nhận là lửa ở 79%. Hơi nước gần như không bị
nhận nhầm (0%).

### Thí nghiệm `night_v2`: thay ảnh xám bằng ảnh giả lập hồng ngoại (02/10/2026)

Spec `docs/superpowers/specs/2026-10-01-irsim-design.md`. **Chỉ đổi một thứ** so với `night_v1`: ảnh xám
thường → ảnh giả lập hồng ngoại (`DATA/processed/final_irsim`: lửa cháy trắng 36% box, nhiễu 13,4 ở 640 px,
sáng ~100 — khớp số đo ảnh hồng ngoại thật). Cùng điểm khởi đầu, 30 epoch, ~3,4 giờ. Run
`runs/detect/yolov8n_night_v2`, [wandb](https://wandb.ai/hoangnguyen21042004-fpt-university/firesmoke-yolo/runs/6n38djo5).

| Tập đánh giá | Model cũ | `night_v1-2` | `night_v2` | Tiêu chí |
|---|---|---|---|---|
| Test màu — R(fire) | 0,690 | 0,674 | **0,686** | S1 ≥ 0,670: **đạt** |
| Test xám — R(fire) | 0,312 | 0,622 | 0,426 | — |
| **Hồng ngoại thật (test) — R(fire)** | **0,159** | 0,091 | 0,114 | S2 > 0,159: **trượt** |
| Hồng ngoại thật (test) — R(smoke) | 0,083 | 0,222 | **0,278** | — |
| Hồng ngoại thật (test) — mAP50 | 0,121 | 0,108 | **0,150** | — |
| Khung hồng ngoại **đã học** — R(fire) | 0,327 | 0,802 | 0,881 | — |
| Khoảng cách học thuộc (đã học − test) | — | 0,711 | **0,767** | S4 < 0,711: **trượt** |
| Đèn LED đỏ — khung bị báo nhầm là lửa | 0,878 | 0,793 | **0,427** | thấp = tốt |

Video ngoài tập dữ liệu `experiment6_cat_vung1.mp4` (thí nghiệm cháy bếp, camera mắt cá, 418×288, màu ngả
tím; phút 0–7 có lửa, 5.760 khung): tỉ lệ khung có box theo ngưỡng conf.

| Model | Lửa ≥0,05 | ≥0,10 | ≥0,15 | **≥0,25** | Khói ≥0,05 | **≥0,25** |
|---|---|---|---|---|---|---|
| Cũ | 68% | 55% | 45% | **29%** | 30% | **13%** |
| `night_v2` | 60% | 43% | 33% | **18%** | 22% | **6%** |

**Nhận định 13 — giả lập hồng ngoại không giải quyết được lửa ban đêm.** Ảnh giả lập khớp số đo nhưng
R(fire) trên video hồng ngoại test vẫn thấp hơn model cũ (0,114 so với 0,159), và khoảng cách học thuộc
còn **tăng** (0,767). Nguyên nhân gốc vẫn là: chỉ 196 khung hồng ngoại thật, 2 video, 1 căn phòng — model
nhớ đúng căn phòng đó. Không có biến đổi ảnh nào thay được dữ liệu thật đa dạng (đã yêu cầu nhóm quay, `docs/13`).
Lưu ý độ tin cậy: tập test chỉ 69 box lửa (chênh 0,045 ≈ 3 box).

**Nhận định 14 — `night_v2` có 2 cải thiện thật:** khói trong ảnh hồng ngoại (R(smoke) 0,083 → 0,278) và
**báo nhầm đèn LED đỏ giảm một nửa** (0,878 → 0,427 khung).

**Nhận định 15 — nhưng kém tổng quát hơn trên video lạ:** trên video cháy bếp, `night_v2` bắt ít lửa hơn
model cũ ở **mọi** ngưỡng (18% so với 29% ở 0,25), dù trên tập test màu công khai gần như bằng nhau. Một
phần là **giảm độ tự tin** (`night_v2` ở ngưỡng 0,15 ≈ model cũ ở 0,25), một phần là bỏ sót thật (ở ngưỡng
0,05 vẫn thua 68% so với 60%). Chỉ 1 video, các khung liền nhau tương quan → là dấu hiệu cảnh báo, chưa
phải kết luận chắc chắn.

**Quyết định (02/10/2026): giữ model cũ `yolov8n_640_ep50_aug-default-2` làm model Tier 1 chính.** Nó tốt
nhất về lửa ở cả ảnh màu lạ lẫn ảnh hồng ngoại thật. Hai model ban đêm không vượt nó ở lửa ban đêm nên
phương án "2 model chọn theo chế độ camera" cũng chưa có lợi. Lửa ban đêm tạm dựa vào Tier 0 (chuyển
động + nhấp nháy bắt 98,8–100% khung) và Tier 2; quay lại YOLO ban đêm khi có video hồng ngoại đa dạng.

## Bảng nhật ký — Quantize INT8 (Bước 5)

> **Máy đo (bắt buộc ghi — số ms/khung hình vô nghĩa nếu không biết đo trên máy gì):**
> CPU **AMD Ryzen 7 8745HX** (8 nhân / 16 luồng), RAM 16 GB, `onnxruntime` 1.26.0,
> `CPUExecutionProvider`, Python 3.12.3, Windows 11. Đo với batch = 1, 100 lần sau 10 lần
> làm nóng.
>
> ⚠️ Lưu ý khi biện luận: CPU này thuộc kiến trúc Zen 4, **có** tập lệnh AVX-512 VNNI (tăng
> tốc phép nhân số nguyên 8-bit). Nghĩa là **không thể đổ lỗi INT8 chậm cho việc "CPU thiếu
> VNNI"** — nguyên nhân thật là model quá nhỏ, chi phí quy đổi kiểu dữ liệu mỗi lớp
> (`DynamicQuantizeLinear`, `Cast`, `Mul`) lớn hơn phần tính toán tiết kiệm được.

| Model | Phiên bản | Kích thước (MB) | ms/khung hình | Recall(fire+smoke) | Ghi chú |
|---|---|---|---|---|---|
| MobileNetV3-Small | FP32 gốc | 6.09 | 0.40 | 0.978 | Baseline |
| MobileNetV3-Small | INT8 dynamic | 1.69 | 2.87 (**+610%**) | 0.005 (**vỡ hoàn toàn**) | Model gần như luôn đoán "negative" |
| MobileNetV3-Small | INT8 dynamic + per-channel | 1.69 | 3.60 (+790%) | 0.003 (vỡ hoàn toàn) | Per-channel không khắc phục được |
| MobileNetV3-Small | INT8 static (300 ảnh hiệu chuẩn) | 1.72 | 0.72 (+78%) | 0.005 (vỡ hoàn toàn) | Static nhanh hơn dynamic nhưng vẫn vỡ độ chính xác |
| CNN tự thiết kế | FP32 gốc | 0.32 | 0.15 | 0.946 | Baseline |
| CNN tự thiết kế | INT8 dynamic | 0.09 | 0.58 (**+276%**) | 0.944 (**-0.2 điểm, gần như không đổi**) | Quantize thành công |

**Kết luận:** MobileNetV3-Small **không phù hợp để quantize hậu-huấn-luyện** bằng ONNX Runtime — hỏng hoàn toàn dù thử cả dynamic, dynamic+per-channel, và static có hiệu chuẩn thật. Nghi vấn nguyên nhân: kiến trúc dùng nhiều hàm kích hoạt h-swish/h-sigmoid và khối Squeeze-and-Excitation — các toán tử này được biết là khó quantize hậu-huấn-luyện, cần Quantization-Aware Training (QAT) mới xử lý tốt, nằm ngoài phạm vi thời gian của đồ án. Ngược lại, CNN tự thiết kế (chỉ dùng Conv/BN/ReLU thuần) quantize gần như không mất gì. **Tuy nhiên cả 2 model đều CHẬM HƠN sau quantize** (không nhanh hơn như kỳ vọng) — cả hai model đều đã rất nhỏ/nhanh ở dạng FP32 (dưới 0.5ms/khung hình), nên chi phí quy đổi kiểu dữ liệu (`DynamicQuantizeLinear`) lúc suy luận lớn hơn phần tính toán tiết kiệm được. **Quyết định:** giữ FP32 cho cả 2 model ở giai đoạn này — quantize không mang lại lợi ích trên máy hiện tại, đây là kết luận thực nghiệm hợp lệ, không phải thất bại.

## Bảng nhật ký — Tuning Risk Gate (Bước 5)

> Dữ liệu: 23 video tự quay — 9 video nhiễu (`DATA/hard_negatives/`: nhang, khói bếp, hơi
> nước, + 2 file chưa phân loại `Den_cay.mp4`/`nang_rem_cua.mp4`) và 14 video lửa thật
> (`DATA/positives/`: 10 ban ngày + **4 ban đêm/hồng ngoại**, mới quay 17/09/2026).
> Công cụ: `scripts/tune_gate.py --extract --search` — chạy Tier 0 một lần duy nhất lấy
> giá trị thô từng khung hình (`logs/gate_tuning/raw_values.csv`, 10.237 dòng), sau đó quét
> lưới ngưỡng trên CSV (không chạy lại video). Còn thiếu hoàn toàn: `red_led_light` (0 video).

| # | Ngưỡng frame_diff | Ngưỡng màu | Ngưỡng CNN | Cách gộp nhánh | Recall | Số lần đánh thức/giờ | Đạt mục tiêu? |
|---|---|---|---|---|---|---|---|
| 1 | `min_changed_area_ratio=0.01` (giữ mặc định) | `fire_area=0.0088`, `smoke_area=0.02` (gần như giữ mặc định) | chưa wire vào `run_edge_gate.py`, không tính ở đây | k=1 (OR, ít nhất 1/3 nhánh) | **0.999** | **~90** | **Không** (mục tiêu ≤12/giờ) |
| 2 | (thử k=2, xem phân tích) | | | k=2 (2/3 nhánh) | 0.91 | ~812 | Không — tệ hơn cả 2 chỉ số |
| 3 | (thử k=3) | | | k=3 (3/3 nhánh) | 0.60 | ~2957 | Không — tệ hơn nhiều |

### Phân tích: vì sao không đạt ≤12 đánh thức/giờ, và vì sao KHÔNG nên sửa bằng cách siết thêm ngưỡng

**Phát hiện chính:** ở bộ ngưỡng tốt nhất tìm được (dòng 1), **100% khung hình của mọi video đều kích hoạt Tier 0** — kể cả 9 video nhiễu (nhang, khói bếp, hơi nước...) lẫn 14 video lửa thật. Tier 0 hiện tại không phân biệt được gì cả, nó "luôn bật".

**Nguyên nhân gốc — không phải do chọn sai ngưỡng diện tích:**
Đo trực tiếp `smoke_color_ratio` (tỉ lệ diện tích khung hình khớp luật màu khói HSV) trên 2 nhóm:

| Nhóm | Trung vị `smoke_color_ratio` | Ngưỡng cấu hình |
|---|---|---|
| Video nhiễu (không có khói/lửa thật) | **0.46** | 0.02 |
| Video lửa thật | 0.23 | 0.02 |

Trung vị của nhóm **không có khói** đã cao gấp **~23 lần** ngưỡng — nghĩa là luật màu khói (`v_min=80, v_max=220, saturation_max=60` trong HSV) đang khớp với ánh sáng trong nhà nói chung (ánh sáng nền, hơi nước, nắng khuếch tán qua rèm), không đặc trưng riêng cho khói. Đây là lỗi **định nghĩa nhánh màu**, không phải lỗi chọn ngưỡng diện tích — không có ngưỡng diện tích nào vừa giữ được recall vừa lọc được nhiễu khi bản thân tín hiệu đầu vào đã không phân biệt được 2 lớp.

**Đã thử và loại bỏ 2 hướng "sửa bằng ngưỡng":**
1. *Tăng `smoke_area_ratio_threshold`* (0.02 → 0.33): đánh thức/giờ **tăng** từ 90 lên 290 thay vì giảm — vì tỉ lệ khói dao động quanh mức ngưỡng mới, gây bật/tắt liên tục (chattering) thay vì "bật liên tục rồi thôi". Đổi 1 lần bật dài thành hàng chục lần bật/tắt ngắn bị tính là nhiều "lần đánh thức" hơn.
2. *Tăng số nhánh tối thiểu* (k=1 → k=2 → k=3, tức chuyển từ OR sang gần-AND): cả recall lẫn đánh thức/giờ **đều tệ đi** (dòng 2, 3) — vì 3 nhánh (chuyển động/màu/nhấp nháy) không đồng bộ theo thời gian ngay cả trên video lửa thật (ví dụ khung hình lửa cháy ổn định có màu nhưng chưa đủ chuyển động), nên yêu cầu nhiều nhánh cùng lúc làm rớt cả những khung hình lửa thật rõ ràng.

**Kết luận cho Bước 5:** bộ ngưỡng hiện tại trong `configs/cascade.yaml` (dòng 1) đã là lựa chọn tốt nhất có thể đạt được **trong phạm vi chỉnh ngưỡng diện tích/tần số** — không tìm được bộ nào tốt hơn đáng kể. Việc không đạt mục tiêu 12 đánh thức/giờ là **hạn chế đã biết, không phải do tuning chưa đủ kỹ** — cần ghi rõ trong báo cáo. Hướng sửa thật sự (nằm ngoài phạm vi Bước 5, để lại cho việc tiếp theo): siết lại chính luật màu HSV của nhánh khói (`saturation_max` thấp hơn, thu hẹp `v_min`-`v_max`) bằng dữ liệu 2 nhóm ở trên, hoặc chấp nhận Tier 0 "luôn bật" như thiết kế gốc đã nêu (`gate.py`: "chấp nhận báo nhầm nhiều, Tier 2 lọc lại phía sau") và coi ràng buộc 12 lần/giờ là ngân sách tính toán cần đánh giá lại chứ không phải chỉ số an toàn.

**Xác nhận trên toàn hệ thống (app FireWatch, 02/10/2026 — `docs/19_bao_cao_app.md`):** chạy cả pipeline
(Tier 0 có CNN → YOLO → bộ quyết định) bằng model đề xuất, Tier 0 đánh thức YOLO ở **99,4%** khung video
cháy bếp `experiment6_cat_vung1.mp4` (10.800 khung) và **79%** khung video đèn LED đỏ `red.mp4`.
Độ trễ trung bình 18 ms/khung (Tier 0: 3 ms, YOLO: 15 ms), 50 fps trên GPU laptop — nên dù Tier 0 "luôn bật",
máy hiện tại vẫn dư sức chạy thời gian thực ở 10 fps.

**Tín hiệu tốt về đêm:** dù nhánh màu bị mù ở chế độ hồng ngoại (đã biết từ trước), 4 video lửa đêm mới quay vẫn đạt **98.8-100% khung hình kích hoạt** nhờ 2 nhánh chuyển động + nhấp nháy — xác nhận thiết kế OR (k=1) là đúng hướng để giữ recall ban đêm, dù nó cũng là nguyên nhân khiến hệ thống "luôn bật" ở trên.

## Bảng nhật ký — Tier 2, T1: đo thử đặc trưng thời gian (Bước 7, 13/10/2026)

> Model `yolov8n_640_ep50_aug-default-2` (conf 0,25), 44 video trong `DATA/video_manifest.csv`, xử lý 15 khung/giây,
> rộng 640. Tách vệt kiểu bài AAIML (IoU ≥ 0,2; xác nhận khi ≥ 3 box/1 s; đóng vệt sau 1,5 s không thấy).
> Cửa sổ 4 s trượt mỗi 1 s, chỉ vệt lớp `fire`, bỏ cửa sổ có bước nhảy độ sáng cả khung > 25 (camera đổi
> hồng ngoại ↔ màu). Kết quả + script: `runs/eval/tier2_t1/` (`windows.csv`, `summary.md`, `features_by_category.png`).
> AUC = xác suất cửa sổ lửa thật có giá trị lớn hơn cửa sổ nhiễu (1 = tách hoàn toàn, 0,5 = không tách).

**YOLO đã tự loại phần lớn nhiễu (tỉ lệ khung có box, trung vị theo video):** lửa thật 1,00 · lửa vườn 0,71 ·
**nến bàn thờ 0,33** · LED đỏ (`red.mp4`) 0,87 · nhang 0,16 · nắng rèm 0,06 · LED màu (hồng ngoại) 0,01 ·
khói bếp 0,00 · hơi nước 0,01 → nhiễu Tier 2 thực sự phải xử lý: **nến bàn thờ** (56 vệt) và **LED đỏ**.

| Đặc trưng (cửa sổ 4 s) | Lửa thật | Lửa vườn | Nến bàn thờ | AUC lửa vs nến (cửa sổ / video) |
|---|---|---|---|---|
| Lan rộng (%/giây, hồi quy diện tích box) | 0,3 [−6,1; 7,2] | 0,5 | 0,05 | **0,51 / 0,58** — không tách |
| Tần số trội (Hz) | 2,0 | 1,5 | 1,75 | 0,57 / 0,54 — không tách |
| Tỉ lệ năng lượng 1–7,5 Hz | 0,61 | 0,64 | **0,72** | 0,38 / 0,18 — **ngược chiều** (nến dao động đều hơn) |
| Biên độ nhấp nháy trong box (%) | 4,5 | **1,1** | 2,9 | 0,77 / 0,76 — vừa phải; **hỏng với lửa hồng ngoại** |
| Bền vững | 0,78 | 1,00 | 0,97 | 0,39 / 0,65 — không tách |
| Biên độ độ sáng **cả khung** (%) | 1,96 | 1,72 | 0,25 | 0,97 / 0,67 |
| Diện tích box (% khung) | 2,3 (ngày) / 9,2 (đêm cũ) | 15,0 | 0,32 | 0,71 / 0,95 / 0,94 |
| Tăng trưởng dài hạn (diện tích max / ban đầu, theo vệt) | 1,0–1,19 | 1,26 | 1,09 | yếu, đúng chiều |

**Nhận định 16 — 3 đặc trưng theo thiết kế ban đầu, đo trong 4 s, KHÔNG tách được lửa thật với nến bàn thờ.**
- *Lan rộng 4 s* bị lấn át bởi độ rung của box YOLO (±6 %/giây) — đám cháy thật lớn lên trong hàng chục
  giây đến vài phút, không thấy được trong 4 s.
- *Tần số trội* vô nghĩa ở 15 fps/4 s (độ phân giải 0,25 Hz, phổ thấp tần chiếm ưu thế); nến **cũng là lửa
  thật** nên dao động đều, thậm chí "có nhịp" hơn lửa cháy hỗn loạn.
- *Biên độ độ sáng trong box* tách vừa phải ban ngày nhưng **sụp ở hồng ngoại**: lửa vườn bị cháy sáng trắng
  (điểm ảnh bão hoà 255) → độ sáng không còn dao động (1,1% < nến 2,9%).
- *Bền vững*: nến cháy liên tục nên còn bền hơn lửa thật.
- Ghi chú trong `temporal/features.py` ("nhấp nháy là đặc trưng tách tốt nhất") **không đúng** với dữ liệu
  này khi nhiễu là nến — một phát hiện đáng đưa vào báo cáo.

*Kiểm tra lẫn LED (13/10):* 7 video bàn thờ có **đèn LED đỏ** (09, 10, 11, 13, 14, 15, 18 — cột `red_led` trong
`video_manifest.csv`). YOLO **không bắt LED đỏ** trong cảnh này: video chỉ có LED (10, 14 — hồng ngoại) có box ở
1,8% / 0,4% khung, 0 vệt; ở 11 và 13 (có màu) vẽ toàn bộ 32 + 68 box lửa → **đều nằm trên ngọn nến**, không box
nào trên đèn; 15, 18 cùng góc quay với 14 nên vệt cũng là nến. ⇒ Số liệu nhóm "nến bàn thờ" ở trên **không bị
lẫn LED**. Báo nhầm LED đỏ 87% chỉ thấy ở `red.mp4` (ban ngày, quay điện thoại, cận cảnh) → cần video LED đỏ
ban ngày quay bằng EZVIZ để biết đây là vấn đề của camera thật hay chỉ của video điện thoại.

**Nhận định 17 — tín hiệu tách được nằm ở QUY MÔ, không ở nhịp:** diện tích box (AUC 0,71–0,95) và mức thay
đổi ánh sáng cả cảnh (0,97 theo cửa sổ) — đám cháy lớn làm sáng/tối cả phòng, ngọn nến thì không. Nhưng:
(1) đám cháy **mới bén** cũng nhỏ như nến → dựa vào kích thước sẽ báo muộn; (2) video lửa ban ngày quay điện
thoại cầm tay → biên độ cả khung có thể lẫn rung máy; (3) LED đỏ chỉ có 1 video (37 cửa sổ) → chưa kết luận.

**Hướng sửa thiết kế Tier 2 (trước khi viết logic mờ):**
1. *Lan rộng* đo trên **cửa sổ dài 20–60 s** so với lúc vệt bắt đầu (trung vị diện tích theo từng 2 s), không
   hồi quy 4 s; vệt phải giữ được lâu (nới điều kiện nối/đóng vệt — hiện trung vị chỉ 8–40 s).
2. *Nhấp nháy* đo bằng **hình dạng** (độ biến thiên diện tích vùng sáng/đường viền ngọn lửa) thay cho độ sáng
   trung bình — chịu được bão hoà ở hồng ngoại; bỏ đặc trưng "tần số trội".
3. Đưa **kích thước tương đối** và **thay đổi ánh sáng cả cảnh** vào làm biến đầu vào; luật mờ kiểu: nhỏ + không
   lớn lên → An toàn; nhỏ + đang lớn → Nghi ngờ; lớn hoặc lớn nhanh → Nguy hiểm.
4. Dữ liệu cần: lửa **trong nhà** quay bằng EZVIZ từ lúc mới bén (để đo "nhỏ nhưng đang lớn"), thêm video LED đỏ.

### T1b — đo lại theo 3 hướng sửa (13/10/2026)

> Cùng model và 44 video như T1. Thay đổi: vệt sống lâu hơn (nối nếu IoU ≥ 0,1 hoặc tâm gần; đóng sau 3 s);
> tính **cả vệt lớp `smoke`**; số mẫu tối thiểu theo fps thật (T1b bản đầu loại nhầm 4 video 10 fps — đã sửa và
> chạy lại). Đặc trưng mới: **kích thước** (trung vị diện tích box 4 s), **đổi hình dạng** (1 − IoU vùng điểm ảnh
> sáng ≥ 220 giữa 2 khung liền nhau, trong box nới 20%), **lan rộng dài hạn** (log₂ diện tích so với 20/40/60 s
> trước, theo vệt và theo tổng diện tích lửa cả khung). Kết quả: `runs/eval/tier2_t1b/`.

**Phát hiện phụ:** ở **hồng ngoại YOLO gọi nến là `smoke`** (quầng sáng trắng), ở chế độ màu gọi là `fire` →
Tier 2 phải xét cả vệt khói. T1 vì chỉ lấy lớp `fire` nên số liệu "nến" ở T1 chỉ là nến chế độ màu.

| Đặc trưng | Lửa ngày (ĐT) | Lửa đêm cũ (EZVIZ IR) | Lửa vườn (eval) | Nến màu | Nến IR | LED đỏ | Nhang |
|---|---|---|---|---|---|---|---|
| Kích thước (% khung) | 3,0 | 10,2 | 10,9 | 0,34 | 0,48 | 0,09 | **6,7** (vệt khói) |
| Đổi hình dạng | 0,50 | 0,19 | 0,08 | 0,10 | 0,03 | 0,30 | 0,06 |
| Lớn lên từ lúc xuất hiện (log₂, trung vị) | 0,06 | 0,16 | 0,17 | 0,05 | 0,01 | −2,6 | −0,05 |

| AUC (cửa sổ / video) | ĐT vs nến màu | **Cùng EZVIZ+IR: lửa đêm cũ vs nến IR** | Eval: vườn vs nến IR | Eval: vườn vs nến màu |
|---|---|---|---|---|
| Kích thước | 0,73 / 0,99 | **1,00 / 1,00** | 0,94 / 1,00 | 0,90 / 1,00 |
| Đổi hình dạng | 0,95 / 0,94 | **0,96 / 1,00** | 0,83 / 0,88 | 0,48 / 0,50 |
| Lớn lên từ lúc xuất hiện (max theo video) | 0,48 / 0,85 | 0,68 / 1,00 | 0,64 / 0,88 | 0,57 / 0,92 |
| Cả khung: so với 40 s trước | 0,86 / 0,78 | — | — | 0,45 / 0,67 |

**Nhận định 18 — sau khi sửa, có 2 đặc trưng tách được lửa thật với nến (kể cả trên lô eval):**
- **Kích thước** mạnh và ổn định nhất (AUC theo video ≈ 1,0 ở mọi phép so). Nhưng: (a) đám cháy nhỏ bị bỏ sót —
  `dot_lua_ban_ngay` không bao giờ vượt 1,5% khung, `09_burn_trash` không vượt 3%, `08_burn_trash` mất 13 s mới
  vượt 1,5%; (b) **video nến 07 lên 8,2%** (đèn bàn chụp đỏ sát nến — YOLO khoanh cả quầng đèn) ⇒ kích thước một
  mình vẫn báo nhầm; (c) vệt **khói của nhang to 6,7%** ⇒ ngưỡng kích thước chỉ áp cho vệt lớp `fire`.
- **Đổi hình dạng** tách tốt khi so **cùng camera EZVIZ, cùng chế độ** (0,96/1,00) — đây là phép so công bằng nhất;
  với video điện thoại (0,95) có thể lẫn rung tay. Nhưng lửa lớn bão hoà ở hồng ngoại (vườn 0,08) ≈ nến chế độ màu
  (0,10) ⇒ ngưỡng phải **theo chế độ camera** (màu / hồng ngoại), hoặc chuẩn hoá theo kích thước vùng sáng.
- **Lan rộng dài hạn** đúng chiều khi lấy **max theo video** (0,85–1,0) nhưng yếu theo từng thời điểm — lửa lớn
  lên từng đợt chứ không đều. **Không đo được 60 s** (video dài nhất 70 s); 40 s chỉ có ở vài video. Lửa vườn đã to
  ngay từ đầu nên gần như không "lớn lên" trong video.
- **Dao động diện tích vùng sáng**, LED đỏ (`red.mp4`: box tí hon 0,09% và nhỏ dần) — kích thước đã xử lý được.

**Hệ quả cho thiết kế Tier 2:** đầu vào nên là *kích thước* (chỉ vệt `fire`), *đổi hình dạng* (ngưỡng theo chế độ
camera) và *lớn lên từ lúc xuất hiện* (theo vệt, cửa sổ dài). Luật mờ dự kiến: nhỏ + hình dạng ổn định + không lớn
→ An toàn; nhỏ + hình dạng biến động hoặc đang lớn → Nghi ngờ; lớn + biến động, hoặc lớn lên ≥ 2 lần → Nguy hiểm.
**Dữ liệu còn thiếu để chốt ngưỡng:** video lửa **trong nhà, EZVIZ cố định, dài 3–5 phút từ lúc mồi lửa** (đo lan
rộng 20–60 s và độ trễ với lửa nhỏ); lửa ngày quay bằng EZVIZ (loại trừ rung tay); thêm cảnh đèn bàn cạnh nến.

### Lõi sáng ở hồng ngoại — chọn bộ luật cho vệt "khói" (13/10/2026)

YOLO gọi nến hồng ngoại là `smoke`. Đo tỉ lệ điểm ảnh ≥ 220 trong box (trung vị theo vệt, chỉ khung chế độ IR,
16 video IR: 8 bàn thờ, 4 lửa đêm cũ, 4 vườn):

| Nhóm, lớp YOLO | n vệt | p10 | p50 | p90 | min |
|---|---|---|---|---|---|
| Nến IR, `smoke` | 9 | 0,63 | 0,66 | 0,88 | **0,62** |
| Lửa đêm cũ, `fire` | 5 | 0,25 | 0,60 | 0,72 | 0,10 |
| Lửa đêm cũ, `smoke` | 3 | 0,18 | 0,21 | 0,30 | 0,18 |
| Lửa vườn, `fire` | 7 | 0,22 | 0,52 | 0,80 | 0,17 |
| Lửa vườn, `smoke` | 10 | 0,00 | 0,26 | 0,70 | 0,00 |

⇒ Ngưỡng **0,3** (`ir_smoke_as_fire_core` trong `configs/app.yaml`): vệt `smoke` ở IR có lõi sáng ≥ 0,3 → bộ luật
vùng lửa. Hạn chế: chưa có khói **không phải từ đám cháy** ở IR (YOLO không bắt khói nhang ban đêm) để kiểm phía ngược lại.

### S6 — đánh giá 3 bộ quyết định trên lô tune (13/10/2026)

> `scripts/evaluate_system.py` — 40 video lô **tune** (14 lửa thật, 26 nhiễu; 23 video trước đây chưa có lô được gán
> `tune` vì đã dùng ở T1/T1b). Tier 0 + YOLO chạy **1 lần**/khung, cùng kết quả đưa vào 3 bộ quyết định (đều bọc chốt
> Nguy hiểm + giữ Nghi ngờ 60 s như app). Đơn vị: **video** (báo = mức cao nhất). Kết quả đầy đủ:
> `runs/eval/system_tune_20261013_1236/` (`summary.md`, `videos.csv`, `timelines.json`). ⚠️ Đây là lô **tune** (ngưỡng
> Tier 2 rút từ chính các video này) → số liệu lạc quan; kết quả chính thức phải từ lô eval (S8).

| Bộ quyết định | Quy ước | Recall | FPR (báo nhầm) | Precision | F1 |
|---|---|---|---|---|---|
| simple (tạm) | Nghi ngờ tính là báo | 1,00 | 0,54 | 0,50 | 0,67 |
| simple | chỉ Nguy hiểm | 0,79 | 0,19 | 0,69 | 0,73 |
| assoc (kiểu AAIML) | (chỉ 2 mức) | 1,00 | 0,23 | 0,70 | 0,82 |
| **tier2** | Nghi ngờ tính là báo | 1,00 | 0,35 | 0,61 | 0,76 |
| **tier2** | **chỉ Nguy hiểm** | **0,86** | **0,00** | **1,00** | **0,92** |

Báo nhầm Nguy hiểm theo loại (số video): nến màu — simple 4/8, **assoc 5/8**, tier2 **0/8**; LED đỏ ngày — simple 1/1,
assoc 1/1, tier2 **0/1**; nến IR, nhang, nắng, khói bếp, hơi nước, LED IR — cả 3 đều 0 ở mức Nguy hiểm.

**Nhận định 19 — Tier 2 không báo Nguy hiểm nhầm lần nào trên 26 video nhiễu (assoc: 6, simple: 5), nhưng:**
- **Nghi ngờ nhầm vẫn nhiều (9/26 video)**: nến màu 5/8, nến IR 2/6, LED đỏ, nắng rèm. Nguyên nhân chính: **R2**
  (nhỏ + hình dạng chập chờn) — ngưỡng "biến động" của H quá sát nến; ngoài ra R10 (đèn bàn, 07), R11 (LED hoa sen
  màu, 11), K2 (nắng — vệt khói chập chờn).
- **2/14 đám cháy chỉ lên Nghi ngờ**: `dot_lua_ban_ngay` (lửa nhỏ; YOLO khoanh 1 box khói 86% khung → bộ luật khói,
  tối đa Nghi ngờ) và `record_20260917_234337` (R11 Nguy hiểm nhưng **không giữ đủ 2 s liên tục trên CÙNG vệt** —
  YOLO chập chờn làm vệt đứt, bộ đếm xác nhận làm lại từ đầu).
- Báo chậm hơn: Nguy hiểm đầu tiên trung vị **6,4 s** (simple 5,0 s; assoc 0,1 s) — 4 s dữ liệu + 2 s xác nhận.
- Kiểu AAIML phát hiện đủ 14/14 ngay lập tức nhưng báo Nguy hiểm **5/8 video nến màu** + LED đỏ — đúng điểm yếu dự đoán.

**Hướng chỉnh ở S7 (chỉ trên lô tune):** (1) nới ngưỡng "biến động" H, hoặc bỏ qua H khi vùng sáng quá ít điểm ảnh;
(2) xác nhận Nguy hiểm theo **khung** (≥ 2 s có vệt Nguy hiểm, không bắt buộc cùng vệt); (3) vệt khói rất lớn + cả
phòng sáng tối mạnh (lửa nhỏ bị YOLO khoanh thành khói) → xem xét cho lên Nguy hiểm.

### Kích thước ảnh khi suy luận 640 / 800 / 960 — không train lại (13/10/2026)

**Mục đích:** kiểm tra xem tăng `imgsz` lúc suy luận (giữ nguyên trọng số) có bắt được lửa nhỏ (`dot_lua_ban_ngay`,
Nhận định 19) mà không tăng báo nhầm hay không. Đo 2 model: `cu` = `yolov8n_640_ep50_aug-default-2` (model app đang dùng)
và `night_v2`.

**Tập có nhãn** (mAP50 / R(fire) / R(smoke)):

| Tập | cu 640 | cu 800 | cu 960 | night_v2 640 | night_v2 800 | night_v2 960 |
|---|---|---|---|---|---|---|
| Test màu đầy đủ (6.356) | 0,812 / 0,690 / 0,767 | **0,814** / 0,703 / 0,764 | 0,797 / 0,706 / 0,727 | 0,809 / 0,688 / 0,772 | 0,809 / 0,694 / 0,757 | 0,789 / 0,691 / 0,732 |
| Test màu "sạch"¹ (2.895) | 0,759 / 0,620 / 0,739 | **0,760** / 0,642 / 0,741 | 0,741 / 0,646 / 0,703 | 0,759 / 0,627 / 0,750 | 0,757 / 0,626 / 0,726 | 0,732 / 0,632 / 0,702 |
| Hồng ngoại thật (117 khung) | 0,121 / 0,201 / 0,083 | 0,109 / 0,246 / 0,111 | 0,089 / 0,217 / 0,111 | 0,150 / 0,114 / 0,278 | **0,166** / 0,116 / 0,266 | 0,131 / 0,145 / 0,194 |

¹ Ảnh test không có ảnh gần trùng trong train `final` (dHash 64 bit, khoảng cách > 4) — xem `docs/19`, mục 4.
Đo với `batch=8` nên R(fire) hồng ngoại của `cu` 640 ra 0,201 thay vì 0,159 (mAP50 giống hệt; recall lấy ở ngưỡng F1
cao nhất nên nhạy với khác biệt nhỏ về letterbox theo batch).

**Video** (`DATA/video_manifest.csv`, 44 video `usable=1`, 1 khung/0,5 s). Tỉ lệ khung có ≥ 1 box (fire hoặc smoke) ở
conf 0,25 — với video lửa là "bắt được", với video nhiễu là "báo nhầm":

| Nhóm (số video, số khung) | cu 640 | cu 800 | cu 960 | night_v2 640 | night_v2 800 | night_v2 960 |
|---|---|---|---|---|---|---|
| Lửa ngày `real_fire` (10, 970) | 0,909 | 0,919 | **0,945** | 0,895 | 0,900 | 0,926 |
| ↳ `dot_lua_ban_ngay` (lửa nhỏ) | 0,248 | 0,339 | **0,523** | 0,266 | 0,284 | 0,376 |
| Lửa đêm phòng `record_*` (4, 365)² | 0,266 | 0,359 | 0,364 | **0,427** | 0,419 | 0,416 |
| **Lửa đêm vườn — lô eval** (4, 485) | 0,757 | 0,691 | 0,664 | **0,969** | 0,957 | 0,922 |
| ↳ R(fire) riêng lớp lửa | 0,489 | 0,392 | 0,353 | **0,932** | 0,907 | 0,841 |
| Nhiễu: bàn thờ đêm (17, 2.014)³ | 0,388 | 0,298 | **0,223** | 0,402 | 0,484 | 0,460 |
| Nhiễu: nhang (3, 192) | 0,292 | 0,401 | 0,344 | **0,286** | 0,479 | 0,526 |
| Nhiễu: LED đỏ `red.mp4` (1, 82) | 0,878 | 0,720 | 0,671 | 0,488 | 0,451 | **0,427** |
| Nhiễu: nắng rèm (1, 117) | **0,060** | 0,145 | 0,333 | 0,077 | 0,265 | 0,256 |
| Nhiễu: khói bếp (2, 131) | **0,000** | 0,015 | **0,000** | 0,130 | 0,046 | 0,015 |
| Nhiễu: hơi nước (2, 170) | 0,006 | **0,000** | **0,000** | **0,000** | 0,006 | 0,006 |

² 2/4 video phòng (`234337`, `234559`) nằm trong tập train của `night_v2` → số của `night_v2` ở dòng này lạc quan.
³ Bàn thờ có nến = lửa thật; YOLO khoanh nến là đúng ở mức khung hình, việc loại nến là của Tier 2.

**Tốc độ CPU** (trung vị 100 ảnh, 1 ảnh/lượt): suy luận 640 → **17 ms**, 800 → 24 ms (+41%), 960 → 29 ms (+73%);
tiền xử lý cũng tăng 1 → 2,4 ms. Hai model như nhau.

**Nhận định 20 — tăng `imgsz` khi suy luận KHÔNG phải cách sửa tốt; giữ 640.**
- Lợi duy nhất rõ ràng: lửa nhỏ ban ngày (`dot_lua_ban_ngay` 0,25 → 0,52 ở 960) — nhưng phần tăng chủ yếu là box
  **khói** (R(fire) không tăng: 0,147 → 0,128), tức vẫn đi vào bộ luật khói, tối đa Nghi ngờ.
- Đổi lại: test màu "sạch" giảm (0,759 → 0,741 ở 960), lửa đêm vườn **giảm** (0,757 → 0,664), báo nhầm **nắng rèm tăng
  5,5 lần** (0,060 → 0,333), nhang tăng; chậm hơn 41–73%. 800 gần như hoà 640 trên tập có nhãn, được/mất lẫn lộn trên video.
- Nguyên nhân hợp lý: model train ở 640, nên ở 960 vật thể to hơn kích thước model đã học → lửa lớn/gần bị khoanh kém đi,
  còn hoa văn nhỏ (vệt nắng, sợi khói nhang) nổi lên.

**Nhận định 21 — trên lô eval ban đêm (chưa từng dùng để train hay chọn model), `night_v2` vượt xa model cũ.**
- 4 video vườn (quay 12/10, sau khi `night_v2` train xong 02/10): bắt được **0,969** khung so với 0,757; riêng lớp lửa
  **0,932 so với 0,489**; video `04` (lửa từ lúc mới bén — phát hiện sớm) **1,000 so với 0,560**.
- Đây là bằng chứng ban đêm **lớn nhất và độc lập nhất** đến nay (485 khung, 4 video), ngược với kết luận chọn model ngày
  02/10 (dựa trên 69 box hồng ngoại + 1 video cháy bếp, Nhận định 15).
- Bù lại `night_v2` báo nhầm khói bếp nhiều hơn (0,130 so với 0) và hơi kém trên lửa ngày (0,895 so với 0,909); LED đỏ thì
  tốt hơn hẳn (0,488 so với 0,878).
- ⚠️ Giới hạn: (1) 4 video cùng 1 khu vườn, 1 đêm, ngoài trời; video `01`/`02` camera tự chuyển hồng ngoại → màu giữa chừng;
  (2) chỉ số "tỉ lệ khung" coi mọi khung đều có lửa; khung liền nhau tương quan; (3) đây là đo **ở mức khung YOLO**, chưa
  phải mức báo động sau Tier 2; (4) **lô eval đã được nhìn một lần** để so model — lần đánh giá cuối cùng (S8) cần nói rõ điều này.
- **Hướng cân nhắc** (chưa làm): đổi `recommended_model` trong `configs/app.yaml` sang `night_v2`, hoặc chọn model theo chế độ
  camera (màu → `cu`, hồng ngoại → `night_v2`; app đã có bỏ phiếu chế độ camera `mode_vote_sec`). Nên xác nhận ở mức báo động
  (chạy lại S6 với `night_v2`) trước khi đổi.

### S7 — chỉnh ngưỡng Tier 2 trên lô tune (13/10/2026)

> `scripts/tier2_tune.py`: trích đặc trưng 1 lần (`extract`, 15 ph, 40 video lô tune) → **phát lại** logic mờ + chống
> nhiễu + chốt bằng **đúng code app** (`Tier2Judge`, `LatchingDecider`) cho từng cấu hình trong vài giây (`grid`, `show`).
> Kiểm tra: phát lại cấu hình cũ cho đúng kết quả S6 chạy thật (12/14 · 0/26 · 9/26) → phát lại tin được.
> **Tiêu chí đặt trước khi chạy:** (1) giữ phát hiện Nguy hiểm ≥ 12/14 **và** các kịch bản canh gác trong
> `tests/test_tier2_fuzzy.py` vẫn đúng; (2) báo nhầm Nguy hiểm = 0; (3) ít video nhiễu bị Nghi ngờ; (4) ít % thời
> gian; (5) thay đổi ít nhất.

Lưới: hệ số nhân ngưỡng H chế độ màu `hm` ∈ {1; 1,25; 1,5; 2; 2,5}, hồng ngoại `hi` ∈ {1; 1,5; 2; 2,5}, xác nhận
Nguy hiểm theo vệt/khung, có/không luật K4 (khói lớn + cả phòng sáng tối rất mạnh → Nguy hiểm).

| Cấu hình | Lửa lên Nguy hiểm | Báo nhầm Nguy hiểm | Nghi ngờ+ nhầm | Ghi chú |
|---|---|---|---|---|
| Ban đầu (hm 1, hi 1, vệt) | 12/14 | 0/26 | 9/26 | = S6 chạy thật |
| hi 1,5 | 12/14 | 0/26 | 7/26 | hết Nghi ngờ nhầm ở 2 video nến IR (17, 18) |
| hm 2, hi 1,5 | 12/14 | 0/26 | 6/26 | thêm nắng rèm — **loại**: kịch bản canh gác "lửa mới bén nhỏ, chập chờn H 0,35" thành An toàn |
| hm 2,5 | 12/14 | 0/26 | 6/26 | loại (như trên; ngưỡng "chập chờn" 0,45–0,75 > H trung vị lửa ngày 0,5) |
| xác nhận theo **khung** | = theo vệt | | | không khác trên lô tune → giữ theo vệt |
| **hi 1,5 + K4 (chọn)** | **13/14** | **0/26** | **7/26** | K4 cứu `dot_lua_ban_ngay` |

**Nhận định 20 — sau S7:**
- Nới H chế độ màu **chỉ đổi 1 video** (nắng) nhưng làm mất độ nhạy với lửa mới bén → không đổi. Ở hồng ngoại nới ×1,5.
- Nghi ngờ nhầm còn lại ở nến màu **không do H**: 07 (R10, đèn bàn lớn đứng yên — đúng thiết kế), 05/11 (R11:
  **cảnh tối ở chế độ màu ban đêm nhiễu cảm biến → C 3–6%** ngang lửa thật), 03 (R3, L 1,58), 13 (video lỗi nén),
  + LED đỏ (box tí hon). C không còn tách được lửa với nến trong cảnh tối có màu → giới hạn cần ghi vào báo cáo.
- **Luật K4** (khói lớn ∧ cả phòng sáng tối *rất* mạnh, C ≥ 3–5%): khói nhiễu (nhang) to tối đa 8,8% khung nhưng
  C ≤ 0,3%; khói đám cháy C 3–17%. Rủi ro: video được cứu quay bằng điện thoại (rung tay → C cao); chưa có khói bếp
  thật bị YOLO bắt → phải kiểm ở lô eval.
- `record_20260917_234337` vẫn sót: cả video YOLO chỉ thấy lửa **1,5 s** → không luật nào cứu được; cần train lại YOLO.

**Kiểm chứng bằng chạy thật** (`evaluate_system.py`, không phát lại — `runs/eval/system_tune_20261013_1357/`): khớp phát
lại — tier2 phát hiện Nguy hiểm **13/14**, báo nhầm Nguy hiểm **0/26**, Nghi ngờ nhầm **7/26** (5 nến màu, LED đỏ, nắng);
quy ước "chỉ Nguy hiểm": recall 0,93 · FPR 0,00 · F1 **0,96** (S6: 0,92). Nguy hiểm đầu tiên trung vị vẫn 6,4 s.
⚠️ Vẫn là lô tune (ngưỡng chỉnh trên chính dữ liệu này) — kết quả chính thức chờ lô eval (S8).

**⚠️ SỬA NHÃN (13/10, sau S7) — các con số trên dựa trên nhãn SAI.** `record_20260917_234559` và `_234645` là **đèn dầu
được thắp, cầm tay sát camera** (không phải đám cháy) → nhãn đúng **An toàn** (lửa có kiểm soát, cùng quy ước với nến
bàn thờ — người dùng xác nhận). Tính lại từ cùng lần chạy (`summary_nhan_sua.md`), lô tune = 12 lửa thật, 28 nhiễu:

| Bộ quyết định (chỉ Nguy hiểm tính là báo) | Phát hiện lửa | Báo nhầm Nguy hiểm | FPR | F1 |
|---|---|---|---|---|
| simple | 9/12 | 7/28 | 0,25 | 0,64 |
| assoc (AAIML) | 12/12 | 8/28 | 0,29 | 0,75 |
| **tier2 (S7)** | **11/12** | **2/28** (cả 2 là đèn dầu) | **0,07** | **0,88** |

**Nhận định 21 — đèn dầu cầm tay sát camera không tách được với giấy cháy cầm tay.** Cả 3 bộ quyết định đều báo Nguy
hiểm. Đặc trưng đèn dầu: K 5–15% (vì sát camera), H 0,18–0,29 (tay lắc), C 1,5–11% (người cử động, camera tự chỉnh
sáng) — trùng khoảng giấy cháy cầm tay (234450: K 3–15%, H 0,11–0,30, C 2,7–10%). Không cấu hình ngưỡng nào sửa được
(lưới S7 chạy lại: 0/36 cấu hình đạt 0 báo nhầm). Nguyên nhân là **kịch bản quay không giống lắp đặt thật**: cả 5 video
trong nhà đều cầm tay, sát camera, có người cử động. Hướng: (1) quay lại theo kịch bản thật — camera gắn cao cố định, đèn
dầu/nến **đặt yên**, lửa đốt trong khay **không có người cầm**; (2) nếu vẫn lẫn → thêm đặc trưng **vùng lửa di chuyển**
(đám cháy đứng yên một chỗ và to dần; vật cầm tay di chuyển) — nhưng giấy cháy cầm tay cũng di chuyển, nên cần dữ liệu
đúng kịch bản trước khi quyết định.

### So sánh với weights bài AAIML 2027 (F1, F5 — YOLO26m) (13/10/2026)

> Weights: `F(C)/F1/best.pt` (train 960, tốt nhất khi suy luận 800), `F(C)/F5/best.pt` (F1 + ảnh cận hồng ngoại giả, 640).
> Box: `eval_test_sets.py` → `runs/eval/aaiml_F1_800.json`, `aaiml_F5_640.json`. Hệ thống: `evaluate_system.py --model-path`
> → `runs/eval/system_tune_F1_800_20261013_1524/`, `system_tune_F5_640_20261013_1537/` (nhãn đã sửa: 12 lửa, 28 nhiễu).

| | yolov8n hiện tại (640) | F1 (800) | F5 (640) |
|---|---|---|---|
| test_color mAP50 · R(fire) · R(smoke) | **0,812** · **0,690** · **0,768** | 0,680 · 0,681 · 0,566 | 0,672 · 0,645 · 0,561 |
| test_gray | **0,568** · 0,312 · **0,695** | 0,475 · 0,367 · 0,513 | 0,555 · **0,512** · 0,534 |
| test_ir (hồng ngoại THẬT) | **0,121** · **0,159** · **0,083** | 0,054 · 0,118 · 0,075 | 0,060 · 0,072 · 0,056 |
| assoc — phát hiện / báo nhầm Nguy hiểm / F1 | 12/12 · **8/28** · **0,75** | 12/12 · 12/28 · 0,67 | 12/12 · 12/28 · 0,67 |
| simple | 9/12 · 7/28 · 0,64 | 10/12 · 7/28 · **0,69** | 10/12 · 8/28 · 0,67 |
| tier2 (ngưỡng chỉnh trên yolov8n) | 11/12 · **2/28** · **0,88** | 10/12 · 3/28 · 0,80 | 11/12 · 4/28 · 0,81 |
| Suy luận 1 khung — GPU / CPU | **7 ms / 19 ms** | 13 ms / 176 ms | 11 ms / 114 ms |

**Nhận định 22 — F1/F5 của bài báo KHÔNG tốt hơn model hiện tại trên dữ liệu của mình; giữ yolov8n.**
- Hồng ngoại thật (điểm yếu chính): F1/F5 đều kém hơn; F5 (có train ảnh NIR giả) còn kém F1 về lửa (0,072) → ảnh NIR
  giả của bài báo không giống camera EZVIZ. Chỉ F5 hơn ở ảnh xám (R(fire) 0,51 so với 0,31) — xám ≠ hồng ngoại thật.
- Mức hệ thống, so công bằng bằng `assoc` (không có ngưỡng chỉnh riêng cho model nào): báo nhầm 12/28 so với 8/28 — F1/F5
  vẫn gọi nến bàn thờ là lửa (IR 5/6) và F5 thêm LED hồng ngoại, LED đỏ.
- Chậm hơn 6–9 lần trên CPU (YOLO26m vs nano) — máy không GPU không đạt 15–20 khung/giây.
- ⚠️ test_color có thể nghiêng về F1/F5 (cùng nguồn D-Fire/Home-fire) mà vẫn thua; cột tier2 chỉ tham khảo vì ngưỡng Tier 2
  chỉnh trên đặc trưng yolov8n. Ứng viên đáng thử hơn là `night_v2` (Nhận định 21 về lô eval ban đêm).

### S8 — đánh giá trên lô eval, PHẦN LỬA (14/10/2026)

> `evaluate_system.py --split eval` → `runs/eval/system_eval_20261014_1245/`. Model `yolov8n_640_ep50_aug-default-2`,
> cấu hình Tier 2 đúng như sau S7 (không đổi gì). Lô eval = 14 video lửa chưa dùng khi chỉnh Tier 2 (4 vườn đêm 12/10 +
> 10 đốt giấy 05–14 từ "03 Ezviz Burning~Paper", nhãn theo bảng mô tả của người dùng, không xem nội dung) + `Den_cay.mp4`.
> ⚠️ Video vườn 01–04 đã bị xem 1 lần ở mức khung YOLO khi so `night_v2` (Nhận định 21 ở trên) — không ảnh hưởng Tier 2.
> **Phần nhiễu chưa đủ**: chỉ 1 video nhiễu chưa dùng → báo nhầm chính thức chờ video nhiễu mới (cấu hình giữ nguyên).

| Bộ quyết định | Phát hiện (Nghi ngờ+) | Phát hiện (Nguy hiểm) | Báo đầu tiên (trung vị) | Nguy hiểm đầu tiên (trung vị) | Den_cay (nhiễu) |
|---|---|---|---|---|---|
| simple | 14/14 | 12/14 | 1,0 s | 6,3 s | Nguy hiểm |
| assoc (AAIML) | 14/14 | **14/14** | 2,7 s | **2,7 s** | Nguy hiểm |
| **tier2** | 14/14 | **14/14** | 7,5 s | 18,7 s | Nguy hiểm (87% thời gian) |

**Nhận định 23 — Tier 2 không mất đám cháy nào trên dữ liệu mới, nhưng báo Nguy hiểm chậm hơn; luật K4 gây báo nhầm.**
- Phát hiện: tier2 14/14 ở mức Nguy hiểm (lô tune 11/12) → độ nhạy giữ được ngoài dữ liệu chỉnh, kể cả 3 video đốt giấy
  hồng ngoại trong nhà (12–14) — simple sót 2 (03 khói vườn, 14 giấy IR).
- Đổi lại **chậm hơn**: Nguy hiểm đầu tiên trung vị 18,7 s so với 2,7 s (assoc), 6,3 s (simple). Nguyên nhân: Tier 2 chờ
  vùng lửa *to lên* (L) — lửa giấy nhỏ (0,1–2% khung) giai đoạn đầu chỉ Nghi ngờ (điểm 50 = không luật nào bắn). Thời điểm
  tính từ đầu video, chưa có mốc lúc châm lửa → chưa phải độ trễ thật.
- `Den_cay` (đèn dầu đặt yên dưới sàn, ban ngày): cả 3 bộ đều báo Nguy hiểm. Tier 2 lên Nguy hiểm sau 7 s qua **luật K4**:
  YOLO khoanh 1 box **khói chiếm 71–75% khung** (sai — cảnh không có khói lớn) + cả phòng sáng tối 8–12% → K4 bắn. Đúng rủi
  ro đã ghi khi thêm K4 ở S7 ("chưa có khói nhiễu thật bị YOLO bắt để kiểm K4"). **Không chỉnh** (cam kết S8); ghi là hạn
  chế. Hướng sửa sau đánh giá: chặn K4 khi box khói gần cả khung (> ~50%) hoặc yêu cầu khói *to lên* (L) chứ không chỉ to.
  → Đã thử sau đánh giá: không hiệu quả, xem Nhận định 29 (nguyên nhân gốc là C cao do người cử động, cả K4 lẫn R11).

### S8 — ĐÓNG (15/10/2026, người dùng chọn không quay thêm nhiễu) + kiểm tra chéo báo nhầm

> Không có video nhiễu mới → báo nhầm ước lượng bằng **kiểm tra chéo giấu-từng-nhóm** trên lô tune: phát lại cache
> đặc trưng S7 (`runs/eval/tier2_tune/features_tune.json`, nhãn lấy lại từ manifest — đèn dầu = An toàn); 22 lượt (mỗi
> loại nhiễu = 1 nhóm, mỗi video lửa = 1 nhóm); mỗi lượt chọn cấu hình bằng đúng tiêu chí S7 (giữ phát hiện ≥ mốc
> trước S7 → ít báo nhầm Nguy hiểm → ít Nghi ngờ nhầm → ít % thời gian → thay đổi ít nhất) trong 32 cấu hình qua hàng
> rào kịch bản `tests/test_tier2_fuzzy.py` (hm ∈ {1; 1,25}, hi ∈ {1; 1,5; 2; 2,5}, track/frame, có/không K4).

| (lô tune) | Lửa → Nguy hiểm | Báo nhầm Nguy hiểm | Báo nhầm Nghi ngờ+ |
|---|---|---|---|
| Trước S7 (không chỉnh) | 10/12 | 2/28 | 11/28 |
| S7 chọn trên cả lô (lạc quan) | 11/12 | 2/28 | 9/28 |
| **Kiểm tra chéo** | **10/12** | **2/28** | **11/28** |

Báo nhầm Nguy hiểm theo loại (kiểm tra chéo): đèn dầu cầm tay 2/2, mọi loại khác 0 (nến màu 0/8, nến IR 0/6, LED IR
0/2, LED đỏ 0/1, nhang 0/4, nắng 0/1, khói bếp 0/2, hơi nước 0/2). Nghi ngờ+: nến màu 5/8, nến IR 2/6, LED đỏ, nắng.

**Nhận định 24 — báo nhầm Nguy hiểm của Tier 2 không phải do chỉnh khớp; phần lợi của S7 thì có.**
- 2/28 giữ nguyên dù giấu nhóm → ước lượng báo nhầm Nguy hiểm ~7% video nhiễu (cả 2 cùng một kịch bản: đèn dầu cầm tay).
- Lợi ích S7 (bớt Nghi ngờ nhầm 11 → 9; K4 cứu `dot_lua_ban_ngay`) **mất khi giấu** → coi là quá khớp; số báo cáo dùng
  dòng kiểm tra chéo. Cấu hình được chọn ổn định qua các lượt (hm 1,25, hi 1,5, track, K4) → cách chọn không nhạy dữ liệu.
- Giới hạn: bộ luật/đặc trưng được thiết kế sau khi xem chính các video này → vẫn có thể lạc quan; 18 video nến/LED
  cùng 1 phòng 1 buổi. Báo cáo phải nêu: "báo nhầm chưa đo trên nhiễu mới".
- Không đổi cấu hình app (giữ đúng cấu hình đã đánh giá ở S8).

### Thử nghiệm SAU đánh giá — `night_v2` ở mức báo động (15/10/2026)

> Người dùng thấy trong app `night_v2` gọi nến hồng ngoại là `fire` (yolov8n gọi `smoke`) → chạy `evaluate_system.py
> --model yolov8n_night_v2` (conf 0,25, cùng điều kiện) trên lô tune và eval: `runs/eval/system_tune_night_v2_20261015_0136/`,
> `system_eval_night_v2_20261015_0147/`. Cấu hình Tier 2 giữ nguyên (chỉnh trên yolov8n). **Không thay kết quả S8.**

| (chỉ Nguy hiểm tính là báo) | yolov8n hiện tại | night_v2 |
|---|---|---|
| Lô eval — lửa: simple / assoc / tier2 | 12/14 · 14/14 · 14/14 | **14/14 · 14/14 · 14/14** |
| Lô tune — lửa: simple / assoc / tier2 | 9/12 · 12/12 · **11/12** | **11/12** · 12/12 · 10/12 |
| Lô tune — báo nhầm: simple / assoc / tier2 | **7/28 · 8/28 · 2/28** | 11/28 · 15/28 · 4/28 |
| Nến bàn thờ IR — assoc / tier2 (Nghi ngờ+) | **0/6 · 0/6** | 4/6 · 3/6 |
| LED hồng ngoại — assoc / tier2 (Nghi ngờ+) | **0/2 · 0/2** | 2/2 · 1/2 |
| tier2 F1 lô tune | **0,88** | 0,77 |

**Nhận định 25 — `night_v2` bắt lửa nhiều hơn nhưng gọi nến/LED hồng ngoại là lửa; với Tier 2, giữ yolov8n.**
- Lợi: `simple` bắt đủ 14/14 lửa eval (yolov8n 12/14) — `night_v2` thấy lửa ổn định hơn ở mức khung (Nhận định 21).
- Hại: chính điều người dùng thấy (nến IR → `fire 0,60`) làm báo nhầm tăng ở MỌI bộ quyết định; nhiễu hồng ngoại vốn
  yolov8n + Tier 2 xử lý sạch (0/6 nến, 0/2 LED) thì nay bị Nghi ngờ 3/6 và 1/2. assoc (không có Tier 2) gần gấp đôi
  báo nhầm (15/28). Tier 2 chặn được phần lớn (4/28) nhưng vẫn kém yolov8n.
- Với Tier 2, yolov8n đã bắt 14/14 lửa eval → lợi phát hiện của `night_v2` không còn ở mức báo động.
- Nếu muốn dùng `night_v2`: phải chỉnh lại Tier 2 trên đặc trưng của nó (S7 lại) và cần nhiễu mới để đánh giá — ngoài phạm vi.

### Tiết kiệm tài nguyên của Tier 0 (Bước 10, 15/10/2026)

> (1) Tỉ lệ khung Tier 0 đánh thức YOLO trên mọi video đã đánh giá: cột `yolo_ratio` của `runs/eval/system_tune_20261013_1357/`
> và `system_eval_20261014_1245/videos.csv` (55 video, 54 phút). (2) `scripts/benchmark_tier0.py`: 11 video đại diện mỗi loại
> cảnh, 30 s đầu, 15 khung/giây, rộng 640 px; YOLO chạy **mọi** khung để có số đo cho cả 2 chế độ trên cùng dữ liệu:
> bật Tier 0 = thời gian Tier 0 + thời gian YOLO nếu được đánh thức; tắt = YOLO mọi khung. Bỏ 10 khung đầu (khởi động).
> Kết quả: `runs/eval/tier0_benchmark_gpu_20261015_1247.json`, `tier0_benchmark_cpu_20261015_1253.json` (CPU: `CUDA_VISIBLE_DEVICES=-1`).

**Tỉ lệ khung chạy YOLO (55 video):** lô tune 99,7% thời lượng, lô eval 100%. Mọi loại cảnh 100%, trừ LED đỏ ban ngày 84,6%
và lửa đêm cũ 98,8–100%. Các lần chạy app (`firewatch.db`, 38 lần): 79,5% (`red.mp4`) – 100%.

| Cảnh (30 s) | YOLO chạy | Tier 0 | YOLO GPU | Bật / tắt Tier 0 (GPU) | YOLO CPU | Bật / tắt Tier 0 (CPU) | Nhánh kích hoạt (% khung): chuyển động · màu · nhấp nháy · CNN |
|---|---|---|---|---|---|---|---|
| Nến bàn thờ IR | 100% | 3,4 ms | 11,5 ms | 14,9 / 11,5 ms | 36,3 ms | 40,2 / 36,3 ms | 0 · 100 · 100 · 0 |
| Nến cạnh đèn bàn (màu) | 100% | 3,3 | 11,4 | 14,7 / 11,4 | 36,4 | 40,3 / 36,4 | 1 · 100 · 100 · 100 |
| LED hồng ngoại | 100% | 3,6 | 10,4 | 14,0 / 10,4 | 42,9 | 47,4 / 42,9 | 8 · 100 · 98 · 0 |
| Nhang ban ngày | 100% | 5,3 | 11,6 | 16,9 / 11,6 | 44,0 | 51,0 / 44,0 | 0 · 100 · 99 · 0 |
| LED đỏ ban ngày | **79,7%** | 3,6 | 11,6 | 12,9 / 11,6 | 45,6 | **41,3 / 45,6** | 0 · **0** · 80 · 2 |
| Nắng rèm | 100% | 3,3 | 10,0 | 13,4 / 10,0 | 43,6 | 48,4 / 43,6 | 37 · 100 · 80 · 67 |
| Khói bếp | 100% | 3,7 | 12,2 | 15,9 / 12,2 | 42,0 | 46,4 / 42,0 | 28 · 100 · 99 · 0 |
| Hơi nước | 100% | 5,6 | 12,3 | 17,9 / 12,3 | 45,2 | 52,3 / 45,2 | 10 · 100 · 96 · 0 |
| Đèn dầu (Den_cay) | 100% | 3,5 | 11,1 | 14,6 / 11,1 | 48,3 | 53,0 / 48,3 | 84 · 100 · 89 · 43 |
| Lửa giấy ban ngày | 100% | 3,9 | 12,5 | 16,4 / 12,5 | 40,9 | 45,1 / 40,9 | 9 · 100 · 93 · 68 |
| Lửa giấy hồng ngoại | 100% | 3,8 | 12,8 | 16,7 / 12,8 | 52,7 | 57,4 / 52,7 | 2 · 100 · 69 · 9 |
| **Tổng (4.450 khung)** | **98,0%** | | **11,6** | **15,4 / 11,6 ms → chậm hơn 32,5%** | **43,3** | **47,4 / 43,3 ms → chậm hơn 9,7%** | |

GPU: RTX 5060 Laptop. Mục tiêu ở Bước 5: ≤ 12 lần đánh thức/giờ (chưa đạt — xem "Tuning Risk Gate").

**Nhận định 26 — trên dữ liệu hiện có, Tier 0 KHÔNG tiết kiệm mà còn tốn thêm tài nguyên.**
- Tier 0 đánh thức YOLO ở 98–100% khung, nên chi phí của chính nó (3–7 ms/khung) cộng thêm vào: chậm hơn 32,5% (GPU),
  9,7% (CPU). Chỉ LED đỏ ban ngày tiết kiệm được (9,4% trên CPU).
- Nguyên nhân: nhánh **màu** kích hoạt 100% khung ở mọi cảnh trừ LED đỏ (luật màu khói HSV khớp ánh sáng trong nhà — đã
  biết từ Bước 5) và nhánh **nhấp nháy** 69–100% (gộp kiểu OR nên chỉ cần 1 nhánh).
- Điểm hoà vốn: Tier 0 chỉ có lợi khi đánh thức YOLO dưới **66%** khung (GPU: 1 − 3,96/11,64 ms) hoặc dưới **89%** khung
  (CPU: 1 − 4,89/43,25 ms). Trên máy chỉ có CPU, YOLO đắt hơn nhiều so với Tier 0 nên dễ hoà vốn hơn.
- Ý nghĩa thực tế: mọi video thử đều **có** nguồn sáng/lửa/khói trong khung. Phần lớn thời gian lắp đặt thật là **phòng
  trống, yên tĩnh** — chưa có dữ liệu cho trường hợp này (chưa có lần chạy camera thật nào thành công). Cần quay 10 phút
  phòng trống ban ngày + 10 phút ban đêm (hồng ngoại) khi thử camera thật (việc B1) rồi chạy lại để có con số tiết kiệm thật.
- Dù vậy hệ thống vẫn chạy thời gian thực **không cần** Tier 0: YOLO một mình 11,6 ms (GPU, ~86 khung/giây) hoặc 43 ms
  (CPU, ~23 khung/giây) > 15 khung/giây của camera.
- Hướng sửa (chưa làm): bỏ hoặc siết luật màu khói HSV, hoặc chỉ tính nhánh màu khi có thêm chuyển động/nhấp nháy; đo lại
  recall Tier 0 trên lửa thật trước khi đổi (Tier 0 phải giữ recall ~0,99).
- Ghi chú: CPU tiêu thụ đo được (600–1.300% của 1 nhân) là khi YOLO chạy MỌI khung, chủ yếu do luồng tính toán của
  PyTorch/ONNX Runtime — không dùng để so 2 chế độ.

**Thử bỏ từng nhánh Tier 0 (ablation)** — `scripts/ablate_tier0.py` → `runs/eval/tier0_ablation/summary.md`: 46.743 khung,
55 video (tune + eval), YOLO chạy mọi khung để biết Tier 0 làm mất box nào. Nhánh kích hoạt: chuyển động 24%, màu lửa 13%,
**màu khói 94%**, **nhấp nháy 92%**, CNN 47% khung.

| Phương án | Đánh thức YOLO (mọi video) | Đánh thức (video nhiễu) | Giữ box trên video lửa thật | Giữ box `fire` trên video lửa |
|---|---|---|---|---|
| V0 hiện tại (OR 5 điều kiện) | 99,8% | 99,6% | **100%** | **100%** |
| V1 bỏ màu khói | 96,5% | 97,1% | 98,0% | 97,9% |
| V2 bỏ màu khói + nhấp nháy | 59,4% | 51,3% | 73,6% | 72,0% |
| V3 chỉ màu lửa / CNN | 52,1% | 42,8% | 68,4% | 66,7% |
| V4 theo chế độ (màu: màu lửa / CNN; IR: chuyển động / nhấp nháy / CNN) | 73,2% | 74,0% | 72,2% | 70,3% |

**Nhận định 28 — không có cách gộp nhánh nào vừa tiết kiệm vừa không bỏ sót; giữ Tier 0 như cũ.**
- Bỏ màu khói (V1) chỉ bớt 3% khung nhưng đã làm mất 2% box lửa (tới 107 khung ở video giấy cửa bếp). Các phương án tiết
  kiệm thật (V2–V4, bớt 27–48% khung) làm mất **26–32% box lửa** — trái mục tiêu của Tier 0 (recall ~0,99).
- Nguyên nhân: 2 nhánh rẻ còn phân biệt được (chuyển động, màu lửa) quá yếu với lửa nhỏ/ổn định và ở hồng ngoại; CNN chỉ
  kích hoạt 47% khung. Muốn Tier 0 tiết kiệm phải **train lại nhánh CNN / luật màu trên dữ liệu camera cố định** — ngoài phạm vi.
- Quyết định: **không đổi Tier 0** (V0 giữ 100% box). Báo cáo ghi: trên máy có GPU, chạy YOLO mọi khung vẫn thời gian thực,
  nên Tier 0 hiện không gây hại (giữ 100% box) nhưng chưa đem lại tiết kiệm; tiết kiệm thật cần dữ liệu phòng trống và Tier 0 tốt hơn.

### S8 — PHẦN NHIỄU (16/10/2026, chạy 1 lần) + so với hệ thống nhóm v2

> 8 video nhiễu MỚI quay 16/10 bằng tab "Quay video" (`DATA/eval/nhieu_moi`, chưa dùng để chỉnh gì; quay SAU khi gói v2
> được build 15/10 23:40 → cũng là dữ liệu mới với v2): đèn cầy hồng ngoại ×3, đèn cầy màu, LED đỏ hồng ngoại ×2, LED đỏ
> màu (5 s), đèn flash điện thoại. `evaluate_system.py --split eval --deciders simple,assoc,tier2,v2` →
> `runs/eval/system_eval_v2_20261016_1529/`. Cấu hình Tier 2 giữ nguyên như S8 phần lửa. Video ghi thực tế ~13,9 khung/giây
> nhưng khai báo 15 (thời gian trong video nhanh hơn thật ~7%).

| Chỉ Nguy hiểm tính là báo | simple | assoc (AAIML) | **tier2** | v2 (nhóm) |
|---|---|---|---|---|
| **8 nhiễu MỚI** — báo nhầm Nguy hiểm | 1/8 | 2/8 | **1/8** | 3/8 |
| 8 nhiễu mới — báo nhầm Nghi ngờ+ | 3/8 | 2/8 | 3/8 | 5/8 |
| 9 nhiễu eval (+ `Den_cay`) — báo nhầm Nguy hiểm | 2/9 | 3/9 | **2/9** | 4/9 |
| 14 lửa eval → Nguy hiểm | 12/14 | 14/14 | **14/14** | 13/14 (sót 07 giấy cửa bếp) |
| Nguy hiểm đầu tiên (trung vị, từ đầu video) | 6,3 s | 2,7 s | 18,7 s | **16,1 s** |
| F1 (lô eval, 23 video) | 0,86 | 0,90 | **0,93** | 0,84 |

Theo video (tier2 / v2): đèn cầy IR `den_cay_hong_ngoai` **Nguy hiểm / Nguy hiểm** (tier2 lúc 42 s qua vệt khói lớn 24% khung
— K4; v2 lúc 31 s qua R2); `_hong_ngoai2` An toàn / Nghi ngờ; `_hong_ngoai3`, đèn cầy màu, LED đỏ màu: An toàn cả hai; flash
điện thoại Nghi ngờ / **Nguy hiểm**; LED đỏ IR `_hong_ngoai` Nghi ngờ / **Nguy hiểm**, `_hong_ngoai2` An toàn / Nghi ngờ.

**Nhận định 30 — trên nhiễu mới, Tier 2 báo nhầm Nguy hiểm 1/8; hợp với ước lượng kiểm tra chéo (2/28 ≈ 7%).**
- Đây là con số báo nhầm **chính thức** (dữ liệu chưa dùng để chỉnh): Tier 2 1/8, ngang `simple`, ít hơn assoc 2/8 và v2 3/8.
  Ít mẫu (8 video) → khoảng tin cậy rộng; không nói "tốt hơn có ý nghĩa thống kê".
- Lỗi còn lại của Tier 2 vẫn là **K4** (khói lớn + cả cảnh sáng tối) — cùng cơ chế với `Den_cay` (Nhận định 29).
- **v2 (nhóm)**: lên Nguy hiểm nhanh hơn (16,1 s so với 18,7 s) nhưng báo nhầm nhiều hơn trên nhiễu mới (LED đỏ IR, flash, đèn
  cầy) và sót 1 đám cháy. ⚠️ Phần **lửa** của lô eval có thể nằm trong 49 video nhóm dùng chỉnh v2 → số phát hiện của v2 có
  thể lạc quan; phần **nhiễu mới** công bằng cho cả hai.
- **S8 ĐÓNG HOÀN TOÀN**: phát hiện 14/14, báo nhầm Nguy hiểm 2/9 trên nhiễu eval (1/8 trên nhiễu mới), F1 0,93.

### Hệ thống nhóm v2 bản 1.1 (19/10/2026) trên lô eval

> Gói `firesmoke_deploy` 1.1 (Tier 3 gộp 3 mô hình đồ vật). `evaluate_system.py --split eval --deciders v2 --tag v2_1.1` →
> `runs/eval/system_eval_v2_1.1_20261019_2024/` (Tier 3 nhịp của nhóm: bản đồ đồ vật 10 s). So với bản 1.0 (`system_eval_v2_20261016_1529`):

| Chỉ Nguy hiểm tính là báo | v2 1.0 | **v2 1.1** | Tier 2 (của dự án) |
|---|---|---|---|
| 14 lửa eval → Nguy hiểm | 13/14 | 13/14 (vẫn sót 07 giấy cửa bếp) | 14/14 |
| 8 nhiễu MỚI → báo nhầm Nguy hiểm | 3/8 | **6/8** | 1/8 |
| 9 nhiễu eval → báo nhầm Nguy hiểm | 4/9 | **7/9** | 2/9 |
| F1 | 0,84 | 0,76 | 0,93 |

Video đổi kết quả 1.0 → 1.1: đèn cầy IR `_hong_ngoai2` Nghi ngờ → **Nguy hiểm**, `_hong_ngoai_3` An toàn → **Nguy hiểm**,
`den_cay_mau` An toàn → **Nguy hiểm** (K4 khói + "cạnh giấy"). Không video nào tốt lên.

**Nhận định 31 — bản 1.1 của nhóm báo nhầm nhiều hơn hẳn trên nhiễu mới (đèn cầy).** Nhóm báo 1.1 "báo nhầm không tăng"
trên 48 video của họ; trên 8 video nhiễu quay 16/10 (sau khi build cả 2 bản) báo nhầm Nguy hiểm tăng 3/8 → 6/8, toàn bộ phần
tăng là **đèn cầy** — hợp với thay đổi Tier 3 của 1.1 ("nguồn lửa hợp lệ chỉ nhận khi mô hình gốc cũng thấy" → đèn cầy ít
được nhận là nguồn hợp lệ hơn). Nên báo lại cho nhóm kèm 3 video này. Ít mẫu (8 video) — chỉ là dấu hiệu, chưa kết luận.

### Hệ thống nhóm v2 1.1 — quét đồ vật liên tục và ngưỡng YOLO 0,10 (21/10/2026)

> Theo yêu cầu người dùng, qua `scripts/v2_server.py` (không sửa gói): Tier 3 quét bản đồ đồ vật mỗi 1 s (nhóm: 10 s) và thử
> ngưỡng YOLO26n 0,10 (nhóm: 0,03) để giảm nhạy với điểm sáng / vật trắng ở hồng ngoại. Lô eval 23 video:
> `runs/eval/system_eval_v2_rt_conf003_20261021_2231/`, `system_eval_v2_rt_conf010_20261021_2200/` (mốc: `system_eval_v2_1.1_20261019_2024`).

| v2 1.1, chỉ Nguy hiểm tính là báo | Nhịp nhóm (10 s, 0,03) | **Quét 1 s, 0,03** | Quét 1 s, 0,10 |
|---|---|---|---|
| 14 lửa → Nguy hiểm | 13/14 | **13/14** | 12/14 (sót thêm 03 khói vườn đêm) |
| 9 nhiễu → báo nhầm Nguy hiểm | 7/9 | **6/9** | 7/9 |
| 8 nhiễu mới → báo nhầm Nguy hiểm | 6/8 | **5/8** | 6/8 |
| 9 nhiễu → báo nhầm Nghi ngờ+ | 8/9 | 8/9 | 7/9 |

Khác biệt theo video: quét 1 s cứu `den_cay_hong_ngoai2` (Nguy hiểm → Nghi ngờ); ngưỡng 0,10 làm nó lên lại Nguy hiểm, làm
video lửa `03_khoi` chỉ còn Nghi ngờ, và chỉ được 1 chỗ: LED đỏ IR `_hong_ngoai2` Nghi ngờ → An toàn.

**Nhận định 33 — quét đồ vật liên tục giúp v2 một chút; tăng ngưỡng YOLO lên 0,10 KHÔNG giúp mà còn hại.**
- Quét 1 s: bớt 1 báo nhầm (đèn cầy), không mất đám cháy nào → nên giữ (đổi lại hình trực tiếp khựng nhẹ mỗi giây).
- Ngưỡng 0,10: mất 1 đám cháy, báo nhầm Nguy hiểm không giảm. Luật Tier 2 của nhóm chỉnh cho ngưỡng 0,03 (nhiều box yếu tạo
  đặc trưng vệt liên tục); bớt box làm vệt đứt / đặc trưng khác → kết quả khó đoán. Muốn giảm nhạy với điểm sáng hồng ngoại
  phải sửa ở phía nhóm (thêm ảnh hồng ngoại LED / vật trắng làm mẫu âm) hoặc khai báo nguồn sáng cố định — không phải đổi ngưỡng.
- Vẫn kém Tier 2 của dự án trên cùng dữ liệu (báo nhầm Nguy hiểm 2/9, lửa 14/14).

### Cohen's kappa — tiêu chí thành công số 5 (21/10/2026)

> 23 video lô eval, đổi tên V01–V23 + trộn thứ tự (`DATA/eval/nhan_kappa/`), người gán không xem kết quả hệ thống. Mỗi video
> 1 nhãn (mức cao nhất cần báo). `scripts/compute_kappa.py --dir DATA/eval/nhan_kappa/nhan_kappa --fix "Hoàng:V06=safe"`.
> 3 người nhận: **Hoàng**, **Hân** đã gán; **Cường để trống** (bỏ qua). Hoàng ghi "đèn LED" vào cột mức ở V06 (video đèn
> flash) → tạm tính `safe` (mọi video đèn khác Hoàng đều `safe`) — chờ xác nhận.

| | Kappa 3 mức | Trùng | Kappa 2 mức (có cần báo?) |
|---|---|---|---|
| **Hoàng – Hân** | **0,38 (kém)** | 12/23 | **1,00 (rất tốt)** |
| Tier 2 – Hoàng / – Hân | 0,65 / 0,17 | 19 / 8 | 0,60 / 0,60 |
| assoc (AAIML) – Hoàng / – Hân | 0,71 / 0,24 | 20 / 9 | 0,71 / 0,71 |
| simple – Hoàng / – Hân | 0,52 / 0,25 | 17 / 10 | 0,60 / 0,60 |
| v2 1.0 (nhóm) – Hoàng / – Hân | 0,39 / 0,12 | 16 / 7 | 0,38 / 0,38 |

Hệ thống: mức cao nhất mỗi video ở `runs/eval/system_eval_v2_20261016_1529/`.

**Nhận định 32 — hai người đồng ý tuyệt đối "có cần báo hay không", nhưng KHÔNG đồng ý ranh giới Nghi ngờ / Nguy hiểm.**
- Cả 11 video khác nhau đều là **lửa thật** (đốt giấy): Hoàng gọi `danger` (14/14 video lửa), Hân gọi `suspicious` (11/14, chỉ 3
  video lửa to là `danger`). 9 video đèn/đèn cầy: cả hai `safe`. → Định nghĩa "Nghi ngờ = lửa nhỏ chưa lan / Nguy hiểm = cháy
  đang lan" **chưa đủ rõ** với lửa giấy nhỏ trong khay: tiêu chí 5 (kappa 3 mức ≥ 0,6) **chưa đạt**.
- Theo `docs/02` mục 6: phải **viết lại định nghĩa** cho ranh giới Nghi ngờ / Nguy hiểm (vd theo kích thước lửa so với vật,
  có ai kiểm soát, có lan sang vật khác không) rồi **gán lại 14 video lửa** — quá trình này là "annotation audit" đưa vào báo cáo.
- Kappa hệ thống – người phụ thuộc người gán: hệ thống báo Nguy hiểm cho lửa thật nên khớp Hoàng (Tier 2: 0,65 tốt) và lệch
  Hân. Ở 2 mức (có báo hay không) Tier 2 0,60, assoc 0,71, v2 0,38 với cả hai người — chênh lệch do báo nhầm trên đèn cầy/LED.

### Thử sửa luật K4 sau S8 (15/10/2026) — KHÔNG sửa

> Phát lại trên đặc trưng đã lưu (`runs/eval/tier2_tune/features_{tune,eval}.json`), cùng code app, 4 phương án:

| Phương án | Lô tune: lửa → Nguy hiểm | Báo nhầm Nguy hiểm | Lô eval: lửa → Nguy hiểm | `Den_cay` | `dot_lua_ban_ngay` |
|---|---|---|---|---|---|
| **Hiện tại (K4: khói lớn ∧ C rất cao)** | **11/12** | 2/28 | **14/14** | Nguy hiểm | Nguy hiểm |
| Bỏ K4 | 10/12 | 2/28 | 13/14 (sót 03 khói vườn) | **vẫn Nguy hiểm** | Nghi ngờ |
| K4 + đòi khói đang to lên (L) | 10/12 | 2/28 | 14/14 | vẫn Nguy hiểm | Nghi ngờ |
| K4 + đòi hình dạng biến động (H) | 11/12 | 2/28 | 13/14 (sót 03) | vẫn Nguy hiểm | Nguy hiểm |

**Nhận định 29 — K4 không phải nguyên nhân duy nhất của báo nhầm `Den_cay`; giữ K4.**
- Bỏ K4, `Den_cay` vẫn lên Nguy hiểm lúc 17,5 s qua **R11** (vệt lửa đèn: cỡ vừa 3,0%, ổn định H 0,09, không to lên, nhưng
  cả cảnh dao động **C 3,9%**). Cả K4 (lúc 7 s) và R11 đều bắt nguồn từ **C cao do người cử động sát đèn và camera tự chỉnh
  sáng** — đúng rủi ro đã ghi khi thêm R11 (S4) và K4 (S7). Sửa đúng phải là đo C **không tính vùng có người/vật cử động**
  — cần thêm dữ liệu, ngoài phạm vi.
- K4 **có ích trên dữ liệu mới**: bỏ K4 làm sót video eval 03 (khói vườn đêm). Sửa Nhận định 23: báo nhầm `Den_cay` do C
  cao (người cử động) kích hoạt K4 trước, R11 sau — không chỉ do K4.
- Quyết định: **giữ nguyên cấu hình** (không có phương án nào hết báo nhầm `Den_cay` mà không mất đám cháy). Ghi vào hạn chế.

## Bảng nhật ký — Fuzzy vs GBT (Bước 8)

> 15/10/2026 — `scripts/benchmark_fuzzy_vs_gbt.py` → `runs/eval/fuzzy_vs_gbt_20261015_1333.json`. Ba cách chấm điểm vệt
> trên **cùng** 4 đặc trưng (cache `runs/eval/tier2_tune/features_{tune,eval}.json`), cùng tách vệt, cùng chống nhiễu 2 s,
> cùng chốt như app; video-level, chỉ Nguy hiểm tính là báo:
> - **Ngưỡng cứng**: đúng 15 luật của Tier 2 nhưng mỗi tập mờ thành bậc thang 0/1 (cắt ở độ thuộc 0,5).
> - **Logic mờ**: Tier 2 như S8.
> - **GBT**: `GradientBoostingClassifier` (100 cây, sâu 2) học điểm rủi ro từ dữ liệu (nhãn = video có cháy thật, mỗi
>   video trọng số bằng nhau), đầu vào K, H, L, C + chế độ hồng ngoại + vệt khói; cùng ngưỡng 35/70.
> Lô tune: GBT kiểm tra chéo giấu từng nhóm (22 lượt); ngưỡng cứng/logic mờ không học thêm (lạc quan — logic mờ kiểm tra
> chéo: 10/12 · 2/28 · 11/28, Nhận định 24). Lô eval (sau S8): GBT học trên toàn bộ lô tune.

| Phương pháp | Lô tune: lửa → Nguy hiểm | Báo nhầm Nguy hiểm | Báo nhầm Nghi ngờ+ | **Lô eval: lửa → Nguy hiểm** | Nguy hiểm đầu tiên (eval, trung vị) | Giải thích được? |
|---|---|---|---|---|---|---|
| Ngưỡng cứng | 11/12 | 2/28 | 10/28 | 13/14 | 19,7 s | Có (tên luật), nhưng **697 lần không luật nào kích hoạt** (khe giữa các bậc → điểm dự phòng 50) |
| **Logic mờ** | 11/12 (kiểm tra chéo 10/12) | **2/28** | 9/28 (11/28) | **14/14** | **18,7 s** | Có — luật + giá trị đặc trưng; 0 lần không luật nào kích hoạt |
| GBT | 10/12 (kiểm tra chéo) | 4/28 (2 nến màu) | 10/28 | **10/14** | 27,7 s | Không (100 cây) |

Báo nhầm Nguy hiểm theo loại (lô tune, ngưỡng cứng / logic mờ / GBT): đèn dầu cầm tay 2/2/2; nến màu 0/0/2; mọi loại khác 0.
Lô eval có 1 video nhiễu (`Den_cay`): cả 3 đều báo Nguy hiểm. Video lửa eval bị sót — ngưỡng cứng: 07 (giấy cửa bếp, chỉ Nghi ngờ);
GBT: 03 (khói vườn), 09 (giấy vườn), 12, 13 (giấy hồng ngoại trong nhà).

**Nhận định 27 — logic mờ thắng cả ngưỡng cứng lẫn GBT trên dữ liệu mới; GBT học "lối tắt" của dữ liệu tune.**
- **GBT tổng quát kém nhất**: chỉ 10/14 đám cháy eval (logic mờ 14/14), báo nhầm nến nhiều gấp đôi (4/28). Độ quan trọng đặc
  trưng: H 0,44, C 0,35, K chỉ 0,10 — trái ngược số đo T1b (K tách tốt nhất, AUC ≈ 1). Nguyên nhân hợp lý: 10/12 video lửa
  của lô tune quay bằng **điện thoại** (có thể rung tay → H, C cao), nên GBT học "rung = cháy" và bỏ sót lửa quay bằng camera
  cố định, nhất là hồng ngoại. Logic mờ đặt điểm gãy theo **khoảng giá trị** từng nhóm (T1b) nên ít phụ thuộc phân bố này.
- **Ngưỡng cứng gần bằng logic mờ trên lô tune** (luật giống nhau) nhưng sót 1 đám cháy eval và để lại khe: 697 lần đặc
  trưng rơi vào vùng không bậc nào phủ → về điểm dự phòng. Phần "mờ" giúp chuyển tiếp mượt giữa các vùng.
- Với dữ liệu nhỏ (40 video tune), luật thiết kế từ số đo + hàm thuộc mờ an toàn hơn mô hình học máy; GBT sẽ cần nhiều
  video quay bằng camera cố định hơn.
- Giới hạn: 1 cấu hình GBT (không dò siêu tham số); nhãn tick = nhãn video (lửa lúc mới bén cũng tính là "cháy").

---

## Sự cố & cách xử lý

Ghi lại lỗi gặp phải và cách khắc phục — phần này rất hữu ích cho mục "Khó khăn và giải pháp"
trong báo cáo, và giúp bạn không mắc lại lỗi cũ.

| Ngày | Sự cố | Nguyên nhân | Cách xử lý |
|---|---|---|---|
| 15/09/2026 | `UnicodeEncodeError` khi in cảnh báo trong `quantize_int8.py` trên PowerShell | Console Windows mặc định dùng bảng mã `cp1252`, không hiển thị được emoji `⚠️` | Bỏ emoji, thay bằng chuỗi ASCII `[CANH BAO]` trong mọi câu lệnh `print()` |
| 15/09/2026 | Quantize INT8 làm MobileNetV3-Small mất hoàn toàn độ chính xác (recall ~0.005) | Kiến trúc dùng nhiều h-swish/h-sigmoid/Squeeze-Excitation — khó quantize hậu-huấn-luyện, đã thử cả dynamic, dynamic+per-channel, static đều vỡ như nhau | Xác nhận không phải lỗi code (CNN tự thiết kế quantize bình thường) — kết luận giữ FP32 cho model này, ghi nhận là hạn chế kiến trúc, không cố sửa thêm |
| 27/10/2026 | Lần đánh giá S8 phần nhiễu (16/10) chấm 2/8 video nhiễu mới là An toàn dù **không đọc được khung nào** (`duration_s = 0`) | 2 video `den_cay_hong_ngoai3.mp4`, `den_cay_mau_20261016_002327.mp4` không đọc được lúc chạy (17/10 được đổi tên vì đặt nhầm chéo — bảng `RENAMED` trong `compute_kappa.py`); `tier2_demo.frames` trả 0 khung mà không báo lỗi → bộ quyết định giữ mức An toàn | Chạy lại lô eval với cấu hình không đổi — mục "Sửa sau đánh giá" bên dưới. Nên cho `evaluate_system.py` báo lỗi khi một video có 0 khung (chưa sửa) |

---

## Sửa sau đánh giá — lô eval đọc thiếu 2 video nhiễu (27/10/2026)

> Phát hiện khi đối chiếu slide Review 2 với `runs/eval/system_eval_v2_20261016_1529/videos.csv`: 2/8 video nhiễu mới có
> `duration_s = 0.0` ở cả 4 bộ quyết định nhưng vẫn được tính là An toàn (xem bảng "Sự cố" ở trên). **Không đổi cấu hình,
> không chỉnh ngưỡng** — chỉ chạy lại để đọc đúng video, nên không vi phạm quy tắc "lô eval chạy 1 lần".
> `evaluate_system.py --split eval --deciders simple,assoc,tier2 --tag sua_doc_file` →
> `runs/eval/system_eval_sua_doc_file_20261027_1806/` (đủ 23 video, không video nào 0 giây). v2 1.0 không chạy lại được
> (gói đã lên 1.1); các lần chạy v2 1.1 (19/10, 21/10) đã đọc đủ 8 video nên số của chúng giữ nguyên.

**Kiểm tra tái lập:** phần **lửa** khớp tuyệt đối lần 16/10 (simple 12/14, assoc 14/14, tier2 14/14; báo đầu tiên 1,0 / 2,7 /
7,5 s; Nguy hiểm đầu tiên 6,3 / 2,7 / 18,7 s) → khác biệt chỉ đến từ 2 video bị đọc thiếu.

Hai video được chạy lại (mức cao nhất, Nguy hiểm đầu tiên):

| Video | simple | assoc | tier2 |
|---|---|---|---|
| `den_cay_hong_ngoai_3.mp4` (đèn cầy, hồng ngoại) | Nghi ngờ | **Nguy hiểm** (16,7 s) | Nghi ngờ |
| `den_cay_mau.mp4` (đèn cầy, màu) | **Nguy hiểm** (22,5 s) | **Nguy hiểm** (13,3 s) | **Nguy hiểm** (92,3 s) |

Số chính thức thay cho bảng "S8 — PHẦN NHIỄU" (chỉ Nguy hiểm tính là báo):

| | simple | assoc (AAIML) | **tier2** | v2 1.0 |
|---|---|---|---|---|
| 8 nhiễu mới — báo nhầm Nguy hiểm | 1/8 → **2/8** | 2/8 → **4/8** | 1/8 → **2/8** | ≥ 3/8 (2 video chưa đọc) |
| 8 nhiễu mới — báo nhầm Nghi ngờ+ | 3/8 → **5/8** | 2/8 → **4/8** | 3/8 → **5/8** | ≥ 5/8 |
| 9 nhiễu eval — báo nhầm Nguy hiểm | 2/9 → **3/9** | 3/9 → **5/9** | 2/9 → **3/9** | ≥ 4/9 |
| F1 (23 video) | 0,86 → **0,83** | 0,90 → **0,85** | 0,93 → **0,90** | ≤ 0,84 |

Báo nhầm Nguy hiểm của tier2 trên nhiễu mới: `den_cay_hong_ngoai` (K4, 42 s) và `den_cay_mau` (92,3 s, vệt lửa cỡ vừa 2,3%,
hình dạng ổn định); cả hai đều là đèn cầy. LED đỏ và đèn flash không lên Nguy hiểm. F1 của v2 1.1: nhịp nhóm 0,76; quét 1 s 0,79;
quét 1 s + ngưỡng 0,10 là 0,73.

**Cohen's kappa hệ thống – người, tính lại** (`compute_kappa.py --fix "Hoàng:V06=safe" --system <thư mục>`; kappa người – người
không đổi: 0,38 / 1,00):

| | Hoàng 3 mức | Hân 3 mức | 2 mức (cả hai) |
|---|---|---|---|
| tier2 | 0,65 → **0,48** | 0,17 → **0,06** | 0,60 → **0,38** |
| assoc | 0,71 → **0,49** | 0,24 → **0,16** | 0,71 → **0,49** |
| simple | 0,52 → **0,37** | 0,25 → **0,14** | 0,60 → **0,38** |
| v2 1.1, quét 1 s (`system_eval_v2_rt_conf003_20261021_2231`) | **0,19** | **0,04** | **0,13** |

**Nhận định 34 — sửa lỗi đọc file làm báo nhầm Nguy hiểm của Tier 2 trên nhiễu mới tăng từ 1/8 lên 2/8; Tier 2 vẫn có F1 cao nhất.**
- Tier 2 bằng `simple` về báo nhầm (2/8, 3/9) nhưng bắt đủ 14/14 lửa (simple 12/14). Nó báo nhầm ít bằng **một nửa** cách AAIML
  (2/8 so với 4/8) và ít hơn v2 1.1 (5–6/8). F1: tier2 0,90 > assoc 0,85 > simple 0,83 > v2 1.1 0,73–0,79.
- Toàn bộ báo nhầm Nguy hiểm còn lại của Tier 2 trên lô eval là **đèn dầu / đèn cầy** (3/3: `Den_cay`, `den_cay_hong_ngoai`, `den_cay_mau`).
  Đây là điểm yếu chính cần nêu khi bảo vệ. Hướng sửa vẫn như Nhận định 29: đo C bỏ vùng có người cử động; thêm ngữ cảnh "nguồn lửa hợp lệ".
- **Sửa Nhận định 30:** "Tier 2 báo nhầm 1/8" → **2/8**. **Sửa Nhận định 31:** trong 3 video đổi từ bản 1.0 sang 1.1, có 2 video
  (`_hong_ngoai_3`, `den_cay_mau`) bản 1.0 **chưa từng đọc** → chỉ `den_cay_hong_ngoai2` (Nghi ngờ → Nguy hiểm) là bằng chứng 1.1 kém
  hơn 1.0; kết luận "1.1 báo nhầm nhiều hơn hẳn" không còn đủ cơ sở.
- Kappa hệ thống – người giảm ở mọi bộ (2 mức: tier2 0,38) vì cả hai người gán đều cho đèn cầy là An toàn. Tiêu chí 5 vẫn chưa đạt.
- App so với đánh giá offline trên `den_cay_hong_ngoai2` (`firewatch.db`): 3 lần chạy lên Nguy hiểm (#57, #61 dùng `yolov8n_night_v2`;
  #63 dùng `yolov8n_night_v1-2`) đều dùng **model YOLO khác** model đã đánh giá; lần chạy với `yolov8n_640_ep50_aug-default-2` (#62)
  ra **An toàn**, khớp offline. Cả 4 lần xử lý 906 khung / 60,3 s = 15 khung/giây (video 15 fps, bước `round(15/20)` = 1) → khác biệt
  do model, **không** do `worker.target_fps`. (Sửa lại một kết luận sai ghi trước đó cùng ngày.)

---

## App FireWatch — giao diện mới + sửa logic cảnh báo (Chat B, 12/11/2026)

Nhánh `feature/ui-redesign` (tách từ `Hoang`). Spec: `docs/superpowers/specs/2026-11-11-ui-redesign-design.md`.

**Đã đổi**
- Giao diện viết lại bằng React + TypeScript + Tailwind (`web/ui/`), bản build commit ở `src/firesmoke/server/static/app/`
  (phục vụ ở `/`; giao diện cũ ở `/legacy`). Màu brand `#94C7DC` không dùng cho mức cảnh báo; mức có icon + chữ, ≥ 4,5:1.
- B1 `decision/latch.py` (vùng chung — đã báo A trong `CONTRACT.md` mục 4): giữ Nghi ngờ không còn bị kéo dài bởi box mà
  bộ bên trong kết luận An toàn.
- B3 `decision/v2_remote.py`: khung đầu An toàn không tính là "đổi mức" (bớt 1 sự kiện "safe" thừa mỗi lần chạy).
- B4 `app/worker.py`: lệnh điều khiển xếp hàng `control-*.json` thay cho 1 file `control.json` (ack + stop gần nhau không mất lệnh).
- B5 `server/api.py`: `/api/status` thêm `heartbeat_age`, `stale` (> 3 s, trừ lúc đang kết nối/dò camera).
- B8 `app/worker.py`: màu dải mức/box trên khung video theo bảng màu mới; box khói `#E0E0E0` (không trùng brand).
- `tests/conftest.py`: bỏ qua 2 script demo (`test_gate_edgegate.py`, `test_edge_gate_color_mask.py`) chạy webcam/cửa sổ lúc
  import → trước đây làm pytest treo.

**Số đo**
| | Trước | Sau |
|---|---|---|
| pytest (`.venv`) | treo (không ra kết quả) → 295 passed sau khi bỏ 2 script demo | **310 passed**, 1 warning, ~17 s |
| Test giao diện (vitest) | không có | **182 passed** |
| Lần chạy thật #124 (`DATA/positives/real_fire/14_burn_trash.mp4`, FireWatch tier2, Telegram tắt) | — | ~40 s, mức cao nhất **Nguy hiểm**, 2 sự kiện, hiện đúng ở Lịch sử |

**Còn dang dở / lưu ý**
- Engine v2 khi kiểm thử video: nhãn "Dữ liệu cũ" có thể hiện 15–60 s lúc máy chủ v2 nạp model (chưa có khung đầu).
- `alert/manager.py` vẫn là khung `NotImplementedError`; Telegram chưa báo khi hạ Nghi ngờ → An toàn.

---

## App FireWatch — Nâng cấp UI Showcase & Báo động toàn màn hình (Chat B, 12/11/2026)

Nhánh `feature/ui-redesign`. Spec: `docs/superpowers/specs/2026-11-12-ui-showcase-features-design.md`.

**Đã hoàn thành:**
- Trang Tổng quan (`#/overview`): thẻ trạng thái `StatusHero` (tương phản cao, hỗ trợ "Nguy hiểm (đã chốt) · Mất camera"), camera trực tiếp thu nhỏ, 4 thẻ chỉ số 24 giờ, dải thời gian 24 giờ SVG (`DayTimeline`), lưới 6 ảnh sự kiện mới nhất (`EventGrid`).
- Trang Mô hình (`#/models`): hiển thị toàn bộ model YOLO kèm thanh ngang recall lửa/khói theo từng tập kiểm thử (Ảnh màu, Ảnh xám, Hồng ngoại thật, D-Fire) và danh sách động cơ suy luận (Inference Engines).
- Tab Giám sát & Kiểm thử: dải mức 10 phút SVG (`LevelTimeline`), biểu đồ sóng tỉ lệ lửa/khói 2 đường SVG (`RatioChart`), sơ đồ luồng Cascaded Edge AI (`PipelineDiagram`) hiển thị độ trễ từng tầng thời gian thực.
- Báo động khẩn cấp (`AlarmOverlay`): tự động mở modal cảnh báo toàn màn hình khi có nguy cơ cháy nổ kèm hình ảnh camera, lý do và nút xác nhận an toàn (Ack); viền đỏ chu vi màn hình (`DangerViewportBorder`).
- Chế độ Trình chiếu (`#/tv`): giao diện Dark mode không sidebar tối ưu cho màn hình lớn của phòng điều hành hoặc máy chiếu bảo vệ đồ án, kèm đồng hồ số và bảng telemetry 4 chỉ số.
- Backend: `/api/status` bổ sung khối `frame` (thông số từng tầng); bổ sung endpoint `GET /api/events`.

**Số đo kiểm thử:**
- vitest: **275 passed** (37 test suites), 0 lỗi.
- pytest: **50 passed** (app API & store worker), 0 lỗi.
- Kiểm định độ tương phản: **46 passed** (đạt chuẩn WCAG 2.1 AA/AAA trên cả 2 theme).
- TypeScript & ESLint: **0 lỗi, 0 cảnh báo**.


## 27/11/2026 tối — Tăng fps khi thử video / camera (hệ thống nhóm v2) + thanh tua video

**Nguyên nhân chậm (đo bằng cProfile trên gói GSc-V8b, video cháy 09, Tier 3 làm mới 1 s như app):** 7,8 khung/s, 129 ms/khung.
Tier 2 của gói tốn ~40 % chỉ vì `work.max(axis=2)` / `work.min(axis=2)` của numpy (rút gọn trên trục màu dài 3, ảnh 640×1138);
Tier 3 dựng bản đồ đồ vật ~38 % (344 ms/lần, mỗi giây khi có lửa).

**Đã làm:**
- Gói (pipeline_v2 → `E:/firesmoke_deploy_GScV8b_2711b`): max/min theo kênh bằng `cv2.max/cv2.min` + chọn nhãn CLIP bằng 1 phép index.
  Tương đương toán học; kiểm định theo AUTO2 PROTOCOL "Bổ sung 27/11 — tăng tốc": 87/87 video DEV + clip giống hệt toàn bộ JSON (mọi vết, điểm rủi ro).
- App: `decision/v2_remote.needs_restart` so cả thư mục gói (trước đây đổi `package_dir` KHÔNG khởi động lại máy chủ → app vẫn chạy gói 25/11).
- App: thanh **tua video** ở tab Kiểm thử video (`POST /api/runs/{id}/seek`, lệnh `seek` cho worker, `RtspClient.seek`). Tua = nhảy tới giây t
  và ĐẶT LẠI trạng thái phát hiện (Tier 0, vệt, bản đồ đồ vật, mức chốt); chỉ file video (RTSP / webcam / giám sát trực tiếp: không tua).

**Số đo (RTX 3060):**
| | Trước | Sau |
|---|---|---|
| Gói chạy riêng, video cháy 09 | 7,8 khung/s | **12,8** |
| Gói chạy riêng, khói nấu ăn / FIRESENSE yên tĩnh | 21,7 / 23,4 | **32,1 / 41,4** |
| App FireWatch, video cháy 09 (máy chủ đã nạp) | 7,64 (#36) | **11,21** (#38); sự kiện giống hệt: Nghi ngờ 1,3 s, Nguy hiểm 5,5 s |
| App, FIRESENSE yên tĩnh | 23,1 | ~35–41 (#39, #40) |

Tua thử thật (#39): bấm tua 60 s lúc đang ở 10,7 s → 1,5 s sau trạng thái t = 63,1 s, chạy tiếp bình thường.

**Kiểm thử:** pytest **331 passed**; vitest **279 passed**; typecheck + eslint 0 lỗi; pipeline_v2 78/78; gói 24/24.
**Còn lại (chưa làm, cần người dùng quyết):** với lửa, Tier 3 chiếm ~57 % thời gian (312 ms/lần/giây) → muốn ~20 khung/s khi có lửa phải chạy Tier 3
ở luồng nền (bản đồ đồ vật dùng kết quả trễ ~0,3 s) hoặc giãn nhịp Tier 3 — đổi kết quả, phải kiểm DEV theo giao thức.
