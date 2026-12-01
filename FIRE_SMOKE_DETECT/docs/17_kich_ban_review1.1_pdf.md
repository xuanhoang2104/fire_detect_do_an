# Kịch bản thuyết trình — bản khớp với `review1.1.pdf`

> Dùng file này khi trình chiếu bằng **`D:\fpt\do an\review1.1.pdf`** (24 slide).
> Nếu trình chiếu bằng deck trên web (26 slide, dạng ít chữ), dùng `docs/15_kich_ban_thuyet_trinh.md`.
> Hai file đánh số slide khác nhau, đừng dùng lẫn.
>
> Lời nói lấy từ ghi chú gốc của đúng phiên bản đã xuất ra PDF, đã thêm tên thành viên và sửa
> những chỗ không khớp PDF. Cập nhật 23/09/2026: đã sắp lại thứ tự slide, đổi phân công, và sửa chữ
> trên slide 20 và 22.

## Phân công

| Người | Slide | Nội dung phụ trách | Thời lượng |
|---|---|---|---|
| Nguyễn Bảo Hân · SE182364 | 1–9 | Bìa, bài toán, tổng quan, luồng hoạt động, phương pháp, dữ liệu, video tự quay, kiến trúc | ~11 phút |
| Huỳnh Quốc Cường · SE183737 | 10–19 | Tầng 0, chọn model, FP32, ảnh chụp huấn luyện, tầng 1, kết quả, tầng 2, phân biệt nhiễu | ~15 phút |
| Nguyễn Xuân Hoàng · SE183154 | 20–25 | Camera hồng ngoại, huấn luyện hồng ngoại, đóng góp, hướng đi, tổng kết, cảm ơn | ~8 phút |

**Tổng: ~34 phút.** Nếu bị giới hạn 20 phút, cắt theo thứ tự: slide 5 (phương pháp làm việc),
slide 11 (so sánh hai kiến trúc tầng 0), slide 16 (dự đoán và ma trận nhầm lẫn). Ba slide này dễ trả lời
bằng miệng khi được hỏi.

Chỗ chuyển người đã viết sẵn câu nối ở cuối slide 9 và slide 19 — **đừng bỏ câu nối**.

## Danh sách slide

| # | Mã slide | Tên | Người nói |
|---|---|---|---|
| 1 | cover | Bìa | Hân |
| 2 | van-de | Hai mục tiêu kéo ngược chiều nhau | Hân |
| 3 | tong-quan-sp | Tổng quan sản phẩm | Hân |
| 4 | luong-tong | Luồng hoạt động — từ ống kính đến điện thoại | Hân |
| 5 | phuong-phap | Phương pháp làm việc | Hân |
| 6 | du-lieu | Dữ liệu: hai luồng, hai mục đích | Hân |
| 7 | video-nhieu | Video nhiễu nhóm tự quay | Hân |
| 8 | video-lua | Video lửa thật — ban ngày và ban đêm | Hân |
| 9 | kien-truc | Kiến trúc đề xuất — chuỗi ba tầng | Hân |
| 10 | tier0 | Tầng 0 — Cổng lọc rủi ro | Cường |
| 11 | model-tier0 | Chọn mô hình cho tầng 0 | Cường |
| 12 | tier0-fp32 | Sản phẩm chạy FP32, không phải INT8 | Cường |
| 13 | demo-tier0 | Ảnh chụp lần huấn luyện tầng 0 | Cường |
| 14 | tier1 | Tầng 1 — Kiến trúc YOLOv8n | Cường |
| 15 | demo-tier1 | Ảnh chụp lần huấn luyện tầng 1 | Cường |
| 16 | demo-tier1-pred | Mô hình tầng 1 dự đoán thật trên ảnh kiểm tra | Cường |
| 17 | ketqua-tier1 | Kết quả tầng 1 và chẩn đoán | Cường |
| 18 | tier2 | Tầng 2 — Xác nhận theo thời gian | Cường |
| 19 | phan-biet | Cơ sở khoa học của tầng 2 | Cường |
| 20 | van-de-ir | Ban đêm camera chuyển hồng ngoại | Hoàng |
| 21 | huanluyen-ir | Phương pháp huấn luyện cho camera hồng ngoại | Hoàng |
| 22 | cai-tien | Đóng góp mới | Hoàng |
| 23 | huong-di | Hướng đi tiếp theo | Hoàng |
| 24 | tong-ket | Tổng kết | Hoàng |
| 25 | cam-on | Cảm ơn | Hoàng |

---

# PHẦN 1 — NGUYỄN BẢO HÂN (slide 1–9)

## Slide 1 — Bìa

Kính chào thầy cô và các bạn. Nhóm em báo cáo đồ án: hệ thống phát hiện cháy và khói sớm cho hộ gia đình, dùng camera IP thông thường và xử lý AI ngay tại máy tính trong nhà.

Điểm khác biệt của đề tài không nằm ở việc nhận ra ngọn lửa, vì việc đó đã có nhiều nghiên cứu làm được. Cái khó nằm ở chỗ hệ thống phải sống được trong nhà người Việt: bàn thờ thắp nhang mỗi ngày, bếp xào nấu ra khói, ấm nước bốc hơi, đèn ngủ màu đỏ. Tất cả những thứ đó đều giống lửa trên một khung hình tĩnh.

Bài báo cáo hôm nay do ba thành viên trình bày. Em là Nguyễn Bảo Hân, phụ trách phần bài toán, tổng quan sản phẩm, dữ liệu, video nhóm tự quay và kiến trúc. Bạn Huỳnh Quốc Cường trình bày ba tầng mô hình, lựa chọn model và kết quả đã đo được. Bạn Nguyễn Xuân Hoàng trình bày bài toán camera hồng ngoại ban đêm, cách huấn luyện mô hình cho ảnh hồng ngoại, đóng góp của nhóm và hướng đi tiếp theo.

Em xin bắt đầu.

## Slide 2 — Hai mục tiêu kéo ngược chiều nhau

Trước khi nói về mô hình, em xin nêu rõ bài toán, vì toàn bộ thiết kế sau này đều sinh ra từ đây.

Một hệ cảnh báo cháy có hai mục tiêu kéo ngược chiều nhau. Mục tiêu thứ nhất là không bỏ sót đám cháy thật, đo bằng recall, nhóm em đặt mốc từ 95 đến 98 phần trăm. Mục tiêu thứ hai là không báo động giả.

Vấn đề là hai mục tiêu này triệt tiêu nhau. Nếu em hạ ngưỡng thật thấp để không bỏ sót cái gì, thì máy sẽ báo động liên tục vì nhang, vì khói bếp, và người dùng sẽ tắt hệ thống đi. Lúc đó recall một trăm phần trăm cũng vô nghĩa. Ngược lại, nếu em nâng ngưỡng lên cho yên tĩnh, thì đám cháy nhỏ mới bùng, đúng lúc quan trọng nhất, lại không bị bắt.

Kết luận là: một mô hình với một ngưỡng duy nhất không giải được cả hai. Nhóm em chia thành ba tầng, mỗi tầng nhận một mục tiêu riêng. Slide tiếp theo em trình bày tổng quan sản phẩm.

## Slide 3 — Tổng quan sản phẩm

Trước khi đi vào kỹ thuật, em xin cho thầy cô một bức tranh tổng quan: sản phẩm gồm năm khối, mỗi khối làm một việc, và em nói luôn khối nào đã chạy được, khối nào chưa.

Khối một là thu hình. Nó đọc luồng video từ camera trong mạng nhà, hạ từ mười lăm xuống mười hình một giây, và luôn giữ sẵn bốn giây gần nhất. Khối này đã chạy thật trên camera.

Khối hai là tầng không, cổng lọc. Nó lọc rẻ trên mọi khung hình và quyết định có đáng gọi tầng một hay không. Khối này đã chạy thật, và chạy ở dạng FP32 chứ không phải INT8, em sẽ giải thích ở phần sau vì sao.

Khối ba là tầng một, định vị. Nó khoanh vùng lửa và khói bằng khung bao. Khối này đã có bản nền và đang được cải thiện.

Khối bốn là tầng hai, xác nhận theo thời gian. Khối này chưa làm, nhóm em xếp vào hướng đi tiếp theo.

Khối năm là cảnh báo và bảng theo dõi. Cũng chưa làm.

Nhóm em xin nói rõ ngay từ đầu để thầy cô theo dõi cho dễ: ba khối đầu có bằng chứng chạy thật, và nhóm sẽ chiếu video tự quay cùng ảnh chụp kết quả huấn luyện ngay trong bài này. Hai khối cuối nhóm vẫn trình bày thiết kế và cách kiểm chứng đã chuẩn bị sẵn, nhưng ghi rõ là chưa chạy, không nhận là đã có.

## Slide 4 — Luồng hoạt động — từ ống kính đến điện thoại

Đây là luồng hoạt động tổng thể, đọc từ trái sang phải theo năm giai đoạn.

Thu hình: camera EZVIZ CS-H1c, loại dân dụng giá rẻ, phát luồng RTSP trong mạng wifi nhà, ảnh Full HD mười lăm hình một giây. Xin nhấn mạnh điểm hay bị hiểu nhầm: camera này không có chip AI, nên không có bước nào là nạp mô hình vào camera.

Đọc luồng: máy chủ đặt trong nhà hạ về mười hình một giây, giữ bốn giây gần nhất trong bộ đệm vòng, và tự kết nối lại khi rớt mạng. Khối này đã chạy thật trên camera, đạt chín phẩy sáu sáu hình một giây và không rớt kết nối lần nào.

Xử lý AI: ba tầng mô hình, tầng sau chỉ chạy khi tầng trước gọi. Bạn thứ hai sẽ đi sâu từng tầng.

Phân mức: đầu ra không phải có hay không, mà là ba mức an toàn, nghi ngờ, nguy hiểm.

Hành động: nghi ngờ thì nhắn Zalo kèm ảnh, nguy hiểm thì thêm còi và ngắt gas, và mọi thứ được ghi nhật ký. Khối này nhóm ghi rõ là chưa làm, thuộc hướng đi tiếp theo.

Dải vàng là lý do nhóm chọn xử lý ngay trong nhà: riêng tư vì chỉ một ảnh rời khỏi nhà, độ trễ thấp vì không chờ Internet, chi phí bằng không, và khi mất mạng thì còi vẫn kêu, chỉ tin Zalo bị chậm.

## Slide 5 — Phương pháp làm việc

Về phương pháp làm việc, nhóm em chia thành bốn giai đoạn trong tám tuần, mỗi giai đoạn kết thúc bằng một thứ chạy được chứ không phải một bản báo cáo.

Giai đoạn một là nền móng: chốt kiến trúc, chốt năm tiêu chí thành công đo được, khảo sát tài liệu và xác minh dữ liệu.

Giai đoạn hai xây tầng không, gồm ba nhánh xử lý ảnh cổ điển không cần huấn luyện, cộng một mạng nơ-ron nhẹ.

Giai đoạn ba làm tầng một và tầng hai, tức là phần học máy nặng nhất.

Giai đoạn bốn ghép toàn hệ thống và đánh giá.

Hai nguyên tắc nhóm em tự đặt ra và giữ suốt quá trình. Thứ nhất, mỗi bước phải chạy được và kiểm chứng được rồi mới sang bước sau, không viết hết code rồi mới chạy, vì như vậy sẽ không biết lỗi nằm ở đâu. Thứ hai, mỗi lần thí nghiệm chỉ đổi đúng một thứ, và ghi vào nhật ký thí nghiệm ngay, vì đến tuần thứ tám sẽ không ai nhớ nổi lần huấn luyện nào cho kết quả nào.

Hai nguyên tắc này là lý do những con số nhóm em trình bày hôm nay đều truy lại được nguồn.

## Slide 6 — Dữ liệu: hai luồng, hai mục đích

Slide cuối phần của em nói về dữ liệu. Nhóm em có hai luồng dữ liệu phục vụ hai mục đích khác nhau.

Luồng trên là dữ liệu công khai, dùng để dạy mô hình nhận ra lửa và khói. Ba bộ, tổng ba mươi ba nghìn ảnh, trong đó gần mười nghìn ảnh nền không có lửa. Có một việc nhóm em phải làm rất kỹ ở đây: một trong ba bộ đánh số lớp ngược so với hai bộ kia, tức là số không của nó là khói chứ không phải lửa. Nếu không phát hiện, mô hình sẽ học lửa thành khói và toàn bộ kết quả về sau đều sai. Nhóm em xác minh bằng hai cách độc lập, đếm số liệu và mở ảnh ra nhìn.

Luồng dưới là video nhóm tự quay, và đây mới là phần đóng góp riêng. Sáu loại nhiễu đặc thù nhà Việt Nam. Hiện có hai mươi ba video, trong đó bốn video lửa thật quay ban đêm bằng chính camera của đề tài.

Dòng cuối cùng giải thích vì sao phải tự quay: bộ dữ liệu công khai gần như toàn ảnh ngoài trời và cháy đã lớn. Nó dạy được cảnh ngoài trời không cháy, nhưng không dạy được phòng khách có đèn đỏ thì không phải cháy.

Hai slide tiếp theo em xin chiếu thẳng video nhóm đã quay, để thầy cô thấy dữ liệu thật chứ không chỉ nghe con số.

## Slide 7 — Video nhiễu nhóm tự quay

> **Trong PDF chỉ có ảnh tĩnh, video không chạy.** Nếu muốn chiếu video thật, mở deck trên web
> ở slide tương ứng. Lời nói dưới đây đã viết cho trường hợp chiếu PDF.

Đây là phần dữ liệu nhóm em tự quay, và em xin cho thầy cô xem hình thật chứ không chỉ kể. Bốn ô là khung hình trích từ bốn video, mỗi video dài từ ba mươi đến năm mươi tám giây.

Ô thứ nhất là nhang bàn thờ. Đây là ca khó nhất của đề tài, vì nhang có khói thật, có màu thật, và tồn tại rất lâu. Không có mẹo nào lách được, phải dùng đặc trưng thời gian.

Ô thứ hai là nấu ăn trong bếp. Camera đặt đúng vị trí sẽ lắp thật, góc cao nhìn xuống bếp, chứ không phải đặt cho đẹp.

Ô thứ ba là ấm nước đun sôi. Hơi nước ở đây rất loãng, mắt người nhìn còn khó thấy, nhưng luật màu khói của tầng không vẫn bắt được. Đó chính là kiểu báo nhầm mà đề tài phải xử lý.

Ô thứ tư là nắng chiếu qua rèm cửa, quay bằng chính camera của đề tài. Rèm màu cam đứng trước nắng rất giống ánh lửa.

Dòng dưới cùng em xin nói thẳng phần còn thiếu: nhóm chưa quay được nhóm đèn LED đỏ, và mới có hai mươi ba trên bốn mươi hai video. Đây là việc đang chặn cả dò ngưỡng lẫn đánh giá cuối, nhóm em coi là đường găng.

## Slide 8 — Video lửa thật — ban ngày và ban đêm

Đây là nhóm video đối chứng, tức là lửa thật. Nhóm em đốt giấy trong tầm kiểm soát, có người trông và có nước sẵn bên cạnh, không đốt lớn.

Ô bên trái là ban ngày, camera ở chế độ màu. Nhóm em cố tình quay từ lúc lửa vừa mới bén, vì đó mới là khoảnh khắc hệ thống cần bắt được. Lửa đã cháy to thì ai cũng thấy rồi.

Ô ở giữa là cùng cảnh đó nhưng ban đêm, camera tự chuyển sang hồng ngoại. Video này hồng ngoại một trăm phần trăm khung hình, nhóm em đã đo. Thầy cô nhìn sẽ thấy ngay: ảnh xám hoàn toàn, ngọn lửa mất hết màu cam đỏ, chỉ còn một vệt trắng cháy sáng. Bạn thứ ba sẽ quay lại hình này để nói về vấn đề lớn nhất của đề tài.

Ô bên phải là đèn dầu. Em xin dừng ở đây một chút vì đây là ca thú vị nhất. Đèn dầu là lửa thật, cháy thật, nhưng là lửa có kiểm soát, diện tích không đổi theo thời gian. Nếu hệ thống báo cháy mỗi lần nhà thắp đèn dầu thì không dùng được. Đây đúng là ca mà tầng hai sinh ra để xử lý.

Điểm mạnh của bộ video này: cả ba đều cùng một căn phòng, cùng một camera. Nhờ vậy nhóm so sánh được ngày với đêm mà không lẫn biến số nào khác.

Slide cuối phần của em là kiến trúc ba tầng, tức là cách hệ thống dùng chỗ dữ liệu vừa xem.

## Slide 9 — Kiến trúc đề xuất — chuỗi ba tầng

Đây là slide quan trọng nhất phần của em: kiến trúc đề xuất. Thầy cô đọc từ trái sang phải, mỗi khối là một giai đoạn, nhãn phía trên cho biết giai đoạn đó là gì.

Khối đầu vào: camera IP gửi luồng RTSP trong mạng nhà. Máy chủ hạ về mười hình một giây, co ảnh về sáu trăm bốn mươi nhân ba trăm tám mươi tư, và luôn giữ bốn giây gần nhất trong bộ đệm vòng. Nhờ bộ đệm này, khi báo cháy ở giây thứ mười thì clip gửi kèm bắt đầu từ giây thứ sáu, người xem thấy được lúc lửa mới bén.

Tầng không là cổng lọc rủi ro, chạy trên mọi khung hình, bốn nhánh song song. Nó rất rẻ và được phép báo nhầm, vì nhiệm vụ duy nhất của nó là không bỏ sót.

Tầng một chỉ chạy khi tầng không đánh thức. YOLOv8n khoanh vùng lửa và khói bằng khung bao. Nhóm cần khung bao vì tầng hai phải đo vùng cháy lớn nhanh cỡ nào.

Tầng hai nhìn cửa sổ bốn giây, rút ra ba đặc trưng động học rồi đưa vào suy diễn mờ. Đây là tầng lọc báo nhầm và giải thích được từng quyết định.

Đầu ra là ba mức: an toàn không làm gì, nghi ngờ thì nhắn Zalo kèm ảnh, nguy hiểm thì bật còi và ngắt gas. Chỉ một tấm ảnh rời khỏi nhà.

Dải màu vàng phía dưới là năm tiêu chí đánh giá nhóm chốt từ tuần đầu tiên. Câu hỏi then chốt của cả kiến trúc là: báo sớm mà không báo giả, trên một máy tính thường không cần card đồ hoạ.

**Em xin chuyển phần trình bày cho bạn Cường, đi vào chi tiết từng tầng.**

---

# PHẦN 2 — HUỲNH QUỐC CƯỜNG (slide 10–19)

## Slide 10 — Tầng 0 — Cổng lọc rủi ro

Cảm ơn bạn. Em trình bày ba tầng mô hình, bắt đầu từ tầng không, đọc từ trái sang phải.

Đầu vào là luồng camera qua RTSP, mười hình một giây, chạy liên tục suốt ngày đêm. Khi rớt mạng, hệ thống tự kết nối lại chứ không dừng.

Tiền xử lý: co ảnh về sáu trăm bốn mươi nhân ba trăm tám mươi tư, giữ bốn giây gần nhất trong bộ đệm vòng, và đánh dấu khung nào là ảnh hồng ngoại. Việc đánh dấu này sẽ quan trọng ở phần của bạn thứ ba.

Khối giữa là bốn nhánh chạy song song. Chuyển động, luật màu lửa và khói, nhấp nháy thô: ba nhánh này là xử lý ảnh cổ điển, không cần huấn luyện. Nhánh thứ tư là mạng nơ-ron nhẹ nhận ảnh chín sáu nhân chín sáu, chạy dạng FP32, đây là phần phải huấn luyện.

Cổng gộp dùng luật k trong n. Nhóm chọn k bằng một, tức chỉ cần một nhánh bật là đủ đánh thức tầng một. Nhóm đã thử k bằng hai và ba, cả hai đều làm recall lẫn số lần đánh thức tệ đi.

Dải vàng là kết quả đo thật trên hai mươi ba video tự quay. Em xin nói rõ: lần đo này mới gồm ba nhánh cổ điển, nhánh CNN chưa được nối vào. Recall không phẩy chín chín chín, gần như không bỏ sót. Nhưng số lần đánh thức khoảng chín mươi lần mỗi giờ, trong khi mục tiêu là mười hai. Nguyên nhân chính nhóm đã truy ra: luật màu khói khớp với cả ánh sáng trong nhà nói chung, chứ không riêng khói. Hướng sửa là định nghĩa lại luật màu, không phải chỉnh ngưỡng.

## Slide 11 — Chọn mô hình cho tầng 0

Đây là chỗ nhóm em muốn nói rõ cách chọn mô hình, vì hội đồng hay hỏi câu này.

Nhóm em không chọn theo cảm tính. Nhóm em huấn luyện hai kiến trúc trên cùng dữ liệu, cùng số vòng lặp, rồi mới quyết định.

Ứng viên một là MobileNetV3-Small, dùng trọng số huấn luyện sẵn rồi tinh chỉnh lại. Ứng viên hai là một mạng nơ-ron nhóm em tự thiết kế, bốn khối, huấn luyện từ đầu, nhẹ hơn mười chín lần.

Nhìn bảng thì thấy ngay: về tốc độ, cái tự thiết kế nhanh hơn, không phẩy một lăm so với không phẩy bốn mili giây. Nhưng tốc độ không phải yếu tố quyết định, vì ngân sách cho cả tầng không là khoảng một trăm mili giây mỗi khung hình, mà cả hai đều dùng chưa tới nửa phần trăm ngân sách đó. Nói cách khác, cả hai đều dư sức.

Vì tốc độ không quyết định, tiêu chí còn lại là recall. MobileNetV3 đạt không phẩy chín bảy chín so với không phẩy chín bốn sáu, và hơn rõ nhất đúng ở lớp khói, là lớp khó nhất. Nên nhóm em chọn MobileNetV3.

Đánh đổi là gì? Là mô hình này không nén xuống tám bit được, nhóm em thử ba cách đều vỡ. Nhưng đánh đổi này hiện chưa gây thiệt hại, vì đo thật cho thấy bản nén còn chạy chậm hơn bản gốc trên máy hiện tại.

Slide tiếp theo em trình bày đầy đủ số liệu của việc này, vì nó trả lời thẳng câu hỏi sản phẩm cuối chạy ở dạng nào.

## Slide 12 — Sản phẩm chạy FP32, không phải INT8

> **Slide này bắt buộc phải nói kỹ.** Đề cương ban đầu của nhóm ghi tầng 0 chạy INT8, nên
> hội đồng gần như chắc chắn sẽ hỏi.

Slide này em dành riêng cho một câu hỏi mà nhóm em biết chắc hội đồng sẽ hỏi, vì trong đề cương ban đầu nhóm ghi là tầng không sẽ chạy INT8.

Câu trả lời: sản phẩm cuối chạy FP32, không phải INT8. Và đây là quyết định có số liệu chống lưng chứ không phải vì nhóm làm không được.

Nhóm em đo đủ năm cấu hình, đo trên đúng một máy, một trăm lần chạy sau mười lần làm nóng.

Nhìn cột recall. MobileNetV3 bản gốc đạt không phẩy chín bảy tám. Cả ba cách nén INT8 đều làm recall rơi xuống khoảng không phẩy không không năm, tức là mô hình gần như luôn đoán không có gì. Nhóm em thử cả nén động, nén động theo kênh, và nén tĩnh có hiệu chuẩn bằng ba trăm ảnh thật. Cả ba đều vỡ như nhau.

Nguyên nhân em ghi ở ô bên trái: kiến trúc MobileNetV3 dùng nhiều hàm kích hoạt đặc biệt và khối ép kênh, vốn được biết là khó nén sau huấn luyện. Muốn nén được thì phải huấn luyện có tính đến việc nén ngay từ đầu, việc đó nằm ngoài thời gian của đồ án.

Bây giờ đến chỗ bất ngờ. Nhìn cột thời gian. Cả năm bản nén đều CHẬM HƠN bản gốc, không phải nhanh hơn. Kể cả dòng cuối, là CNN tự thiết kế nén thành công và giữ được recall, nó vẫn chậm hơn gần ba lần.

Lý do ở ô giữa: hai mô hình này đã quá nhỏ rồi, dưới nửa mili giây. Chi phí đổi kiểu dữ liệu ở mỗi lớp lớn hơn phần tính toán tiết kiệm được.

Và xin nói rõ để tránh bị hỏi vặn: CPU của máy đo có tập lệnh tăng tốc số nguyên tám bit, nên không thể đổ lỗi cho phần cứng thiếu hỗ trợ.

Kết luận: giữ FP32.

## Slide 13 — Ảnh chụp lần huấn luyện tầng 0

Đây là ảnh chụp thật từ lần huấn luyện tầng không, lấy nguyên từ thư mục nhật ký của nhóm, không vẽ lại.

Biểu đồ là hàm mất mát và recall theo từng vòng lặp. Thầy cô nhìn sẽ thấy: mất mát trên tập thẩm định bắt đầu dao động và nhích lên từ khoảng vòng thứ sáu, trong khi mất mát huấn luyện vẫn tiếp tục giảm. Đó là dấu hiệu quá khớp nhẹ. Nhờ đọc được biểu đồ này mà nhóm em biết mô hình tốt nhất rơi vào vòng sáu trên ba mươi, chứ không phải vòng cuối. Thẻ bên trái ghi đúng điều này.

Thẻ bên phải là recall từng lớp của mô hình đã lưu: lửa không phẩy chín tám bảy, khói không phẩy chín bảy, không có gì không phẩy chín tám bốn. Lớp khói yếu nhất, cụ thể ba mươi mốt trên một nghìn một trăm mười ba ảnh khói bị đoán nhầm thành không có gì.

Em xin nhấn mạnh một chi tiết về phương pháp: các con số này lấy từ mô hình đã lưu, không lấy số in ra ở vòng cuối. Hai con số đó khác nhau, và lấy nhầm là tự khen mình.

## Slide 14 — Tầng 1 — Kiến trúc YOLOv8n

Đây là kiến trúc tầng một, đọc từ trái sang phải theo sáu giai đoạn. Em trình bày ở mức nguyên lý.

Đầu vào là khung hình đáng ngờ do tầng không gửi lên, được co về sáu trăm bốn mươi nhân sáu trăm bốn mươi.

Xương sống là CSPDarknet với khối C2f, khởi tạo từ trọng số đã học trên bộ COCO rồi tinh chỉnh lại. Nhiệm vụ của nó là rút đặc trưng: ảnh nhỏ dần nhưng đặc trưng sâu dần.

Khối thứ ba là ba bản đồ đặc trưng ở ba tỉ lệ: tám mươi, bốn mươi và hai mươi. P3 là bản dày nhất, giữ được chi tiết của ngọn lửa nhỏ. Với đề tài này điều đó rất quan trọng vì đám cháy mới bùng thì rất nhỏ trong khung hình.

Cổ nối PAN-FPN trộn thông tin theo hai chiều, gộp chi tiết ở lớp nông với ngữ nghĩa ở lớp sâu, để đám cháy nhỏ không bị mất khi ảnh bị thu nhỏ.

Đầu dò tách làm hai nhánh và không dùng anchor: một nhánh đoán lớp lửa hay khói, một nhánh đoán tâm và kích thước khung bao. Ngưỡng tin cậy đặt thấp, không phẩy hai lăm, vì phía sau còn tầng hai lọc tiếp.

Đầu ra là khung bao, nhãn và độ tin cậy. Diện tích khung bao được chuyển sang tầng hai.

Dải vàng phía dưới là kế hoạch đánh giá. Lần huấn luyện đầu cho mAP50 không phẩy tám một hai, precision không phẩy tám một sáu, recall không phẩy bảy hai chín. Cột cuối là điểm yếu lớn nhất: recall lửa ban ngày không phẩy tám chín lăm nhưng ban đêm chỉ không phẩy một tám. Các chữ 'thử nghiệm kế tiếp' trong hai khối đầu là hai hướng cải thiện nhóm sẽ thử lần lượt: tăng kích thước ảnh lên chín trăm sáu mươi, rồi so bản n với bản s.

## Slide 15 — Ảnh chụp lần huấn luyện tầng 1

Tương tự tầng không, đây là ảnh chụp thật của lần huấn luyện tầng một. YOLOv8n, ảnh sáu trăm bốn mươi, năm mươi vòng lặp, trên ba mươi ba nghìn ảnh.

Khối bên trái là toàn bộ đường huấn luyện. Nhóm em đọc ba thứ ở đây.

Thứ nhất, hàng trên là các hàm mất mát khi huấn luyện, hàng dưới là khi thẩm định. Cả hai đều giảm đều và không có đường nào quay đầu đi lên. Nghĩa là mô hình chưa quá khớp, khác với tầng không đã quá khớp từ vòng sáu.

Thứ hai, các chỉ số bên phải là precision, recall, mAP50 và mAP50-95. Chúng vẫn đang dốc lên ở vòng cuối cùng, chưa đi ngang. Đây là bằng chứng bằng hình cho lập luận của nhóm: huấn luyện thêm vòng lặp thì còn cải thiện được, nhóm em chưa chạm trần.

Khối bên phải là đường precision theo recall. Điều cần nhìn: đường của lớp lửa nằm trên đường của lớp khói. Nghĩa là khói khó hơn lửa, và điều này khớp đúng với những gì nhóm quan sát ở tầng không. Hai tầng độc lập nhau nhưng cùng chỉ ra một điểm yếu, nên đây là kết luận đáng tin chứ không phải trùng hợp.

## Slide 16 — Mô hình tầng 1 dự đoán thật trên ảnh kiểm tra

Hai hình này là bằng chứng trực quan, và cũng là một quy tắc làm việc của nhóm em.

Bên trái là dự đoán thật của mô hình trên một lô ảnh kiểm tra. Mỗi khung bao là mô hình tự vẽ ra, kèm nhãn lửa hay khói và độ tin cậy. Thầy cô nhìn sẽ thấy khung bao bám khá sát ngọn lửa và cột khói, không lệch chỗ, không vẽ thừa những vùng vô nghĩa.

Bên phải là ma trận nhầm lẫn đã chuẩn hoá. Với đồ án này, ô đáng quan tâm nhất không phải ô lửa nhầm thành khói, mà là ô lửa bị đoán thành nền. Đó chính là tỉ lệ bỏ sót, và với một hệ cảnh báo cháy thì bỏ sót nguy hiểm hơn báo nhầm rất nhiều.

Và em xin nói về quy tắc ở ô cuối bên phải. Nhóm em tự đặt ra từ đầu: trước khi tin vào bảng số, phải mở vài chục ảnh dự đoán ra xem bằng mắt. Lý do là con số hoàn toàn có thể đẹp trong khi khung bao vẫn sai, ví dụ mô hình khoanh đúng chỗ nhưng lệch một nửa, hoặc mô hình chỉ giỏi trên một kiểu ảnh chiếm đa số. Slide tiếp theo chính là ví dụ cho trường hợp thứ hai.

## Slide 17 — Kết quả tầng 1 và chẩn đoán

Đây là kết quả lần huấn luyện đầu tiên của tầng một, và em xin trình bày cả phần chưa tốt.

Bốn con số trên cùng: mAP50 là không phẩy tám một hai, recall không phẩy bảy hai chín, precision không phẩy tám một sáu. Recall thấp hơn mong đợi. Đáng chú ý hơn là ô cuối: recall trên tập kiểm tra thấp hơn tập thẩm định tới mười tám phẩy bốn điểm. Chênh lệch lớn như vậy không thể là nhiễu ngẫu nhiên, nên nhóm em dừng lại chẩn đoán trước khi chỉnh bất kỳ tham số nào.

Nhóm em chạy lại mô hình tách riêng theo từng nguồn dữ liệu, và bảng dưới cho câu trả lời. Bộ ảnh ngoài trời chiếm sáu mươi tám phần trăm tập kiểm tra, recall lửa của riêng nó chỉ không phẩy sáu hai ba, trong khi hai bộ còn lại đều khoảng không phẩy tám lăm. Một mình nó kéo trung bình chung xuống.

Nguyên nhân gốc: đây là nguồn duy nhất không có tập thẩm định riêng, nên trong suốt quá trình huấn luyện, việc chọn mô hình tốt nhất chưa từng nhìn thấy kiểu ảnh của nó.

Một chi tiết củng cố kết luận: recall khói thì đồng đều cả ba nguồn. Nghĩa là mô hình không yếu toàn diện, vấn đề chỉ nằm ở lửa nhỏ và ở xa. Hướng sửa ưu tiên là tăng kích thước ảnh đầu vào, làm trước khi đụng đến kiến trúc.

## Slide 18 — Tầng 2 — Xác nhận theo thời gian

> **Nhớ nói câu đầu tiên về việc chưa viết code.** Slide có dán nhãn đỏ, nếu không nói mà
> hội đồng tự đọc thấy thì mất điểm trung thực.

Tầng hai là tầng nhóm em coi là đóng góp chính, vì đây là nơi phân biệt nhang với lửa thật. Em xin nói rõ trước, như nhãn đỏ trên slide: tầng này CHƯA viết code. Nhóm đã có thiết kế và đã viết sẵn bộ kiểm thử, nên em trình bày ở đây là phương án, chưa phải kết quả.

Đọc từ trái sang phải. Đầu vào là khung bao do tầng một trả về, mười khung mỗi giây.

Cửa sổ trượt giữ bốn giây gần nhất, khoảng bốn mươi khung. Từ đây hệ thống không còn nhìn một ảnh, mà nhìn một đoạn thời gian.

Từ đoạn đó rút ra ba con số: tần số nhấp nháy, đo bằng biến đổi Fourier; tốc độ lan rộng, tức vùng cháy lớn nhanh cỡ nào; và độ bền vững, tức tỉ lệ khung có phát hiện.

Mờ hoá đổi mỗi con số thành mức thấp, vừa, cao. Nhờ vậy bốn phẩy chín héc và năm phẩy một héc không còn cho hai kết quả trái ngược như khi dùng ngưỡng cứng.

Luật mờ theo kiểu Mamdani. Ví dụ: nhấp nháy cao và lan nhanh và bền vững cao thì nguy hiểm. Mỗi cảnh báo đều truy ngược được về một luật cụ thể, điều mà mạng nơ-ron đầu cuối không làm được.

Đầu ra: giải mờ ra một điểm rủi ro rồi cắt thành ba mức.

Dải vàng là kế hoạch đánh giá. Ngoài recall và tỉ lệ báo nhầm theo từng loại nhiễu, nhóm sẽ đối chứng với ngưỡng cứng và cây quyết định tăng cường, và đo mức đồng thuận kappa với người gán nhãn.

Slide sau em trình bày cơ sở khoa học của tầng này.

## Slide 19 — Cơ sở khoa học của tầng 2

Slide này nhóm em đoán là hội đồng sẽ hỏi nhiều nhất, nên em xin dành thêm một chút thời gian.

Câu hỏi là: hệ thống phân biệt nhang bàn thờ với lửa thật bằng cách nào?

Câu trả lời nằm ở bảng này. Trên một khung hình tĩnh, nhang và lửa rất giống nhau, kể cả người nhìn cũng khó phân biệt. Nhưng theo thời gian thì chúng hoàn toàn khác nhau.

Lửa thật đang cháy lan thì cả ba đặc trưng đều cao: nhấp nháy cao và ngẫu nhiên do dòng đối lưu, diện tích tăng dần, và tồn tại bền.

Nhang thì nhấp nháy rất thấp, diện tích gần như không đổi, nhưng độ bền lại cao. Đúng một đặc trưng giống lửa, hai đặc trưng còn lại khác hẳn.

Đèn LED đỏ thì nhấp nháy gần bằng không và diện tích bằng không.

Khói bếp và hơi nước thì có lan nhưng rồi dừng lại, nên hệ thống xếp vào mức nghi ngờ chứ không phải an toàn, tức là vẫn nhắn cho chủ nhà biết.

Và em xin nhấn mạnh: bảng này không phải để trang trí báo cáo. Đây là bảng nhóm em dùng để tự kiểm tra. Nếu số đo thật trên video không ra đúng xu hướng này, nghĩa là cách tính đặc trưng của nhóm sai, phải quay lại sửa chứ không đi tiếp.

Nhưng toàn bộ lập luận này dựa trên một giả định: camera còn nhìn thấy được.

**Em xin chuyển phần trình bày cho bạn Hoàng, nói về điều xảy ra khi giả định đó không còn đúng.**

---

# PHẦN 3 — NGUYỄN XUÂN HOÀNG (slide 20–25)

## Slide 20 — Ban đêm camera chuyển hồng ngoại

Cảm ơn bạn. Đây là vấn đề lớn nhất mà nhóm đang phải giải, và cũng là phần đóng góp mới của đề tài. Em xin bắt đầu bằng hai tấm hình chứ không bằng con số.

Hai tấm này cùng một căn phòng, cùng một camera, quay lúc gần nửa đêm, cách nhau khoảng một phút.

Tấm bên trái quay lúc hai mươi ba giờ bốn mươi sáu, camera đang ở chế độ màu. Ngọn đèn dầu cho quầng sáng vàng cam rõ ràng. Luật màu lửa của tầng không hoạt động bình thường với tấm này.

Tấm ở giữa quay lúc hai mươi ba giờ bốn mươi lăm, camera ở chế độ hồng ngoại. Toàn ảnh xám, không còn một chút màu nào. Ngọn lửa biến thành một vệt trắng cháy sáng. Thầy cô để ý: nhìn bằng mắt thì vẫn biết đó là lửa, nhưng mọi thông tin màu mà thuật toán dựa vào thì đã mất sạch.

Ba con số bên phải là hậu quả, và đều là số đo thật.

Recall lửa của tầng một ban đêm chỉ còn không phẩy một tám, trong khi ban ngày là không phẩy tám chín lăm. Mất gần tám mươi phần trăm khả năng phát hiện.

Tầng không đánh thức một trăm phần trăm khung hình trên cảnh tĩnh không có gì cháy, tức mất sạch tác dụng tiết kiệm tài nguyên.

Và luật màu lửa trả về đúng bằng không.

Hai ô dưới. Thứ nhất, đây là mù thật chứ không phải mô hình thiếu tự tin: hạ ngưỡng từ không phẩy hai lăm xuống không phẩy không năm chỉ nâng tỉ lệ bắt được từ không phẩy hai bốn lên không phẩy bốn ba. Hơn một nửa khung hình không sinh ra khung bao nào kể cả ở ngưỡng dễ nhất. Nên bắt buộc phải huấn luyện lại, không chỉnh ngưỡng được.

Thứ hai, và quan trọng hơn: cháy nhà hay xảy ra ban đêm khi mọi người đang ngủ, đúng lúc camera ở chế độ hồng ngoại. Đây là kịch bản cốt lõi chứ không phải ca hiếm.

## Slide 21 — Phương pháp huấn luyện cho camera hồng ngoại

Đây là phương pháp nhóm em chọn để huấn luyện mô hình nhận diện cháy qua ảnh hồng ngoại, đọc từ trái sang phải theo năm giai đoạn. Điểm mấu chốt: không huấn luyện lại từ đầu.

Dữ liệu có hai nguồn. Nguồn thật là video đêm quay bằng chính camera của đề tài. Nguồn thứ hai là ảnh màu sẵn có được chuyển thành ảnh giả hồng ngoại: chuyển xám, thêm nhiễu, giảm tương phản cho giống ảnh camera đêm. Cách này cho hàng chục nghìn ảnh mà không phải đốt lửa hàng chục lần.

Gán nhãn và trộn: trích một khung mỗi giây, vẽ khung bao trên ảnh hồng ngoại thật, rồi trộn chung với tập ảnh màu cũ. Nếu chỉ huấn luyện trên ảnh đêm, mô hình sẽ giỏi ban đêm nhưng quên ban ngày.

Khởi tạo từ mô hình YOLOv8n đã học ba mươi ba nghìn ảnh màu. Ảnh đêm thật của nhóm chỉ có vài trăm khung, học từ đầu trên chừng đó chắc chắn quá khớp.

Tinh chỉnh: huấn luyện tiếp, thêm các phép biến đổi ảnh mô phỏng điều kiện đêm, giữ nguyên kiến trúc, và mỗi lần chỉ đổi một thứ.

Đánh giá tách riêng ban ngày và ban đêm, báo hai con số chứ không gộp trung bình.

Dải vàng là kế hoạch đánh giá với số liệu trước khi sửa đã có sẵn: recall lửa ban đêm hiện không phẩy một tám, ban ngày không phẩy tám chín lăm và không được phép tụt. Song song đó, tầng không sẽ tắt hai nhánh màu mỗi khi gặp khung hồng ngoại, việc này không cần huấn luyện.

Rủi ro nhóm đã lường trước ghi ở góc phải: camera tự chuyển qua lại giữa chế độ màu và hồng ngoại ngay trong một video, nên phải gán nhãn cẩn thận. Nhóm đã đo: ba trên bốn video đêm có lẫn cả hai chế độ.

## Slide 22 — Đóng góp mới

Slide này trả lời câu hỏi: đóng góp mới của đề tài so với nghiên cứu đã có là gì.

Hàng một của bảng là Ahn và cộng sự năm hai nghìn không hai ba, tạp chí Q1. Họ xử lý nhiễu hoàn toàn bằng cách nhồi thêm năm trăm mười bốn ảnh âm vào tập huấn luyện, không có tầng xác nhận theo thời gian nào. Chính nhóm tác giả kết luận hệ thống của họ khó dùng một mình. Khoảng trống là: nguồn nhiễu chưa từng có trong tập huấn luyện thì vẫn báo nhầm.

Hàng hai là FIRESTART. Có dùng thời gian, nhưng chỉ để làm mượt nhiễu ngẫu nhiên giữa các khung hình, nên sau khi làm mượt thì nhang và lửa đều cho chuỗi ổn định như nhau.

Trước khi sang hàng của nhóm, em xin nói thẳng một điều mà bảng này chưa ghi. Bài của de Venâncio và cộng sự năm hai nghìn không hai ba, chính nhóm tác giả tạo ra bộ D-Fire mà nhóm em đang dùng, đã có tầng thời gian thật sự: họ nối YOLOv5s với luật kiểm tra độ bền vững và biến thiên diện tích của vùng phát hiện trên ba mươi khung liên tiếp. Nên ý tưởng nối tầng không gian với tầng thời gian không phải của nhóm em, và việc đo diện tích lan rộng cũng đã có người làm.

Vậy đóng góp của nhóm nằm ở đâu? Ở hàng cuối của bảng và ba thẻ bên dưới.

Thẻ một: nhóm dùng ba đặc trưng, thêm tần số nhấp nháy vào độ bền vững và tốc độ lan, rồi gộp bằng suy diễn mờ để ra ba mức có giải thích, thay vì luật cứng chỉ trả lời có hoặc không. Phía trước còn có tầng lọc rẻ để không phải chạy YOLO trên mọi khung hình.

Thẻ hai: bộ dữ liệu nhiễu đặc thù Việt Nam. Danh mục này không tự nghĩ ra tuỳ tiện, nó dựa trên chuẩn công nghiệp FM ba hai ba hai, nhóm chỉ bổ sung nhóm đặc thù sinh hoạt như nhang bàn thờ, khói bếp kiểu Á Đông và hơi nước.

Thẻ ba: xử lý riêng chế độ hồng ngoại ban đêm. ba bài nhóm đọc kỹ đều đánh giá trên ảnh màu, không bài nào báo cáo số liệu tách riêng ban đêm.

## Slide 23 — Hướng đi tiếp theo

Slide này là phần nhóm em chưa làm, và em xin trình bày thẳng thay vì lướt qua.

Ô thứ nhất là tầng hai. Sẽ làm: trích ba đặc trưng động học, dựng hàm thành viên và bảng luật, rồi so với ngưỡng cứng và cây quyết định tăng cường. Nhóm em chưa viết code, nhưng đã viết sẵn bộ kiểm thử đặc tả với các kịch bản biết trước đáp án. Nghĩa là nhóm đã biết trước code phải thoả điều kiện gì rồi mới viết, chứ không phải viết xong mới nghĩ cách kiểm.

Ô thứ hai là cảnh báo và bảng theo dõi. Sẽ làm: gửi Zalo kèm ảnh, còi và ngắt gas ở chế độ mô phỏng vì chưa có phần cứng, và một trang xem nhật ký. Kiểm chứng bằng ảnh chụp tin nhắn thật và bảng đo độ trễ từng chặng.

Ô thứ ba là đường găng thật sự: bộ video đánh giá. Mới có hai mươi ba trên bốn mươi hai, và thiếu hẳn nhóm đèn LED đỏ. Nó chặn cả dò ngưỡng lẫn đánh giá cuối. Việc này không rút ngắn được bằng cách làm nhanh hơn, chỉ có thể bắt đầu sớm hơn, nên nhóm xếp lên ưu tiên một.

Bốn ô đen bên dưới là thứ tự nhóm sẽ làm. Quay nốt video, huấn luyện lại tầng một cho ảnh hồng ngoại, viết tầng hai cho bộ kiểm thử đạt, rồi mới ghép hệ thống và gửi Zalo.

Dòng cuối là rủi ro nhóm phải nêu: hạng mục Zalo phụ thuộc chính sách nền tảng chứ không phụ thuộc nhóm. Nhóm cần biết sớm để kịp chuyển phương án dự phòng.

## Slide 24 — Tổng kết

Em xin tổng kết phần nhóm đã làm được.

Thứ nhất, camera thật đã chạy. Nhóm đọc được luồng RTSP từ camera EZVIZ trong mạng nhà ở chín phẩy sáu sáu hình một giây, và không rớt kết nối lần nào.

Thứ hai, tầng không chạy được trực tiếp trên luồng đó: một trăm bảy mươi sáu khung liên tục, bốn nhánh lọc chạy trên hình lấy thẳng từ camera chứ không phải ảnh có sẵn.

Thứ ba, mô hình nhận ra lửa và khói trong điều kiện ban ngày. Recall lửa ban ngày đạt không phẩy tám chín lăm trên video nhóm tự quay, và mAP50 đạt không phẩy tám một hai trên tập ảnh kiểm tra.

Nói gọn lại: nhóm đã đưa được mô hình lên camera thật, chạy trên máy tính đặt trong nhà, và nó nhận ra lửa và khói ban ngày.

Dải vàng phía dưới là phần chưa xong, nhóm đã nêu rõ trong bài chứ không giấu: ban đêm recall còn không phẩy một tám, tầng hai chưa viết code, cảnh báo Zalo chưa ghép vào hệ thống, và bộ video đánh giá mới có hai mươi ba trên bốn mươi hai.

## Slide 25 — Cảm ơn

Phần trình bày của nhóm em đến đây là hết. Cảm ơn thầy cô đã lắng nghe. Nhóm em xin sẵn sàng trả lời câu hỏi của hội đồng.

---

# Chuẩn bị hỏi đáp

Nguyên tắc chung: **ai trình bày slide liên quan thì người đó trả lời**, không nhường qua nhường lại.

| # | Câu hỏi nhiều khả năng bị hỏi | Ai trả lời | Bám vào slide |
|---|---|---|---|
| 1 | Vì sao ba tầng mà không dùng một model duy nhất? | Hân | 2, 9 |
| 2 | Sản phẩm hoàn chỉnh gồm những gì, đã có tới đâu? | Hân | 3 |
| 3 | Dữ liệu lấy từ đâu, người tạo dữ liệu đã làm được gì trên đó? | Hân | 6, và `docs/02_dataset_protocol.md` mục 1b |
| 4 | Vì sao chọn YOLOv8 bản nhỏ nhất? | Cường | 14 |
| 5 | Đề cương ghi INT8, sao sản phẩm lại chạy FP32? | Cường | 12 |
| 6 | Recall bao nhiêu, và những trường hợp bị bỏ sót là gì? | Cường | 16, 17 |
| 7 | Vì sao dùng logic mờ mà không dùng học sâu cho tầng xác nhận? | Cường | 18 |
| 8 | Phân biệt nhang bàn thờ với lửa thật bằng cách nào? | Cường | 19 |
| 9 | Ban đêm ảnh xám thì mask màu còn tác dụng không? | Hoàng | 20, 21 |
| 10 | Nếu mất internet thì sao? | Hân | 4 |
| 11 | Vì sao không xử lý trên cloud cho mạnh hơn? | Hân | 4 |
| 12 | Dữ liệu train chủ yếu là cháy lớn, làm sao phát hiện cháy mới bùng? | Hoàng | 21 |
| 13 | Đóng góp mới so với nghiên cứu đã có là gì? | Hoàng | 22 |

**Sáu câu hỏi khó nhất và cách trả lời thẳng thắn:**

- *"Chính nhóm tạo D-Fire đã nối YOLO với tầng thời gian từ năm 2023. Vậy đồ án có gì mới?"* — Thừa
  nhận ngay: ý tưởng nối tầng không phải của nhóm. Bài đó dùng luật cứng trên 30 khung, kiểm tra độ
  bền vững và biến thiên diện tích, trả lời có hoặc không. Đồ án khác ở bốn chỗ: thêm tần số nhấp
  nháy, gộp ba đặc trưng bằng suy diễn mờ ra ba mức có giải thích, có tầng lọc rẻ phía trước để
  không chạy YOLO mọi khung, và đánh giá trên nhiễu trong nhà Việt Nam cùng ảnh hồng ngoại ban đêm.
- *"Tầng 0 đánh thức 100% khung hình thì kiến trúc cascade còn ý nghĩa gì?"* — Thừa nhận đây là
  hạn chế đã biết, đã đo, và đã truy ra nguyên nhân: luật màu khói khớp với ánh sáng trong nhà
  nói chung chứ không đặc trưng cho khói. Trung vị tỉ lệ màu khói trên nhóm video **không có
  khói** là 0,46, cao gấp 23 lần ngưỡng 0,02. Nhóm đã thử hai hướng sửa bằng ngưỡng và cả hai
  đều làm mọi thứ tệ hơn, nên hướng sửa thật là định nghĩa lại luật màu, không phải chỉnh ngưỡng.
- *"Sao chưa có số liệu tầng 2?"* — Vì tầng 2 bị chặn bởi dữ liệu video tự quay, và nhóm chọn
  không bịa số. Bộ kiểm thử đặc tả cho tầng 2 đã viết sẵn với các kịch bản đã biết trước đáp án.
- *"Nếu cây quyết định tăng cường cho kết quả tốt hơn fuzzy thì sao?"* — Nhóm sẽ báo cáo trung
  thực và lập luận theo hướng đánh đổi: nó cần bao nhiêu mẫu gán nhãn ba mức, và nó có giải
  thích được từng quyết định không.
- *"Video đèn LED đỏ đâu?"* — Chưa quay được, thư mục `red_led_light` hiện trống. Nhóm ghi rõ
  trong slide 7 và slide 23 chứ không giấu. `Den_cay.mp4` là đèn dầu, không phải đèn LED, nên
  không dùng thay thế được.
- *"Đã chạy thử toàn hệ thống từ camera tới điện thoại chưa?"* — Chưa. Đã chạy được từ camera
  qua tầng 0 (176 khung liên tục, không rớt kết nối) và tầng 1 chạy được rời. Phần ghép và gửi
  Zalo là ưu tiên 4 trong slide 23.

Nguồn các bài báo nằm ở `docs/16_tai_lieu_tham_khao.md`. Nếu bị hỏi con số của bài nào, đọc đúng con số
ghi ở đó, không nói ước chừng.

---

# Ghi chú thao tác khi trình chiếu

- **Slide 7 và 8 trong PDF chỉ là ảnh tĩnh.** Muốn chiếu video thật thì mở deck trên web,
  bấm vào từng ô, chạy 5–8 giây rồi chuyển.
- **Slide 13, 15, 16 là ảnh chụp gốc** từ `logs/train_tiny_cnn/` và
  `runs/detect/yolov8n_640_ep50_aug-default-2/`. Nếu hội đồng hỏi nguồn, nói đúng đường dẫn này.
- **Hai slide dễ mất điểm nhất nếu nói lướt:** slide 12 vì đề cương ghi INT8 mà sản phẩm chạy FP32,
  và slide 18 vì tầng 2 chưa viết code. Cả hai phải chủ động nói ra trước khi bị hỏi.
- **Slide 20 và 22 đã được sửa lại chữ ngày 23/09/2026** cho khớp sự thật: nhãn ảnh ghi theo giờ
  quay, và thẻ đóng góp 1 nêu đúng phần khác biệt so với de Venâncio 2023.
