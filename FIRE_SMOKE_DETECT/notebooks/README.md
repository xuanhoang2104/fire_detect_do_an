# notebooks/ — khảo sát dữ liệu & vẽ biểu đồ cho báo cáo

Notebook hợp để **khám phá** và **vẽ hình**. Khi một đoạn code đã chạy ổn và cần dùng lại,
hãy chuyển nó vào `src/firesmoke/` — notebook không viết test được và rất khó tái sử dụng.

## Các notebook nên tạo

| Tên | Bước | Nội dung | Hình xuất ra cho báo cáo |
|---|---|---|---|
| `01_explore_dataset.ipynb` | 1 | Đếm ảnh/nhãn, phân bố kích thước bbox, xem ảnh mẫu | Biểu đồ phân bố lớp, ảnh mẫu có bbox |
| `02_color_mask_tuning.ipynb` | 3 | Thử ngưỡng YCbCr/HSV trực quan, so trên ảnh lửa và ảnh nhang | Ảnh minh họa mask màu |
| `03_temporal_analysis.ipynb` | 7 | ⭐ Vẽ 3 đặc trưng theo thời gian, chồng lửa thật vs nhang | **Biểu đồ quan trọng nhất của báo cáo** |
| `04_fuzzy_membership.ipynb` | 8 | Vẽ các hàm thành viên, thử suy diễn với đầu vào khác nhau | Đồ thị hàm thành viên |
| `05_results_analysis.ipynb` | 10 | Vẽ bảng kết quả, biểu đồ FPR theo loại nhiễu, ablation | Biểu đồ cột kết quả cuối |

## Mẹo

- Lưu hình bằng `plt.savefig("../docs/figures/ten_hinh.png", dpi=300, bbox_inches="tight")`.
  `dpi=300` để in ra báo cáo không bị vỡ.
- Ghi tiêu đề và nhãn trục **bằng tiếng Việt** ngay từ đầu, đỡ phải sửa lại lúc viết báo cáo.
- Nếu notebook không `import firesmoke` được, chạy: `pip install -e .` ở thư mục gốc project.
