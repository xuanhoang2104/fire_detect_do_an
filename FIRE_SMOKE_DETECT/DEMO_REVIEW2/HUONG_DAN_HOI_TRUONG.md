# Demo Review 2 tại hội trường — làm theo thứ tự

Mọi thứ cần cho buổi demo nằm trong thư mục này:

| File / thư mục | Dùng để |
|---|---|
| `1_MO_APP.bat` | Bấm đúp: mở FireWatch, trình duyệt tự vào http://localhost:8000. **Không đóng cửa sổ đen** khi đang demo |
| `2_DO_CAMERA.bat` | Bấm đúp: dò camera trong mạng đang kết nối và tự lưu IP mới |
| `3_XEM_THU_CAMERA.bat` | Bấm đúp: xem thử hình camera 20 giây (kiểm tra mật khẩu RTSP và mạng) |
| `1_lua_that__ky_vong_NGUY_HIEM/` | 4 video lửa thật — kết quả đúng là **Nguy hiểm** |
| `2_nhieu__ky_vong_AN_TOAN/` | 6 video nhiễu — kết quả đúng là **An toàn** |
| `3_han_che_da_biet/` | 3 video báo nhầm đã biết — chỉ mở khi hội đồng hỏi về hạn chế |

Các video là **bản sao**; bản gốc vẫn ở `DATA/`. Trong app chúng hiện đầu danh sách ở tab *Kiểm thử video*, nhóm `DEMO_REVIEW2/...`.

---

## A. Chuẩn bị ở nhà (hôm trước — bắt buộc tập 1 lần)

Wi-Fi hội trường thường có cổng đăng nhập hoặc chặn các máy nói chuyện với nhau, nên **camera và laptop phải
dùng chung một mạng của mình**: điện thoại phát hotspot (hoặc router du lịch).

1. **Đồ mang theo:** laptop + sạc, camera EZVIZ + adapter nguồn, ổ cắm kéo dài, điện thoại phát hotspot (còn dung
   lượng 4G — Telegram cần Internet), điện thoại thứ hai đã vào nhóm/bot Telegram để hội đồng thấy tin nhắn.
2. **Bật hotspot ở băng tần 2,4 GHz.** Camera chỉ bắt Wi-Fi 2,4 GHz. iPhone: bật *Tối đa hoá tương thích*.
   Android: chọn băng tần 2,4 GHz. Đặt tên và mật khẩu hotspot cố định, không đổi đến hôm demo.
3. **Cho camera vào Wi-Fi hotspot** bằng app EZVIZ trên điện thoại (cài đặt thiết bị → mạng Wi-Fi → chọn hotspot).
   Nếu app không cho đổi mạng: reset camera rồi thêm lại camera bằng app EZVIZ, chọn mạng hotspot.
   ⚠️ Sau khi reset, kiểm tra lại **RTSP vẫn bật** (mục *Cài đặt Dịch vụ Cục bộ*, xem `docs/12_camera_setup_report.md`)
   và **mật khẩu admin** vẫn khớp với `configs/camera.local.yaml`. Nếu đổi mật khẩu thì sửa file đó; ký tự `@` viết là `%40`.
4. **Laptop vào cùng hotspot**, tắt VPN.
5. Bấm `2_DO_CAMERA.bat` → phải thấy 1 dòng có IP camera và dòng báo đã cập nhật `camera.local.yaml`.
6. Bấm `3_XEM_THU_CAMERA.bat` → thấy hình camera, fps khoảng 15.
7. Bấm `1_MO_APP.bat` → tab **Giám sát trực tiếp** → *Bắt đầu giám sát* → trên điện thoại gõ `/status` cho bot Telegram,
   bot phải trả lời. Bấm **Dừng**.
8. Tab **Kiểm thử video** → chạy thử 1 video trong `1_lua_that...` → điện thoại phải nhận ảnh Nghi ngờ rồi Nguy hiểm.

Làm được cả 8 bước ở nhà thì ở hội trường chỉ cần lặp lại bước 4–7.

---

## B. Tại hội trường (đến sớm 15–20 phút)

| # | Việc | Kết quả đúng |
|---|---|---|
| 1 | Cắm điện camera, bật hotspot, đợi khoảng 1 phút cho camera vào mạng | Đèn camera ổn định |
| 2 | Laptop: **ngắt Wi-Fi hội trường**, kết nối hotspot | Laptop có Internet qua hotspot |
| 3 | Bấm `2_DO_CAMERA.bat` | Thấy IP camera (IP có thể khác ở nhà — bình thường, script tự lưu) |
| 4 | Bấm `1_MO_APP.bat` | Trình duyệt mở FireWatch |
| 5 | Tab *Giám sát trực tiếp* → *Tự dò camera* (hoặc nhập IP vừa thấy) → *Kết nối thử* | Báo kết nối được |
| 6 | *Bắt đầu giám sát* | Có hình trực tiếp, ô Telegram "bật", khoảng 15 khung/giây |
| 7 | Gõ `/status` cho bot | Bot trả lời trạng thái |
| 8 | Để giám sát chạy sẵn; khi cần demo video thì bấm **Dừng** trước | — |

> ⚠️ App chỉ chạy **một lần chạy** tại một thời điểm: đang *Giám sát trực tiếp* thì phải bấm **Dừng** mới chạy được
> *Kiểm thử video* (nếu không sẽ báo lỗi 409).

---

## C. Kịch bản demo gợi ý (khoảng 5 phút)

1. **Trực tiếp:** camera đang giám sát hội trường → mức An toàn. Đưa ngọn nến/bật lửa vào khung hình (nếu hội trường cho
   phép) → vệt lửa nhỏ, ổn định → vẫn An toàn hoặc Nghi ngờ, kèm lý do trên màn hình. **Không đốt giấy trong hội trường** —
   phần lửa thật dùng video.
2. **Dừng** → tab *Kiểm thử video* → chạy `05_giay_hat_bep_ngay_canh.mp4` → Nghi ngờ khoảng 8 s, Nguy hiểm khoảng 17–18 s,
   điện thoại rung, bấm *An toàn — bỏ chốt* trên Telegram.
3. Chạy `16_nen_hong-ngoai_khach_dem_canh.mp4` → An toàn suốt video (nến bàn thờ hồng ngoại không bị báo).
4. Nếu còn thời gian: `12_giay_hong-ngoai_khach_toi_canh.mp4` (lửa ban đêm hồng ngoại → Nguy hiểm khoảng 15 s).

Khi chạy video, giữ nguyên lựa chọn mặc định: **model `yolov8n_640_ep50_aug-default-2`**, **hệ thống FireWatch (Tier 2)**.
Không chọn model `night_v1` / `night_v2` — các model đó cho kết quả khác số đã trình bày.

---

## D. Kết quả mong đợi từng video (đã đo offline, Tier 2, model mặc định)

Thời gian tính **từ đầu video**. Cột *Lô*: `eval` = video hệ thống chưa từng thấy khi chỉnh; `tune` = video đã dùng để chỉnh
(kết quả lạc quan).

| Thư mục | Video | Kết quả | Nghi ngờ lúc | Nguy hiểm lúc | Lô |
|---|---|---|---|---|---|
| 1 | `05_giay_hat_bep_ngay_canh.mp4` — giấy cháy, bếp, ban ngày | Nguy hiểm | 8,0 s | 17,6 s | eval |
| 1 | `12_giay_hong-ngoai_khach_toi_canh.mp4` — giấy cháy, hồng ngoại, trong nhà | Nguy hiểm | 12,8 s | 14,9 s | eval |
| 1 | `04_giay_hong-ngoai_vuon_dem_chinh.mp4` — lửa vườn đêm, từ lúc mới bén | Nguy hiểm | 4,3 s | 6,4 s | eval |
| 1 | `15_burn_trash.mp4` — đốt rác ban ngày (điện thoại) | Nguy hiểm | 4,3 s | 6,4 s | tune |
| 2 | `16_nen_hong-ngoai_khach_dem_canh.mp4` — nến bàn thờ, hồng ngoại | An toàn | — | — | tune |
| 2 | `18_nhang-nen_led-mau_hong-ngoai_khach_dem_canh.mp4` — nhang + nến + LED | An toàn | — | — | tune |
| 2 | `07_incense_altar.mp4` — nhang ban ngày | An toàn | — | — | tune |
| 2 | `01_cooking_smoke.mp4` — khói bếp | An toàn | — | — | tune |
| 2 | `03_water_vapor.mp4` — hơi nước | An toàn | — | — | tune |
| 2 | `den_led_do_hong_ngoai2.mp4` — đèn LED đỏ, hồng ngoại | An toàn | — | — | eval |
| 3 | `Den_cay.mp4` — đèn dầu đặt yên, người cử động gần | **Nguy hiểm (báo nhầm)** | 5,0 s | 7,0 s | eval |
| 3 | `red.mp4` — LED đỏ ban ngày (điện thoại) | Nghi ngờ (box rất nhỏ) | 4,5 s | — | tune |
| 3 | `nang_rem_cua.mp4` — nắng qua rèm | Nghi ngờ | 27,5 s | — | tune |

Cách giải thích thư mục 3 khi bị hỏi: `Den_cay` lên Nguy hiểm qua luật K4 vì ánh sáng cả phòng dao động mạnh khi người cử
động và camera tự chỉnh sáng (slide 26); LED đỏ và nắng chỉ dừng ở Nghi ngờ, không bị chốt.

Trong app, kết quả có thể lệch vài trăm mili-giây so với bảng. Kiểm thử video **có gửi Telegram thật**
(`notify_video_tests: true` trong `configs/alert.yaml`) — tốt cho demo, nhưng nhớ báo người nhận trong nhóm.

---

## E. Sự cố thường gặp

| Hiện tượng | Nguyên nhân hay gặp | Cách xử lý |
|---|---|---|
| `2_DO_CAMERA.bat` không thấy camera | Laptop và camera khác mạng; camera chưa vào hotspot; hotspot 5 GHz | Kiểm tra laptop đang ở hotspot; bật lại hotspot 2,4 GHz; rút điện camera, cắm lại, đợi 1 phút, dò lại |
| App báo IP "không thuộc mạng LAN" | Laptop đang ở Wi-Fi hội trường | Chuyển laptop sang hotspot |
| Kết nối thử thất bại / lỗi 401 | Sai mật khẩu admin, hoặc RTSP bị tắt sau khi reset | Mở `3_XEM_THU_CAMERA.bat` xem lỗi; bật lại RTSP; sửa mật khẩu trong `configs/camera.local.yaml` |
| Hình trực tiếp đứng | Sóng hotspot yếu | Đặt điện thoại gần camera; app tự báo "mất camera" và tự dò lại sau 60 s |
| Telegram không nhận tin | Hotspot hết 4G / không có Internet | Kiểm tra Internet trên laptop; ô Telegram trên app báo "lỗi" |
| Lỗi 409 khi bấm chạy | Đang có lần chạy khác | Bấm **Dừng**; sau 15 s chưa dừng thì chọn *Buộc dừng* |
| Cửa sổ `1_MO_APP` báo cổng 8000 bận | App cũ còn chạy | Đóng cửa sổ đen cũ, hoặc dùng trình duyệt mở lại http://localhost:8000 |
| Camera hỏng hẳn | — | Bỏ phần trực tiếp, demo hoàn toàn bằng video trong thư mục này |

## F. Sau buổi demo

- Bấm **Dừng**, đóng cửa sổ `1_MO_APP`.
- Muốn camera về lại Wi-Fi nhà: đổi mạng trong app EZVIZ như bước A3, rồi chạy `2_DO_CAMERA.bat` ở nhà.
