# Protocol dữ liệu & gán nhãn (GĐ1-W2)

Bạn tự điền các phần đánh dấu ✍️ sau khi khảo sát dữ liệu ở Bước 1.

## 1. Ba nguồn dữ liệu đang dùng (đã loại MS-FSDB khỏi kế hoạch)

| # | Nguồn | Vai trò | Trạng thái |
|---|---|---|---|
| 1 | Zenodo 15826133 — Indoor Fire Smoke | Nguồn chính, ảnh **trong nhà** sát bối cảnh đồ án | ✅ đã tải + xác minh nhãn |
| 2 | gaia-solutions-on-demand/DFireDataset | Ảnh nền + tăng số lượng | ✅ đã tải + xác minh nhãn (⚠️ mã lớp ngược, đã sửa `class_map`) |
| 3 | PengBo0/Home-fire-dataset | Cháy trong nhà — ưu tiên cho **test set** | ✅ đã tải + xác minh nhãn |


> **Vì sao loại MS-FSDB:** giấy phép chưa rõ ràng, ảnh phải tải tay qua Google Drive (bị chặn
> tải bằng lệnh), và 3 nguồn còn lại đã đủ 33.055 ảnh + 9.973 ảnh nền cho phạm vi đồ án.
> Quyết định này ghi lại trong `configs/datasets.yaml` (block `ms_fsdb`, `status: LOAI_BO`) —
> nếu hội đồng hỏi "sao chỉ dùng 3/4 bộ đã chọn ban đầu", đây là câu trả lời có căn cứ.

## 1b. Bài báo gắn với từng bộ dữ liệu và điều rút ra (tra cứu 22/09/2026)

Khi dùng dữ liệu của ai thì trích bài công bố của người đó, không chỉ trích link GitHub. Hai trong
ba bộ có bài báo đi kèm.

| Bộ | Bài công bố | Họ làm gì | Kết quả họ báo cáo | Nhóm rút ra |
|---|---|---|---|---|
| D-Fire | de Venâncio, Lisboa, Barbosa (2022). *An automatic fire detection system based on deep convolutional neural networks for low-power, resource-constrained devices.* Neural Computing and Applications, 34, 15349–15368. | Huấn luyện mạng phát hiện rồi cắt tỉa các bộ lọc tích chập ít quan trọng | Giảm tới 83,60% chi phí tính toán và 83,86% bộ nhớ mà không giảm hiệu năng; chạy thử trên Raspberry Pi 4 | Mô hình nhẹ vẫn đủ dùng, củng cố lựa chọn YOLOv8n chạy CPU |
| D-Fire | de Venâncio, Campos, Rezende, Lisboa, Barbosa (2023). *A hybrid method for fire detection based on spatial and temporal patterns.* Neural Computing and Applications, 35(13), 9349–9361. | YOLOv5s nối với hai kỹ thuật thời gian trên 30 khung: TPT (độ bền vững) và AVT (biến thiên diện tích vùng phát hiện) | Giảm tỉ lệ báo nhầm mà không ảnh hưởng đáng kể tới tỉ lệ phát hiện đúng hay thời gian xử lý | Tầng thời gian là hướng đúng. **Nhưng ý tưởng nối tầng không gian với tầng thời gian đã có trước** — xem cảnh báo bên dưới |
| Home-fire | Peng, Kim (2025). *YOLO-HF: Early Detection of Home Fires Using YOLO.* IEEE Access, 13, 79451–79466. DOI 10.1109/ACCESS.2025.3566907. | YOLOv5s thêm cơ chế chú ý kênh PBCA và lấy mẫu SPD để giữ chi tiết lửa nhỏ, khói sớm | Recall +4,6%, mAP50 +2,8%, mAP50-95 +4,2% so với các mô hình hiện có | Lửa nhỏ cần giữ chi tiết ảnh → thử tăng `imgsz` lên 960 trước |
| Indoor Fire Smoke | Không có bài báo. Chỉ có bản ghi Zenodo: Arya Krisna Putra (Binus University), 29/03/2025, CC-BY-4.0, DOI 10.5281/zenodo.15826133. | — | — | Chỉ dùng số liệu nhóm tự khảo sát ở mục 2 |

> ⚠️ **Cảnh báo cho phần "Đóng góp" của báo cáo.** `docs/06_literature_review.md` mục 5 viết
> "không bài nào dùng tốc độ lan rộng làm tiêu chí phân biệt". Bài de Venâncio 2023 ở trên (chính
> nhóm tạo ra D-Fire) đã có kỹ thuật AVT theo dõi biến thiên diện tích vùng phát hiện qua các khung
> hình, và TPT theo dõi độ bền vững. Câu đó **không còn đứng được**. Điểm khác của đồ án cần nói là:
> thêm tần số nhấp nháy, gộp ba đặc trưng bằng suy diễn mờ ra ba mức có giải thích (thay vì luật cứng
> có/không), có tầng lọc rẻ phía trước, bộ nhiễu trong nhà Việt Nam, và đánh giá riêng ban đêm hồng ngoại.
> Nên đọc toàn văn bài này trước khi viết báo cáo cuối.

> ⚠️ **Đừng nhầm bộ Indoor Fire Smoke với bộ "Indoor FS".** Bài Sozol, Mondal, Thamrin (2025),
> *Indoor fire and smoke detection based on optimized YOLOv5*, PLOS One, cũng dùng 5.000 ảnh trong nhà
> và đạt mAP@0.5 = 92,1%. Nhưng dữ liệu của họ đặt trên HuggingFace (`shahriar-5/IFireSmoke`), chia
> 80/10/10 với 5.931 đối tượng — khác bản ghi Zenodo nhóm đang dùng (chia 70/15/15). Không được lấy
> con số 92,1% làm mốc so sánh cho bộ của nhóm.

Danh mục trích dẫn đầy đủ kèm DOI và BibTeX: `docs/16_tai_lieu_tham_khao.md`.

Nguồn đã tra: [D-Fire GitHub](https://github.com/gaia-solutions-on-demand/DFireDataset) ·
[bài D-Fire 2022](https://link.springer.com/article/10.1007/s00521-022-07467-z) ·
[bài hybrid 2023](https://link.springer.com/article/10.1007/s00521-023-08260-2) ·
[mã nguồn AVT/TPT](https://github.com/pedbrgs/Fire-Detection) ·
[Home-fire GitHub](https://github.com/PengBo0/Home-fire-dataset) ·
[YOLO-HF, IEEE Xplore](https://ieeexplore.ieee.org/document/10985749/) ·
[Zenodo 15826133](https://zenodo.org/records/15826133) ·
[bài PLOS One 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC12040180/)

## 2. Bảng khảo sát (đã điền — chạy bằng `scripts/inspect_dataset.py`)

| Nguồn | Số ảnh | Box fire | Box smoke | Ảnh nền | Trong nhà / Ngoài trời | Ghi chú |
|---|---|---|---|---|---|---|
| Indoor Fire Smoke | 5.000 | 3.592 | 3.343 | **0** | chủ yếu trong nhà | Không có ảnh nền nào |
| Home-fire | 6.500 | 4.838 | 3.140 | 135 | hỗn hợp | Có cả cảnh dàn dựng ngoài trời |
| D-Fire | 21.527 | 14.692 | 11.865 | **9.838** | hỗn hợp, thiên ngoài trời | ⚠️ mã lớp **ngược**; chỉ có train/test |
| **Tổng dùng được** | **33.027** | **23.122** | **18.348** | **9.973** | | |

**Nhận xét rút ra:**
- Bộ Zenodo **không có ảnh nền nào** → một mình nó không dạy được model "cái gì KHÔNG phải lửa".
- D-Fire có **9.838 ảnh nền** → giá trị lớn nhất của bộ này, nhưng ảnh nền chủ yếu là cảnh
  ngoài trời (sườn đồi, toàn cảnh thành phố) — dạy được "cảnh ngoài trời không cháy" chứ
  chưa dạy được "phòng khách có đèn đỏ không cháy". Khoảng trống đó chỉ video tự quay lấp được.
- Home-fire có ảnh dàn dựng (nhà búp bê đốt ngoài trời) lẫn cảnh trong nhà thật → nên **lọc thủ công**
  trước khi đưa vào test set, vì test set phải phản ánh đúng điều kiện triển khai.

## 3. Xác định class_map ⚠️ QUAN TRỌNG

`data/raw/indoor_fire_smoke/data.yaml` ghi `names: ['0','1']` — không nói lớp nào là gì.

**Cách xác định:** chạy `python scripts/inspect_dataset.py --dataset <tên>` → script vẽ box lên ảnh
và tách riêng ảnh *chỉ có lớp 0* / *chỉ có lớp 1* / *có cả hai*. Mở `logs/inspect/<tên>/` nhìn bằng mắt.
Ảnh có **cả hai lớp** là bằng chứng chắc chắn nhất vì thấy được cả hai màu box trong cùng một cảnh.

| Bộ | Lớp `0` | Lớp `1` | Trạng thái |
|---|---|---|---|
| Indoor Fire Smoke | **fire** | **smoke** | ✅ đã xác minh |
| Home-fire | **fire** | **smoke** | ✅ đã xác minh |
| **D-Fire** | **smoke** | **fire** | ✅ đã xác minh — ⚠️ **NGƯỢC** |

> ⚠️ **Đây chính là cái bẫy đã cảnh báo, và nó có thật.** D-Fire đánh số ngược với hai bộ kia.
> Nếu gộp thẳng bốn bộ mà không đổi mã lớp, toàn bộ 21.527 ảnh của D-Fire sẽ vào tập huấn luyện
> với nhãn lộn ngược — mô hình học lửa thành khói và ngược lại. Đây là loại lỗi **không báo lỗi
> gì cả**, chỉ làm kết quả kém đi một cách khó hiểu.
>
> Đáng đưa vào báo cáo: nó cho thấy bước kiểm chứng nhãn không phải thủ tục hình thức.

**D-Fire được xác minh bằng hai cách độc lập:**

1. **Đếm số liệu** — số ảnh đơn lớp khớp chính xác tài liệu tác giả:

   | Nhóm | Script đếm được | README tác giả |
   |---|---|---|
   | Chỉ lớp `0` | 5.867 | "Only smoke: 5,867" |
   | Chỉ lớp `1` | 1.164 | "Only fire: 1,164" |
   | Cả hai lớp | 4.658 | "Fire and smoke: 4,658" |
   | Ảnh nền | 9.838 | "None: 9,838" |

2. **Nhìn bằng mắt** — ảnh có cả hai lớp: khung lớp `0` trùm cột khói, khung lớp `1` trùm lõi
   lửa sáng nằm bên trong. Rõ ràng lớp `0` là khói.

> 💡 Vì mỗi bộ đánh số một kiểu, `scripts/inspect_dataset.py` tô màu theo **tên lớp** chứ không
> theo mã số: lửa luôn đỏ, khói luôn xanh ở mọi bộ. Nếu tô theo mã số thì cùng một màu lại mang
> ý nghĩa khác nhau giữa các bộ, rất dễ nhầm khi đối chiếu.

> Nếu map sai, model sẽ học ngược nhãn và mọi kết quả về sau đều vô nghĩa.
> Đây là lỗi rất hay gặp khi gộp nhiều dataset khác nguồn.

## 4. Quy tắc chia train / val / test

| Tham số | Giá trị | Lý do |
|---|---|---|
| Tỉ lệ | 70 / 15 / 15 | ✍️ |
| Seed | 42 | Để tái lập được kết quả |
| Nguyên tắc | Không để cùng một ảnh (hoặc các khung hình cắt từ cùng một video) nằm ở 2 split | Tránh rò rỉ dữ liệu làm kết quả test ảo cao |

> ⚠️ Nhiều dataset cháy được cắt từ video: hàng chục ảnh gần như giống hệt nhau.
> Nếu chia ngẫu nhiên theo ảnh, các khung hình gần nhau sẽ rơi vào cả train lẫn test → test cao giả tạo.
> Cân nhắc chia theo **video/nhóm ảnh** thay vì theo từng ảnh. Ghi rõ cách bạn xử lý: ✍️

## 4b. ⚠️ Phát hiện quan trọng: dataset gán nhãn hơi nước & nhang là "smoke"

Khi vẽ bbox lên ảnh bộ Zenodo (`logs/inspect/indoor_fire_smoke/`) phát hiện:

- Ảnh **máy khuếch tán tinh dầu / máy phun sương** — luồng hơi nước được gán nhãn `smoke`
- Ảnh **nhang/hương trong nhà** — làn khói mỏng được gán nhãn `smoke`
- Bộ Home-fire cũng có ảnh trong nhà kiểu Á Đông, khói nhang gán `smoke`

**Đây chính là các nguồn nhiễu mà đồ án đặt mục tiêu KHÔNG báo động.** Nhưng dữ liệu train
lại gán chúng là dương tính.

### Vì sao điều này KHÔNG phải là lỗi cần sửa

Nhãn của dataset đúng theo nghĩa đen: đó *thật sự* là khói/hơi. Nhiệm vụ của Tier 1 (YOLO) là
**phát hiện có khói ở đâu**, không phải phán xét khói đó nguy hiểm hay không. Việc kết luận
"nhang → an toàn" thuộc về Tier 2 dựa trên động học thời gian.

Thực tế đây là **bằng chứng ủng hộ kiến trúc 3 tầng**: nếu chỉ dùng YOLO, hệ thống chắc chắn
báo động với nhang và máy phun sương — vì nó được dạy đúng như vậy. Dùng làm lập luận trong báo cáo.

### ⚠️ Rủi ro phải tránh

**Đừng gán ảnh nhang/hơi nước của mình thành ảnh nền (nhãn rỗng) khi train chung với các bộ này.**
Sẽ tạo ra **mâu thuẫn nhãn**: cùng một hiện tượng, dataset công khai bảo "có khói" còn dữ liệu
của bạn bảo "không có gì". Model học từ hai tín hiệu ngược nhau sẽ kém đi ở cả hai phía —
vừa bỏ sót khói thật, vừa vẫn báo nhầm nhang.

Cách xử lý đúng: video nhiễu tự quay dùng cho **Tier 2 và tập đánh giá**, không trộn vào tập
train của YOLO dưới dạng ảnh nền. Ảnh nền cho YOLO nên lấy từ **cảnh không có khói/lửa gì cả**
(phòng trống, tường, đồ đạc) — D-Fire có sẵn 9.838 ảnh loại này.

### Ghi chú thêm

Một số ảnh trong bộ Zenodo có **watermark của kho ảnh thương mại** (nhìn thấy chữ "shutterstock").
Nên nêu trong báo cáo phần hạn chế dữ liệu: bộ này gộp ảnh nhiều nguồn, chất lượng và giấy phép
không đồng nhất.

---

## 5. Dữ liệu nhiễu tự thu thập (hard negatives)

Đây là phần **đóng góp riêng** của đồ án — dataset công khai không có. Tự quay bằng chính camera EZVIZ.

| Loại nhiễu | Thư mục | Số video tối thiểu | Đã quay |
|---|---|---|---|
| Nhang bàn thờ | `data/hard_negatives/incense_altar/` | 5 | ⬜ |
| Đèn LED đỏ | `data/hard_negatives/red_led_light/` | 5 | ⬜ |
| Nắng rọi qua rèm | `data/hard_negatives/sunlight_curtain/` | 5 | ⬜ |
| Khói bếp nấu ăn | `data/hard_negatives/cooking_smoke/` | 5 | ⬜ |
| Hơi nước | `data/hard_negatives/water_vapor/` | 5 | ⬜ |
| **Lửa thật (đối chứng)** | `data/positives/real_fire/` | 5 | ⬜ |

**Lưu ý khi quay:**
- Quay đúng bằng camera sẽ dùng thật, đúng góc đặt thật → dữ liệu mới phản ánh điều kiện triển khai.
- Mỗi video tối thiểu 30 giây (Tier 2 cần vài giây để tính đặc trưng thời gian).
- Quay cả ban ngày và ban đêm (ban đêm camera chuyển hồng ngoại, ảnh khác hẳn).
- Video lửa thật: đốt an toàn (nến, giấy trong chậu kim loại, có nước gần bên), **không tự đốt lớn**.

## 6. Gán nhãn 3 mức Safe / Suspicious / Danger (GĐ1-W2)

YOLO chỉ cần nhãn bbox fire/smoke. Nhưng để đánh giá Tier 2 và tính Cohen's kappa,
cần nhãn **mức nguy hiểm cho từng đoạn video**.

Định nghĩa (bạn chốt lại và ghi rõ — hội đồng sẽ hỏi "căn cứ nào để gọi là Nghi ngờ?"):

| Mức | Định nghĩa ✍️ | Ví dụ |
|---|---|---|
| **Safe** | Không có cháy, hoặc có nguồn nhiệt/ánh sáng nhưng được kiểm soát | Nhang, đèn LED, nắng rèm, hơi nước |
| **Suspicious** | Có dấu hiệu bất thường nhưng chưa đủ khẳng định | Khói bếp nhiều bất thường, lửa nhỏ chưa lan |
| **Danger** | Cháy thật, đang lan rộng | Lửa lan trên vật liệu dễ cháy |

**Cách gán nhãn:** mỗi video chia thành các đoạn (ví dụ mỗi 5 giây) và gán 1 mức cho từng đoạn.
File nhãn: `data/eval/manifest.csv` với các cột `video_path, start_sec, end_sec, level, category`.

**Để tính Cohen's kappa cần ≥ 2 người gán nhãn độc lập** trên cùng tập video (bạn + 1 bạn cùng lớp),
rồi đo mức đồng thuận. Nếu kappa giữa 2 người thấp → định nghĩa 3 mức của bạn chưa đủ rõ, phải sửa
định nghĩa rồi gán lại. Ghi lại quá trình này, đó là phần *annotation audit* trong GĐ4-W8.

## 7. Tăng cường dữ liệu (augmentation) — GĐ2-W3

Chọn phép biến đổi **phù hợp bối cảnh thật**, không dùng bừa:

| Phép biến đổi | Nên dùng? | Lý do ✍️ |
|---|---|---|
| Lật ngang | Có | Lửa có thể xuất hiện bên trái hoặc phải |
| Lật dọc | **Không** | Lửa luôn bốc lên trên — lật dọc tạo ảnh phi thực tế |
| Đổi độ sáng/tương phản | Có | Mô phỏng ngày/đêm, đèn bật/tắt |
| Đổi màu (hue) mạnh | Cân nhắc | Màu là đặc trưng chính của lửa, đổi mạnh sẽ phá đặc trưng |
| Xoay nhẹ (±10°) | Có | Camera có thể lệch |
| Mosaic (mặc định của YOLO) | Có | Tăng đa dạng ngữ cảnh |
| Làm mờ / thêm nhiễu | Có | Mô phỏng camera dân dụng chất lượng thấp, thiếu sáng |
