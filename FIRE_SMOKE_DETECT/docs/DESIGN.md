# FireWatch Design System (DESIGN.md)

Tài liệu đặc tả hệ thống thiết kế giao diện FireWatch, xây dựng theo tiêu chuẩn **Impeccable** (Paul Bakaus), **Taste-Skill** (Leonxlnx), và **Hallmark** (Hassan El Mghari / Together AI).

---

## 1. Định hướng Nghệ thuật (Art Direction & Philosophy)

* **Phong cách:** *Tactical Industrial Glass & Steel*.
* **Bối cảnh:** Hệ thống giám sát an toàn cháy nổ và xử lý sự cố khẩn cấp trên camera biên (Edge AI). Giao diện mang tính kiểm soát cao độ, chính xác, không gây phân tâm và phản hồi tức thời.
* **Nguyên tắc "Anti-AI Slop":**
  1. **Không lạm dụng thẻ lồng nhau (Anti Cards-in-Cards):** Phân chia không gian bằng đường kẻ hairline mảnh 1px (`border-line`) và nhịp điệu khoảng trống, không bọc nhiều tầng card xám-trắng.
  2. **Không dùng màu tím SaaS đại trà:** Bảng màu hoàn toàn phục vụ mục đích vận hành kỹ thuật và an toàn.
  3. **Không làm tròn quá đà:** Bo góc chuẩn công nghiệp `rounded-xl` (12px) hoặc `rounded-2xl` (16px) cho vùng chứa lớn; các ô số liệu đo lường giữ góc sắc gọn gàng.
  4. **Tách biệt rõ ràng Telemetry vs UI tĩnh:** Số liệu kỹ thuật số thời gian thực luôn dùng font Monospace (`tabular-nums`) kích thước lớn.

---

## 2. Hệ Thống Màu & Tokens (Color Tokens)

### 2.1 Màu Thương hiệu (Brand Colors)
> [!IMPORTANT]
> Màu thương hiệu `#94C7DC` chỉ sử dụng cho các thành phần điều hướng, trạng thái đang chọn (active), và viền tiêu điểm (focus ring). **Tuyệt đối không sử dụng màu thương hiệu để biểu thị bất kỳ mức cảnh báo nào.**

| Token | Theme Sáng (Light) | Theme Tối (Dark) | Tỷ lệ Tương phản | Mục đích sử dụng |
|---|---|---|---|---|
| `--brand` | `#94C7DC` | `#94C7DC` | — | Nền nút chính, điểm nhấn logo, tab đang chọn |
| `--brand-ink` | `#1A1D21` | `#0F1A24` | 9.2:1 (AAA) | Màu chữ trên nền `--brand` |
| `--brand-strong` | `#2F6F8A` | `#94C7DC` | 5.1:1 / 8.5:1 (AA/AAA) | Chữ nhấn, liên kết, viền focus-visible |
| `--brand-soft` | `#E8F3F8` | `#16262E` | — | Nền badge nhẹ, hover mục điều hướng |

### 2.2 Màu Cảnh báo Ngữ nghĩa (Alert Level Quarantine)
> Toàn bộ logic màu và nhãn mức được quản lý duy nhất tại `src/alert/levels.ts`.

| Mức | Nhãn Tiếng Việt | Token | Màu Sáng | Màu Tối | Icon | Biểu hiện Ngoài Màu |
|---|---|---|---|---|---|---|
| `safe` | **An toàn** | `--safe` | `#0F766E` | `#4CC38A` | `ShieldCheck` | Chữ xanh, nền dịu |
| `suspicious` | **Nghi ngờ** | `--warn` | `#F2A900` (chữ `#8A5A00`) | `#F5B83D` | `TriangleAlert` | Viền 1px đậm |
| `danger` | **Nguy hiểm** | `--danger-solid` | **Khối đặc `#B42318`** | **Khối đặc `#B42318`** | `Flame` | Chữ trắng, âm báo, nháy title |
| `pending` | **Chưa kết luận** | `--neutral` | `#5D6570` | `#9AA3AD` | `Loader` | Trung tính |
| `camera_lost` | **Mất camera** | `--neutral` | `#5D6570` | `#9AA3AD` | `CameraOff` | Viền nét đứt (dashed) |
| `offline` | **Mất kết nối** | `--neutral` | `#5D6570` | `#9AA3AD` | `WifiOff` | Viền nét đứt + Banner |
| `stale` | **Treo xử lý** | `--neutral` | `#5D6570` | `#9AA3AD` | `ClockAlert` | Viền nét đứt |

---

## 3. Kiểu Chữ & Tỷ Lệ (Typography)

* **Font Sans:** `Inter Variable` (tích hợp sẵn gói tiếng Việt offline, không tải CDN).
* **Font Mono:** `Cascadia Mono`, `Consolas`, monospace.
* **Tỷ lệ kích thước:**
  * **Page Heading (H1):** 28px (`text-[28px]`, leading 36px), font-weight 600.
  * **Section Title (H2):** 18px (`text-lg`, leading 28px), font-weight 600.
  * **Body Text:** 15px (`text-sm` tương đương 0.9375rem), leading 22px — tối ưu cho màn hình máy chiếu phòng lab.
  * **Caption / Meta:** 13px (`text-xs`), leading 18px.
  * **Telemetry Numbers (Gauges):** 32px – 40px, font-mono hoặc sans `tabular-nums` (`.tnum`), font-weight 600.

---

## 4. Công Thái Học & Tương Tác (Tactile Ergonomics)

1. **Vùng chạm (Touch Targets):**
   * Desktop (≥ 768px): Chiều cao chuẩn các nút và trường nhập là 40px (`h-10`).
   * Mobile (< 768px): Tối thiểu 44px (`h-11`) để đảm bảo tiêu chuẩn chạm ngón tay.
2. **Tiêu điểm truy cập (Accessibility Focus):**
   * Mọi phần tử tương tác đều có `focus-visible`: `outline: 2px solid var(--focus-ring, var(--brand-strong)); outline-offset: 2px;`.
   * Hỗ trợ liên kết "Bỏ qua tới nội dung" (`#main`) cho người dùng bàn phím / screen reader.
3. **Phản hồi cơ học (Tactile Response):**
   * Nút bấm có hiệu ứng `active:scale-[0.98]` và `active:brightness-90`.
   * Chuyển động 120ms – 200ms bằng `cubic-bezier(0.16, 1, 0.3, 1)`. Tự động triệt tiêu hoàn toàn khi người dùng bật `prefers-reduced-motion: reduce`.

---

## 5. Quy Chuẩn Trạng Thái Dữ Liệu (4 Data States)

Mọi khối chức năng trực quan (Timeline, Gauges, Video Viewer, Grid) đều phải hiển thị đầy đủ 4 trạng thái:

1. **Đang tải (Loading):** Sử dụng `Skeleton` mô phỏng chính xác hình học của dữ liệu thật; có nhãn ẩn `sr-only` "Đang tải…"; không sử dụng animation nhấp nháy gây mỏi mắt.
2. **Có dữ liệu (Populated):** Dữ liệu thật 100% từ API, không bịa số.
3. **Rỗng (Empty):** Sử dụng `EmptyState` với biểu tượng trung tính, thông báo ngắn gọn và nút bấm hành động gợi ý tiếp theo (CTA).
4. **Lỗi (Error):** Sử dụng `ErrorState` với nút "Thử lại" (`onRetry`), màu trung tính/ink, **không** dùng màu đỏ Nguy hiểm của cháy để tránh gây hiểu nhầm báo cháy thật.
