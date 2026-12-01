# Kịch bản thuyết trình — Review 2 (khớp với `review2_EN.pdf` bản rút gọn, 15 slide)

> Slide tiếng Anh, nói tiếng Việt. Mọi con số lấy từ `docs/04_experiment_log.md` (Nhận định 16–34, gồm mục "Sửa sau đánh giá"
> 27/10 — số trên slide là **số đã sửa**) và các thư mục `runs/eval/`. Nguồn HTML: `docs/review2/review2_EN.html`. Bản 28/10/2026.
> Bản 28 slide đầy đủ (có các slide Tier 0, kappa, hạn chế) vẫn còn ở `D:\fpt\do an\REVIEW2_FINAL\`.

## Phân công

| Người | Slide | Nội dung | Thời lượng |
|---|---|---|---|
| Nguyễn Bảo Hân · SE182364 | 1–5 | Bìa, việc đã làm từ Review 1, luồng hệ thống, kiến trúc, dữ liệu + quy trình đánh giá | ~6 phút |
| Huỳnh Quốc Cường · SE183737 | 6–11 | Tier 2: đo trước khi thiết kế, logic mờ, từ điểm đến cảnh báo, kết quả cuối, vì sao logic mờ, hệ thống v2 | ~9 phút |
| Nguyễn Xuân Hoàng · SE183154 | 12–15 | Ban đêm, app FireWatch + Telegram, bước tiếp theo, tổng kết + cảm ơn | ~5 phút |

**Tổng ~20 phút.** Nếu phải rút còn 15 phút: nói lướt slide 5 (một câu: "lô đánh giá chạy đúng một lần") và slide 10 (một câu:
"học máy chỉ bắt 10/14").

**Nguyên tắc khi nói:** (1) luôn nói con số đo trên **video nào** (lô chỉnh hay lô đánh giá); (2) với slide sơ đồ, chỉ tay theo
mũi tên từ trái sang phải; (3) phần chưa làm được trình bày là **bước tiếp theo**, nhưng khi hội đồng hỏi thì trả lời thẳng bằng số
(bảng hỏi đáp cuối file).

---

# PHẦN 1 — NGUYỄN BẢO HÂN (slide 1–5)

## Slide 1 — Bìa
Chào thầy cô. Nhóm báo cáo Review 2 của đồ án phát hiện sớm lửa và khói bằng camera trong nhà. Ở Review 1, nhóm hứa làm tầng xác
nhận theo thời gian và cảnh báo thật. Hôm nay cả hai đã chạy trên camera trong nhà và đã được đánh giá trên những video hệ thống
**chưa từng thấy**. Phần 1 em trình bày tiến độ, luồng hệ thống, kiến trúc và cách đánh giá; phần 2 bạn Cường trình bày Tier 2 và
kết quả; phần 3 bạn Hoàng trình bày ban đêm, sản phẩm và bước tiếp theo.

## Slide 2 — Những gì Review 1 còn mở, giờ đã giao
Bảng lấy đúng danh sách "chưa làm" của Review 1. **Tier 2**: đo đặc trưng trước, rồi theo dõi vệt + 4 đặc trưng + logic mờ, chỉ chỉnh
trên một lô video — bắt 14/14 đám cháy chưa thấy. **Cảnh báo**: app FireWatch và Telegram có ảnh kèm lý do bằng chữ. **Ban đêm**: nến
hồng ngoại được xử lý ngay trong Tier 2 bằng quy tắc lõi sáng; 7/7 đám cháy hồng ngoại được xác nhận. **Dữ liệu**: 63 video có nhãn, chia
theo video thành lô chỉnh và lô đánh giá. **Kiểm tra nhãn**: hai thành viên tự gán nhãn độc lập, không xem kết quả hệ thống — đồng ý
tuyệt đối về việc có cần báo hay không. Thêm trong quá trình làm: tab Quay video và hệ thống v2 của nhóm chọn được ngay trong app.
Quyền riêng tư không đổi: AI chạy trong nhà, chỉ ảnh cảnh báo ra ngoài, và chỉ khi mức tăng lên.

## Slide 3 — Luồng hệ thống: từ ống kính đến điện thoại
Đi theo mũi tên: camera EZVIZ phát RTSP, khung thu về rộng 640 → **Tier 0** bốn nhánh rẻ quyết định có đánh thức YOLO không →
**Tier 1** YOLOv8n vẽ box lửa và khói, ngưỡng 0,25 → **Tier 2** (mới) nối box thành vệt, tính 4 đặc trưng mỗi 0,5 giây, luật mờ ra điểm
rủi ro 0–100, Nguy hiểm phải giữ 2 giây → **Đầu ra** (mới): chốt Nguy hiểm đến khi người bấm "Đã kiểm tra — an toàn", Telegram gửi ảnh
kèm lý do. Hàng dưới: hệ thống v2 của nhóm là một bộ máy thay thế, chọn trong app, chạy máy chủ riêng; FireWatch gửi khung sang, cảnh
báo và lịch sử dùng chung. Ví dụ lý do thật: "Nguy hiểm 84/100 — vệt lửa cỡ vừa 5,1% khung, lớn lên, ánh sáng cảnh dao động — luật R6".
Tốc độ 25 ms mỗi khung, khoảng 28 khung/giây, dư cho camera 15 khung/giây.

## Slide 4 — Kiến trúc: cascade ba tầng, Tier 2 đã được lấp đầy
Hàng trên là kiến trúc: đầu vào → Tier 0 cổng rủi ro (chuyển động, màu lửa/khói, nhấp nháy, CNN nhỏ) → Tier 1 YOLOv8n → Tier 2 xác
nhận theo thời gian (vệt; K kích thước, H đổi hình dạng, L lớn lên, C dao động sáng cả cảnh; 15 luật mờ) → ba mức: An toàn bỏ qua,
Nghi ngờ gửi ảnh, Nguy hiểm chốt và nhắc lại. Ba thẻ dưới: Tier 0 đặt **bỏ sót là ưu tiên số một** — giữ 100% box lửa, không mất gì
trước Tier 1; Tier 1 mAP50 0,812, 19 ms/khung trên CPU, chọn sau khi so ở mức cả hệ thống; Tier 2 biến box theo thời gian thành quyết
định có lý do, tách nến bàn thờ khỏi đám cháy thật. Khung tối cuối slide là nguyên tắc thiết kế: các tầng đầu không bao giờ bỏ một
đám cháy; chỉ Tier 2 quyết định, và quyết định nào cũng kèm lý do.

## Slide 5 — Dữ liệu và quy trình đánh giá
Lô chỉnh 40 video: 12 đám cháy, 28 nhiễu — nến bàn thờ màu và hồng ngoại, LED hồng ngoại, đèn dầu, nhang, LED đỏ, nắng qua rèm, khói
bếp, hơi nước — dùng để thiết kế và chỉnh Tier 2. Lô đánh giá 23 video: 14 đám cháy, 9 nhiễu — **không dùng cho quyết định nào**; 8
video nhiễu quay **sau** khi thiết kế đã chốt. Bốn quy tắc trong bảng: chia theo video chứ không theo khung (khung liền nhau gần giống
hệt, chia theo khung làm số đẹp giả); tiêu chí chỉnh viết trước mỗi lần chạy — không sót lửa, rồi ít báo nhầm Nguy hiểm, rồi ít báo
nhầm Nghi ngờ; lô đánh giá chạy một lần, không sửa sau; chấm theo video ở mức cảnh báo — vì người nhà quan tâm điện thoại có reo không.
**Câu nối:** "Bạn Cường sẽ trình bày Tier 2 được thiết kế từ số đo thế nào và kết quả trên lô đánh giá này."

---

# PHẦN 2 — HUỲNH QUỐC CƯỜNG (slide 6–11)

## Slide 6 — Đo trước khi viết Tier 2
Trước khi code, nhóm đo các đặc trưng định dùng trên video thật, lửa so với nến, bằng AUC (0,5 = đoán bừa, 1 = tách hoàn hảo). Tần số
nhấp nháy chỉ 0,57 vì nến cũng nhấp nháy; lan rộng 4 giây 0,51 vì box tự rung; bền vững 0,39 — chỉ dùng để xác nhận vệt. Kích thước
box gần 1,0 và dao động sáng cả cảnh tách rõ → thành đầu vào. Bốn đặc trưng cuối cùng: **K** kích thước (nến 0,3–0,5% khung, lửa
1,6–12%), **H** đổi hình dạng (thang riêng cho màu và hồng ngoại), **L** lớn lên (nến ≈ 0,89, lửa 1,4 trở lên), **C** dao động sáng cả
phòng — không phụ thuộc YOLO. Phát hiện ở hồng ngoại: YOLO gọi nến là "khói"; quy tắc lõi sáng (≥ 30% điểm ảnh bão hoà) đưa vệt đó
sang luật lửa, nơi hình dạng ổn định giữ nó ở An toàn.

## Slide 7 — Logic mờ: 15 luật đọc được
Đồ thị là các hàm thuộc, điểm gãy đặt từ khoảng giá trị đo ở slide trước. Bảng là các luật tiêu biểu: R1 nhỏ + ổn định + không lớn →
An toàn (nến); R3 nhỏ + lớn lên → Nghi ngờ; R6 vừa + lớn lên → Nguy hiểm; R8 lớn + cảnh dao động mạnh → Nguy hiểm; R10 lớn + ổn định +
không lớn + cảnh yên (đèn, nắng) → Nghi ngờ. Mamdani tự viết: min cho VÀ, max để gộp, trọng tâm ra điểm. 11 luật cho vệt lửa, 4 cho
vệt khói. Có test duyệt mọi tổ hợp tập mờ để không tình huống nào thiếu luật.

## Slide 8 — Từ điểm đến cảnh báo
Ba lớp an toàn: **xác nhận** — vệt phải ở Nguy hiểm liên tục 2 giây, trong lúc chờ hiện Nghi ngờ; **chốt** — Nguy hiểm giữ đến khi người
bấm "Đã kiểm tra — an toàn", Telegram nhắc mỗi 30 giây; **giữ** — Nghi ngờ chỉ hạ sau 60 giây không còn box nào. Mỗi cảnh báo kèm luật
mạnh nhất và 4 giá trị đo, bằng tiếng Việt — ảnh bên phải là tin Telegram thật. Chỉnh không quá khớp: 80 cấu hình được phát lại trên lô
chỉnh bằng đúng code của app; báo nhầm Nguy hiểm giữ 2/28 khi kiểm tra chéo giấu từng nhóm.

## Slide 9 — Kết quả cuối trên video chưa từng thấy
Chạy một lần trên 23 video đánh giá. Tier 2 bắt đủ **14/14** đám cháy, gồm 7 đám cháy hồng ngoại; báo nhầm Nguy hiểm **2/8** trên
nhiễu mới — cả hai là đèn dầu, còn LED đỏ và đèn flash không lên Nguy hiểm; F1 **0,90**, cao nhất. Cảnh báo đầu tiên (Nghi ngờ) trung vị
7,5 giây tính từ đầu video. Bảng: cùng đầu ra Tier 0 + YOLO, cách của bài AAIML cũng 14/14 nhưng báo nhầm 4/8 — Tier 2 bằng một nửa;
cách đếm tỉ lệ đơn giản báo nhầm 2/8 nhưng sót 2 đám cháy. Hai thẻ dưới: 0/6 nến hồng ngoại và 0/8 nến màu lên Nguy hiểm (kiểm tra chéo
trên lô chỉnh); chạy trong app thật cho cùng kết quả trong vòng một giây.
**Dòng chú thích nhỏ — đọc lên:** "Ngày 27/10 nhóm phát hiện ở lần chạy đầu 2 video nhiễu không đọc được do lỗi tên file. Nhóm chạy lại với
cấu hình không đổi; phần lửa ra y hệt. Số trên slide là số đã sửa."

## Slide 10 — Vì sao logic mờ
Cùng 4 đặc trưng, cùng cách theo dõi, chỉ đổi cách chấm điểm. Ngưỡng cứng sót 1 đám cháy và có 697 thời điểm không luật nào áp dụng.
Học máy GBT chỉ bắt 10/14 và báo nhầm gấp đôi. Dấu sao: GBT được kiểm tra chéo; logic mờ cũng giữ 2/28 khi kiểm tra chéo; ngưỡng cứng
thì chưa. Ba lý do: tổng quát tốt hơn — GBT học "rung là cháy" vì phần lớn video lửa để chỉnh quay bằng điện thoại, nên sót đám cháy quay
bằng camera cố định; ranh giới mềm — không có khe hở; hợp với sản phẩm gia đình — giải thích được từng cảnh báo.

## Slide 11 — Hướng thứ hai của nhóm: v2
v2 là hướng song song trong nhóm: Tier 0 MOG2 bỏ qua cảnh tĩnh → YOLO26n ngưỡng thấp → Tier 2 logic mờ theo vệt, 4 mức → **Tier 3 ngữ
cảnh đồ vật**: YOLOE và mô hình học từ ảnh dựng 3D, CLIP kiểm tra lại — nói được "lửa trên túi nilon, cạnh nồi" hay "trong bàn thờ — lửa
hợp lệ", quét mỗi giây. Bảng trên cùng lô đánh giá: Tier 2 14/14, báo nhầm 2/8, F1 0,90; v2 1.1 quét mỗi giây — đúng cấu hình đang chạy
trong FireWatch — 13/14, 5/8, F1 0,79. v2 chạy ở máy chủ riêng, không sửa dòng code nào của nhóm, tái lập đúng kết quả kiểm định (Nguy
hiểm ở 18,93 giây trên video bếp mẫu). Mỗi hướng mạnh một mặt: Tier 2 ít báo nhầm nhất; v2 nói được lửa **ở đâu** và chấm lửa nhỏ là
Nghi ngờ.
**Câu nối:** "Phần cuối, bạn Hoàng trình bày ban đêm, sản phẩm FireWatch và các bước tiếp theo."

---

# PHẦN 3 — NGUYỄN XUÂN HOÀNG (slide 12–15)

## Slide 12 — Ban đêm và hồng ngoại
Ban đêm hệ thống vẫn bắt mọi đám cháy: 7/7 đám cháy hồng ngoại chưa từng thấy — 4 ngoài vườn, 3 đốt giấy trong nhà — đều lên Nguy hiểm;
Tier 2 chỉ cần vài box tốt trong vài giây, không cần mọi khung. 0/6 nến bàn thờ hồng ngoại lên Nguy hiểm. Trong app, đốt giấy hồng ngoại
lên Nguy hiểm và gửi Telegram sau 14 giây. Cách xử lý: nhận chế độ camera mỗi khung; màu và hồng ngoại có thang đổi hình dạng riêng; lửa
trắng bão hoà xét bằng hình dạng chứ không bằng độ sáng; nến bị YOLO gọi là "khói" được đưa sang luật lửa nhờ lõi sáng. Nhóm đã so dữ
liệu đêm, huấn luyện hồng ngoại giả và các mô hình của bài AAIML ở mức cả hệ thống — YOLOv8n + Tier 2 cân bằng nhất.

## Slide 13 — Sản phẩm: FireWatch + Telegram
Một app chạy trong nhà cho kiểm thử, giám sát và cảnh báo. Ảnh: nến bàn thờ hồng ngoại, YOLO vẽ "smoke 0,53", Tier 2 thấy lõi sáng ổn
định nên giữ An toàn. Ba tab: Kiểm thử video — chạy cả hệ thống trên video bất kỳ, có lịch sử; Giám sát trực tiếp — tự tìm camera, báo
"mất camera"; Quay video — lưu video gốc cho tập dữ liệu. Cảnh báo: Nghi ngờ một ảnh, tối đa 2 phút một lần; Nguy hiểm nhắc mỗi 30 giây
đến khi bấm "Đã xem"; tắt tiếng không bao giờ chặn Nguy hiểm hay "mất camera"; bot chỉ trả lời chat của chủ nhà. Chọn bộ máy Tier 2 hay
v2 cho từng lần chạy.

## Slide 14 — Bốn bước tới buổi bảo vệ
(1) **Độ trễ thật**: đo từ lúc châm lửa đến điện thoại rung trên camera thật bằng đồng hồ bấm giờ — xử lý đã là 25 ms/khung. (2) **Gán
nhãn vòng 2**: người gán đã đồng ý tuyệt đối về có báo hay không; vòng 2 làm rõ ranh giới Nghi ngờ và Nguy hiểm với ba người gán. (3) **Dữ
liệu đêm**: gán nhãn ảnh hồng ngoại từ camera của nhóm để tăng sức YOLO ban đêm. (4) **Kết hợp hai hướng**: đưa ngữ cảnh "lửa hợp lệ"
của v2 (bàn thờ, đèn) vào Tier 2, cho người lắp khai báo đèn cố định theo camera. Sau đó: báo cáo cuối và slide bảo vệ, viết từ nhật ký
thí nghiệm 34 nhận định có ngày tháng.

## Slide 15 — Tổng kết và cảm ơn
Tier 2 đã xong và đứng vững trên video chưa từng thấy: 14/14 đám cháy, gồm 7 hồng ngoại; báo nhầm Nguy hiểm 2/8 trên nhiễu mới — bằng
một nửa cách của bài AAIML; F1 0,90, cao nhất các bộ máy đã thử; 25 ms mỗi khung trên máy tính gia đình. Nhóm cảm ơn thầy cô đã lắng
nghe và sẵn sàng trả lời câu hỏi. (Nếu có thời gian: chuyển sang demo — xem `DEMO_REVIEW2/HUONG_DAN_HOI_TRUONG.md`.)

---

## Câu hỏi hội đồng có thể hỏi — trả lời ngắn

Các điểm dưới đây đã bỏ khỏi slide để bài gọn, nhưng **phải trả lời thẳng bằng số** nếu được hỏi.

| Câu hỏi | Trả lời (kèm số) |
|---|---|
| Số liệu này đo trên dữ liệu nào? | Lô đánh giá 23 video, chưa dùng cho quyết định nào. Số trên lô chỉnh có kiểm tra chéo. Lỗi đọc file phát hiện ngày 27/10 đã chạy lại với cấu hình không đổi và báo riêng (slide 9). |
| Tier 2 lên Nguy hiểm nhanh hay chậm? | Chậm hơn có chủ ý: trung vị 18,7 giây từ đầu video (cách AAIML 2,7 giây), nhưng Nghi ngờ đã gửi ảnh lúc 7,5 giây. Tier 2 chờ bằng chứng lửa lớn lên — đổi lại báo nhầm bằng một nửa. |
| Tier 0 tiết kiệm được bao nhiêu? | Hiện gần như không: YOLO vẫn bị đánh thức ở 98–100% khung vì nhánh màu khói và nhấp nháy khớp ánh sáng trong nhà; Tier 0 thêm 32,5% thời gian trên GPU. Bỏ bớt nhánh thì mất 28–32% box lửa nên giữ nguyên — bỏ sót nguy hiểm hơn tốn tài nguyên. Tiết kiệm thật cần đo ở phòng trống; không có Tier 0 hệ thống vẫn chạy thời gian thực. |
| Kappa bao nhiêu? | Hai người gán: có báo hay không 1,00; ba mức 0,38 — cả 11 chỗ khác đều là đốt giấy trong khay (Nguy hiểm vs Nghi ngờ), nên định nghĩa đang được viết lại. Hệ thống so với người (2 mức): Tier 2 0,38, vì người gán gọi đèn cầy là An toàn còn hệ thống báo. |
| Hai báo nhầm còn lại là gì? | Cả hai là đèn cầy / đèn dầu (`den_cay_hong_ngoai` qua luật K4, `den_cay_mau` sau 92 giây). Đèn dầu cầm tay sát camera là hạn chế đã biết; hướng sửa là ngữ cảnh "lửa hợp lệ" (slide 14, bước 4). |
| Độ trễ từ lúc cháy đến điện thoại? | Chưa đo trên camera thật — bước 1 của slide 14. Xử lý 25 ms/khung; tối thiểu khoảng 6 giây cho đám cháy rõ (4 giây dữ liệu + 2 giây giữ). |
| Phân biệt nến bàn thờ với lửa bằng gì? | Không nhận diện "cây nến" mà xét hành vi: nhỏ, ổn định, không lớn, không làm phòng sáng tối. 0/14 video nến (màu + hồng ngoại) lên Nguy hiểm khi kiểm tra chéo. |
| Vì sao không dùng học sâu cho tầng xác nhận? | Chỉ có 40 video để chỉnh; GBT bắt 10/14 so với 14/14 của logic mờ, và không giải thích được. Với vài trăm video quay bằng camera cố định thì đáng thử lại. |
| Tại sao có hai hệ thống (Tier 2 và v2)? | Hai hướng song song trong nhóm, chung một app và cùng lô đánh giá để so công bằng (slide 11). v2 1.1 báo nhầm 5–6/8 tuỳ cấu hình, yếu với điểm sáng và vật trắng ở hồng ngoại; tăng ngưỡng YOLO lên 0,10 còn tệ hơn (12/14, 6/8). |
| Mỗi ngày báo nhầm bao nhiêu lần? | Chưa đo — cần ghi 24–72 giờ sinh hoạt bình thường; đi cùng việc quay phòng trống. |
| Sang nhà khác, camera khác thì sao? | Ngưỡng đặt từ dữ liệu 1–2 căn nhà, 1 camera; K phụ thuộc khoảng cách lắp. Cần thử nhà khác và bước hiệu chuẩn khi lắp đặt. |
| Thắp nến sát rèm, hệ thống báo An toàn? | Hệ thống cảnh báo **đám cháy**, không cảnh báo **nguy cơ**. Khi rèm bắt lửa, vùng lửa to lên → L, K tăng → Nguy hiểm. |
| Sao không dùng đầu báo khói rẻ? | Bổ sung chứ không thay: camera cho ảnh để xác minh từ xa, báo khi người vắng nhà, phủ vùng không có cảm biến. |
| 15 luật lấy từ đâu, có khớp quá không? | Đặt từ khoảng giá trị đo được (slide 6), K4 thêm khi chỉnh; báo nhầm 2/28 giữ nguyên khi kiểm tra chéo; test duyệt mọi tổ hợp tập mờ. |

## Xuất lại PDF sau khi sửa HTML

```powershell
& "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --headless=new --disable-gpu --no-pdf-header-footer `
  --virtual-time-budget=15000 --print-to-pdf="D:\fpt\do an\review2_EN.pdf" `
  "file:///D:/fpt/do%20an/FIRE_SMOKE_DETECT/docs/review2/review2_EN.html"
```
