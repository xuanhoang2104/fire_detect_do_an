# Kịch bản thuyết trình — Báo cáo tổng quan đồ án

> Bản in để cầm khi thuyết trình. Nội dung trùng với phần ghi chú người nói trong bộ slide,
> gom lại một chỗ để dễ luyện tập và dễ chia file cho từng người.
>
> Cập nhật gần nhất: 22/09/2026 — bản 26 slide dạng ít chữ, thêm hai slide dữ liệu và bài báo ở đầu.
> Chữ trên slide chỉ còn nhãn ngắn và sơ đồ luồng, mọi giải thích nằm trong lời nói dưới đây.

## Phân công

| Người | Slide | Nội dung phụ trách | Thời lượng |
|---|---|---|---|
| Nguyễn Xuân Hoàng · SE183154 | 1–11 | Bài toán, dữ liệu và bài báo, tổng quan, kiến trúc, phương pháp, video tự quay | ~14 phút |
| Huỳnh Quốc Cường · SE183737 | 12–20 | Tầng 0, chọn model, FP32, ảnh chụp huấn luyện, tầng 1, kết quả, tầng 2 | ~11 phút |
| Nguyễn Bảo Hân · SE182364 | 21–26 | Phân biệt nhiễu, hồng ngoại, huấn luyện hồng ngoại, đóng góp, hướng đi, kết luận | ~9 phút |

**Tổng: khoảng 34 phút.** Nếu bị giới hạn 20 phút, cắt theo thứ tự: slide 8 (phương pháp làm
việc), slide 9 (hai luồng dữ liệu, đã nói phần lớn ở slide 3), slide 13 (so sánh hai
kiến trúc tầng 0), slide 18 (dự đoán và ma trận nhầm lẫn). Các slide này dễ trả lời bằng miệng khi được hỏi.

Phần của Hoàng dài nhất. Nếu cần cân lại, chuyển slide 9 đến 11 (dữ liệu và video) sang Cường.

Chỗ chuyển người đã viết sẵn câu nối ở cuối slide 11 và slide 20 — **đừng bỏ câu nối**.

## Danh sách slide

| # | Mã slide | Tên | Người nói |
|---|---|---|---|
| 1 | cover | Bìa | Hoàng |
| 2 | van-de | Bài toán: hai mục tiêu kéo ngược nhau | Hoàng |
| 3 | du-lieu-loai | Dữ liệu: bốn nguồn, bốn vai trò | Hoàng |
| 4 | du-lieu-bai-bao | Bài báo gắn với dữ liệu | Hoàng |
| 5 | tong-quan-sp | Tổng quan sản phẩm: năm khối | Hoàng |
| 6 | luong-tong | Luồng hoạt động | Hoàng |
| 7 | kien-truc | Kiến trúc đề xuất: chuỗi ba tầng | Hoàng |
| 8 | phuong-phap | Phương pháp làm việc | Hoàng |
| 9 | du-lieu | Hai luồng dữ liệu | Hoàng |
| 10 | video-nhieu | Video nhiễu tự quay (4 clip) | Hoàng |
| 11 | video-lua | Video lửa thật ngày và đêm | Hoàng |
| 12 | tier0 | Tầng 0: cổng lọc rủi ro | Cường |
| 13 | model-tier0 | Chọn mô hình tầng 0 | Cường |
| 14 | tier0-fp32 | Tầng 0 chạy FP32, không phải INT8 | Cường |
| 15 | demo-tier0 | Ảnh chụp huấn luyện tầng 0 | Cường |
| 16 | tier1 | Tầng 1: kiến trúc YOLOv8n | Cường |
| 17 | demo-tier1 | Ảnh chụp huấn luyện tầng 1 | Cường |
| 18 | demo-tier1-pred | Dự đoán thật trên ảnh kiểm tra | Cường |
| 19 | ketqua-tier1 | Kết quả tầng 1 và chẩn đoán | Cường |
| 20 | tier2 | Tầng 2: xác nhận theo thời gian | Cường |
| 21 | phan-biet | Phân biệt lửa thật với nhiễu | Hân |
| 22 | van-de-ir | Điểm nghẽn camera hồng ngoại | Hân |
| 23 | huanluyen-ir | Huấn luyện cho camera hồng ngoại | Hân |
| 24 | cai-tien | Đóng góp mới | Hân |
| 25 | huong-di | Hướng đi tiếp theo | Hân |
| 26 | ket-luan | Kết luận | Hân |

---

# PHẦN 1 — NGUYỄN XUÂN HOÀNG (slide 1–11)

## Slide 1 — Bìa

Kính chào thầy cô và các bạn. Nhóm em báo cáo đồ án: hệ thống phát hiện cháy và khói sớm cho hộ gia đình, dùng camera IP thông thường và xử lý AI ngay tại máy tính trong nhà.

Dòng giữa slide là toàn bộ sản phẩm trong một câu: camera IP, AI ba tầng chạy trong nhà, rồi cảnh báo qua Zalo.

Điểm khác biệt của đề tài không nằm ở việc nhận ra ngọn lửa, vì việc đó đã có nhiều nghiên cứu làm được. Cái khó là hệ thống phải sống được trong nhà người Việt: bàn thờ thắp nhang, bếp xào nấu ra khói, ấm nước bốc hơi, đèn ngủ màu đỏ. Tất cả đều giống lửa trên một khung hình tĩnh.

Bài báo cáo do ba thành viên trình bày. Em là Nguyễn Xuân Hoàng, phụ trách dữ liệu, các bài báo gắn với dữ liệu, tổng quan, kiến trúc và video nhóm tự quay. Bạn Huỳnh Quốc Cường trình bày ba tầng mô hình và ảnh chụp kết quả huấn luyện thật. Bạn Nguyễn Bảo Hân trình bày bài toán camera hồng ngoại ban đêm và hướng đi tiếp theo.

Em xin bắt đầu.

## Slide 2 — Bài toán: hai mục tiêu kéo ngược nhau

Trước khi nói về mô hình, em xin nêu rõ bài toán, vì toàn bộ thiết kế sau này đều sinh ra từ đây.

Một hệ cảnh báo cháy có hai mục tiêu kéo ngược chiều nhau, và sơ đồ này cho thấy vì sao không chiều được cả hai bằng một ngưỡng.

Hàng trên: nếu chỉ lo không bỏ sót, em hạ ngưỡng thật thấp. Máy báo động cả khi thắp nhang, khi xào nấu. Người dùng tắt hệ thống đi, và hệ thống mất tác dụng.

Hàng dưới: nếu chỉ lo không báo giả, em nâng ngưỡng lên. Đám cháy nhỏ mới bùng, đúng lúc quan trọng nhất, bị bỏ qua. Hệ thống cũng mất tác dụng.

Dòng cuối là kết luận: một mô hình với một ngưỡng không giải được cả hai. Nhóm chia thành ba tầng, mỗi tầng nhận một mục tiêu riêng.

## Slide 3 — Dữ liệu: bốn nguồn, bốn vai trò

Trước khi vào kiến trúc, em xin giới thiệu dữ liệu, vì mọi con số phía sau đều phụ thuộc vào nó.

Thanh ngang trên cùng là tỉ trọng của ba bộ công khai, tổng ba mươi ba nghìn ảnh. D-Fire chiếm gần hai phần ba.

Bốn thẻ bên dưới là bốn nguồn, mỗi nguồn một vai trò.

Indoor Fire Smoke, năm nghìn ảnh, toàn cảnh trong nhà, sát bối cảnh đề tài nhất. Nhưng nó không có một ảnh nền nào, nên một mình nó không dạy được mô hình cái gì không phải lửa.

Home-fire, sáu nghìn năm trăm ảnh, chuyên về cháy sớm và lửa nhỏ. Điểm phải cẩn thận: ảnh được cắt từ khoảng bốn trăm video, nên nếu chia tập ngẫu nhiên theo từng ảnh thì các khung gần giống nhau sẽ rơi vào cả tập huấn luyện lẫn tập kiểm tra, làm kết quả kiểm tra cao giả tạo.

D-Fire, hai mươi mốt nghìn ảnh, giá trị lớn nhất là gần mười nghìn ảnh nền. Nhưng bộ này đánh số lớp ngược với hai bộ kia, và ảnh nền chủ yếu là cảnh ngoài trời.

Thẻ cuối là video nhóm tự quay: hai mươi ba video, sáu loại nhiễu, có bốn video ban đêm. Đây là phần duy nhất dạy được câu phòng khách có đèn đỏ thì không phải cháy.

Dải vàng là bốn điều rút ra khi khảo sát. Đáng chú ý nhất là ô thứ hai: dữ liệu công khai gán nhãn khói nhang và hơi nước là khói. Nhãn đó không sai, nhưng nó có nghĩa là nếu chỉ dùng một mô hình phát hiện thì chắc chắn sẽ báo động mỗi lần thắp nhang. Đây là bằng chứng lấy từ chính dữ liệu cho kiến trúc ba tầng.

Ngoài ra, bộ MS-FSDB có trong kế hoạch ban đầu đã bị loại vì giấy phép chưa rõ và không tải tự động được.

## Slide 4 — Bài báo gắn với dữ liệu

> **Nói rõ hàng hai.** Bài 2023 của nhóm tạo D-Fire đã có tầng thời gian. Không được nhận ý
> tưởng nối tầng không gian với tầng thời gian là của nhóm.

Hai trong ba bộ dữ liệu có bài báo công bố đi kèm. Nhóm đọc để biết chính người tạo ra dữ liệu đã làm gì với nó, và mình học được gì. Mỗi hàng đọc từ trái sang phải: họ làm gì, được kết quả gì, nhóm rút ra gì.

Hàng một là bài công bố bộ D-Fire năm hai nghìn không hai hai, tạp chí Neural Computing and Applications. Họ huấn luyện mạng phát hiện rồi cắt bớt các bộ lọc ít quan trọng. Kết quả: giảm tới tám mươi ba phẩy sáu phần trăm chi phí tính toán mà không làm giảm hiệu năng, và chạy thử được trên Raspberry Pi 4. Nhóm rút ra: mô hình nhẹ vẫn đủ dùng, củng cố lựa chọn YOLOv8 bản nhỏ nhất chạy trên CPU.

Hàng hai là bài năm hai nghìn không hai ba của cùng nhóm tác giả. Họ nối YOLOv5s với một tầng phân tích thời gian trên ba mươi khung liên tiếp, kiểm tra độ bền vững và biến thiên diện tích của vùng phát hiện. Kết quả: giảm tỉ lệ báo nhầm mà không ảnh hưởng đáng kể tới tỉ lệ phát hiện đúng hay tốc độ xử lý. Nhóm rút ra hai điều. Thứ nhất, tầng xác nhận theo thời gian là hướng đúng. Thứ hai, và em xin nói thẳng: ý tưởng này đã có người làm trước, nên đóng góp của nhóm không nằm ở việc có tầng thời gian, mà ở cách làm tầng đó. Bạn thứ ba sẽ nói rõ ở phần đóng góp.

Hàng ba là bài công bố bộ Home-fire năm hai nghìn không hai lăm, tạp chí IEEE Access. Họ thêm cơ chế chú ý kênh và một cách lấy mẫu giữ chi tiết vào YOLOv5s. Recall tăng bốn phẩy sáu phần trăm, mAP50 tăng hai phẩy tám phần trăm. Nhóm rút ra: lửa nhỏ cần giữ chi tiết ảnh, nên hướng cải thiện đầu tiên của nhóm là tăng kích thước ảnh đầu vào lên chín trăm sáu mươi.

Dòng cuối: bộ Indoor Fire Smoke chỉ là một bản ghi dữ liệu trên Zenodo, chưa có bài báo đi kèm, nên nhóm chỉ dùng số liệu tự khảo sát.

## Slide 5 — Tổng quan sản phẩm: năm khối

Trước khi đi vào kỹ thuật, em xin cho thầy cô một bức tranh tổng quan: sản phẩm gồm năm khối, mỗi khối làm một việc, và em nói luôn khối nào đã chạy được, khối nào chưa.

Khối một là thu hình. Nó đọc luồng video từ camera trong mạng nhà, hạ từ mười lăm xuống mười hình một giây, và luôn giữ sẵn bốn giây gần nhất. Khối này đã chạy thật trên camera.

Khối hai là tầng không, cổng lọc. Nó lọc rẻ trên mọi khung hình và quyết định có đáng gọi tầng một hay không. Khối này đã chạy thật, và chạy ở dạng FP32 chứ không phải INT8, em sẽ giải thích ở phần sau vì sao.

Khối ba là tầng một, định vị. Nó khoanh vùng lửa và khói bằng khung bao. Khối này đã có bản nền và đang được cải thiện.

Khối bốn là tầng hai, xác nhận theo thời gian. Khối này chưa làm, nhóm em xếp vào hướng đi tiếp theo.

Khối năm là cảnh báo và bảng theo dõi. Cũng chưa làm.

Nhóm em xin nói rõ ngay từ đầu để thầy cô theo dõi cho dễ: ba khối đầu có bằng chứng chạy thật, và nhóm sẽ chiếu video tự quay cùng ảnh chụp kết quả huấn luyện ngay trong bài này. Hai khối cuối nhóm vẫn trình bày thiết kế và cách kiểm chứng đã chuẩn bị sẵn, nhưng ghi rõ là chưa chạy, không nhận là đã có.

## Slide 6 — Luồng hoạt động

Đây là luồng hoạt động tổng thể, đọc từ trái sang phải theo năm giai đoạn.

Thu hình: camera EZVIZ CS-H1c, loại dân dụng giá rẻ, phát luồng RTSP trong mạng wifi nhà, ảnh Full HD mười lăm hình một giây. Xin nhấn mạnh điểm hay bị hiểu nhầm: camera này không có chip AI, nên không có bước nào là nạp mô hình vào camera.

Đọc luồng: máy chủ đặt trong nhà hạ về mười hình một giây, giữ bốn giây gần nhất trong bộ đệm vòng, và tự kết nối lại khi rớt mạng. Khối này đã chạy thật trên camera, đạt chín phẩy sáu sáu hình một giây và không rớt kết nối lần nào.

Xử lý AI: ba tầng mô hình, tầng sau chỉ chạy khi tầng trước gọi. Bạn thứ hai sẽ đi sâu từng tầng.

Phân mức: đầu ra không phải có hay không, mà là ba mức an toàn, nghi ngờ, nguy hiểm.

Hành động: nghi ngờ thì nhắn Zalo kèm ảnh, nguy hiểm thì thêm còi và ngắt gas, và mọi thứ được ghi nhật ký. Khối này nhóm ghi rõ là chưa làm, thuộc hướng đi tiếp theo.

Dải vàng là lý do nhóm chọn xử lý ngay trong nhà: riêng tư vì chỉ một ảnh rời khỏi nhà, độ trễ thấp vì không chờ Internet, chi phí bằng không, và khi mất mạng thì còi vẫn kêu, chỉ tin Zalo bị chậm.

## Slide 7 — Kiến trúc đề xuất: chuỗi ba tầng

Đây là slide quan trọng nhất phần của em: kiến trúc đề xuất. Thầy cô đọc từ trái sang phải, mỗi khối là một giai đoạn, nhãn phía trên cho biết giai đoạn đó là gì.

Khối đầu vào: camera IP gửi luồng RTSP trong mạng nhà. Máy chủ hạ về mười hình một giây, co ảnh về sáu trăm bốn mươi nhân ba trăm tám mươi tư, và luôn giữ bốn giây gần nhất trong bộ đệm vòng. Nhờ bộ đệm này, khi báo cháy ở giây thứ mười thì clip gửi kèm bắt đầu từ giây thứ sáu, người xem thấy được lúc lửa mới bén.

Tầng không là cổng lọc rủi ro, chạy trên mọi khung hình, bốn nhánh song song. Nó rất rẻ và được phép báo nhầm, vì nhiệm vụ duy nhất của nó là không bỏ sót.

Tầng một chỉ chạy khi tầng không đánh thức. YOLOv8n khoanh vùng lửa và khói bằng khung bao. Nhóm cần khung bao vì tầng hai phải đo vùng cháy lớn nhanh cỡ nào.

Tầng hai nhìn cửa sổ bốn giây, rút ra ba đặc trưng động học rồi đưa vào suy diễn mờ. Đây là tầng lọc báo nhầm và giải thích được từng quyết định.

Đầu ra là ba mức: an toàn không làm gì, nghi ngờ thì nhắn Zalo kèm ảnh, nguy hiểm thì bật còi và ngắt gas. Chỉ một tấm ảnh rời khỏi nhà.

Dải màu vàng phía dưới là năm tiêu chí đánh giá nhóm chốt từ tuần đầu tiên. Câu hỏi then chốt của cả kiến trúc là: báo sớm mà không báo giả, trên một máy tính thường không cần card đồ hoạ.

## Slide 8 — Phương pháp làm việc

Về phương pháp làm việc, nhóm em chia bốn giai đoạn trong tám tuần, đọc từ trái sang phải. Mỗi giai đoạn kết thúc bằng một thứ chạy được chứ không phải một bản báo cáo.

Giai đoạn một là nền móng: chốt kiến trúc, chốt tiêu chí thành công, xác minh dữ liệu. Giai đoạn hai xây tầng không. Giai đoạn ba làm tầng một và tầng hai. Giai đoạn bốn ghép hệ thống và đánh giá.

Ba hình thoi bên dưới là ba cột mốc phải chốt, chốt rồi thì không sửa nữa. M1 là tầng không hoàn chỉnh. M2 là tầng hai hoàn chỉnh. M3 là đánh giá cuối.

Dải vàng là vòng làm việc của từng bước: làm một bước, chạy thật, kiểm chứng bằng tiêu chí đã đặt trước, ghi vào nhật ký thí nghiệm, rồi mới sang bước sau. Và mỗi lần thí nghiệm chỉ đổi đúng một thứ, để biết cái gì gây ra thay đổi.

Đó là lý do mọi con số và hình ảnh hôm nay đều truy lại được nguồn.

## Slide 9 — Hai luồng dữ liệu

Nhóm em có hai luồng dữ liệu, mỗi luồng một mục đích, đọc từ trái sang phải.

Hàng trên là dữ liệu công khai, dùng để dạy mô hình nhận ra lửa và khói. Ba bộ, ba mươi ba nghìn ảnh, được chuẩn hoá nhãn, gộp và chia tập, rồi đưa vào huấn luyện tầng không và tầng một.

Hàng dưới là video nhóm tự quay, phần đóng góp riêng: sáu loại nhiễu đặc thù nhà Việt Nam, hiện có hai mươi ba video trong đó bốn video quay đêm, dùng để dò ngưỡng tầng không và đánh giá cuối.

Dòng cảnh báo cuối là việc nhóm phải làm rất kỹ: một trong ba bộ đánh số lớp ngược, số không của nó là khói chứ không phải lửa. Nếu không phát hiện, mô hình sẽ học lửa thành khói. Nhóm xác minh bằng hai cách độc lập, đếm số liệu và mở ảnh ra nhìn.

Vì sao phải tự quay? Vì dữ liệu công khai gần như toàn ảnh ngoài trời và cháy đã lớn. Nó không dạy được câu phòng khách có đèn đỏ thì không phải cháy.

Hai slide tiếp theo em xin chiếu thẳng video nhóm đã quay.

## Slide 10 — Video nhiễu tự quay (4 clip)

> **Thao tác:** bấm vào từng ô để chạy video. Chỉ chạy 5–8 giây mỗi ô rồi chuyển, đừng để
> chạy hết 30 giây.

Đây là phần dữ liệu nhóm em tự quay, và em xin chiếu thật chứ không chỉ kể.

Bốn ô này là bốn loại nhiễu. Thầy cô bấm vào ô nào thì video ô đó chạy.

Ô thứ nhất là nhang bàn thờ. Đây là ca khó nhất của đề tài, vì nhang có khói thật, có màu thật, và tồn tại rất lâu. Không có mẹo nào lách được, phải dùng đặc trưng thời gian.

Ô thứ hai là nấu ăn trong bếp. Camera đặt đúng vị trí sẽ lắp thật, góc cao nhìn xuống bếp, chứ không phải đặt cho đẹp.

Ô thứ ba là ấm nước đun sôi. Hơi nước ở đây rất loãng, mắt người nhìn còn khó thấy, nhưng luật màu khói của tầng không vẫn bắt được. Đó chính là kiểu báo nhầm mà đề tài phải xử lý.

Ô thứ tư là nắng chiếu qua rèm cửa, quay bằng chính camera của đề tài. Rèm màu cam đứng trước nắng rất giống ánh lửa.

Dòng dưới cùng em xin nói thẳng phần còn thiếu: nhóm chưa quay được nhóm đèn LED đỏ, và mới có hai mươi ba trên bốn mươi hai video. Đây là việc đang chặn cả dò ngưỡng lẫn đánh giá cuối, nhóm em coi là đường găng.

## Slide 11 — Video lửa thật ngày và đêm

Đây là nhóm video đối chứng, tức là lửa thật. Nhóm em đốt giấy trong tầm kiểm soát, có người trông và có nước sẵn bên cạnh, không đốt lớn.

Ô bên trái là ban ngày, camera ở chế độ màu. Nhóm em cố tình quay từ lúc lửa vừa mới bén, vì đó mới là khoảnh khắc hệ thống cần bắt được. Lửa đã cháy to thì ai cũng thấy rồi.

Ô ở giữa là cùng cảnh đó nhưng ban đêm, camera tự chuyển sang hồng ngoại. Video này hồng ngoại một trăm phần trăm khung hình, nhóm em đã đo. Thầy cô nhìn sẽ thấy ngay: ảnh xám hoàn toàn, ngọn lửa mất hết màu cam đỏ, chỉ còn một vệt trắng cháy sáng. Bạn thứ ba sẽ quay lại hình này để nói về vấn đề lớn nhất của đề tài.

Ô bên phải là đèn dầu. Em xin dừng ở đây một chút vì đây là ca thú vị nhất. Đèn dầu là lửa thật, cháy thật, nhưng là lửa có kiểm soát, diện tích không đổi theo thời gian. Nếu hệ thống báo cháy mỗi lần nhà thắp đèn dầu thì không dùng được. Đây đúng là ca mà tầng hai sinh ra để xử lý.

Điểm mạnh của bộ video này: cả ba đều cùng một căn phòng, cùng một camera. Nhờ vậy nhóm so sánh được ngày với đêm mà không lẫn biến số nào khác.

**Em xin chuyển phần trình bày cho bạn thứ hai, nói về ba tầng mô hình.**

---

# PHẦN 2 — HUỲNH QUỐC CƯỜNG (slide 12–20)

## Slide 12 — Tầng 0: cổng lọc rủi ro

Cảm ơn bạn. Em trình bày ba tầng mô hình, bắt đầu từ tầng không, đọc từ trái sang phải.

Đầu vào là luồng camera qua RTSP, mười hình một giây, chạy liên tục suốt ngày đêm. Khi rớt mạng, hệ thống tự kết nối lại chứ không dừng.

Tiền xử lý: co ảnh về sáu trăm bốn mươi nhân ba trăm tám mươi tư, giữ bốn giây gần nhất trong bộ đệm vòng, và đánh dấu khung nào là ảnh hồng ngoại. Việc đánh dấu này sẽ quan trọng ở phần của bạn thứ ba.

Khối giữa là bốn nhánh chạy song song. Chuyển động, luật màu lửa và khói, nhấp nháy thô: ba nhánh này là xử lý ảnh cổ điển, không cần huấn luyện. Nhánh thứ tư là mạng nơ-ron nhẹ nhận ảnh chín sáu nhân chín sáu, chạy dạng FP32, đây là phần phải huấn luyện.

Cổng gộp dùng luật k trong n. Nhóm chọn k bằng một, tức chỉ cần một nhánh bật là đủ đánh thức tầng một. Nhóm đã thử k bằng hai và ba, cả hai đều làm recall lẫn số lần đánh thức tệ đi.

Dải vàng là kết quả đo thật trên hai mươi ba video tự quay. Em xin nói rõ: lần đo này mới gồm ba nhánh cổ điển, nhánh CNN chưa được nối vào. Recall không phẩy chín chín chín, gần như không bỏ sót. Nhưng số lần đánh thức khoảng chín mươi lần mỗi giờ, trong khi mục tiêu là mười hai. Nguyên nhân chính nhóm đã truy ra: luật màu khói khớp với cả ánh sáng trong nhà nói chung, chứ không riêng khói. Hướng sửa là định nghĩa lại luật màu, không phải chỉnh ngưỡng.

## Slide 13 — Chọn mô hình tầng 0

Nhóm em không chọn mô hình theo cảm tính. Nhóm huấn luyện hai kiến trúc trên cùng dữ liệu, cùng số vòng lặp, rồi mới quyết định.

Bên trái là MobileNetV3-Small, dùng trọng số huấn luyện sẵn rồi tinh chỉnh. Bên phải là mạng nhóm tự thiết kế, huấn luyện từ đầu, nhẹ hơn mười chín lần. Ô có dấu tích xanh là bên thắng ở từng tiêu chí.

MobileNetV3 thắng ở cả hai dòng recall, rõ nhất ở lớp khói: không phẩy chín bảy so với không phẩy chín không chín. Mạng tự thiết kế thắng ở tốc độ, số tham số và khả năng nén.

Dòng cuối là cách nhóm ra quyết định. Về tốc độ, cả hai đều dư sức: ngân sách cho tầng không khoảng một trăm mili giây mỗi khung, cả hai đều dưới nửa mili giây. Nên tốc độ không quyết định. Tiêu chí còn lại là recall, vì bỏ sót nguy hiểm hơn báo nhầm. Kết luận: chọn MobileNetV3, giữ mạng tự thiết kế làm dự phòng.

Đánh đổi là MobileNetV3 không nén xuống tám bit được. Slide sau em trình bày số liệu của việc này.

## Slide 14 — Tầng 0 chạy FP32, không phải INT8

> **Slide này bắt buộc phải nói kỹ.** Đề cương ban đầu của nhóm ghi tầng 0 chạy INT8, nên
> hội đồng gần như chắc chắn sẽ hỏi.

Trong đề cương ban đầu nhóm ghi tầng không chạy INT8. Sản phẩm cuối chạy FP32, và đây là quyết định có số đo chứ không phải vì làm không được.

Biểu đồ bên trái là thời gian chạy một khung của MobileNetV3 ở bốn dạng, đo trên cùng một máy, một trăm lần sau mười lần làm nóng. Thanh càng dài càng chậm. Thanh xanh ngắn nhất là bản gốc FP32, không phẩy bốn mili giây. Cả ba thanh đỏ là ba cách nén INT8, đều dài hơn, tức chậm hơn từ bảy mươi tám đến bảy trăm chín mươi phần trăm.

Cột bên phải mỗi thanh là recall. Bản gốc không phẩy chín bảy tám. Cả ba bản nén đều rơi xuống khoảng không phẩy không không năm, tức mô hình gần như luôn đoán không có gì.

Luồng bên phải tóm lại: thử nén theo ba cách, kết quả vừa vỡ độ chính xác vừa chậm hơn, nên giữ FP32.

Vì sao chậm hơn? Như dòng cuối: mô hình đã quá nhỏ, chi phí đổi kiểu dữ liệu ở mỗi lớp lớn hơn phần tính toán tiết kiệm được. CPU của máy đo có tập lệnh tăng tốc tám bit, nên không thể đổ lỗi cho phần cứng.

Riêng mạng tự thiết kế thì nén được và giữ recall không phẩy chín bốn bốn, nhưng cũng chậm hơn gần ba lần, nên cũng giữ FP32.

## Slide 15 — Ảnh chụp huấn luyện tầng 0

Đây là ảnh chụp thật từ lần huấn luyện tầng không, lấy nguyên từ thư mục nhật ký của nhóm, không vẽ lại.

Biểu đồ là hàm mất mát và recall theo từng vòng lặp. Thầy cô sẽ thấy mất mát trên tập thẩm định bắt đầu dao động và nhích lên từ khoảng vòng thứ sáu, trong khi mất mát huấn luyện vẫn giảm. Đó là quá khớp nhẹ. Nhờ đọc biểu đồ này, nhóm biết mô hình tốt nhất nằm ở vòng sáu trên ba mươi chứ không phải vòng cuối.

Ba con số bên dưới là recall của mô hình đã lưu: lửa không phẩy chín tám bảy, khói không phẩy chín bảy, nền không phẩy chín tám bốn. Lớp khói yếu nhất: ba mươi mốt trên một nghìn một trăm mười ba ảnh khói bị đoán nhầm thành không có gì.

## Slide 16 — Tầng 1: kiến trúc YOLOv8n

Đây là kiến trúc tầng một, đọc từ trái sang phải theo sáu giai đoạn. Em trình bày ở mức nguyên lý.

Đầu vào là khung hình đáng ngờ do tầng không gửi lên, được co về sáu trăm bốn mươi nhân sáu trăm bốn mươi.

Xương sống là CSPDarknet với khối C2f, khởi tạo từ trọng số đã học trên bộ COCO rồi tinh chỉnh lại. Nhiệm vụ của nó là rút đặc trưng: ảnh nhỏ dần nhưng đặc trưng sâu dần.

Khối thứ ba là ba bản đồ đặc trưng ở ba tỉ lệ: tám mươi, bốn mươi và hai mươi. P3 là bản dày nhất, giữ được chi tiết của ngọn lửa nhỏ. Với đề tài này điều đó rất quan trọng vì đám cháy mới bùng thì rất nhỏ trong khung hình.

Cổ nối PAN-FPN trộn thông tin theo hai chiều, gộp chi tiết ở lớp nông với ngữ nghĩa ở lớp sâu, để đám cháy nhỏ không bị mất khi ảnh bị thu nhỏ.

Đầu dò tách làm hai nhánh và không dùng anchor: một nhánh đoán lớp lửa hay khói, một nhánh đoán tâm và kích thước khung bao. Ngưỡng tin cậy đặt thấp, không phẩy hai lăm, vì phía sau còn tầng hai lọc tiếp.

Đầu ra là khung bao, nhãn và độ tin cậy. Diện tích khung bao được chuyển sang tầng hai.

Dải vàng phía dưới là kết quả lần huấn luyện đầu. Lần huấn luyện đầu cho mAP50 không phẩy tám một hai, precision không phẩy tám một sáu, recall không phẩy bảy hai chín. Cột cuối là điểm yếu lớn nhất: recall lửa ban ngày không phẩy tám chín lăm nhưng ban đêm chỉ không phẩy một tám. Chữ 'thử tiếp' ở khối đầu vào là hướng cải thiện đầu tiên: tăng kích thước ảnh lên chín trăm sáu mươi. Sau đó nhóm sẽ so bản n với bản s.

## Slide 17 — Ảnh chụp huấn luyện tầng 1

Tương tự tầng không, đây là ảnh chụp thật của lần huấn luyện tầng một. YOLOv8n, ảnh sáu trăm bốn mươi, năm mươi vòng lặp, trên ba mươi ba nghìn ảnh.

Khối bên trái là toàn bộ đường huấn luyện. Nhóm em đọc ba thứ ở đây.

Thứ nhất, hàng trên là các hàm mất mát khi huấn luyện, hàng dưới là khi thẩm định. Cả hai đều giảm đều và không có đường nào quay đầu đi lên. Nghĩa là mô hình chưa quá khớp, khác với tầng không đã quá khớp từ vòng sáu.

Thứ hai, các chỉ số bên phải là precision, recall, mAP50 và mAP50-95. Chúng vẫn đang dốc lên ở vòng cuối cùng, chưa đi ngang. Đây là bằng chứng bằng hình cho lập luận của nhóm: huấn luyện thêm vòng lặp thì còn cải thiện được, nhóm em chưa chạm trần.

Khối bên phải là đường precision theo recall. Điều cần nhìn: đường của lớp lửa nằm trên đường của lớp khói. Nghĩa là khói khó hơn lửa, và điều này khớp đúng với những gì nhóm quan sát ở tầng không. Hai tầng độc lập nhau nhưng cùng chỉ ra một điểm yếu, nên đây là kết luận đáng tin chứ không phải trùng hợp.

## Slide 18 — Dự đoán thật trên ảnh kiểm tra

Hai hình này là bằng chứng trực quan.

Bên trái là dự đoán thật của mô hình trên một lô ảnh kiểm tra. Mỗi khung bao do mô hình tự vẽ, kèm nhãn và độ tin cậy. Khung bao bám khá sát ngọn lửa và cột khói.

Bên phải là ma trận nhầm lẫn đã chuẩn hoá. Ô đáng xem nhất là lửa bị đoán thành nền, vì đó chính là tỉ lệ bỏ sót. Với hệ cảnh báo cháy, bỏ sót nguy hiểm hơn báo nhầm rất nhiều.

Dòng cuối là quy tắc nhóm tự đặt: xem vài chục ảnh dự đoán bằng mắt trước khi tin bảng số. Con số có thể đẹp mà khung bao vẫn sai, hoặc mô hình chỉ giỏi trên kiểu ảnh chiếm đa số. Slide sau chính là ví dụ cho trường hợp thứ hai.

## Slide 19 — Kết quả tầng 1 và chẩn đoán

Đây là kết quả lần huấn luyện đầu tiên của tầng một, và em xin trình bày cả phần chưa tốt, theo đúng thứ tự nhóm chẩn đoán.

Luồng bên trái đọc từ trên xuống. Recall trên tập kiểm tra chỉ không phẩy bảy hai chín. Chênh với tập thẩm định tới mười tám phẩy bốn điểm, quá lớn để là nhiễu ngẫu nhiên. Nên nhóm dừng lại, không chỉnh tham số nào, mà chạy lại mô hình tách riêng theo từng nguồn dữ liệu.

Biểu đồ bên phải là kết quả. Thanh đỏ là D-Fire: chiếm sáu mươi tám phần trăm tập kiểm tra, recall lửa chỉ không phẩy sáu hai ba, trong khi hai bộ kia đều khoảng không phẩy tám lăm. Một mình D-Fire kéo trung bình xuống.

Nguyên nhân gốc: D-Fire là nguồn duy nhất không có tập thẩm định riêng, nên lúc chọn mô hình tốt nhất, mô hình chưa từng được chấm trên kiểu ảnh này, phần lớn là lửa nhỏ, ở xa, ngoài trời.

Ô cuối cùng bên phải: recall khói đồng đều cả ba nguồn, chứng tỏ mô hình không yếu toàn diện. Hướng sửa ưu tiên, ô đen cuối luồng, là tăng ảnh đầu vào từ sáu trăm bốn mươi lên chín trăm sáu mươi.

## Slide 20 — Tầng 2: xác nhận theo thời gian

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

**Em xin chuyển cho bạn thứ ba, trình bày cơ sở khoa học của tầng này và vấn đề camera ban đêm.**

---

# PHẦN 3 — NGUYỄN BẢO HÂN (slide 21–26)

## Slide 21 — Phân biệt lửa thật với nhiễu

Cảm ơn bạn. Em xin mở đầu bằng slide mà nhóm đoán là hội đồng sẽ hỏi nhiều nhất, nên xin dành thêm một chút thời gian.

Câu hỏi là: hệ thống phân biệt nhang bàn thờ với lửa thật bằng cách nào?

Câu trả lời nằm ở bảng này. Trên một khung hình tĩnh, nhang và lửa rất giống nhau, kể cả người nhìn cũng khó phân biệt. Nhưng theo thời gian thì chúng hoàn toàn khác nhau.

Lửa thật đang cháy lan thì cả ba đặc trưng đều cao: nhấp nháy cao và ngẫu nhiên do dòng đối lưu, diện tích tăng dần, và tồn tại bền.

Nhang thì nhấp nháy rất thấp, diện tích gần như không đổi, nhưng độ bền lại cao. Đúng một đặc trưng giống lửa, hai đặc trưng còn lại khác hẳn.

Đèn LED đỏ thì nhấp nháy gần bằng không và diện tích bằng không.

Khói bếp và hơi nước thì có lan nhưng rồi dừng lại, nên hệ thống xếp vào mức nghi ngờ chứ không phải an toàn, tức là vẫn nhắn cho chủ nhà biết.

Và em xin nhấn mạnh: bảng này không phải để trang trí báo cáo. Đây là bảng nhóm em dùng để tự kiểm tra. Nếu số đo thật trên video không ra đúng xu hướng này, nghĩa là cách tính đặc trưng của nhóm sai, phải quay lại sửa chứ không đi tiếp.

Nhưng toàn bộ lập luận này dựa trên một giả định: camera còn nhìn thấy được. Slide sau em trình bày điều xảy ra khi giả định đó không còn đúng.

## Slide 22 — Điểm nghẽn camera hồng ngoại

Đây là vấn đề lớn nhất nhóm đang phải giải, và cũng là phần đóng góp mới của đề tài. Em xin bắt đầu bằng hai tấm hình.

Hai tấm cùng một căn phòng, cùng một camera, quay cách nhau khoảng một phút lúc gần nửa đêm. Tấm bên trái camera đang ở chế độ màu, ngọn đèn dầu còn quầng vàng cam. Tấm bên phải camera ở chế độ hồng ngoại: toàn ảnh xám, ngọn lửa chỉ còn một vệt trắng. Mắt người vẫn nhận ra lửa, nhưng mọi thông tin màu mà thuật toán dựa vào đã mất.

Dòng dưới là chuỗi hậu quả, đọc từ trái sang phải, và đều là số đo thật. Mất màu, nên luật màu lửa trả về đúng bằng không. Tầng không bị đánh thức một trăm phần trăm khung hình trên cảnh không có gì cháy. Recall lửa của tầng một ban đêm chỉ còn không phẩy một tám, so với không phẩy tám chín lăm ban ngày.

Và đây là mù thật chứ không phải thiếu tự tin: hạ ngưỡng tin cậy từ không phẩy hai lăm xuống không phẩy không năm, tỉ lệ bắt được chỉ tăng từ không phẩy hai bốn lên không phẩy bốn ba. Nên ô cuối là kết luận: phải huấn luyện lại, không chỉnh ngưỡng được.

Cháy nhà hay xảy ra ban đêm khi mọi người đang ngủ, nên đây là kịch bản cốt lõi chứ không phải ca hiếm.

## Slide 23 — Huấn luyện cho camera hồng ngoại

Đây là phương pháp nhóm em chọn để huấn luyện mô hình nhận diện cháy qua ảnh hồng ngoại, đọc từ trái sang phải theo năm giai đoạn. Điểm mấu chốt: không huấn luyện lại từ đầu.

Dữ liệu có hai nguồn. Nguồn thật là video đêm quay bằng chính camera của đề tài. Nguồn thứ hai là ảnh màu sẵn có được chuyển thành ảnh giả hồng ngoại: chuyển xám, thêm nhiễu, giảm tương phản cho giống ảnh camera đêm. Cách này cho hàng chục nghìn ảnh mà không phải đốt lửa hàng chục lần.

Gán nhãn và trộn: trích một khung mỗi giây, vẽ khung bao trên ảnh hồng ngoại thật, rồi trộn chung với tập ảnh màu cũ. Nếu chỉ huấn luyện trên ảnh đêm, mô hình sẽ giỏi ban đêm nhưng quên ban ngày.

Khởi tạo từ mô hình YOLOv8n đã học ba mươi ba nghìn ảnh màu. Ảnh đêm thật của nhóm chỉ có vài trăm khung, học từ đầu trên chừng đó chắc chắn quá khớp.

Tinh chỉnh: huấn luyện tiếp, thêm các phép biến đổi ảnh mô phỏng điều kiện đêm, giữ nguyên kiến trúc, và mỗi lần chỉ đổi một thứ.

Đánh giá tách riêng ban ngày và ban đêm, báo hai con số chứ không gộp trung bình.

Dải vàng là kế hoạch đánh giá với số liệu trước khi sửa đã có sẵn: recall lửa ban đêm hiện không phẩy một tám, ban ngày không phẩy tám chín lăm và không được phép tụt. Song song đó, tầng không sẽ tắt hai nhánh màu mỗi khi gặp khung hồng ngoại, việc này không cần huấn luyện.

Rủi ro nhóm đã lường trước ghi ở góc phải: camera tự chuyển qua lại giữa chế độ màu và hồng ngoại ngay trong một video, nên phải gán nhãn cẩn thận. Nhóm đã đo: ba trên bốn video đêm có lẫn cả hai chế độ.

## Slide 24 — Đóng góp mới

Slide này trả lời câu hỏi: đóng góp mới của đề tài là gì. Em so sánh bốn luồng xử lý, mỗi hàng một nghiên cứu, đọc từ trái sang phải.

Hàng một là Ahn và cộng sự năm hai nghìn không hai ba, tạp chí Q1. Luồng đi thẳng từ ảnh qua YOLOv5 ra cảnh báo, chống báo giả bằng cách nhồi năm trăm mười bốn ảnh âm vào tập huấn luyện. Nguồn nhiễu chưa có trong tập huấn luyện thì vẫn báo nhầm.

Hàng hai là FIRESTART. Có thêm bước làm mượt theo thời gian, nhưng chỉ để khử nhiễu ngẫu nhiên, nên sau khi làm mượt thì nhang và lửa đều cho chuỗi ổn định như nhau.

Hàng ba là de Venâncio năm hai nghìn không hai ba, chính nhóm tác giả tạo ra bộ D-Fire. Họ đã có tầng thời gian thật sự: luật kiểm tra độ bền vững và biến thiên diện tích của vùng phát hiện trên ba mươi khung liên tiếp, trả lời có cháy hoặc không. Em xin nói thẳng: ý tưởng nối tầng không gian với tầng thời gian không phải của nhóm em.

Hàng bốn là đồ án. Khác biệt nằm ở ô tô màu cam. Nhóm dùng ba đặc trưng, thêm tần số nhấp nháy, và gộp chúng bằng suy diễn mờ để ra ba mức có giải thích, thay vì luật cứng chỉ trả lời có hoặc không. Phía trước còn có tầng lọc rẻ để không phải chạy YOLO trên mọi khung hình.

Ba đóng góp ở dưới. Một, ba đặc trưng gộp bằng suy diễn mờ, ra ba mức giải thích được. Hai, bộ nhiễu đặc thù nhà Việt Nam, dựa trên chuẩn công nghiệp FM 3232 chứ không tự nghĩ ra. Ba, đánh giá tách riêng ban đêm khi camera ở chế độ hồng ngoại, điều mà Ahn và FIRESTART đều chưa báo cáo.

## Slide 25 — Hướng đi tiếp theo

Đây là hướng đi tiếp theo, đọc từ trái sang phải theo thứ tự ưu tiên. Cuối mỗi khung là thứ nhóm sẽ dùng để chứng minh bước đó đã xong.

Ưu tiên một, quay nốt video. Đây là đường găng: mới có hai mươi ba trên bốn mươi hai, thiếu hẳn nhóm đèn LED đỏ, và nó chặn cả dò ngưỡng lẫn đánh giá cuối. Việc này không làm nhanh hơn được, chỉ bắt đầu sớm hơn được.

Ưu tiên hai, huấn luyện lại tầng một cho ảnh hồng ngoại theo phương pháp vừa trình bày. Xong khi recall lửa ban đêm vượt không phẩy một tám mà ban ngày không tụt.

Ưu tiên ba, viết tầng hai. Bộ kiểm thử đặc tả đã có sẵn, nên xong nghĩa là bộ kiểm thử đạt.

Ưu tiên bốn, ghép hệ thống và gửi Zalo. Xong khi có ảnh chụp tin nhắn thật, kèm bảng độ trễ từng chặng.

Dải vàng là rủi ro cao nhất: Zalo phụ thuộc chính sách nền tảng chứ không phụ thuộc nhóm, nên phải kiểm tra sớm để còn kịp chuyển sang kênh cảnh báo dự phòng.

## Slide 26 — Kết luận

Slide cuối. Nhóm em xin quay lại năm tiêu chí thành công đã chốt từ tuần đầu tiên, trước khi viết một dòng code nào. Nhóm em cố tình chốt trước để không rơi vào tình trạng làm xong rồi mới chọn chỉ số nào đẹp thì báo cáo.

Năm tiêu chí: recall toàn hệ thống, tỉ lệ báo nhầm tách riêng từng loại nhiễu, độ trễ từ lúc cháy đến lúc điện thoại rung, tỉ lệ khung hình phải chạy tầng một, và mức đồng thuận với người gán nhãn.

Điều nhóm đã chứng minh được: kiến trúc phân tầng chạy được trên camera dân dụng giá rẻ và máy tính thường, không cần chip AI gắn trên camera. Đây là điều kiện để hệ thống thực sự dùng được trong nhà dân.

Hạn chế nhóm xin nói thẳng, không giấu. Tầng không hiện gần như luôn bật, tức chưa đạt mục tiêu tiết kiệm tài nguyên. Và mô hình còn yếu với ảnh hồng ngoại. Cả hai đều đã truy ra nguyên nhân bằng số liệu thật và đều có hướng sửa cụ thể, chứ không phải vấn đề chưa biết gì.

Hướng phát triển tiếp theo là xử lý nhiều camera cùng lúc, bổ sung cảm biến khí để kiểm chứng chéo, và đối chiếu với tiêu chuẩn phòng cháy chữa cháy trong nước.

Nhóm em xin hết. Rất mong nhận được góp ý của thầy cô.

---

# Chuẩn bị hỏi đáp

Nguyên tắc chung: **ai trình bày slide liên quan thì người đó trả lời**, không nhường qua
nhường lại.

| # | Câu hỏi nhiều khả năng bị hỏi | Ai trả lời | Bám vào slide |
|---|---|---|---|
| 1 | Vì sao ba tầng mà không dùng một model duy nhất? | Hoàng | 2, 7 |
| 2 | Dữ liệu lấy từ đâu, người tạo dữ liệu đã làm được gì trên đó? | Hoàng | 3, 4 |
| 3 | Sản phẩm hoàn chỉnh gồm những gì, đã có tới đâu? | Hoàng | 5 |
| 4 | Vì sao chọn YOLOv8 bản nhỏ nhất? | Cường | 16, 4 |
| 5 | Đề cương ghi INT8, sao sản phẩm lại chạy FP32? | Cường | 14 |
| 6 | Recall bao nhiêu, và những trường hợp bị bỏ sót là gì? | Cường | 18, 19 |
| 7 | Vì sao dùng logic mờ mà không dùng học sâu cho tầng xác nhận? | Cường | 20 |
| 8 | Phân biệt nhang bàn thờ với lửa thật bằng cách nào? | Hân | 21 |
| 9 | Ban đêm ảnh xám thì mask màu còn tác dụng không? | Hân | 22, 23 |
| 10 | Nếu mất internet thì sao? | Hoàng | 6 |
| 11 | Vì sao không xử lý trên cloud cho mạnh hơn? | Hoàng | 6 |
| 12 | Dữ liệu train chủ yếu là cháy lớn, làm sao phát hiện cháy mới bùng? | Hân | 23, 4 |
| 13 | Đóng góp mới so với nghiên cứu đã có là gì? | Hân | 24 |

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
  trong slide 10 và slide 25 chứ không giấu. `Den_cay.mp4` là đèn dầu, không phải đèn LED, nên
  không dùng thay thế được.
- *"Đã chạy thử toàn hệ thống từ camera tới điện thoại chưa?"* — Chưa. Đã chạy được từ camera
  qua tầng 0 (176 khung liên tục, không rớt kết nối) và tầng 1 chạy được rời. Phần ghép và gửi
  Zalo là ưu tiên 4 trong slide 25.

**Nguồn các bài báo về dữ liệu** nằm ở `docs/02_dataset_protocol.md` mục 1b. Nếu bị hỏi con số của
bài nào, đọc đúng con số ghi ở đó, không nói ước chừng. Bộ Indoor Fire Smoke không có bài báo đi kèm.
Đừng nhầm nó với bộ "Indoor FS" của bài PLOS One 2025, là một bộ khác.

---

# Ghi chú thao tác khi trình chiếu

- **Slide 10 và 11 có video chạy được.** Bấm vào từng ô để chạy. Chạy 5–8 giây rồi chuyển, đừng
  để hết 30 giây. Tập trước ít nhất một lần để quen thao tác bấm.
- **Slide 15, 17, 18 là ảnh chụp gốc** từ `logs/train_tiny_cnn/` và
  `runs/detect/yolov8n_640_ep50_aug-default-2/`. Nếu hội đồng hỏi nguồn, nói đúng đường dẫn này.
- **Bốn slide dễ mất điểm nhất nếu nói lướt:** slide 4 và 24 vì bài D-Fire 2023 đã có tầng
  thời gian, slide 14 vì đề cương ghi INT8 mà sản phẩm chạy FP32, slide 20 vì tầng 2 chưa viết code.
  Cả bốn phải chủ động nói ra trước khi bị hỏi.
