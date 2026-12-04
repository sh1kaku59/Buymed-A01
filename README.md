# Bài thực hành kỹ thuật trực tuyến — Mã đề A01 (Python)

Giải pháp hoàn chỉnh cho **Bài thực hành trực tuyến — Mã đề A01**, bao gồm:
- **Bài 1:** Làm sạch, chuẩn hóa tiền tệ và đối chiếu doanh thu từ `data/orders.csv` với báo cáo nháp `data/report.txt`.
- **Bài 2 (v1):** Hệ thống tính thanh toán và kiểm tra đầu vào nghiêm ngặt qua CLI (file hoặc `stdin`).
- **Bài 3 (v2):** Mở rộng nghiệp vụ tách trường `eligible` làm cơ sở tính giảm giá tự động trên cùng lõi `pricing_core.py`, đảm bảo tương thích ngược với v1 khi `eligible == subtotal`.

> **Lưu ý:** Mã nguồn chính chỉ sử dụng **Python Standard Library** (không cần cài thư viện ngoài khi chạy). `pytest` chỉ dùng cho bộ kiểm thử tự động. Toàn bộ dữ liệu trong dự án là dữ liệu giả lập; không chứa thông tin cá nhân, bí mật hay thông tin đăng nhập.

---

## 1. Cấu trúc thư mục

```text
.
├── data/
│   ├── DE_BAI.md             # Đề bài gốc
│   ├── orders.csv            # Dữ liệu đơn hàng đầu vào Bài 1 (50 dòng dữ liệu)
│   ├── report.txt            # Báo cáo nháp cần kiểm tra & đối chiếu
│   ├── sample_v1.json        # Dữ liệu mẫu đầu vào Bài 2 (v1)
│   ├── sample_v2.json        # Dữ liệu mẫu đầu vào Bài 3 (v2)
│   └── starter.py            # Bản gốc đề bài giữ lại để đối chiếu
├── src/
│   ├── __init__.py
│   ├── task1_reconcile.py    # Bài 1: làm sạch, phân loại lỗi, xuất kết quả & báo cáo đối chiếu
│   ├── pricing_core.py       # Lõi dùng chung Bài 2 & Bài 3 (validation + số học nguyên)
│   ├── pricing_v1.py         # CLI Bài 2 (v1): đọc mảng JSON từ file hoặc stdin
│   └── pricing_v2.py         # CLI Bài 3 (v2): thêm trường eligible, dùng chung pricing_core
├── tests/
│   ├── test_task1.py         # Kiểm thử Bài 1 (dữ liệu thật + unit test giả lập)
│   ├── test_v1.py            # Kiểm thử Bài 2 (mốc biên, validation, batch, CLI)
│   └── test_v2.py            # Kiểm thử Bài 3 (eligible vs subtotal, hồi quy v1==v2, CLI)
├── clean.csv                 # Output bắt buộc Bài 1 (20 đơn hợp lệ)
├── excluded.csv              # Output bắt buộc Bài 1 (30 dòng bị loại)
├── summary.json              # Output bắt buộc Bài 1 (tổng hợp doanh thu chuẩn)
├── requirements-dev.txt      # Chỉ chứa pytest cho kiểm thử
├── .gitignore
└── README.md
```

---

## 2. Hướng dẫn cài đặt & cách chạy

### Yêu cầu môi trường
- **Python 3.10+** (đã kiểm thử thực tế trên Python 3.12.4).
- Không cần cài thư viện ngoài để chạy các script trong `src/`.
- Để chạy bộ kiểm thử tự động, cài `pytest`:
  ```bash
  pip install -r requirements-dev.txt
  ```

### Chạy Bài 1 — Làm sạch & đối chiếu `orders.csv`
Lệnh sau đọc mặc định `data/orders.csv`, sinh ra `clean.csv`, `excluded.csv`, `summary.json` ngay tại thư mục gốc và in bảng đối chiếu ra terminal:
```bash
python src/task1_reconcile.py
```

### Chạy Bài 2 (v1) — Tính thanh toán
- **Truyền đường dẫn tệp JSON (Windows PowerShell / CMD / Linux / macOS):**
  ```bash
  python src/pricing_v1.py data/sample_v1.json
  ```
- **Truyền qua `stdin` trên Windows PowerShell:**
  ```powershell
  Get-Content -Raw -Encoding UTF8 data/sample_v1.json | python src/pricing_v1.py
  ```
- **Truyền qua `stdin` trên Linux / macOS (bash/zsh):**
  ```bash
  python src/pricing_v1.py < data/sample_v1.json
  ```

### Chạy Bài 3 (v2) — Tính thanh toán với `eligible`
- **Truyền đường dẫn tệp JSON (Windows PowerShell / CMD / Linux / macOS):**
  ```bash
  python src/pricing_v2.py data/sample_v2.json
  ```
- **Truyền qua `stdin` trên Windows PowerShell:**
  ```powershell
  Get-Content -Raw -Encoding UTF8 data/sample_v2.json | python src/pricing_v2.py
  ```
- **Truyền qua `stdin` trên Linux / macOS (bash/zsh):**
  ```bash
  python src/pricing_v2.py < data/sample_v2.json
  ```

### Chạy bộ kiểm thử tự động
```bash
pytest -v
```

---

## 3. Phân tích & Đối chiếu Bài 1

### 3.1. Các sai sót trong báo cáo nháp (`data/report.txt`)
Báo cáo nháp cộng trực tiếp toàn bộ cột `amount` của cả 50 dòng dữ liệu ra **20,600,142 VND** (thổi phồng doanh thu thực lên gấp **2.34 lần**) do 5 lỗi nghiêm trọng:
1. **Tính cả 22 đơn chưa hoàn tất (`STATUS`):** Bao gồm 8 đơn `PENDING`, 7 đơn `CANCELLED` và 7 đơn `REFUNDED`, cộng khống **11,640,000 VND**.
2. **Không khử 5 dòng trùng lặp `order_id` (`DUPLICATE`):** Các dòng bị lặp là dòng 14 (`O001`, 340,000), dòng 28 (`O002`, 330,000), dòng 31 (`O006`, 21 USD), dòng 42 (`O012`, thiếu amount) và dòng 47 (`O030`, 0 VND), cộng khống giá trị thô **670,021**.
3. **Cộng thô đơn vị tiền tệ khác nhau như VND:**
   - Đơn `O006` (dòng 29, `COMPLETED`, `21 USD`) bị cộng thô là `21` thay vì quy đổi theo tỷ giá `1 USD = 24,100 VND` thành `506,100 VND` (làm thiếu **506,079 VND**).
   - Đơn `O024` (dòng 38, `COMPLETED`, `200 EUR`) thuộc tiền tệ không hỗ trợ (`CURRENCY`) nhưng vẫn bị cộng thô **200**.
4. **Cộng luôn đơn có số tiền âm (`NEGATIVE_AMOUNT`):** Đơn `O018` (dòng 4, `COMPLETED`, `-100 VND`) làm lệch **-100**.
5. **Bỏ qua việc kiểm soát dòng thiếu số tiền (`MISSING_AMOUNT`):** Đơn `O012` xuất hiện lần đầu ở dòng 35 bị trống `amount` phải bị loại với lý do `MISSING_AMOUNT`; lần xuất hiện thứ hai ở dòng 42 (vẫn trống `amount`) phải bị loại với lý do `DUPLICATE` do ưu tiên loại trừ kiểm tra trùng lặp trước.

> **Lưu ý về giá trị 0:** Đơn `O030` (dòng 30, `C03`, `COMPLETED`, `0 VND`) là đơn hợp lệ (không âm) nên được giữ trong `clean.csv` và tính vào `valid_orders`; bản sao ở dòng 47 bị loại với lý do `DUPLICATE`.

### 3.2. Bảng cầu nối đối chiếu từng đồng (`report.txt` → `summary.json`)

| Hạng mục đối chiếu | Số dòng | Tác động giá trị (VND / thô) | Giải thích |
| --- | ---: | ---: | --- |
| Tổng thô cột `amount` (`report.txt`) | 50 | `20,600,142` | Cộng trực tiếp không lọc, không quy đổi |
| Trừ đơn chưa hoàn tất (`STATUS`) | -22 | `-11,640,000` | 8 `PENDING`, 7 `CANCELLED`, 7 `REFUNDED` |
| Trừ bản sao trùng lặp (`DUPLICATE`) | -5 | `-670,021` | Các dòng CSV: 14, 28, 31, 42, 47 |
| Trừ đơn số tiền âm (`NEGATIVE_AMOUNT`) | -1 | `+100` | Loại `O018` (dòng 4, `-100 VND`) → trừ `-100` là `+100` |
| Trừ đơn thiếu số tiền (`MISSING_AMOUNT`) | -1 | `0` | Loại `O012` (dòng 35, `amount` rỗng) |
| Trừ tiền tệ không hỗ trợ (`CURRENCY`) | -1 | `-200` | Loại `O024` (dòng 38, `200 EUR`) |
| Cộng chênh lệch quy đổi tỷ giá (`USD → VND`) | — | `+506,079` | Quy đổi `O006` (dòng 29): `21 × 24,100 - 21 = +506,079` |
| **Doanh thu chuẩn (`summary.json`)** | **20** | **`8,796,100`** | **Khớp tuyệt đối từng đồng** |

Công thức kiểm chứng:
`20,600,142 - 11,640,000 - 670,021 - (-100) - 200 + 506,079 = 8,796,100`

### 3.3. Doanh thu theo khách hàng hợp lệ

| Khách hàng | Số đơn hợp lệ | Doanh thu chuẩn (VND) | Tỷ trọng doanh thu | Ghi chú |
| --- | ---: | ---: | ---: | --- |
| `C01` | 3 | `1,240,000` | 14.10% | |
| **`C02`** | **4** | **`1,890,000`** | **21.49%** | **Doanh thu cao nhất** |
| `C03` | 4 | `1,440,000` | 16.37% | Gồm 1 đơn hợp lệ `0 VND` (`O030`) |
| `C04` | 2 | `1,210,000` | 13.76% | |
| `C05` | 2 | `1,210,000` | 13.76% | |
| `C06` | 2 | `440,000` | 5.00% | |
| `C07` | 3 | `1,366,100` | 15.53% | Gồm 1 đơn `21 USD = 506,100 VND` (`O006`) |
| **Tổng cộng** | **20** | **`8,796,100`** | **100.00%** | |

Khách hàng có doanh thu cao nhất là **`C02`** với **`1,890,000 VND`** (chiếm khoảng **21.5%** tổng doanh thu).

### 3.4. Phân tích nghiệp vụ: Lợi nhuận & phân bổ ngân sách ưu đãi

1. **Không thể xác định khách hàng có lợi nhuận cao nhất chỉ từ doanh thu:**
   - Doanh thu mới chỉ là dòng tiền thu vào trước chi phí; dữ liệu hiện tại hoàn toàn thiếu **giá vốn hàng bán (COGS)** và **biên lợi nhuận gộp theo từng sản phẩm/nhóm hàng** (một khách mua nhóm hàng biên mỏng có thể tạo lợi nhuận thấp hơn khách có doanh thu nhỏ hơn nhưng mua hàng biên cao).
   - Thiếu **chi phí vận chuyển, đóng gói, phí thanh toán và chi phí xử lý hoàn/hủy đơn**. Đáng chú ý, ngay trong `orders.csv`, **`C02` có tới 2 đơn bị hoàn/hủy giá trị rất cao** là `O029` (`REFUNDED`, `840,000 VND`) và `O022` (`CANCELLED`, `590,000 VND`) — tổng giá trị hoàn/hủy lên đến `1,430,000 VND` (tương đương ~75.7% doanh thu hoàn tất của chính `C02`), chưa kể 1 đơn `PENDING` (`O015`, `420,000 VND`). Tỷ lệ hoàn/hủy cao tạo chi phí logistics ngược và bào mòn biên lợi nhuận ròng.
   - Thiếu thông tin **chi phí khuyến mãi/chiết khấu đã trợ giá trước đó** trên từng đơn.

2. **Không nên dồn 100% ngân sách ưu đãi cho duy nhất một khách hàng:**
   - **Rủi ro tập trung (Concentration risk):** Phụ thuộc doanh thu và ngân sách vào một tài khoản duy nhất làm tăng rủi ro nếu khách hàng ngừng mua hoặc phát sinh hoàn trả lớn.
   - **Mức chênh lệch không áp đảo:** `C02` (21.49%) chỉ dẫn trước nhóm kế cận `C03` (16.37%), `C07` (15.53%), `C01` (14.10%), `C04` và `C05` (13.76%) một khoảng cách vừa phải; còn tới ~78.5% doanh thu đến từ 6 khách hàng còn lại.
   - **Hiệu suất tăng trưởng biên (Incremental uplift):** Dồn toàn bộ ngân sách cho 1 khách dễ dẫn tới hiệu suất biên giảm dần (trợ giá cho đơn hàng vốn dĩ khách vẫn sẽ mua), trong khi bỏ lỡ cơ hội kích cầu hoặc giữ chân ở các phân khúc khách hàng khác có ROI khuyến mãi cao hơn.

3. **Các dữ liệu cần bổ sung để đánh giá lợi nhuận và phân bổ ngân sách hiệu quả:**
   - **COGS & biên lợi nhuận gộp** theo từng SKU / danh mục sản phẩm.
   - **Chi phí vận hành đơn hàng:** phí vận chuyển, chi phí xử lý hoàn/hủy (reverse logistics), phí cổng thanh toán và lý do hoàn/hủy.
   - **Lịch sử chi phí khuyến mãi/voucher** đã cấp cho từng đơn và từng khách hàng.
   - **Mốc thời gian (`order_date`, `completed_at`)** để phân tích RFM (Recency – Frequency – Monetary), tỷ lệ giữ chân (Retention/Churn) và tính mùa vụ.
   - **Giá trị vòng đời khách hàng (CLV)** và dữ liệu **độ nhạy cảm với khuyến mãi / uplift (A/B testing)** để phân bổ ngân sách theo lợi nhuận tăng thêm kỳ vọng.

### 3.5. Cách đối chiếu & kiểm tra kết quả Bài 1
- **Kiểm tra bảo toàn số dòng:** `len(clean.csv) + len(excluded.csv) == 20 + 30 == 50` dòng dữ liệu gốc.
- **Đối chiếu cầu nối tài chính:** Tính tổng thô cột `amount` trực tiếp từ CSV, trừ tổng thô từng nhóm bị loại và cộng chênh lệch quy đổi tỷ giá USD → xác nhận `bridge_revenue_vnd == summary["revenue_vnd"] == 8,796,100`.
- **Soi thủ công các dòng bẫy:** Kiểm tra trực tiếp dòng 4 (`O018`, `NEGATIVE_AMOUNT`), dòng 29 & 31 (`O006`, quy đổi `506,100 VND` & `DUPLICATE`), dòng 30 & 47 (`O030`, giữ lại `0 VND` & `DUPLICATE`), dòng 35 & 42 (`O012`, `MISSING_AMOUNT` & `DUPLICATE`), dòng 38 (`O024`, `CURRENCY`).
- **Tự động hóa kiểm chứng:** Khóa toàn bộ mốc đối chiếu và thứ tự ưu tiên lỗi trong `tests/test_task1.py`.

---

## 4. Thiết kế Bài 2 (v1) & Thay đổi sang Bài 3 (v2)

### 4.1. Kiến trúc dùng chung (`src/pricing_core.py`)
- Tách toàn bộ logic kiểm tra hợp lệ (`is_strict_int`, `process_order`, `process_batch`), công thức tính toán (`calculate_pricing`) và luồng đọc/ghi CLI (`read_json_input`, `run_cli`) vào một module lõi duy nhất `src/pricing_core.py`.
- Hai điểm vào `src/pricing_v1.py` (`require_eligible=False`) và `src/pricing_v2.py` (`require_eligible=True`) chỉ làm lớp vỏ mỏng gọi xuống lõi, tránh sao chép mã và loại bỏ nguy cơ lệch công thức giữa v1 và v2.

### 4.2. Quyết định kỹ thuật quan trọng
1. **Số học nguyên chính xác (`(discount_base * 9) // 100`):**
   - Không dùng phép nhân số thực như `int(base * 0.09)` để tránh rủi ro sai số biểu diễn nhị phân IEEE-754 (trong Python, `Decimal(0.09)` thực tế là `0.089999999999999996669...`, nhỏ hơn `9/100`; và với các tỷ lệ khác hoặc phép nhân `(1 - 0.09)` rất dễ lệch 1 VND khi cắt phần nguyên).
   - Phép chia lấy nguyên `(base * 9) // 100` tương đương chính xác `floor(base * 9 / 100)` cho mọi số nguyên không âm, đồng thời Python `int` có độ chính xác tùy ý nên không bao giờ tràn số ở biên tối đa `1,000,000,000`.
2. **Chặn bẫy `bool` là subclass của `int` trong Python:**
   - Trong Python, `isinstance(True, int)` và `isinstance(False, int)` đều trả về `True`.
   - Hàm `is_strict_int(value, min_val, max_val)` kiểm tra rõ `isinstance(value, int) and not isinstance(value, bool) and min_val <= value <= max_val`, chặn triệt để `True`/`False`, `float` (kể cả `0.0`, `100.0`), `str`, `None`, `list`/`dict` và các giá trị vượt biên.
3. **Cách ly lỗi theo từng phần tử (Batch resilience):**
   - Khi một phần tử không hợp lệ (sai kiểu, vượt miền giá trị, thiếu trường bắt buộc, không phải object hoặc thiếu `id`), hệ thống trả đúng 2 khóa `{"id": ..., "error": "INVALID_INPUT"}` và tiếp tục xử lý toàn bộ các phần tử còn lại theo đúng thứ tự.
   - Các trường dư trong JSON đầu vào được bỏ qua không báo lỗi.

### 4.3. Thay đổi từ v1 sang v2 (Bài 3)
- **Đầu vào:** Bổ sung trường bắt buộc `eligible` (số nguyên nghiêm ngặt trong `[0, subtotal]`). Nếu thiếu `eligible`, sai kiểu, `< 0` hoặc `eligible > subtotal` → trả `{"id": ..., "error": "INVALID_INPUT"}`.
- **Tách biệt cơ sở tính toán trong lõi:**
  - `automatic_discount`: chuyển từ xét theo `subtotal` (v1) sang xét theo `discount_base = eligible` (v2): nếu `eligible > 420,000` thì giảm `min((eligible * 9) // 100, 70,000)`, ngược lại `0`.
  - **Miễn phí giao hàng (`shipping`):** giữ nguyên xét theo **`subtotal` đầy đủ trước giảm** (`subtotal >= 930,000` → `shipping = 0`).
  - **Tổng thanh toán (`total`):** giữ nguyên công thức `subtotal - automatic_discount - voucher_discount + output_shipping` trên `subtotal` đầy đủ.
- **Đảm bảo không làm hỏng hành vi cũ (Regression Equivalence):** Trong `tests/test_v2.py`, test `test_v2_matches_v1_exactly_when_eligible_equals_subtotal` chạy đồng thời 26 ca (gồm đầy đủ mốc biên `0`, `1`, `419,999`, `420,000`, `420,001`, `777,777`, `777,778`, `929,999`, `930,000`, `1,000,000,000`, trường dư và các ca dữ liệu bẩn) cho cả v1 và v2 với `eligible = subtotal`, xác nhận kết quả v2 khớp 100% với v1.

---

## 5. Kết quả chạy thực tế

### 5.1. Output chạy Bài 1 (`python src/task1_reconcile.py`)

```text
=== TASK 1: ORDERS RECONCILIATION REPORT ===
Total CSV data rows : 50 (valid=20, excluded=30)
Clean revenue (VND) : 8,796,100

Excluded breakdown:
  - STATUS          : 22 row(s), raw amount sum = 11,640,000
  - DUPLICATE       :  5 row(s), raw amount sum = 670,021
  - NEGATIVE_AMOUNT :  1 row(s), raw amount sum = -100
  - MISSING_AMOUNT  :  1 row(s), raw amount sum = 0
  - CURRENCY        :  1 row(s), raw amount sum = 200

Reconciliation bridge (raw report.txt -> clean summary.json):
  Raw sum of amount column     :   20,600,142
  - Less STATUS                :  -11,640,000
  - Less DUPLICATE             :     -670,021
  - Less NEGATIVE_AMOUNT       :         +100
  - Less MISSING_AMOUNT        :           +0
  - Less CURRENCY              :         -200
  + FX conversion adjustment   :     +506,079
  = Reconciled revenue (VND)   :    8,796,100
  Bridge matches summary.json  : True

Revenue by customer (VND):
  - C01:  1,240,000
  - C02:  1,890,000
  - C03:  1,440,000
  - C04:  1,210,000
  - C05:  1,210,000
  - C06:    440,000
  - C07:  1,366,100
Top customer by revenue: C02 (1,890,000 VND)
```

### 5.2. Output chạy Bài 2 (v1) — đối số file & `stdin` (`data/sample_v1.json`)

Cả 2 lệnh `python src/pricing_v1.py data/sample_v1.json` và `Get-Content -Raw -Encoding UTF8 data/sample_v1.json | python src/pricing_v1.py` đều trả về kết quả giống hệt nhau:

```json
[
  {
    "id": "S1",
    "automatic_discount": 0,
    "voucher_discount": 0,
    "shipping": 30000,
    "total": 30000
  },
  {
    "id": "S2",
    "automatic_discount": 0,
    "voucher_discount": 0,
    "shipping": 30000,
    "total": 30001
  },
  {
    "id": "S3",
    "automatic_discount": 0,
    "voucher_discount": 0,
    "shipping": 30000,
    "total": 449999
  }
]
```

### 5.3. Output chạy Bài 3 (v2) — đối số file & `stdin` (`data/sample_v2.json`)

Cả 2 lệnh `python src/pricing_v2.py data/sample_v2.json` và `Get-Content -Raw -Encoding UTF8 data/sample_v2.json | python src/pricing_v2.py` đều trả về kết quả giống hệt nhau:

```json
[
  {
    "id": "S1",
    "automatic_discount": 0,
    "voucher_discount": 0,
    "shipping": 30000,
    "total": 30000
  },
  {
    "id": "S2",
    "automatic_discount": 0,
    "voucher_discount": 0,
    "shipping": 30000,
    "total": 30001
  },
  {
    "id": "S3",
    "automatic_discount": 0,
    "voucher_discount": 0,
    "shipping": 30000,
    "total": 449999
  }
]
```

### 5.4. Output chạy kiểm thử tự động (`pytest -v`)

```text
============================= test session starts =============================
platform win32 -- Python 3.12.4, pytest-9.1.1, pluggy-1.6.0
rootdir: <project-root>
collecting ... collected 70 items

tests/test_task1.py::TestTask1RealDataset::test_reconcile_real_orders_exact_benchmarks PASSED [  1%]
tests/test_task1.py::TestTask1RealDataset::test_excluded_breakdown_and_tricky_rows PASSED [  2%]
tests/test_task1.py::TestTask1RealDataset::test_reconciliation_bridge_matches_report_txt PASSED [  4%]
tests/test_task1.py::TestTask1RealDataset::test_write_outputs_and_cli_execution PASSED [  5%]
tests/test_task1.py::TestTask1UnitRules::test_exclusion_priority_order PASSED [  7%]
tests/test_task1.py::TestTask1UnitRules::test_zero_amount_usd_conversion_and_malformed_numbers PASSED [  8%]
tests/test_v1.py::TestV1BoundariesAndRules::test_boundary_values[0-30000-0-30000-30000] PASSED [ 10%]
tests/test_v1.py::TestV1BoundariesAndRules::test_boundary_values[1-30000-0-30000-30001] PASSED [ 11%]
tests/test_v1.py::TestV1BoundariesAndRules::test_boundary_values[419999-30000-0-30000-449999] PASSED [ 12%]
tests/test_v1.py::TestV1BoundariesAndRules::test_boundary_values[420000-30000-0-30000-450000] PASSED [ 14%]
tests/test_v1.py::TestV1BoundariesAndRules::test_boundary_values[420001-30000-37800-30000-412201] PASSED [ 15%]
tests/test_v1.py::TestV1BoundariesAndRules::test_boundary_values[777777-30000-69999-30000-737778] PASSED [ 17%]
tests/test_v1.py::TestV1BoundariesAndRules::test_boundary_values[777778-30000-70000-30000-737778] PASSED [ 18%]
tests/test_v1.py::TestV1BoundariesAndRules::test_boundary_values[929999-30000-70000-30000-889999] PASSED [ 20%]
tests/test_v1.py::TestV1BoundariesAndRules::test_boundary_values[930000-30000-70000-0-860000] PASSED [ 21%]
tests/test_v1.py::TestV1BoundariesAndRules::test_boundary_values[1000000000-1000000000-70000-0-999930000] PASSED [ 22%]
tests/test_v1.py::TestV1BoundariesAndRules::test_boundary_values[0-0-0-0-0] PASSED [ 24%]
tests/test_v1.py::TestV1BoundariesAndRules::test_never_discounts_shipping PASSED [ 25%]
tests/test_v1.py::TestV1BoundariesAndRules::test_exact_integer_arithmetic_matches_rational_floor PASSED [ 27%]
tests/test_v1.py::TestV1BoundariesAndRules::test_extra_fields_are_ignored PASSED [ 28%]
tests/test_v1.py::TestV1ValidationAndBatchResilience::test_invalid_subtotal_and_shipping_values[True] PASSED [ 30%]
tests/test_v1.py::TestV1ValidationAndBatchResilience::test_invalid_subtotal_and_shipping_values[False] PASSED [ 31%]
tests/test_v1.py::TestV1ValidationAndBatchResilience::test_invalid_subtotal_and_shipping_values[0.0] PASSED [ 32%]
tests/test_v1.py::TestV1ValidationAndBatchResilience::test_invalid_subtotal_and_shipping_values[100.0] PASSED [ 34%]
tests/test_v1.py::TestV1ValidationAndBatchResilience::test_invalid_subtotal_and_shipping_values[420001.5] PASSED [ 35%]
tests/test_v1.py::TestV1ValidationAndBatchResilience::test_invalid_subtotal_and_shipping_values[500000] PASSED [ 37%]
tests/test_v1.py::TestV1ValidationAndBatchResilience::test_invalid_subtotal_and_shipping_values[0] PASSED [ 38%]
tests/test_v1.py::TestV1ValidationAndBatchResilience::test_invalid_subtotal_and_shipping_values[None] PASSED [ 40%]
tests/test_v1.py::TestV1ValidationAndBatchResilience::test_invalid_subtotal_and_shipping_values[-1] PASSED [ 41%]
tests/test_v1.py::TestV1ValidationAndBatchResilience::test_invalid_subtotal_and_shipping_values[-100000] PASSED [ 42%]
tests/test_v1.py::TestV1ValidationAndBatchResilience::test_invalid_subtotal_and_shipping_values[1000000001] PASSED [ 44%]
tests/test_v1.py::TestV1ValidationAndBatchResilience::test_invalid_subtotal_and_shipping_values[bad_value11] PASSED [ 45%]
tests/test_v1.py::TestV1ValidationAndBatchResilience::test_invalid_subtotal_and_shipping_values[bad_value12] PASSED [ 47%]
tests/test_v1.py::TestV1ValidationAndBatchResilience::test_missing_keys_and_non_dict_items[bad_item0-NO_SUB] PASSED [ 48%]
tests/test_v1.py::TestV1ValidationAndBatchResilience::test_missing_keys_and_non_dict_items[bad_item1-NO_SHIP] PASSED [ 50%]
tests/test_v1.py::TestV1ValidationAndBatchResilience::test_missing_keys_and_non_dict_items[bad_item2-None] PASSED [ 51%]
tests/test_v1.py::TestV1ValidationAndBatchResilience::test_missing_keys_and_non_dict_items[bad_item3-None] PASSED [ 52%]
tests/test_v1.py::TestV1ValidationAndBatchResilience::test_missing_keys_and_non_dict_items[not-a-dict-None] PASSED [ 54%]
tests/test_v1.py::TestV1ValidationAndBatchResilience::test_missing_keys_and_non_dict_items[123-None] PASSED [ 55%]
tests/test_v1.py::TestV1ValidationAndBatchResilience::test_missing_keys_and_non_dict_items[None-None] PASSED [ 57%]
tests/test_v1.py::TestV1ValidationAndBatchResilience::test_missing_keys_and_non_dict_items[bad_item7-None] PASSED [ 58%]
tests/test_v1.py::TestV1ValidationAndBatchResilience::test_mixed_batch_preserves_order_and_isolates_errors PASSED [ 60%]
tests/test_v1.py::TestV1CLI::test_cli_with_file_argument_and_stdin PASSED [ 61%]
tests/test_v2.py::TestV2EligibleSeparation::test_eligible_vs_subtotal_rules[950000-420000-30000-0-0-950000] PASSED [ 62%]
tests/test_v2.py::TestV2EligibleSeparation::test_eligible_vs_subtotal_rules[1000000-500000-40000-45000-0-955000] PASSED [ 64%]
tests/test_v2.py::TestV2EligibleSeparation::test_eligible_vs_subtotal_rules[929999-800000-30000-70000-30000-889999] PASSED [ 65%]
tests/test_v2.py::TestV2EligibleSeparation::test_eligible_vs_subtotal_rules[930000-0-50000-0-0-930000] PASSED [ 67%]
tests/test_v2.py::TestV2EligibleSeparation::test_eligible_vs_subtotal_rules[930000-420001-20000-37800-0-892200] PASSED [ 68%]
tests/test_v2.py::TestV2EligibleSeparation::test_eligible_vs_subtotal_rules[900000-777777-25000-69999-25000-855001] PASSED [ 70%]
tests/test_v2.py::TestV2EligibleSeparation::test_eligible_vs_subtotal_rules[900000-777778-25000-70000-25000-855000] PASSED [ 71%]
tests/test_v2.py::TestV2EligibleSeparation::test_eligible_vs_subtotal_rules[1000000000-511100-100000-45999-0-999954001] PASSED [ 72%]
tests/test_v2.py::TestV2EligibleSeparation::test_extra_fields_ignored_in_v2 PASSED [ 74%]
tests/test_v2.py::TestV2Validation::test_invalid_eligible_values[-1] PASSED [ 75%]
tests/test_v2.py::TestV2Validation::test_invalid_eligible_values[-500] PASSED [ 77%]
tests/test_v2.py::TestV2Validation::test_invalid_eligible_values[500001] PASSED [ 78%]
tests/test_v2.py::TestV2Validation::test_invalid_eligible_values[1000000001] PASSED [ 80%]
tests/test_v2.py::TestV2Validation::test_invalid_eligible_values[True] PASSED [ 81%]
tests/test_v2.py::TestV2Validation::test_invalid_eligible_values[False] PASSED [ 82%]
tests/test_v2.py::TestV2Validation::test_invalid_eligible_values[0.0] PASSED [ 84%]
tests/test_v2.py::TestV2Validation::test_invalid_eligible_values[100.0] PASSED [ 85%]
tests/test_v2.py::TestV2Validation::test_invalid_eligible_values[0] PASSED [ 87%]
tests/test_v2.py::TestV2Validation::test_invalid_eligible_values[500000] PASSED [ 88%]
tests/test_v2.py::TestV2Validation::test_invalid_eligible_values[None] PASSED [ 90%]
tests/test_v2.py::TestV2Validation::test_invalid_eligible_values[bad_eligible11] PASSED [ 91%]
tests/test_v2.py::TestV2Validation::test_invalid_eligible_values[bad_eligible12] PASSED [ 92%]
tests/test_v2.py::TestV2Validation::test_missing_eligible_is_invalid PASSED [ 94%]
tests/test_v2.py::TestV2Validation::test_eligible_greater_than_zero_subtotal_is_invalid PASSED [ 95%]
tests/test_v2.py::TestV2Validation::test_mixed_batch_resilience_v2 PASSED [ 97%]
tests/test_v2.py::TestV2RegressionEquivalenceWithV1::test_v2_matches_v1_exactly_when_eligible_equals_subtotal PASSED [ 98%]
tests/test_v2.py::TestV2CLI::test_cli_with_file_argument_and_stdin PASSED [100%]

============================= 70 passed in 0.67s ==============================
```

---

## 6. Giả định, giới hạn & cách kiểm tra kết quả

- **Tỷ giá cố định (Bài 1):** Áp dụng cố định `1 USD = 24,100 VND` đúng theo đề; các ngoại tệ khác (`EUR`...) bị loại với mã `CURRENCY`.
- **Trùng lặp `order_id` (Bài 1):** Dữ liệu `orders.csv` có các bản sao giống hệt nhau nên giữ dòng xuất hiện đầu tiên; `order_id` được ghi nhận vào tập `seen_order_ids` ngay lần gặp đầu tiên để bảo đảm ưu tiên `DUPLICATE` cho các lần xuất hiện sau (ví dụ dòng 42 của `O012`).
- **Phòng thủ định dạng số (Bài 1):** Ngoài 5 mã lỗi chính thức trong `DE_BAI.md`, hàm phân tích số nguyên nghiêm ngặt có nhánh phòng thủ `INVALID_AMOUNT` cho chuỗi thập phân/chữ nếu xuất hiện trong dữ liệu mở rộng; trên `data/orders.csv`, `excluded.csv` chỉ chứa đúng 5 mã chuẩn (`DUPLICATE`, `STATUS`, `MISSING_AMOUNT`, `NEGATIVE_AMOUNT`, `CURRENCY`).
- **Định dạng đầu vào JSON (Bài 2 & 3):** Giả định đầu vào gốc là một mảng JSON hợp lệ; từng phần tử trong mảng nếu không phải JSON object hoặc thiếu/`null` khóa `id` sẽ trả về `{"id": null, "error": "INVALID_INPUT"}` thay vì làm dừng cả lô. `voucher_discount` luôn cố định bằng `0` theo đúng yêu cầu hiện tại.
- **Cách kiểm tra tổng thể:** Kết hợp đối chiếu số học độc lập (bảo toàn 50 dòng, cầu nối từng đồng từ `20,600,142` về `8,796,100`), kiểm tra thủ công các tệp đầu ra (`clean.csv`, `excluded.csv`, `summary.json`), chạy trực tiếp CLI ở cả 2 chế độ (file & `stdin`) và kiểm thử tự động toàn diện bằng `pytest -v`.

---

## 7. Ghi chú sử dụng AI

Trong quá trình thực hiện, có sử dụng công cụ AI để hỗ trợ phân tích đặc tả, rà soát các edge case dễ sót (như `bool` là subclass của `int` trong Python, rủi ro sai số dấu phẩy động IEEE-754, thứ tự ưu tiên loại trừ `DUPLICATE` trước `MISSING_AMOUNT` ở dòng 35/42 của `O012`, và sự tách biệt cơ sở tính giữa `eligible` với `subtotal`), cũng như hỗ trợ dựng khung mã nguồn và bộ kiểm thử. Toàn bộ logic xử lý, phép tính cầu nối đối chiếu từng đồng và kết quả chạy thực tế trên terminal đều được kiểm chứng lại độc lập qua chạy thực thi và bộ 70 kiểm thử tự động.
