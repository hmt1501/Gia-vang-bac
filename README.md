# Giá vàng bạc Việt Nam → Google Sheets

Tool cá nhân lấy giá vàng/bạc từ các doanh nghiệp trong nước và giá thế giới, 30 phút/lần trong khung 08:00–18:00 giờ Việt Nam. Script Python chạy trên **GitHub Actions** (miễn phí cho repo public), dữ liệu ghi vào **Google Sheets**.

## Nguồn

| Nguồn | Kim loại | Cách lấy | Trạng thái |
|---|---|---|---|
| PNJ | vàng | JSON | ✅ |
| Phú Quý | vàng + bạc | HTML | ✅ |
| Ancarat | bạc | HTML | ✅ |
| DOJI | vàng + bạc | Playwright đọc trang đã render | ✅ |
| Thế giới XAU/XAG + tỷ giá USD Vietcombank | tham chiếu | JSON + XML | ✅ |
| SJC | vàng | — | ❌ Cloudflare chặn IP của GitHub (403) |
| Bảo Tín Minh Châu | vàng + bạc | — | ❌ chặn IP nước ngoài (timeout) |
| SBJ | bạc | — | ❌ giá đăng dạng ảnh |

Giá vàng miếng SJC vẫn có qua PNJ, DOJI và Phú Quý. Chi tiết URL, đơn vị và mẫu response của từng nguồn: [SOURCES.md](SOURCES.md).

## Các sheet

| Sheet | Nội dung |
|---|---|
| **Dashboard** | 4 biểu đồ: vàng (SJC miếng, nhẫn 9999, thế giới quy đổi), bạc, chênh lệch vàng và bạc so với thế giới |
| **Latest** | Giá mới nhất của từng sản phẩm theo từng nguồn, chênh lệch mua–bán, thay đổi so với giá cuối ngày hôm qua |
| **PriceLog** | Chỉ ghi thêm (append). Một dòng mỗi khi giá mua hoặc bán của một sản phẩm thay đổi |
| **Daily** | Mỗi ngày một dòng, là dữ liệu cho Dashboard |
| **RunLog** | Mỗi lần chạy: thời điểm, số bản ghi theo nguồn, lỗi |
| **Mapping** | `source` + `product_raw` → `product_code`. Sửa trực tiếp, không cần đụng code |
| **State** | Bộ đếm lỗi liên tiếp phục vụ cảnh báo. Không cần sửa |

Mọi giá đều quy về **VND/lượng** (1 lượng = 10 chỉ = 37,5 g; 1 kg = 26,67 lượng; 1 oz = 31,1035 g). Tên gốc của sản phẩm nằm ở cột `product_raw` để bạn đối chiếu. Sản phẩm bán theo thỏi (5 lượng, 1 kg…) được chia theo khối lượng đọc từ tên sản phẩm.

**Cảnh báo email:**
- Một nguồn lỗi hoặc trả về rỗng 3 lần liên tiếp: gửi 1 email. Nguồn chạy lại bình thường thì bộ đếm reset.
- Giá lệch quá 5% so với lần ghi trước (dấu hiệu parse sai): gửi 1 email. Giá mới trở thành mốc so sánh, nên không gửi lặp lại.

Ngoài ra, GitHub tự gửi email cho bạn khi cả workflow thất bại.

## Cài đặt

### 1. Google Sheet và service account
1. Tạo một Google Sheet trống. Copy **Sheet ID** từ URL: `docs.google.com/spreadsheets/d/<SHEET_ID>/edit`.
2. Vào [Google Cloud Console](https://console.cloud.google.com/), tạo project (hoặc dùng project có sẵn). Vào **APIs & Services → Library** và bật **Google Sheets API**.
3. Vào **IAM & Admin → Service Accounts → Create**. Đặt tên tùy ý, không cần gán role. Sau đó vào tab **Keys → Add key → JSON** để tải file JSON về.
4. Mở Google Sheet → **Share**, thêm email của service account (dạng `...@...iam.gserviceaccount.com`) với quyền **Editor**.

### 2. Gmail App Password (cho email cảnh báo, không bắt buộc)
Tài khoản Google phải bật xác minh 2 bước. Vào <https://myaccount.google.com/apppasswords> để tạo App Password. Nếu bỏ qua bước này, cảnh báo chỉ được in ra log của workflow.

### 3. GitHub Secrets
```
gh secret set GOOGLE_SERVICE_ACCOUNT_JSON < path/to/service-account.json
gh secret set SHEET_ID --body "<SHEET_ID>"
gh secret set GMAIL_USER --body "ban@gmail.com"
gh secret set GMAIL_APP_PASSWORD --body "<app password 16 ký tự>"
gh secret set ALERT_TO --body "noi-nhan@example.com"   # không bắt buộc, mặc định = GMAIL_USER
```
**Repo đang public:** tuyệt đối không commit file JSON hay mật khẩu vào repo. Workflow chỉ đọc secrets khi chạy theo lịch hoặc khi bạn bấm chạy tay; PR từ fork không đọc được secrets.

### 4. Chạy setup và lần chạy đầu tiên
```
gh workflow run run -f command=setup     # tạo các sheet, header, định dạng, Mapping ban đầu, biểu đồ
gh workflow run run -f command=run       # cào một lần
gh run watch
```
`setup` chạy lại bao nhiêu lần cũng được: nó chỉ tạo những gì còn thiếu, không xóa dữ liệu, không tạo trùng biểu đồ. Lịch chạy nằm trong [.github/workflows/run.yml](.github/workflows/run.yml) nên không có trigger nào để bị nhân bản.

## Chạy và test trên máy local
```
python -m venv .venv && .venv\Scripts\activate      # Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
python -m playwright install chromium
pytest -q                                          # test parse và quy đổi trên fixtures/, không gọi mạng
python -m giavang dry-run                          # gọi thật tất cả nguồn, in số bản ghi, không ghi sheet
```
Muốn ghi vào sheet từ máy local thì đặt các biến môi trường `GOOGLE_SERVICE_ACCOUNT_JSON` (nội dung file JSON) và `SHEET_ID`, rồi chạy `python -m giavang run`.

Kiểm tra lại việc truy cập các nguồn từ IP của GitHub: `gh workflow run test-sources` (xem [scripts/test_sources.py](scripts/test_sources.py)).

## Cấu trúc code
```
giavang/
  core.py        schema bản ghi, giờ VN, http_get (timeout 20 s, thử lại 1 lần)
  units.py       quy đổi đơn vị, đọc khối lượng từ tên       ← hàm thuần
  html.py        đọc bảng HTML bằng regex                     ← hàm thuần
  pipeline.py    mapping, chống ghi trùng, Latest, cảnh báo, Daily  ← hàm thuần
  adapters/      mỗi nguồn một file: fetch() / parse() / run()
  sheets.py      gspread: setup, đọc/ghi các sheet
  alerts.py      gửi email qua Gmail SMTP
  __main__.py    python -m giavang run | setup | dry-run
tests/           pytest trên fixtures/
```

## Thêm một nguồn mới
1. Chụp response thật vào `fixtures/`, ví dụ: `curl -o fixtures/abc.html https://...`.
2. Tạo `giavang/adapters/abc.py` gồm:
   - `SOURCE = "ABC"`
   - `fetch()`: gọi mạng bằng `http_get(...)`, trả về chuỗi hoặc dict các chuỗi.
   - `parse(raw, fetched_at=None)`: hàm thuần, trả về list `record(SOURCE, tên_gốc, "gold"|"silver", mua_VND_lượng, bán_VND_lượng, thời_điểm_công_bố, fetched_at)`. Dùng các hàm trong `units.py` để quy đổi. Nếu không thấy nhãn đơn vị mong đợi thì `raise ValueError`, vì trang đổi định dạng thì báo lỗi tốt hơn là ghi sai giá.
   - `run()`: `return parse(fetch())`
3. Thêm module vào `ADAPTERS` trong [giavang/adapters/__init__.py](giavang/adapters/__init__.py).
4. Viết test trong `tests/test_adapters.py`, rồi chạy `pytest` và `python -m giavang dry-run`.
5. Thêm các dòng ánh xạ `product_code` vào sheet **Mapping**.

Nếu muốn nguồn mới xuất hiện trên Dashboard, sửa `DAILY_SERIES` trong [giavang/pipeline.py](giavang/pipeline.py).

## Giới hạn
- **Cron của GitHub không đúng giờ:** thường trễ 5–30 phút, đôi khi bỏ qua một lần chạy lúc hệ thống tải cao.
- **Repo public bị tắt workflow theo lịch sau 60 ngày không có commit.** GitHub gửi email báo trước; vào tab Actions bấm bật lại là được.
- **Chạy từ IP nước ngoài:** nguồn nào chặn IP này thì ghi nhận là không hỗ trợ, không dùng proxy để lách.
- **Mỗi lần chạy mất khoảng 1–2 phút,** phần lớn là thời gian cài Chromium cho DOJI.
