# Kịch bản thuyết trình chi tiết — Review 2 (bản 17 trang, cấu trúc mới)

> Dùng cho `docs/review2/review2_VI.html` (bản PDF cùng thứ tự, cùng số trang). Mọi con số lấy từ `docs/04_experiment_log.md` (Nhận định 16–34);
> số kết quả là **số đã sửa ngày 27/10**. Bản 29/10/2026. Slide mới so với bản trước: 3 (Pipeline baseline 2025, dựng từ các bài báo 2025), 10 (So sánh model, thay slide tune), 4 (Pipeline đề xuất của nhóm),
> 5 (Chuẩn bị dữ liệu); slide 9 gộp luật mờ + chốt cảnh báo; slide 13 có thêm kết quả v2; slide 16 (Giải quyết được gì).

## Cách đọc kịch bản này

- **Lời nói** là câu nói gần nguyên văn — không cần thuộc từng chữ, nhưng nên giữ đúng con số và thứ tự ý.
- `[chỉ: ...]` là chỗ chỉ tay / con trỏ trên slide. Với slide sơ đồ, luôn đi theo mũi tên **trái → phải, trên → dưới**.
- **Nhấn mạnh** là câu nói chậm lại, nhìn hội đồng.
- **Nếu bị hỏi ngay** là câu trả lời 1–2 câu khi hội đồng ngắt lời giữa chừng. Câu hỏi dài hơn → bảng hỏi đáp cuối file.
- Slide đã bỏ đường dẫn code: không cần đọc tên hàm / file. Nếu hội đồng hỏi, trả lời bằng tên khối trên sơ đồ.

## Phân công và thời gian

| Slide | Nội dung | Người | Thời lượng |
|---|---|---|---|
| 1 | Bìa | Hân | 0:40 |
| 2 | Tiến độ từ Review 1 | Hân | 1:00 |
| 3 | Pipeline baseline (2025) | Hân | 1:30 |
| 4 | Pipeline đề xuất của nhóm | Hân | 1:40 |
| 5 | Chuẩn bị dữ liệu | Hân | 1:40 |
| 6 | Đặc trưng cũ không đạt | Cường | 1:20 |
| 7 | Bám vệt từng nguồn sáng | Cường | 1:10 |
| 8 | Bốn đặc trưng mỗi vệt | Cường | 1:30 |
| 9 | Luật mờ và chốt cảnh báo | Cường | 2:10 |
| 10 | So sánh model | Cường | 1:40 |
| 11 | Kết quả trên video mới | Cường | 1:40 |
| 12 | Vì sao chọn logic mờ | Hoàng | 1:10 |
| 13 | Ngữ cảnh vật thể (v2) | Hoàng | 1:40 |
| 14 | Ban đêm và hồng ngoại | Hoàng | 1:15 |
| 15 | Ứng dụng FireWatch | Hoàng | 1:20 |
| 16 | Giải quyết được gì | Hoàng | 1:30 |
| 17 | Tổng kết và cảm ơn | Hoàng | 0:50 |
| | **Tổng** | Hân 6:30 · Cường 9:30 · Hoàng 7:45 | **~23:45** |

**Nếu bị giới hạn 15 phút**, rút theo thứ tự: slide 7 (một câu: "mỗi nến, đèn, đám cháy là một vệt riêng, chớp 1–2 khung không bao giờ
được xác nhận"), slide 10 (một câu: "YOLOv8n nhanh nhất, tốt nhất trên ảnh màu; night_v2 bắt khói đêm tốt hơn nhưng lửa kém hơn nên không chọn"), slide 12 (một câu: "học máy chỉ bắt 10/14"), slide 13
(chỉ nói "Tier 3 chạy trong v2, chưa ghép vào Tier 2" và kết quả 13/14, 5/8), slide 5 (chỉ nói hai làn: ảnh để huấn luyện, video để đánh giá, chia theo video).

**Trước buổi review:** mỗi người tập riêng phần mình 2 lần có bấm giờ; tập chung 1 lần để luyện hai câu nối (cuối slide 5, cuối
slide 11). Cả nhóm đọc bảng hỏi đáp — hội đồng có thể hỏi bất kỳ ai.

---

# PHẦN 1 — NGUYỄN BẢO HÂN (slide 1–5)

## Slide 1 — Bìa · 0:40
**Mục tiêu:** chào, nêu đề tài, nêu ba lời hứa của Review 1, giới thiệu phân công.

**Lời nói:**
"Chúng em chào thầy cô. Nhóm em xin báo cáo Review 2 của đồ án *Phát hiện sớm cháy và khói bằng camera trong nhà*.
Ở Review 1, nhóm đã cam kết ba việc: một tầng xác nhận theo thời gian — Tier 2; cảnh báo thật đến điện thoại; và một đánh giá ban đêm
trung thực. Hôm nay nhóm trình bày cả ba đã được xây dựng, được đo trên những video mà hệ thống **chưa từng thấy**, và được đối chiếu với
baseline lấy từ các bài báo.
[chỉ: ba thẻ tên ở dưới] Bài gồm ba phần. Phần 1, slide 2 đến 5, em — Bảo Hân — trình bày tiến độ, baseline, pipeline đề xuất của
nhóm và dữ liệu. Phần 2, slide 6 đến 11, bạn Quốc Cường trình bày Tier 2 được thiết kế thế nào, so sánh model và kết quả. Phần 3, slide 12 đến 17,
bạn Xuân Hoàng trình bày vì sao chọn logic mờ, ngữ cảnh vật thể, ban đêm, ứng dụng và những gì nhóm giải quyết được so với baseline."

## Slide 2 — Tiến độ từ Review 1 · 1:00
**Mục tiêu:** cho hội đồng thấy nhóm làm đúng những gì đã hứa, có bằng chứng.

**Lời nói:**
"Bảng này lấy nguyên danh sách các mục còn mở ở cuối Review 1. [chỉ: cột trái] Cột trái là hạng mục còn mở, cột giữa là việc đã làm, cột
phải là kết quả.
- [chỉ: dòng 1] **Tier 2** — lúc Review 1 chưa có dòng code nào. Nay đã có bám vệt, bốn đặc trưng và logic mờ. Bắt 14 trên 14 đám cháy
  chưa thấy, báo nhầm 2 trên 8 video nhiễu mới.
- [chỉ: dòng 2] **Cảnh báo và dashboard** — web app FireWatch cùng Telegram, thay cho Zalo như dự kiến ban đầu. Tin Telegram thật ở slide 15.
- [chỉ: dòng 3] **Ban đêm** — xử lý hồng ngoại ngay trong Tier 2. Kết quả: 7 trên 7 đám cháy ban đêm chưa thấy lên Nguy hiểm.
- [chỉ: dòng 4] **Video đánh giá** — 63 video có nhãn, chia thành 40 video để tune và 23 video để đánh giá.
- [chỉ: dòng 5] **Kiểm tra nhãn** — hai người gán nhãn độc lập cả 23 video đánh giá, không biết kết quả của hệ thống. Vòng 1: báo / không báo 1,00; ba mức mới 0,38 — vòng 2 sẽ làm lại."

**Nhấn mạnh:** [chỉ: khung vàng] "Nguyên tắc xuyên suốt cả bài: mọi con số đều ghi rõ đo trên video nào. Số đo trên video dùng để tune
được đánh dấu là lạc quan."

**Nếu bị hỏi ngay** "kappa ba mức thì sao?": "Ba mức là 0,38 — hai người lệch nhau ở ranh giới Nghi ngờ / Nguy hiểm của đốt giấy trong khay;
nhóm đang viết lại định nghĩa cho vòng 2."

## Slide 3 — Pipeline baseline (2025) · 1:30
**Mục tiêu:** cho hội đồng thấy nhóm xuất phát từ đâu: baseline dựng từ bốn bài báo **2025** nhóm đã tra — và nói rõ nhóm mới đọc tóm tắt, số liệu là của các bài, nhóm chưa tái hiện.

**Lời nói:**
"Trước khi nói nhóm đề xuất gì, em nói baseline là gì. Đây **không phải** hệ thống nhóm đã chạy lại, mà là pipeline chung dựng từ bốn bài báo năm 2025. [chỉ: sơ đồ, từ trái sang phải]
Đầu vào là camera, từng khung hình. [chỉ: ô 1] Bước 1, **phát hiện từng khung**: YOLO-HF [3] dùng YOLOv5s thêm PBCA và SPD; YOLOv11-CHBG [14] là YOLOv11 rút gọn; còn FLAME [12] và FOCUS [13] dùng mạng phát hiện có recall cao. [chỉ: ô 2] Bước 2, **lọc ứng viên**: [3] và [14] **không có** bước này — chỉ cải tiến bộ phát hiện. FLAME [12] thêm phân tích chuyển động để bỏ ứng viên ở nền hoặc chuyển động không giống lửa. FOCUS [13] vừa lọc theo chuyển động, vừa dùng mô hình thị giác–ngôn ngữ để xác nhận cảnh báo theo bối cảnh từng cảnh quay. [chỉ: ô 3] Đầu ra là **báo cháy khi ứng viên qua bước lọc**.
[chỉ: bốn thẻ] Bốn thẻ dưới là ý chính và số liệu **do chính các bài công bố**. FLAME [12], tạp chí Neural Computing and Applications 2025: detector recall cao cộng phân tích chuyển động, chạy được trên thiết bị nhúng. FOCUS [13], Image and Vision Computing 2025: thêm mô hình thị giác–ngôn ngữ xác nhận. YOLO-HF [3], IEEE Access 2025: recall lửa nhỏ tăng 4,6%. YOLOv11-CHBG [14], tạp chí Fire 2025: mAP50 78,4% trên D-Fire, ít hơn 30,8% tham số so với YOLOv11."
[chỉ: khung tối] "Cái nhóm nhắm tới: tách từng nguồn sáng thành vệt riêng, chấm 4 đặc trưng đo được bằng luật mờ có lý do, xử lý hồng ngoại — và chạy cục bộ."
[chỉ: dòng chữ nhỏ cuối] "Em nhấn mạnh: **nhóm mới đọc tóm tắt** các bài này; số liệu là của từng bài, **nhóm chưa tái hiện trên video của nhóm**."

**Nhấn mạnh:** "Đây là baseline lấy từ bài báo, không phải baseline nhóm đã đo. Bài AAIML 2027 là báo cáo của một nhóm sinh viên khác, nhóm không coi nó là baseline."

**Nếu bị hỏi ngay** "sao không so bằng số đo với các bài này?": "Chưa làm: các bài dùng dữ liệu và cách đo khác nhau, nhóm chưa cài lại trên 23 video của mình, và mới đọc tóm tắt. Cái gần nhất đã đo là luật tỉ lệ của nhóm trước Tier 2 — 12/14 đám cháy, báo nhầm Nguy hiểm 3/9 — slide 11."

## Slide 4 — Pipeline đề xuất của nhóm · 1:40
**Mục tiêu:** hội đồng nắm một khung hình đi qua hệ thống thế nào; thấy phần nào kế thừa, phần nào mới, phần nào cải thiện so với baseline; hiểu Tier 3 hiện chỉ có trong v2, chưa ghép vào Tier 2.

**Lời nói:**
"Đây là pipeline đề xuất của nhóm. Em đi theo mũi tên từ trái sang và chỉ theo ba nhãn: **KẾ THỪA** — lấy từ baseline; **MỚI** — nhóm thêm; **CẢI THIỆN** — có ở baseline nhưng nhóm làm tốt hơn.
- [chỉ: khối Thu hình] Camera EZVIZ phát luồng RTSP, 15 khung/giây, 1080p, thu nhỏ về rộng 640 điểm ảnh.
- [chỉ: nhãn MỚI · Tier 0] **Tier 0** là cổng lọc 4 nhánh — chuyển động, màu lửa/khói, nhấp nháy, Tiny CNN — gộp bằng phép OR, mất 3 đến 6 mili-giây. Baseline không có bước này.
- [chỉ: ô thoi 'kích hoạt?'] Nếu một trong 4 nhánh kích hoạt — [chỉ: nhãn KẾ THỪA · Tier 1] **YOLOv8n** chạy, vẽ box lửa và khói, ngưỡng từ 0,25. Đây là phần **kế thừa**: nhóm giữ ý tưởng bộ phát hiện từng khung, đổi YOLOv5s của baseline thành YOLOv8n. [chỉ: đường phía dưới] Nếu cổng không kích hoạt, YOLO được bỏ qua nhưng Tier 2 **vẫn được cập nhật**, để vệt đang theo dõi không bị đứt.
- [chỉ: làn Tier 2, từ trái sang] Tier 2 chạy mỗi 0,5 giây. **MỚI**: trạng thái cảnh, IR hay màu. **CẢI THIỆN**: vệt từng nguồn sáng — mỗi nến, đèn, đám lửa một vệt riêng, xác nhận khi có 3 box trong 1 giây; baseline chỉ có bước thời gian thô, nhóm tách theo từng nguồn. **MỚI**: bốn đặc trưng K, H, L, C; logic mờ 15 luật ra rủi ro 0–100; bước giữ 2 giây — rủi ro trên 70 liên tục 2 giây mới lên Nguy hiểm.
- [chỉ: Giữ mức, rồi Cảnh báo] **Bộ chốt** giữ mức Nguy hiểm cho đến khi có người xác nhận. Cuối cùng là Telegram và app, **ảnh kèm lý do bằng chữ** — cũng là phần mới."

[chỉ: khối nét đứt phía trên, Tier 3, không có mũi tên nối] "Còn khối nét đứt này — **Tier 3, ngữ cảnh vật thể**, dùng YOLOE và CLIP để biết vệt sáng nằm cạnh bàn thờ, bếp hay đèn. Em nói rõ để không gây hiểu lầm: Tier 3 hiện **chỉ có trong bộ máy v2** của nhóm, **chưa ghép vào quyết định Tier 2 của FireWatch** — ghép là kế hoạch, bạn Hoàng sẽ nói ở slide 13. Cái nhóm đã hoàn thành và đo trên video mới là phần nét liền."

[chỉ: ba thẻ dưới] "Thẻ xanh: cải thiện so với baseline — tách từng nguồn sáng, chấm 4 đặc trưng, nói được vì sao báo, xử lý hồng ngoại. Thẻ giữa: trên 23 video chưa từng thấy, **14 trên 14** đám cháy, Nguy hiểm sai **2 trên 8**, F1 **0,90**. Thẻ phải, tốc độ: xử lý 25 ms mỗi khung; còn cả app chạy khoảng 28 khung/giây, đủ cho camera 15 khung/giây. Ví dụ lý do thật kèm cảnh báo: *Nguy hiểm 84 trên 100, vệt lửa đang lớn lên gấp 61 lần, độ sáng cảnh dao động, luật R6*."

**Nhấn mạnh:** "Tier 3 chưa phải một phần của Tier 2. Nó chạy trong v2 và là bước tiếp theo — không phải thứ nhóm đã hoàn thành. Và các con số bên dưới là của pipeline nhóm; nhóm chưa chạy baseline trên cùng video để so."
"Toàn bộ AI chạy trên máy tính trong nhà; chỉ ảnh cảnh báo đi ra ngoài."

**Nếu bị hỏi ngay** "Tier 3 ghép chưa?": "Chưa. Nó chạy trong bộ máy v2, chưa nằm trong quyết định Tier 2 của FireWatch; ghép là việc tiếp theo."

## Slide 5 — Chuẩn bị dữ liệu · 1:40
**Mục tiêu:** chứng minh dữ liệu huấn luyện sạch, dữ liệu đánh giá công bằng — hai làn khác mục đích.

**Lời nói:**
"Trước khi nói kết quả, em trình bày dữ liệu, vì nó quyết định con số có đáng tin hay không. Có **hai làn** với hai mục đích khác nhau.
[chỉ: làn trái, xanh] **Làn trái — ảnh, để huấn luyện YOLOv8n.** Bước 1, ba bộ ảnh công khai: Indoor Fire Smoke 5.000 ảnh, D-Fire 21.527, Home-fire 6.500.
Bước 2, chuẩn hoá nhãn: D-Fire đánh số lớp bị ngược nên nhóm đổi lại, và xác minh bằng cả đếm lẫn nhìn bằng mắt. Bước 3, gộp lại với tiền tố tên nguồn,
giữ nguyên cách chia gốc của từng bộ — D-Fire chỉ có train và test. Bước 4, kiểm tra rò rỉ: chỉ so **tên file**, không trùng giữa các tập; nhóm chưa kiểm ảnh gần trùng. [chỉ: ô vàng cuối làn trái] Kết quả: **33.027 ảnh**,
23.122 box lửa và 18.348 box khói."
[chỉ: làn phải, xanh lá] **Làn phải — video, để đánh giá cả hệ thống.** Bước 1: 63 video có nhãn trong một manifest; với lô eval, nhãn cố định **trước** khi chạy, còn 2 video tune được sửa nhãn ngày 13/10.
Bước 2: chia theo **video**, không theo khung — vì các khung liền kề gần giống nhau, chia theo khung sẽ thổi phồng điểm. [chỉ: hai ô tune và eval] Lô tune 40 video,
12 cháy và 28 nhiễu; lô đánh giá 23 video, 14 cháy và 9 nhiễu. Bước 3: lô đánh giá chạy **một lần**, cấu hình đã cố định; 8 clip nhiễu được quay **sau** khi cố định cấu hình.
[chỉ: ô cuối] Hai người gán nhãn độc lập, đồng thuận báo hay không báo là 1,00."

[chỉ: khung vàng dưới] "Đơn vị chấm là **một video**: gia đình quan tâm điện thoại có báo hay không, chứ không phải đếm bao nhiêu box được vẽ."

**Nhấn mạnh:** "Ảnh dùng để dạy YOLO; video dùng để đo cả hệ thống — hai thứ này không bao giờ trộn với nhau."

**Nếu bị hỏi ngay** "sao lô đánh giá ít video nhiễu?": "Lô đánh giá có 9 nhiễu, trong đó 8 quay sau khi cố định cấu hình. Mẫu nhỏ — nên slide kết quả ghi rõ khác biệt chỉ mang tính gợi ý."

**Câu nối (nhìn sang Cường):** "Có dữ liệu rồi, vấn đề là đặc trưng nào thực sự phân biệt được cháy với nến — mời bạn Cường trình bày phần 2."

---

# PHẦN 2 — HUỲNH QUỐC CƯỜNG (slide 6–11)

## Slide 6 — Đặc trưng cũ không đạt · 1:20
**Mục tiêu:** chứng minh Tier 2 được thiết kế từ số đo, không chép tài liệu.

**Lời nói:**
"Cảm ơn Hân. Ở Review 1, nhóm định dùng các đặc trưng phổ biến trong tài liệu. Trước khi viết code, nhóm **đo thử** chúng trên video thật —
đám cháy so với nến — bằng AUC: 0,5 là đoán bừa, 1 là tách hoàn hảo.
[chỉ: từng dòng bảng]
- Tần số nhấp nháy 1–15 Hz: chỉ 0,57 — vì nến cũng nhấp nháy. **Loại bỏ.**
- Độ lan trong 4 giây: 0,51 — gần như đoán bừa, vì box YOLO tự rung khoảng 6% mỗi giây. Thay bằng **mức lớn lên**.
- Độ bền vững: 0,39 — còn tệ hơn đoán bừa, vì nến còn ổn định hơn đám cháy. Chỉ giữ để xác nhận vệt tồn tại.
- Dao động độ sáng trong box: hỏng ở hồng ngoại, vì ngọn lửa bão hoà ở mức 255. Thay bằng **đổi hình dạng**.
- [chỉ: hai dòng xanh] Ngược lại, hai đặc trưng mới: **kích thước box** tách gần như hoàn hảo, AUC xấp xỉ 1, thành đầu vào chính; và **dao động sáng cả
  cảnh**: đám cháy 2% so với nến 0,25% — cho đám cháy lớn."

[chỉ: hai thẻ dưới] "Một phát hiện bất ngờ: ở hồng ngoại, YOLO gọi **100%** vệt nến là 'khói'. Nếu Tier 2 tin vào lớp của YOLO thì một đám cháy ban đêm bị gọi là
khói sẽ không bao giờ lên được Nguy hiểm. Cách sửa là **luật lõi sáng**: nến hồng ngoại có lõi sáng 0,62 đến 0,88, còn khói thật từ đám cháy chỉ 0,21 đến 0,26.
Vệt 'khói' có lõi sáng từ 0,3 trở lên được xét bằng bộ luật cháy."

**Nhấn mạnh:** "Đo trước rồi mới thiết kế — đó là lý do Tier 2 khác với đề xuất ở Review 1."

## Slide 7 — Bám vệt từng nguồn sáng · 1:10
**Mục tiêu:** giải thích vì sao phải theo dõi từng vùng riêng.

**Lời nói:**
"Bước đầu tiên của Tier 2 là bám vệt. [chỉ: hàng trên, trái sang phải] Mỗi khung, bốn bước:
1. Cặp ứng viên: cùng lớp, IoU từ 0,1, hoặc tâm gần nhau.
2. Ghép tham lam: IoU cao nhất trước; mỗi vệt và mỗi box chỉ dùng một lần.
3. Cập nhật: vệt khớp thì làm mượt vị trí — 0,6 box mới cộng 0,4 cũ; box lẻ tạo vệt mới.
4. Dọn dẹp: đóng vệt sau 3 giây không có box, giữ lịch sử 120 giây.
[chỉ: hàng dưới — vòng đời] Vòng đời một vệt: vệt mới → đủ 3 box trong 1 giây thì **xác nhận** → tuổi từ 4 giây thì được **chấm** mỗi 0,5 giây → mất box quá 3 giây thì đóng.
[chỉ: ô hồng] Một chớp sáng 1–2 khung không bao giờ được xác nhận, tự bỏ."

**Nhấn mạnh:** [chỉ: khung xanh dưới] "Vì sao cần vệt: trên cùng một bàn thờ, hai cây nến và một cái đèn là **ba vệt riêng**. Nên nến không thể 'mượn' chuyển
động của một đám cháy bên cạnh."

## Slide 8 — Bốn đặc trưng mỗi vệt · 1:30
**Mục tiêu:** định nghĩa K, H, L, C và cho thấy giá trị đo tách được cháy với nến.

**Lời nói:**
"Bước hai: bốn đặc trưng. [chỉ: ba cột] Cột trái là đầu vào đo mỗi khung, cột giữa là đặc trưng tính mỗi 0,5 giây trên 4 giây gần nhất, cột phải là giá trị đo — cháy so với nến.
- [chỉ: K] **K — kích thước**: trung vị diện tích box, theo phần trăm khung. Đám cháy đêm 8 đến 12%, cháy ban ngày 1,6%, còn nến chỉ 0,3 đến 0,5%. Đây là đầu vào chính.
- [chỉ: H] **H — đổi hình dạng**: một trừ IoU của mặt nạ điểm sáng giữa hai khung. Cháy đêm 0,19, nến hồng ngoại chỉ 0,03. Ảnh màu và hồng ngoại có thang riêng.
- [chỉ: L] **L — lớn lên**: log cơ số 2 của diện tích hiện tại so với lúc đầu, và không bao giờ giảm. Cháy đêm 1,4 đến 2,2; nến tối đa 0,89.
- [chỉ: C] **C — dao động sáng cả phòng**: không cần YOLO. Cháy 1,2 đến 5,4%, nến 0,25%. Lưu ý: người đi lại cũng làm C tăng."

**Nhấn mạnh:** "Các giá trị ở cột phải chính là căn cứ để đặt điểm gãy của hàm thuộc ở slide sau."
[chỉ: ô dưới] "Vệt chỉ được chấm khi đã xác nhận, tuổi từ 4 giây và có ít nhất 3 khung có box; nếu không thì trả 'chưa kết luận', không phải An toàn."

## Slide 9 — Luật mờ và chốt cảnh báo · 2:10
**Mục tiêu:** chỉ ra đường đi từ 4 con số đến điểm rủi ro, rồi từ điểm đến cảnh báo thật — gồm luật đọc được, giữ 2 giây và chốt.

**Lời nói:**
"Slide này gộp hai bước cuối của Tier 2: suy luận mờ, rồi chốt cảnh báo. Em đi theo từng hàng.
**Hàng trên: từ bốn con số đến điểm rủi ro.** [chỉ: ô đầu vào] Đầu vào là K, H, L, C của vệt, cùng chế độ màu hay hồng ngoại và lõi sáng.
[chỉ: ô thoi 'bộ luật?'] Chọn bộ luật: vệt lửa, hoặc vệt 'khói' hồng ngoại có lõi sáng từ 0,3, dùng **11 luật cháy** R1 đến R11; mọi vệt khói còn lại dùng
**4 luật khói** K1 đến K4. [chỉ: Mờ hoá → Áp luật → Giải mờ] Mờ hoá tính độ thuộc, áp luật lấy min nhân trọng số, giải mờ bằng trọng tâm ra điểm 0 đến 100.
[chỉ: ô Mức] Đến 35 là An toàn, đến 70 là Nghi ngờ, trên 70 là Nguy hiểm. [chỉ: mũi tên đỏ] Nếu không luật nào kích hoạt, hệ thống cho Nghi ngờ —
**không bao giờ** âm thầm cho An toàn."
"Luật đọc như câu tiếng Việt: nhỏ, ổn định, không lớn lên → An toàn, đó là cây nến; trung bình, đang lớn lên → Nguy hiểm, luật R6; lớn và ánh sáng cảnh dao động cao → Nguy hiểm, luật R8. Nhóm có test duyệt **mọi** tổ hợp tập mờ để không có tình huống nào thiếu luật."
**Hàng dưới: từ điểm số đến cảnh báo.** [chỉ: An toàn → Nghi ngờ] Điểm vượt 35 → **Nghi ngờ**: gửi một ảnh kèm lý do.
[chỉ: ô Chờ Nguy hiểm, nét đứt] Điểm vượt 70 → chưa báo ngay, vào trạng thái 'chờ Nguy hiểm', trên app vẫn hiện Nghi ngờ. [chỉ: mũi tên vòng] Nếu điểm tụt xuống trước 2 giây thì đếm lại từ đầu.
[chỉ: mũi tên đỏ] **Giữ đủ 2 giây** → **Nguy hiểm**, và **chốt**. [chỉ: mũi tên xanh dưới cùng] Chỉ con người mới bỏ chốt được — bấm 'Đã kiểm tra — an toàn'. [chỉ: mũi tên vòng về An toàn] Nghi ngờ hạ xuống sau 60 giây không còn box."
[chỉ: thẻ phải và ảnh] "Telegram: Nguy hiểm gửi ảnh kèm nút, lặp mỗi 30 giây đến khi bấm 'Đã xem'. Độ trễ tối thiểu là 4 giây dữ liệu cộng 2 giây giữ, khoảng 6 giây với đám cháy rõ. Ảnh bên phải là tin Telegram thật."

**Nhấn mạnh:** "Báo Nguy hiểm phải giữ 2 giây rồi mới chốt — chớp thoáng qua không báo; và chỉ con người mới bỏ được chốt."

## Slide 10 — So sánh model · 1:40
**Mục tiêu:** giải thích vì sao Tier 1 là YOLOv8n; thừa nhận đánh đổi của night_v2; nói rõ giới hạn của phép so (IR chỉ 1 video, T_26n khác dữ liệu).

**Lời nói:**
"Slide này trả lời câu hỏi 'sao chọn YOLOv8n?'. [chỉ: bảng, từng dòng] Bảng có bốn dòng; cột là tham số, GFLOPs, thời gian trên CPU cho một ảnh, mAP50 trên ảnh màu, mAP50 trên ảnh xám, và recall lửa trên video hồng ngoại thật.
- [chỉ: dòng xanh] **YOLOv8n — cái nhóm chọn, dùng trong FireWatch**: 3,01 triệu tham số, 8,2 GFLOPs, **23,6 ms** trên CPU, mAP50 màu **0,812**, xám 0,568, lửa hồng ngoại thật 0,159.
- **YOLOv8n night_v2 — không chọn**: cùng kiến trúc nhưng thêm ảnh hồng ngoại giả và thật. CPU 24,0 ms, mAP50 màu 0,809, xám tăng lên **0,650**, nhưng lửa hồng ngoại thật lại giảm còn 0,114.
- **YOLO26n, bản T_26n — dùng trong v2**: nhỏ hơn, 2,50 triệu tham số, 5,9 GFLOPs, nhưng trên CPU lại chậm hơn, 26,3 ms; mAP50 màu chỉ 0,657; lửa hồng ngoại thật cao hơn một chút, 0,188.
- [chỉ: dòng xám] **YOLOv5s** là nền của bài [3], 7,0 triệu tham số, khoảng 16 GFLOPs. Nhóm **không đo** dòng này, chỉ để so cỡ.
[chỉ: thẻ xanh] **Vì sao YOLOv8n**: tốt nhất trên ảnh màu, nhanh nhất trên CPU; và khi đi qua Tier 2 thì bắt 14 trên 14 đám cháy chưa thấy.
[chỉ: thẻ giữa] **night_v2 là đánh đổi**: khói trong ảnh hồng ngoại tăng từ 0,083 lên 0,278, đèn LED đỏ báo nhầm giảm một nửa — nhưng trên video cháy bếp, chỉ 18% số khung có lửa, so với 29% của YOLOv8n. Thấy khói đêm tốt hơn nhưng bắt lửa kém hơn trên video lạ, nên nhóm không chọn.
[chỉ: thẻ vàng] **Đọc cẩn thận**: số lửa hồng ngoại thật chỉ từ **một video, 69 box lửa** — rất ít, đừng đọc quá. Và T_26n được huấn luyện trên dữ liệu **khác**, nên bảng so **hai model cụ thể**, không kết luận YOLO26 kém hơn YOLOv8 về kiến trúc."
[chỉ: dòng chữ nhỏ cuối] "Tất cả đo trên cùng tập test 6.356 ảnh màu, bản xám cho cột xám. Trên tập 'sạch' đã bỏ ảnh gần trùng, mAP50 là 0,759, 0,759 và 0,714 — thứ tự không đổi. Lửa hồng ngoại thật là recall lớp lửa ở ngưỡng 0,25."

**Nhấn mạnh:** "Nhóm chọn YOLOv8n vì nhanh nhất và tốt nhất trên ảnh màu, không vì nó tốt nhất ở mọi mặt — ban đêm nó vẫn yếu, và bảng này không đủ để kết luận về kiến trúc."

**Nếu bị hỏi ngay** "sao không dùng YOLO26n?": "Nó nhỏ hơn nhưng không nhanh hơn trên CPU (26,3 so với 23,6 ms) và mAP50 màu thấp hơn (0,657 so với 0,812); lại học trên dữ liệu khác nên không so công bằng về kiến trúc. Nó vẫn nằm trong v2."

## Slide 11 — Kết quả trên video mới · 1:40
**Mục tiêu:** con số chính của bài — nói chậm, rõ.

**Lời nói:**
"Đây là kết quả chính. Lô đánh giá 23 video, chạy **một lần**.
[chỉ: thẻ 1] **14 trên 14** đám cháy lên Nguy hiểm — gồm 7 đám ban đêm.
[chỉ: thẻ 2] Báo nhầm Nguy hiểm **2 trên 8** video nhiễu mới — cả hai là đèn dầu.
[chỉ: thẻ 3] **F1 0,90** — cao nhất trong các bộ máy.
[chỉ: thẻ đỏ] Cái giá phải trả: Tier 2 lên Nguy hiểm sau trung vị 18,7 giây tính từ đầu video. Tier 2 chờ bằng chứng đám cháy lớn lên trước khi báo Nguy hiểm."

[chỉ: bảng] "Bảng so ba bộ máy trên **cùng** đầu ra Tier 0 và YOLO:
- Luật tỉ lệ đơn giản — cách của nhóm trước khi có Tier 2: **sót 2 đám cháy**, 12 trên 14; sai 3 trên 9; F1 0,83.
- Liên kết vệt theo bài AAIML 2027: bắt 14 trên 14, nhanh hơn — 2,7 giây — nhưng báo nhầm **4 trên 8**, hay 5 trên 9; F1 0,85.
- Tier 2: 14 trên 14, báo nhầm 2 trên 8 — **bằng một nửa** phương pháp của bài báo — F1 0,90."

**Bắt buộc đọc dòng chú thích** [chỉ: dòng chữ nhỏ dưới bảng]: "Một điều nhóm cần báo cáo — sửa ngày 27/10: khi đối chiếu, nhóm phát hiện ở lần chạy đầu có 2 trong số
video nhiễu **không được đọc**, và bị tính là An toàn. Nhóm đã chạy lại với **cấu hình không đổi**; kết quả trên đám cháy giữ nguyên. Số trên slide là số đã sửa."

Thêm một câu: "Tám video nhiễu là mẫu nhỏ, nên khác biệt chỉ mang tính gợi ý, chưa có ý nghĩa thống kê."

**Câu nối (nhìn sang Hoàng):** "Vì sao nhóm chọn logic mờ thay cho học máy, hướng v2 của nhóm, ban đêm và sản phẩm — mời bạn Hoàng trình bày phần 3."

---

# PHẦN 3 — NGUYỄN XUÂN HOÀNG (slide 12–17)

## Slide 12 — Vì sao chọn logic mờ · 1:10
**Mục tiêu:** trả lời trước câu hỏi "sao không dùng học máy?".

**Lời nói:**
"Cảm ơn Cường. Câu hỏi tự nhiên là: sao không dùng học máy? Nhóm đã thử. [chỉ: bảng] Cùng bốn đặc trưng, cùng cách theo dõi vệt — chỉ đổi cách chấm điểm:
- Ngưỡng cứng — cùng 15 luật nhưng dạng bậc thang: bắt 13 trên 14, và có 697 thời điểm không luật nào kích hoạt.
- Luật mờ — Tier 2: 14 trên 14, sai 2 trên 28, và nêu được luật cùng giá trị.
- Gradient boosting học từ lô tune: chỉ **10 trên 14**, sai gấp đôi — 4 trên 28 — và không giải thích được, vì là 100 cây.
[chỉ: dấu sao] Gradient boosting và luật mờ đều là số kiểm tra chéo — ẩn một nhóm video, chọn cấu hình trên các nhóm còn lại, chỉ chấm nhóm bị ẩn; chi tiết ở bảng hỏi đáp."

[chỉ: thẻ trái] "Vì sao học máy thua: mười trong mười hai đám cháy lô tune được quay bằng điện thoại cầm tay, nên nó học 'rung lắc nghĩa là cháy', và bỏ sót đám cháy quay bằng camera cố định."

**Nhấn mạnh:** [chỉ: thẻ phải] "Với chỉ 40 video, điểm gãy đặt từ khoảng giá trị đo được tổng quát hoá tốt hơn một mô hình khớp theo chính dữ liệu đó — và mọi cảnh báo đều giải thích được."

## Slide 13 — Ngữ cảnh vật thể (v2) · 1:40
**Mục tiêu:** giới thiệu hướng v2 và Tier 3; nói thật Tier 3 chưa ghép vào Tier 2; nêu kết quả v2 trên cùng 23 video.

**Lời nói:**
"Song song với Tier 2, nhóm có một hướng thứ hai — v2 — chạy trong cùng một app. [chỉ: khối trái] Bên trái là worker FireWatch: gửi khung JPEG, nhận mức và vệt, đổi về ba mức, dùng chung cảnh báo và lịch sử.
[chỉ: mũi tên qua lại] Hai bên trao đổi qua HTTP và JSON. [chỉ: khung nét đứt bên phải] Bên phải là máy chủ v2 trong môi trường riêng, nhóm **không sửa package**.
[chỉ: từng khối] v2 có bốn tầng: Tier 0 cổng MOG2 bỏ qua cảnh tĩnh; Tier 1 YOLO26n với ngưỡng **0,03 — thấp có chủ đích**, chỉnh được ngay trong app; Tier 2 mờ theo vệt có luật ức chế;
và [chỉ: khối vàng] **Tier 3 ngữ cảnh vật thể**, YOLOE cùng CLIP, quét mỗi 1 giây thay vì 10 giây mặc định của nhóm."

[chỉ: thẻ xanh] "Ngữ cảnh giúp gì: biết vệt sáng nằm cạnh bàn thờ, bếp hay đèn. Mẫu bàn thờ giữ **An toàn** chỉ là một mẫu minh họa; đóng góp riêng của Tier 3 nhóm chưa đo."
[chỉ: thẻ giữa] "Kết quả của v2 trên **cùng 23 video đánh giá**: 13 trên 14 đám cháy, báo nhầm 5 trên 8, F1 0,79 — thấp hơn Tier 2 của FireWatch, 14 trên 14, 2 trên 8, F1 0,90. Lưu ý: lửa eval có thể trùng video nhóm đã dùng để chỉnh v2."
[chỉ: thẻ vàng] "Và em nói rõ: Tier 3 **hiện chỉ chạy trong bộ máy v2**, **chưa được ghép vào Tier 2 của FireWatch**. Bước tiếp theo là ghép Tier 3 vào Tier 2 để giảm báo nhầm — nhóm chưa làm và chưa đo kết quả sau khi ghép."

**Nhấn mạnh:** "Hai hướng có thế mạnh khác nhau: Tier 2 ít báo nhầm hơn; v2 nói được lửa đang ở đâu, cạnh vật gì; Tier 3 giúp bao nhiêu thì chưa đo riêng. Ghép hai thế mạnh là bước tiếp theo."

**Nếu bị hỏi ngay** "sao chạy máy chủ riêng?": "Hai package cùng tên `firesmoke`, không chung được một tiến trình Python; nhóm không sửa code của v2 (41/41 file khớp mã băm bản build)."

## Slide 14 — Ban đêm và hồng ngoại · 1:15
**Mục tiêu:** chốt lời hứa thứ ba của Review 1.

**Lời nói:**
"Lời hứa thứ ba của Review 1 là ban đêm. [chỉ: ba thẻ trên]
- Chạy trong app, một đám cháy giấy ở hồng ngoại lên Nguy hiểm và gửi Telegram sau **14,9 giây**.
- Trên lô đánh giá, **7 trên 7** đám cháy đêm chưa thấy lên Nguy hiểm. Tier 2 chỉ cần vài box tốt trong vài giây, không cần box ở mọi khung.
- Và **0 trên 6** nến hồng ngoại bị báo Nguy hiểm — số này trên lô tune, có kiểm tra chéo.
[chỉ: ảnh trái] "Ảnh là khung hồng ngoại thật lúc hệ thống báo Nguy hiểm."
[chỉ: sơ đồ phải, trên xuống] "Vì sao làm được: một, nhận ra khung hồng ngoại — ba kênh màu chênh lệch dưới 3 thì là ảnh xám. Hai, bỏ phiếu 2 giây để quyết định chế độ; vừa chuyển chế độ thì bỏ qua 1 giây.
[chỉ: ô thoi IR?] Nếu là hồng ngoại: H dùng thang riêng, và vệt 'khói' có lõi sáng từ 0,3 chỉ được chuyển sang bộ luật cháy. Nếu là ảnh màu: dùng thang màu và tin lớp của YOLO."
[chỉ: khung vàng] "Nhóm đã so ở mức cả hệ thống: dữ liệu ban đêm, ảnh xám, các mô hình night_v1, night_v2, mô hình của bài báo — YOLOv8n kết hợp Tier 2 cân bằng nhất."

## Slide 15 — Ứng dụng FireWatch · 1:20
**Mục tiêu:** cho thấy sản phẩm chạy được thật, kiến trúc bền.

**Lời nói:**
"Sản phẩm cuối là FireWatch. [chỉ: sơ đồ, trái sang phải]
- Trình duyệt hoặc điện thoại có 4 tab: thử video, trực tiếp, lịch sử, ghi hình.
- Web app FastAPI chỉ **đọc** kết quả và **ghi** lệnh — **không bao giờ** chạy nhận diện.
- [chỉ: khung giữa 'trên đĩa'] Hai bên trao đổi qua thư mục chung trên đĩa: SQLite cho lần chạy và sự kiện; khung mới nhất cho video trực tiếp; trạng thái mức và lý do cập nhật mỗi 0,5 giây; và lệnh — dừng, đổi IP, xác nhận.
- [chỉ: khối phải] Worker là tiến trình riêng: camera, cascade, ghi kết quả, gửi và nhận nút Telegram. Mật khẩu camera chỉ nằm trong biến môi trường.
- [chỉ: đường nét đứt trên] Worker vẫn chạy khi web app khởi động lại, nên **giám sát không dừng**."

[chỉ: ảnh app] "Ảnh app: nến bàn thờ ở hồng ngoại — YOLO khoanh là 'smoke', nhưng Tier 2 thấy vệt nhỏ, ổn định, không lớn lên (luật R1) nên giữ An toàn; lõi sáng từ 0,3 chỉ đưa vệt vào bộ luật cháy.
[chỉ: ảnh Telegram] Và tin Telegram thật. [chỉ: ba nhãn] Ba mức cảnh báo:
- **Nguy hiểm**: ảnh kèm nút, lặp mỗi 30 giây.
- **Nghi ngờ**: một ảnh, tối đa 2 phút một lần.
- **Mất camera**: luôn gửi."

**Nhấn mạnh:** "Mỗi cảnh báo kèm luật và bốn giá trị đo; bot chỉ nhận lệnh từ chat của gia đình."

## Slide 16 — Giải quyết được gì · 1:30
**Mục tiêu:** đối chiếu với baseline 2025 ở slide 3: nhóm giải quyết được gì, bằng chứng gì, và nói thẳng những gì chưa giải quyết — kể cả việc chưa tái hiện baseline.

**Lời nói:**
"Quay lại baseline 2025 ở slide 3. Bảng này đặt vấn đề, cách của baseline, cách của nhóm và bằng chứng cạnh nhau. Cột baseline là theo **tóm tắt** các bài báo, **không phải số nhóm đo**; cột bằng chứng là số nhóm đo trên video chưa thấy. [chỉ: từng dòng]
- **Nhiễu đứng yên — nến, nhang, đèn**: FLAME [12] và FOCUS [13] lọc ứng viên theo chuyển động; nhóm dùng vệt riêng, 4 đặc trưng, logic mờ. Bằng chứng: Nguy hiểm sai **2 trên 8** video nhiễu mới. Em không nói đây là hơn baseline, vì chưa đo baseline trên cùng video.
- **Lửa nhỏ đang lan**: [3] và [14] cải tiến bộ phát hiện; nhóm đo lớn lên theo từng vệt. Bằng chứng: 14 trên 14 đám cháy lên Nguy hiểm.
- **Cháy ban đêm**: trong phần tóm tắt, nhóm không thấy bước riêng cho hồng ngoại; nhóm nhận biết hồng ngoại và dùng luật lõi sáng. Bằng chứng: 7 trên 7 đám cháy đêm, 0 trên 6 nến hồng ngoại (lô tune, nên lạc quan hơn).
- **Không biết vì sao báo**: [3] và [14] cho nhãn hoặc xác suất; nhóm gửi lý do bằng chữ, gồm luật và giá trị — mọi tin Telegram đều có.
- **Đánh giá**: các bài đánh giá trên bộ dữ liệu công khai; nhóm dùng video EZVIZ thật, lô đánh giá chạy một lần, cấu hình cố định: F1 0,90 trên 23 video.
- **Bối cảnh — bàn thờ, bếp**: FOCUS [13] dùng mô hình thị giác–ngôn ngữ; nhóm có Tier 3 ngữ cảnh vật thể, nhưng chỉ có trong **v2**, **chưa ghép, chưa đo** — mới có một mẫu minh họa."
[chỉ: khung hồng] "Và những gì **chưa giải quyết**, nhóm nói thẳng: một, **đèn dầu vẫn báo nhầm** — 3 trên 3 lỗi còn lại. Hai, Nguy hiểm đến **chậm**: trung vị 18,7 giây. Ba, Tier 3 **chưa ghép, chưa đo**. Bốn, **nhóm chưa tái hiện baseline trên video của mình** — nên mọi so sánh ở bảng này là so với mô tả trong bài báo, không phải so đo cùng điều kiện. Năm, mới có 8 video nhiễu, còn ít."

**Nhấn mạnh:** "Nhóm có số đo cho pipeline của mình, nhưng chưa đo baseline trên cùng video, và mới đọc tóm tắt các bài baseline. Nhóm không nói đã giải quyết hết."

**Nếu bị hỏi ngay** "chậm 18,7 giây có chấp nhận được không?": "Đó là đánh đổi có chủ ý: Tier 2 chờ bằng chứng lớn lên để giảm báo nhầm. Nghi ngờ kèm ảnh đã đến điện thoại sớm hơn Nguy hiểm — trung vị 7,5 giây."

## Slide 17 — Tổng kết và cảm ơn · 0:50
**Lời nói:**
"Tóm lại: Tier 2 đã hoàn thành và đứng vững trên video chưa từng thấy. [chỉ: từng thẻ]
**14 trên 14** đám cháy, gồm 7 ban đêm. Báo nhầm Nguy hiểm **2 trên 8** trên nhiễu mới — cả hai là đèn dầu. **F1 0,90**, cao nhất trong các bộ máy nhóm đã đo. Và **25 mili-giây** mỗi khung, thời gian thực.
Một camera trong nhà, AI chạy trên máy cục bộ, mỗi cảnh báo kèm lý do bằng chữ. Việc tiếp theo rõ ràng: ghép Tier 3 vào Tier 2.
Nhóm em xin cảm ơn thầy cô đã lắng nghe, và sẵn sàng trả lời câu hỏi của hội đồng."

(Nếu còn thời gian và hội đồng muốn xem: chuyển sang demo — xem `DEMO_REVIEW2/HUONG_DAN_HOI_TRUONG.md`.)

---

## Bảng hỏi đáp — trả lời ngắn, kèm số

Các điểm dưới đây không có trên slide, nhưng **phải trả lời thẳng bằng số** nếu được hỏi. Trả lời theo khuôn: **thừa nhận → con số → lý
do / hướng xử lý**. Không chối, không vòng vo.
Người trả lời gợi ý: dữ liệu, quy trình, pipeline → **Hân**; Tier 2, kết quả → **Cường**; v2, ban đêm, app → **Hoàng**.

### Về pipeline và dữ liệu (câu hỏi mới)

| Câu hỏi | Trả lời |
|---|---|
| Tier 3 đã ghép vào chưa? | Chưa. Tier 3 (YOLOE + CLIP) chạy trong bộ máy v2, chưa nằm trong quyết định Tier 2 của FireWatch (slide 4, 13). Ghép là bước tiếp theo; nhóm chưa đo kết quả sau khi ghép. Con số 14/14, 2/8 của FireWatch là chưa có Tier 3. |
| Vì sao không so với đầu báo khói bằng số đo? | Nhóm **không có so sánh đo được** với đầu báo khói: không có thiết bị và quy trình đo thời gian báo của đầu báo trong cùng điều kiện. Bài thuyết trình không có số đo nào với đầu báo khói; chỉ có thể nêu điểm yếu theo nguyên lý (khói phải lan tới trần, không ảnh, không lý do). Nhóm coi camera là bổ sung chứ không thay. |
| Dữ liệu huấn luyện lấy từ đâu, có rò rỉ không? | Ba bộ ảnh công khai: Indoor Fire Smoke 5.000, D-Fire 21.527, Home-fire 6.500; gộp thành 33.027 ảnh, 23.122 box lửa, 18.348 box khói. Giữ nguyên cách chia gốc của từng bộ (D-Fire chỉ train/test). Kiểm tra rò rỉ chỉ so tên file, chưa kiểm ảnh gần trùng — nhóm nói thẳng điều này. Nhãn lô eval cố định trước khi chạy; 2 video tune được sửa nhãn ngày 13/10. Nhãn D-Fire bị ngược đã đổi lại, xác minh bằng đếm và nhìn. Video đánh giá là dữ liệu riêng, không dùng để huấn luyện YOLO. |
| Vì sao chia theo video mà không theo khung? | Các khung liền kề gần giống hệt nhau; chia theo khung sẽ để khung gần-trùng nằm ở cả tune lẫn eval và thổi phồng điểm. |
| Vì sao Nguy hiểm sai là 2/8 ở slide 4 mà có chỗ ghi 3/9? | Cùng nguồn: slide 11 có cả cột 'sai · 8 mới' và 'sai · cả 9'. Luật tỉ lệ 3/9, AAIML 5/9, Tier 2 3/9 khi tính cả 9; Tier 2 2/8 khi chỉ tính 8 video nhiễu mới. |
| Pipeline nhóm khác bản cài lại AAIML ở slide 11 ở đâu? (AAIML là báo cáo của nhóm sinh viên khác, không phải baseline ở slide 3.) | AAIML nối box thành vệt và báo khi vệt đủ bền; nhóm thêm 4 đặc trưng trên từng vệt (kích thước, đổi hình dạng, lớn lên, dao động sáng cả cảnh) rồi chấm bằng logic mờ. Đổi lại báo Nguy hiểm chậm hơn (18,7 giây so với 2,7 giây). |
| Sao không chạy lại baseline trên video của nhóm? | Nói thẳng: **chưa làm**. Các bài báo dùng dữ liệu và cách đo khác nhau, và nhóm chưa cài lại chúng trên 23 video của mình, nên slide 3 chỉ dẫn số liệu của chính bài báo và ghi rõ như vậy. Cái gần nhất nhóm đã đo là luật tỉ lệ của nhóm trước khi có Tier 2 (cùng Tier 0 + YOLOv8n): bắt 12/14 đám cháy, báo nhầm Nguy hiểm 3/9 — hành vi tương tự lọc thô theo thời gian ở mức khung hình. Đó là phép so tương tự, không phải tái hiện bài báo; chạy lại baseline là việc có thể làm tiếp. |
| Khác FLAME / FOCUS ở đâu? | Theo **tóm tắt** (nhóm mới đọc phần này): FLAME [12] và FOCUS [13] lọc **ứng viên trên cả khung hình** bằng phân tích chuyển động, và FOCUS còn dùng mô hình thị giác–ngôn ngữ để xác nhận. Nhóm theo dõi **từng nguồn sáng** thành vệt riêng, chấm 4 đặc trưng đo được (kích thước, đổi hình dạng, lớn lên, sáng cả cảnh) bằng 15 luật mờ cho ra lý do bằng chữ, và có xử lý hồng ngoại; chạy cục bộ. Vì chỉ đọc tóm tắt nên nhóm không khẳng định hai bài thiếu gì ngoài điều tóm tắt nói, và chưa chạy hai bài trên video của nhóm. |
| Bài nào gần cách làm của nhóm nhất? | **STV-FSANet** (Ghimire và cộng sự, *Sensors* 2026): YOLO11l → nối vệt theo IoU → GRU hai nhánh (hình ảnh + hình học) phân loại cả vệt là lửa / khói / báo nhầm. Bài ra năm 2026 nên không nằm trong nhóm baseline 2025 ở slide 3; nhóm dùng nó để trả lời câu hỏi này. Khác biệt: nhóm chấm vệt bằng 4 đặc trưng và luật mờ giải thích được, không học GRU (slide 12). |
| Sao không dùng YOLO26n cho FireWatch? | Slide 10: YOLO26n (T_26n) nhỏ hơn — 2,50 M tham số, 5,9 GFLOPs — nhưng trên CPU chậm hơn YOLOv8n (26,3 so với 23,6 ms), mAP50 màu thấp hơn (0,657 so với 0,812; tập sạch 0,714 so với 0,759). Lửa hồng ngoại thật cao hơn (0,188 so với 0,159) nhưng chỉ từ 1 video, 69 box. T_26n học trên dữ liệu khác nên phép so này là hai model chứ không phải hai kiến trúc. Nó chạy trong v2. |

### Về số liệu và đánh giá

| Câu hỏi | Trả lời |
|---|---|
| Số liệu đo trên dữ liệu nào? | Lô đánh giá 23 video, chưa dùng cho quyết định nào. Số trên lô tune có kiểm tra chéo. Lỗi đọc file phát hiện 27/10 đã chạy lại với cấu hình không đổi, ghi trên slide 11. |
| Vì sao lỗi đọc file mà không phát hiện sớm? | Công cụ đọc video trả 0 khung mà không báo lỗi, nên video bị tính An toàn. Nhóm phát hiện khi đối chiếu số liệu với từng video; hướng sửa là cho công cụ đánh giá báo lỗi khi một video có 0 khung. |
| 8 video nhiễu có đủ không? | Không đủ để kết luận thống kê — slide đã ghi rõ khác biệt chỉ mang tính gợi ý. Kết quả nhất quán với lô tune (2/28 khi kiểm tra chéo). |
| Kappa bao nhiêu? | Hai người gán: có báo hay không 1,00; ba mức 0,38 — cả 11 chỗ khác đều là đốt giấy trong khay (một người gọi Nguy hiểm, người kia Nghi ngờ). Định nghĩa đang được viết lại: lửa to hơn bàn tay, lan sang vật khác, hoặc to dần quá 10 giây là Nguy hiểm; vòng 2 gán với ba người. Hệ thống so với người (2 mức): Tier 2 0,38, vì người gán gọi đèn cầy là An toàn còn hệ thống báo. |

### Về Tier 2

| Câu hỏi | Trả lời |
|---|---|
| Tier 2 lên Nguy hiểm nhanh hay chậm? | Chậm hơn có chủ ý: trung vị 18,7 giây từ đầu video (bản cài lại AAIML 2,7 giây; slide 11), nhưng lên Nghi ngờ ở trung vị 7,5 giây (đánh giá offline, không gửi Telegram). Đổi lại báo nhầm bằng một nửa. |
| Hai báo nhầm còn lại là gì? | Cả hai là đèn cầy / đèn dầu (`den_cay_hong_ngoai` qua luật K4 ở giây 42, `den_cay_mau` sau 92 giây). Hướng sửa: đưa ngữ cảnh "lửa hợp lệ" của Tier 3 (v2) vào Tier 2, cho khai báo đèn cố định theo camera, và đo C bỏ vùng có người cử động. |
| Phân biệt nến bàn thờ với lửa bằng gì? | Không nhận diện "cây nến" mà xét hành vi: nhỏ, ổn định, không lớn, không làm phòng sáng tối. 0/14 video nến (màu + hồng ngoại) lên Nguy hiểm khi kiểm tra chéo. |
| 15 luật lấy từ đâu, có khớp quá không? | Đặt từ khoảng giá trị đo được (slide 8), K4 thêm khi tune; báo nhầm 2/28 giữ nguyên khi kiểm tra chéo (xem dòng ngay dưới); có test duyệt mọi tổ hợp tập mờ (slide 9). |
| Tune tham số thế nào, có quá khớp không? (đã bỏ khỏi slide) | 40 video lô tune (12 cháy, 28 nhiễu), không dùng lô đánh giá. Trích xuất một lần Tier 0 + YOLO + đặc trưng, thử 80 cấu hình (thang hình dạng màu / hồng ngoại, luật K4), mỗi cấu hình chạy lại vài giây bằng code của app. Chọn: thang hình dạng hồng ngoại ×1,5 + K4. Kiểm tra quá khớp bằng bỏ-ra-một-nhóm, 22 lần: ẩn 1 nhóm, chọn cấu hình trên 21 nhóm còn lại, chỉ chấm nhóm ẩn. Lô tune, mức Nguy hiểm — trước tune: cháy→Nguy hiểm 10/12, sai 2/28, Nghi ngờ trở lên sai 11/28; tune trên cả lô (lạc quan): 11/12, 2/28, 9/28; kiểm tra chéo: 10/12, 2/28, 11/28. Báo nhầm 2/28 giữ nguyên nên không quá khớp; phần lợi thêm không giữ được nên nhóm báo dòng kiểm tra chéo. |
| Vì sao không dùng học sâu cho tầng xác nhận? | Chỉ có 40 video để tune; gradient boosting bắt 10/14 so với 14/14 của logic mờ, và không giải thích được (slide 12). Với vài trăm video quay bằng camera cố định thì đáng thử lại. |
| Độ trễ từ lúc cháy đến điện thoại? | Chưa đo trên camera thật bằng đồng hồ bấm giờ — là việc tiếp theo. Xử lý 25 ms/khung; tối thiểu khoảng 6 giây cho đám cháy rõ (4 giây dữ liệu + 2 giây giữ, slide 9). |

### Về Tier 0, Tier 1 và ban đêm

| Câu hỏi | Trả lời |
|---|---|
| Tier 0 tiết kiệm được bao nhiêu? | Hiện gần như không: YOLO vẫn chạy ở 98–100% khung, vì nhánh màu khói và nhấp nháy khớp ánh sáng trong nhà; Tier 0 thêm 32,5% thời gian trên GPU. Bỏ bớt nhánh thì mất 28–32% box lửa nên giữ nguyên — bỏ sót nguy hiểm hơn tốn tài nguyên. Không có Tier 0 hệ thống vẫn chạy thời gian thực; tiết kiệm thật cần đo ở phòng trống. |
| Vì sao chọn YOLOv8n mà không dùng mô hình lớn như bản cài lại AAIML? | Bảng model ở slide 10: YOLOv8n nhanh nhất trên CPU (23,6 ms) và mAP50 màu cao nhất (0,812). Ở mức cả hệ thống: YOLO26m chậm 6–9 lần trên CPU và báo nhầm nhiều hơn; ảnh 960 điểm ảnh tốn thêm 73% thời gian. YOLOv8n + Tier 2 đã bắt 14/14 nên lợi thế của mô hình lớn mất. |
| YOLO ban đêm có tốt không? | Ở mức box còn yếu: recall lửa trên ảnh hồng ngoại thật 0,159. Nhưng ở mức hệ thống 7/7 đám cháy đêm vẫn lên Nguy hiểm vì Tier 2 chỉ cần vài box tốt (slide 14). Việc tiếp: gán nhãn khung hồng ngoại thật từ camera của nhóm. |
| Mô hình ban đêm night_v2 có tốt hơn không? | Slide 10: khói hồng ngoại tăng 0,083 → 0,278 và LED đỏ báo nhầm giảm một nửa, nhưng trên video cháy bếp chỉ 18% khung có lửa (YOLOv8n 29%), lửa hồng ngoại thật 0,114 so với 0,159; nó cũng gọi nến hồng ngoại là lửa nên báo nhầm tăng; trong app, các lần chạy bằng night_v1/v2 trên clip đèn dầu lên Nguy hiểm, còn YOLOv8n giữ An toàn. |

### Về v2 và sản phẩm

| Câu hỏi | Trả lời |
|---|---|
| Tại sao có hai hệ thống? | Hai hướng song song trong nhóm, chung một app và cùng lô đánh giá để so công bằng (slide 13). |
| v2 so với Tier 2 thế nào? | Cùng 23 video đánh giá: v2 quét vật thể mỗi giây 13/14, báo nhầm 5/8, F1 0,79; Tier 2 14/14, 2/8, 0,90. v2 mạnh ở chỗ nói được lửa ở đâu và chấm lửa nhỏ là Nghi ngờ; yếu với điểm sáng và vật trắng ở hồng ngoại; tăng ngưỡng YOLO lên 0,10 còn tệ hơn (12/14, 6/8). Ngưỡng 0,03 chỉnh được trong app. |
| Mỗi ngày báo nhầm bao nhiêu lần? | Chưa đo — cần ghi 24–72 giờ sinh hoạt bình thường. |
| Sang nhà khác, camera khác thì sao? | Ngưỡng đặt từ dữ liệu 1–2 căn nhà, 1 camera; K phụ thuộc khoảng cách lắp. Cần thử nhà khác và bước hiệu chuẩn khi lắp đặt. |
| Thắp nến sát rèm, hệ thống báo An toàn? | Hệ thống cảnh báo **đám cháy**, không cảnh báo **nguy cơ**. Khi rèm bắt lửa, vùng lửa to lên → L, K tăng → Nguy hiểm. |
| Sao không dùng đầu báo khói rẻ? | Bổ sung chứ không thay: camera cho ảnh để xác minh từ xa, báo khi người vắng nhà, phủ vùng không có cảm biến. Nhóm chưa có số đo so sánh với đầu báo khói. |
| Quyền riêng tư? | AI chạy trên máy trong nhà; chỉ ảnh cảnh báo (và ảnh khi người nhà gõ `/anh`) ra ngoài qua Telegram; không gửi video. Bot chỉ trả lời chat của gia đình. |

### Câu hỏi về kế hoạch

| Câu hỏi | Trả lời |
|---|---|
| Từ giờ đến bảo vệ làm gì? | Bốn việc: (1) đo độ trễ thật từ lúc châm lửa đến điện thoại rung; (2) gán nhãn vòng 2 với định nghĩa mới và ba người; (3) gán nhãn khung hồng ngoại thật để tăng sức YOLO ban đêm; (4) ghép Tier 3 ngữ cảnh vật thể của v2 vào Tier 2, cho khai báo đèn cố định, rồi đo lại trên lô đánh giá. Sau đó viết báo cáo cuối từ nhật ký 34 nhận định. |
