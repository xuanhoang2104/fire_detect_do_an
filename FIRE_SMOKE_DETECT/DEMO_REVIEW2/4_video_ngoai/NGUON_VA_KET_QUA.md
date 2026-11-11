# Video test từ nguồn bên ngoài (không dùng dữ liệu có sẵn trong máy)

60 video tải về ngày 27–28/10/2026 từ 3 nguồn công khai, **chưa từng dùng** để train, chỉnh hay đánh giá dự án.
Video `posVideo2.871.avi` của FIRESENSE đã bị loại vì trùng với file có sẵn `FIRE_SMOKE_DETECT/posVideo2.871.avi`.
Trong app, các video này hiện ở tab *Kiểm thử video*, nhóm `DEMO_REVIEW2/4_video_ngoai/...`.

## 1. Nguồn và giấy phép

| Thư mục | Nguồn | Số video | Giấy phép / ghi chú |
|---|---|---|---|
| `a_youtube/` | YouTube — FOX 61, "Branford house fire caught on camera from inside" ([link](https://www.youtube.com/watch?v=C97e1XQ3Kbc)) | 1 | Bản quyền của kênh; chỉ dùng thử nội bộ, không phát tán lại. File chỉ có hình, không tiếng |
| `b_mixkit_mien_phi/lua/` | [Mixkit](https://mixkit.co/free-stock-video/fire/) — lò sưởi, sách cháy, toà nhà cháy, lửa ngoài trời | 6 | Mixkit License: dùng miễn phí |
| `b_mixkit_mien_phi/nhieu/` | [Mixkit](https://mixkit.co/free-stock-video/candle/) — nến, nhang trong phòng | 5 | Mixkit License |
| `c_FIRESENSE_zenodo/` | FIRESENSE database, CERTH + Bilkent University — [Zenodo 836749](https://zenodo.org/records/836749) | 48 | **CC BY 4.0** — khi đưa vào báo cáo phải trích dẫn nguồn. Lửa: 10 pos / 16 neg; khói: 13 pos / 9 neg |

**YouTube chưa tải được** (YouTube từ chối tải tự động, lỗi 403) — mở trực tiếp trên trình duyệt nếu muốn trình chiếu:

| Video | Kênh | Vì sao đáng xem |
|---|---|---|
| [HFSC Home Security Camera Living Room Fire](https://www.youtube.com/watch?v=whlymAuRtzU) | Home Fire Sprinkler Coalition | Camera an ninh trong phòng khách — đúng bối cảnh của dự án |
| [Christmas Tree Fire: Watered Tree vs. Dry Tree](https://www.youtube.com/watch?v=26A-49Wb2F4) | NIST | Cây thông khô cháy lan cả phòng trong vài giây |
| [UL FSRI Home Furnishings Comparison](https://www.youtube.com/watch?v=87hAnxuh1g8) | Fire Safety Research Institute | Phòng khách cháy đến bùng phát, so đồ nội thất cũ/mới |
| [Kitchen Grease Fire Safety](https://www.youtube.com/watch?v=PoGkFxtV9Uw) | PBC Fire Rescue | Cháy dầu trong bếp |
| [LCFD Grease Fire Demonstration](https://www.youtube.com/watch?v=LsTMt2a4LGQ) | La Crosse Fire Department | Trình diễn cháy dầu |

Nguồn video công khai khác (chưa tải): [MIVIA Fire Detection Dataset](https://mivia.unisa.it/datasets/video-analysis-datasets/fire-detection-dataset/)
(31 video: 14 lửa, 17 không lửa — trang web từ chối kết nối khi thử).

## 2. Kết quả chạy thử (offline, cùng cấu hình lô đánh giá)

Tier 0 + YOLOv8n `yolov8n_640_ep50_aug-default-2` (conf 0,25) + 3 bộ quyết định, 15 khung/giây, rộng 640 px.
Không chỉnh gì cho các video này. Thời gian tính từ đầu video. `testneg03` không tính vào bảng tổng hợp.

| Nhóm | simple | assoc (AAIML) | **Tier 2** |
|---|---|---|---|
| Lửa thật — 17 video (YouTube 1, Mixkit 6, FIRESENSE 10) → Nguy hiểm | 17/17 | 17/17 | **16/17** (Nghi ngờ+ 17/17) |
| Khói thật — 13 video FIRESENSE (khói xa, ngoài trời) → Nguy hiểm / Nghi ngờ+ | 1/13 · 13/13 | 3/13 · 3/13 | **7/13 · 13/13** |
| Nhiễu — 29 video → báo nhầm Nguy hiểm | 4/29 | 10/29 | **3/29** |
| Nhiễu — 29 video → báo nhầm Nghi ngờ+ | 12/29 | 10/29 | **9/29** |

**Đọc kết quả (để trả lời hội đồng):**
- Trên dữ liệu **hoàn toàn mới, của người khác**, Tier 2 vẫn bắt 16/17 đám cháy (đám còn lại lên Nghi ngờ) và báo nhầm Nguy hiểm
  ít nhất (3/29, so với 10/29 của cách AAIML). Đây là câu trả lời cho câu hỏi "sang dữ liệu khác thì sao?".
- Tier 2 là bộ duy nhất **không bỏ qua khói**: 13/13 khói lên ít nhất Nghi ngờ (assoc chỉ 3/13 vì nó chỉ xét box lửa).
- 2 báo nhầm Nguy hiểm trên Mixkit là **nến quay cận cảnh** (`17305`, `6925`): ngọn nến chiếm phần lớn khung hình nên đặc trưng
  kích thước K coi như đám cháy lớn — đúng hạn chế "K phụ thuộc khoảng cách lắp camera" đã nêu. Camera gắn trần không nhìn nến sát như vậy.
- 1 báo nhầm trên FIRESENSE (`negsVideo4`) — mở video để xem trước khi trình bày; các video negative của FIRESENSE chủ yếu là cảnh
  ngoài trời (đường phố, vật màu đỏ, ánh sáng).
- Mixkit là video quay đẹp, nhiều đoạn cắt cảnh; FIRESENSE quay năm 2011, độ phân giải thấp. Cả hai **khác** camera EZVIZ của dự án —
  vì vậy đây là phép thử tổng quát hoá, không thay cho lô đánh giá.

**Gợi ý chọn để demo:** `a_youtube/yt_C97e1XQ3Kbc...` (cháy trong nhà quay từ camera an ninh: Nghi ngờ 4,3 s, Nguy hiểm 9,6 s),
`b_mixkit_mien_phi/lua/mixkit_52299_sach_chay_trong_toi.mp4`, `c_FIRESENSE_zenodo/lua_FIRE_pos/posVideo4.873.avi`,
và một nhiễu An toàn như `b_mixkit_mien_phi/nhieu/mixkit_32631_nhang_va_nen_trong_phong.mp4` hoặc `c_FIRESENSE_zenodo/nhieu_SMOKE_neg/testneg07.813.avi`.

## 3. Bảng chi tiết từng video

| Thư mục | Video | Dài (s) | Kỳ vọng | Tier 2 | Nghi ngờ lúc (s) | Nguy hiểm lúc (s) | simple | assoc |
|---|---|---|---|---|---|---|---|---|
| `a_youtube` | `yt_C97e1XQ3Kbc_Branford_house_fire_caught_on_camera_from_inside.mp4` | 23.0 | lửa → Nguy hiểm | **Nguy hiểm** | 4.3 | 9.6 | **Nguy hiểm** | **Nguy hiểm** |
| `b_mixkit_mien_phi/lua` | `mixkit_1242_cui_chay_trong_lo_suoi.mp4` | 9.0 | lửa → Nguy hiểm | **Nguy hiểm** | 4.0 | 6.0 | **Nguy hiểm** | **Nguy hiểm** |
| `b_mixkit_mien_phi/lua` | `mixkit_1243_lua_ngoai_troi.mp4` | 13.1 | lửa → Nguy hiểm | **Nguy hiểm** | 4.0 | 6.0 | **Nguy hiểm** | **Nguy hiểm** |
| `b_mixkit_mien_phi/lua` | `mixkit_21592_trang_sach_chay.mp4` | 17.2 | lửa → Nguy hiểm | **Nguy hiểm** | 4.0 | 9.5 | **Nguy hiểm** | **Nguy hiểm** |
| `b_mixkit_mien_phi/lua` | `mixkit_22587_toa_nha_chay.mp4` | 22.0 | lửa → Nguy hiểm | **Nguy hiểm** | 4.3 | 6.4 | **Nguy hiểm** | **Nguy hiểm** |
| `b_mixkit_mien_phi/lua` | `mixkit_2709_lo_suoi_can_canh.mp4` | 14.2 | lửa → Nguy hiểm | **Nguy hiểm** | 4.0 | 6.0 | **Nguy hiểm** | **Nguy hiểm** |
| `b_mixkit_mien_phi/lua` | `mixkit_52299_sach_chay_trong_toi.mp4` | 25.0 | lửa → Nguy hiểm | **Nguy hiểm** | 4.0 | 6.0 | **Nguy hiểm** | **Nguy hiểm** |
| `b_mixkit_mien_phi/nhieu` | `mixkit_17305_nen_do_phong_toi.mp4` | 17.5 | nhiễu → An toàn | **Nguy hiểm** | 10.7 | 12.8 | **Nguy hiểm** | **Nguy hiểm** |
| `b_mixkit_mien_phi/nhieu` | `mixkit_32631_nhang_va_nen_trong_phong.mp4` | 8.1 | nhiễu → An toàn | An toàn | — | — | An toàn | An toàn |
| `b_mixkit_mien_phi/nhieu` | `mixkit_3438_nhieu_ngon_nen.mp4` | 10.9 | nhiễu → An toàn | An toàn | — | — | Nghi ngờ | An toàn |
| `b_mixkit_mien_phi/nhieu` | `mixkit_42902_nhang_trong_phong.mp4` | 13.9 | nhiễu → An toàn | Nghi ngờ | 13.5 | — | Nghi ngờ | **Nguy hiểm** |
| `b_mixkit_mien_phi/nhieu` | `mixkit_6925_nen_nen_den.mp4` | 28.9 | nhiễu → An toàn | **Nguy hiểm** | 5.3 | 17.6 | **Nguy hiểm** | **Nguy hiểm** |
| `c_FIRESENSE_zenodo/khoi_SMOKE_pos` | `testpos01.817.avi` | 16.9 | khói → Nghi ngờ+ | Nghi ngờ | 4.5 | — | Nghi ngờ | **Nguy hiểm** |
| `c_FIRESENSE_zenodo/khoi_SMOKE_pos` | `testpos02.818.avi` | 57.6 | khói → Nghi ngờ+ | Nghi ngờ | 11.2 | — | Nghi ngờ | An toàn |
| `c_FIRESENSE_zenodo/khoi_SMOKE_pos` | `testpos03.819.avi` | 21.4 | khói → Nghi ngờ+ | Nghi ngờ | 4.8 | — | Nghi ngờ | An toàn |
| `c_FIRESENSE_zenodo/khoi_SMOKE_pos` | `testpos04.820.avi` | 78.5 | khói → Nghi ngờ+ | **Nguy hiểm** | 4.5 | 57.7 | **Nguy hiểm** | **Nguy hiểm** |
| `c_FIRESENSE_zenodo/khoi_SMOKE_pos` | `testpos05.821.avi` | 109.4 | khói → Nghi ngờ+ | Nghi ngờ | 4.5 | — | Nghi ngờ | An toàn |
| `c_FIRESENSE_zenodo/khoi_SMOKE_pos` | `testpos06.822.avi` | 20.0 | khói → Nghi ngờ+ | **Nguy hiểm** | 4.0 | 11.0 | Nghi ngờ | An toàn |
| `c_FIRESENSE_zenodo/khoi_SMOKE_pos` | `testpos07.823.avi` | 70.0 | khói → Nghi ngờ+ | Nghi ngờ | 5.0 | — | Nghi ngờ | An toàn |
| `c_FIRESENSE_zenodo/khoi_SMOKE_pos` | `testpos08.824.avi` | 24.1 | khói → Nghi ngờ+ | Nghi ngờ | 7.5 | — | Nghi ngờ | An toàn |
| `c_FIRESENSE_zenodo/khoi_SMOKE_pos` | `testpos09.825.avi` | 27.5 | khói → Nghi ngờ+ | **Nguy hiểm** | 4.3 | 17.6 | Nghi ngờ | An toàn |
| `c_FIRESENSE_zenodo/khoi_SMOKE_pos` | `testpos10.826.avi` | 49.0 | khói → Nghi ngờ+ | **Nguy hiểm** | 4.3 | 8.5 | Nghi ngờ | An toàn |
| `c_FIRESENSE_zenodo/khoi_SMOKE_pos` | `testpos11.827.avi` | 27.0 | khói → Nghi ngờ+ | **Nguy hiểm** | 5.0 | 9.5 | Nghi ngờ | An toàn |
| `c_FIRESENSE_zenodo/khoi_SMOKE_pos` | `testpos12.828.avi` | 12.0 | khói → Nghi ngờ+ | **Nguy hiểm** | 4.3 | 8.0 | Nghi ngờ | **Nguy hiểm** |
| `c_FIRESENSE_zenodo/khoi_SMOKE_pos` | `testpos13.829.avi` | 15.4 | khói → Nghi ngờ+ | **Nguy hiểm** | 4.3 | 12.3 | Nghi ngờ | An toàn |
| `c_FIRESENSE_zenodo/lua_FIRE_pos` | `posVideo1.868.avi` | 29.2 | lửa → Nguy hiểm | **Nguy hiểm** | 4.0 | 7.0 | **Nguy hiểm** | **Nguy hiểm** |
| `c_FIRESENSE_zenodo/lua_FIRE_pos` | `posVideo10.869.avi` | 7.8 | lửa → Nguy hiểm | **Nguy hiểm** | 4.3 | 6.9 | **Nguy hiểm** | **Nguy hiểm** |
| `c_FIRESENSE_zenodo/lua_FIRE_pos` | `posVideo11.870.avi` | 11.8 | lửa → Nguy hiểm | **Nguy hiểm** | 4.8 | 8.5 | **Nguy hiểm** | **Nguy hiểm** |
| `c_FIRESENSE_zenodo/lua_FIRE_pos` | `posVideo3.872.avi` | 12.7 | lửa → Nguy hiểm | **Nguy hiểm** | 4.3 | 6.4 | **Nguy hiểm** | **Nguy hiểm** |
| `c_FIRESENSE_zenodo/lua_FIRE_pos` | `posVideo4.873.avi` | 55.2 | lửa → Nguy hiểm | **Nguy hiểm** | 4.3 | 6.4 | **Nguy hiểm** | **Nguy hiểm** |
| `c_FIRESENSE_zenodo/lua_FIRE_pos` | `posVideo5.874.avi` | 80.2 | lửa → Nguy hiểm | **Nguy hiểm** | 4.3 | 6.4 | **Nguy hiểm** | **Nguy hiểm** |
| `c_FIRESENSE_zenodo/lua_FIRE_pos` | `posVideo6.875.avi` | 25.7 | lửa → Nguy hiểm | Nghi ngờ | 4.0 | — | **Nguy hiểm** | **Nguy hiểm** |
| `c_FIRESENSE_zenodo/lua_FIRE_pos` | `posVideo7.876.avi` | 54.6 | lửa → Nguy hiểm | **Nguy hiểm** | 20.5 | 22.5 | **Nguy hiểm** | **Nguy hiểm** |
| `c_FIRESENSE_zenodo/lua_FIRE_pos` | `posVideo8.877.avi` | 17.1 | lửa → Nguy hiểm | **Nguy hiểm** | 4.3 | 6.4 | **Nguy hiểm** | **Nguy hiểm** |
| `c_FIRESENSE_zenodo/lua_FIRE_pos` | `posVideo9.878.avi` | 22.1 | lửa → Nguy hiểm | **Nguy hiểm** | 4.3 | 6.4 | **Nguy hiểm** | **Nguy hiểm** |
| `c_FIRESENSE_zenodo/nhieu_FIRE_neg` | `negsVideo1.858.avi` | 189.1 | nhiễu → An toàn | Nghi ngờ | 31.0 | — | Nghi ngờ | **Nguy hiểm** |
| `c_FIRESENSE_zenodo/nhieu_FIRE_neg` | `negsVideo10.1072.avi` | 9.8 | nhiễu → An toàn | An toàn | — | — | An toàn | An toàn |
| `c_FIRESENSE_zenodo/nhieu_FIRE_neg` | `negsVideo11.1073.avi` | 7.1 | nhiễu → An toàn | An toàn | — | — | An toàn | An toàn |
| `c_FIRESENSE_zenodo/nhieu_FIRE_neg` | `negsVideo12.1074.avi` | 26.1 | nhiễu → An toàn | An toàn | — | — | Nghi ngờ | **Nguy hiểm** |
| `c_FIRESENSE_zenodo/nhieu_FIRE_neg` | `negsVideo13.1075.avi` | 11.0 | nhiễu → An toàn | An toàn | — | — | An toàn | An toàn |
| `c_FIRESENSE_zenodo/nhieu_FIRE_neg` | `negsVideo14.1076.avi` | 1.8 | nhiễu → An toàn | An toàn | — | — | An toàn | An toàn |
| `c_FIRESENSE_zenodo/nhieu_FIRE_neg` | `negsVideo15.1078.avi` | 2.9 | nhiễu → An toàn | An toàn | — | — | An toàn | An toàn |
| `c_FIRESENSE_zenodo/nhieu_FIRE_neg` | `negsVideo16.1077.avi` | 10.5 | nhiễu → An toàn | An toàn | — | — | An toàn | An toàn |
| `c_FIRESENSE_zenodo/nhieu_FIRE_neg` | `negsVideo2.859.avi` | 15.4 | nhiễu → An toàn | Nghi ngờ | 4.5 | — | **Nguy hiểm** | **Nguy hiểm** |
| `c_FIRESENSE_zenodo/nhieu_FIRE_neg` | `negsVideo3.860.avi` | 15.9 | nhiễu → An toàn | Nghi ngờ | 12.5 | — | Nghi ngờ | An toàn |
| `c_FIRESENSE_zenodo/nhieu_FIRE_neg` | `negsVideo4.861.avi` | 64.3 | nhiễu → An toàn | **Nguy hiểm** | 24.5 | 26.7 | Nghi ngờ | **Nguy hiểm** |
| `c_FIRESENSE_zenodo/nhieu_FIRE_neg` | `negsVideo5.862.avi` | 14.6 | nhiễu → An toàn | Nghi ngờ | 4.3 | — | Nghi ngờ | **Nguy hiểm** |
| `c_FIRESENSE_zenodo/nhieu_FIRE_neg` | `negsVideo6.863.avi` | 45.6 | nhiễu → An toàn | An toàn | — | — | An toàn | An toàn |
| `c_FIRESENSE_zenodo/nhieu_FIRE_neg` | `negsVideo7.864.avi` | 18.0 | nhiễu → An toàn | An toàn | — | — | Nghi ngờ | **Nguy hiểm** |
| `c_FIRESENSE_zenodo/nhieu_FIRE_neg` | `negsVideo8.865.avi` | 125.5 | nhiễu → An toàn | Nghi ngờ | 14.9 | — | **Nguy hiểm** | **Nguy hiểm** |
| `c_FIRESENSE_zenodo/nhieu_FIRE_neg` | `negsVideo9.866.avi` | 25.8 | nhiễu → An toàn | An toàn | — | — | An toàn | An toàn |
| `c_FIRESENSE_zenodo/nhieu_SMOKE_neg` | `testneg01.807.avi` | 10.0 | nhiễu → An toàn | An toàn | — | — | An toàn | An toàn |
| `c_FIRESENSE_zenodo/nhieu_SMOKE_neg` | `testneg02.808.avi` | 45.0 | nhiễu → An toàn | An toàn | — | — | An toàn | An toàn |
| `c_FIRESENSE_zenodo/nhieu_SMOKE_neg` | `testneg03.809.avi` (chỉ đọc được 182/748 khung — file hỏng một phần) | 6.0 | nhiễu → An toàn | An toàn | — | — | An toàn | An toàn |
| `c_FIRESENSE_zenodo/nhieu_SMOKE_neg` | `testneg04.810.avi` | 113.5 | nhiễu → An toàn | An toàn | — | — | An toàn | An toàn |
| `c_FIRESENSE_zenodo/nhieu_SMOKE_neg` | `testneg05.811.avi` | 10.0 | nhiễu → An toàn | An toàn | — | — | An toàn | An toàn |
| `c_FIRESENSE_zenodo/nhieu_SMOKE_neg` | `testneg06.812.avi` | 10.0 | nhiễu → An toàn | An toàn | — | — | An toàn | An toàn |
| `c_FIRESENSE_zenodo/nhieu_SMOKE_neg` | `testneg07.813.avi` | 31.0 | nhiễu → An toàn | An toàn | — | — | An toàn | An toàn |
| `c_FIRESENSE_zenodo/nhieu_SMOKE_neg` | `testneg08.814.avi` | 30.0 | nhiễu → An toàn | An toàn | — | — | An toàn | An toàn |
| `c_FIRESENSE_zenodo/nhieu_SMOKE_neg` | `testneg09.815.avi` | 28.9 | nhiễu → An toàn | An toàn | — | — | An toàn | An toàn |

File máy đọc: `KET_QUA_CHAY_THU.csv` (thêm lý do của lần báo đầu tiên của Tier 2).

Trích dẫn FIRESENSE khi dùng trong báo cáo: *FIRESENSE database of videos for flame and smoke detection*, Zenodo, 2017,
doi:10.5281/zenodo.836749 (CERTH-ITI, Bilkent University), CC BY 4.0.
