# Giá vàng bạc Việt Nam → Supabase

Tool cá nhân lấy giá vàng/bạc từ các doanh nghiệp trong nước và giá thế giới, 30 phút/lần trong khung 08:00–18:00 giờ Việt Nam. Script Python chạy trên **GitHub Actions**, dữ liệu lưu ở **Supabase** (Postgres, gói miễn phí), dashboard là một trang tĩnh trên **GitHub Pages**.

## Nguồn

| Nguồn                                        | Kim loại    | Cách lấy                         | Trạng thái                             |
| --------------------------------------------- | ------------ | ---------------------------------- | ---------------------------------------- |
| PNJ                                           | vàng        | JSON                               | ✅                                       |
| Phú Quý                                     | vàng + bạc | HTML                               | ✅                                       |
| Ancarat                                       | bạc         | HTML                               | ✅                                       |
| DOJI                                          | vàng + bạc | Playwright đọc trang đã render | ✅                                       |
| Thế giới XAU/XAG + tỷ giá USD Vietcombank | tham chiếu  | JSON + XML                         | ✅                                       |
| SJC                                           | vàng        | —                                 | ❌ Cloudflare chặn IP của GitHub (403) |
| Bảo Tín Minh Châu                          | vàng + bạc | —                                 | ❌ chặn IP nước ngoài (timeout)      |
| SBJ                                           | bạc         | —                                 | ❌ giá đăng dạng ảnh                |

Giá vàng miếng SJC vẫn có qua PNJ, DOJI và Phú Quý. Chi tiết URL, đơn vị và mẫu response của từng nguồn: [SOURCES.md](SOURCES.md).

## Dữ liệu (các bảng trong Supabase)

| Bảng         | Nội dung                                                                                                                     |
| ------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| `price_log` | Chỉ thêm dòng. Một dòng mỗi khi giá mua hoặc bán của một sản phẩm thay đổi                                     |
| `latest`    | Giá mới nhất của từng sản phẩm theo từng nguồn, chênh lệch mua–bán, thay đổi so với giá cuối ngày hôm qua |
| `daily`     | Mỗi ngày một dòng, là dữ liệu cho các biểu đồ                                                                      |
| `run_log`   | Mỗi lần chạy: thời điểm, số bản ghi theo nguồn, lỗi                                                                 |
| `mapping`   | `source` + `product_raw` → `product_code`. Sửa trong **Table Editor** của Supabase, không cần đụng code    |
| `state`     | Bộ đếm lỗi liên tiếp phục vụ cảnh báo. Không cần sửa                                                             |

Mọi giá đều quy về **VND/lượng** (1 lượng = 10 chỉ = 37,5 g; 1 kg = 26,67 lượng; 1 oz = 31,1035 g). Tên gốc của sản phẩm nằm ở cột `product_raw` để bạn đối chiếu. Sản phẩm bán theo thỏi (5 lượng, 1 kg…) được chia theo khối lượng đọc từ tên sản phẩm. Thời gian `fetched_at` là giờ Việt Nam.

Vì đây là Postgres, bạn có thể truy vấn thẳng bằng **SQL Editor** của Supabase, ví dụ:

```sql
select fetched_at, source, sell_price from price_log
where product_code = 'SJC_BAR' and fetched_at > now() - interval '7 days' order by fetched_at;
```

**Cảnh báo:** tool tự mở một **GitHub Issue** trong repo, và GitHub sẽ email cho bạn (không cần mật khẩu email).

- Một nguồn lỗi hoặc trả về rỗng 3 lần liên tiếp: mở 1 issue. Nguồn chạy lại bình thường thì bộ đếm reset.
- Giá lệch quá 5% so với lần ghi trước (dấu hiệu parse sai): mở 1 issue. Giá mới trở thành mốc so sánh, nên không mở lặp lại.

Ngoài ra, GitHub tự email khi cả workflow thất bại.

## Cài đặt (khoảng 5 phút)

### 1. Supabase

1. Đăng ký tại [https://supabase.com](https://supabase.com) và tạo **New project**. Chọn region **Southeast Asia (Singapore)**; mật khẩu database đặt tùy ý, tool không dùng đến.
2. Vào **SQL Editor → New query**, dán toàn bộ [schema.sql](schema.sql) rồi bấm **Run**. File này tạo bảng, quyền đọc công khai cho dashboard và bảng mapping ban đầu; chạy lại nhiều lần không mất dữ liệu.
3. Vào **Project Settings → API Keys** và lấy:

   - **Project URL**, dạng `https://xxxx.supabase.co`
   - **Secret key** (`sb_secret_...`): dùng cho GitHub Actions, **không được công khai**
   - **Publishable key** (`sb_publishable_...`): dùng cho dashboard, được phép công khai

   Key kiểu cũ (`service_role` / `anon`, bắt đầu bằng `eyJ`) cũng dùng được.

### 2. GitHub Secrets

```
gh secret set SUPABASE_URL --body "https://xxxx.supabase.co"
gh secret set SUPABASE_SECRET_KEY --body "sb_secret_..."
```

**Repo đang public:** tuyệt đối không commit secret key vào repo. PR từ fork không đọc được secrets.

### 3. Chạy lần đầu

```
gh workflow run run
gh run watch
```

Sau đó mở bảng `latest` trong Table Editor để xem kết quả.

### 4. Dashboard (GitHub Pages)

1. Sửa 2 hằng số đầu thẻ `<script>` trong [docs/index.html](docs/index.html): `SUPABASE_URL` và `SUPABASE_PUBLISHABLE_KEY`. Commit rồi push.
2. Bật Pages: `gh api -X POST repos/{owner}/{repo}/pages -f "source[branch]=master" -f "source[path]=/docs"`, hoặc vào Settings → Pages → Deploy from branch → `master` / `/docs`.
3. Mở `https://<user>.github.io/<repo>/`.

Publishable key chỉ đọc được 3 bảng `price_log`, `latest`, `daily` (do RLS trong `schema.sql`); các bảng `mapping`, `state`, `run_log` không đọc được từ ngoài.

## Chạy và test trên máy local

```
python -m venv .venv && .venv\Scripts\activate      # Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
python -m playwright install chromium
pytest -q                                          # test parse, quy đổi, pipeline, REST client; không gọi mạng
python -m giavang dry-run                          # gọi thật tất cả nguồn, in số bản ghi, không ghi DB
```

Muốn ghi vào Supabase từ máy local thì đặt các biến môi trường `SUPABASE_URL` và `SUPABASE_SECRET_KEY`, rồi chạy `python -m giavang run`.

Kiểm tra lại việc truy cập các nguồn từ IP của GitHub: `gh workflow run test-sources` (xem [scripts/test_sources.py](scripts/test_sources.py)).

## Cấu trúc code

```
giavang/
  core.py        schema bản ghi, giờ VN, http_get (timeout 20 s, thử lại 1 lần)
  units.py       quy đổi đơn vị, đọc khối lượng từ tên       ← hàm thuần
  html.py        đọc bảng HTML bằng regex                     ← hàm thuần
  pipeline.py    mapping, chống ghi trùng, latest, cảnh báo, daily  ← hàm thuần
  adapters/      mỗi nguồn một file: fetch() / parse() / run()
  db.py          Supabase REST (select / insert / upsert)
  alerts.py      mở GitHub Issue
  __main__.py    python -m giavang run | dry-run
schema.sql       bảng + RLS + mapping ban đầu
docs/index.html  dashboard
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
5. Thêm các dòng vào bảng `mapping` trong Supabase.

Nếu muốn nguồn mới xuất hiện trên biểu đồ, sửa `DAILY_SERIES` trong [giavang/pipeline.py](giavang/pipeline.py).

## Giới hạn

- **Cron của GitHub không đúng giờ:** thường trễ 5–30 phút, đôi khi bỏ qua một lần chạy lúc hệ thống tải cao.
- **Repo public bị tắt workflow theo lịch sau 60 ngày không có commit.** GitHub gửi email báo trước; vào tab Actions bấm bật lại là được.
- **Supabase gói miễn phí tạm dừng project sau 7 ngày không có hoạt động.** Tool ghi dữ liệu mỗi ngày nên project vẫn chạy, nhưng nếu workflow bị tắt lâu thì cần vào Supabase bấm Restore. Dung lượng 500 MB, đủ dùng nhiều năm nhờ `price_log` chỉ ghi khi giá đổi.
- **Chạy từ IP nước ngoài:** nguồn nào chặn IP này thì ghi nhận là không hỗ trợ, không dùng proxy để lách.
- **Mỗi lần chạy mất khoảng 1–2 phút,** phần lớn là thời gian cài Chromium cho DOJI.
