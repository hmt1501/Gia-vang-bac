# Khảo sát nguồn giá

Khảo sát ngày 30/11/2026 từ máy local (IP Việt Nam) bằng `curl` và `scripts/test_sources.py`. Tool chạy bằng **Python trên GitHub Actions** (IP Azure ở Mỹ) — cột "GitHub Actions" là kết quả workflow `test-sources` chạy ngày 30/11/2026 10:14 UTC (run 46397913498).

SJC (sau Cloudflare) và BTMC chặn request từ IP datacenter nước ngoài. Không dùng proxy để lách. Giá vàng miếng SJC vẫn có qua PNJ, DOJI, Phú Quý.

Mẫu response đầy đủ nằm trong [fixtures/](fixtures/). Quy đổi: 1 lượng = 10 chỉ = 37,5 g; 1 kg = 26,6667 lượng; 1 oz troy = 31,1034768 g.

## Tổng quan

| Nguồn | Kim loại | URL | Kiểu | Local | GitHub Actions |
|---|---|---|---|---|---|
| SJC | vàng | `https://sjc.com.vn/GoldPrice/Services/PriceService.ashx` (GET) | JSON | ✅ | ❌ 403 (Cloudflare chặn IP datacenter) |
| PNJ | vàng | `https://edge-api.pnj.io/ecom-frontend/v1/get-gold-price?zone=00` | JSON | ✅ | ✅ |
| Bảo Tín Minh Châu | vàng + bạc | `https://btmc.vn/` | HTML | ✅ | ❌ ConnectTimeout (chặn IP nước ngoài) |
| Phú Quý | vàng | `https://phuquygroup.vn/` | HTML | ✅ | ✅ |
| Phú Quý | bạc | `https://giabac.phuquygroup.vn/PhuQuyPrice/SilverPricePartial` | HTML partial | ✅ | ✅ |
| Ancarat | bạc | `https://giabac.ancarat.com/` | HTML | ✅ | ✅ |
| Thế giới XAU/XAG | — | `https://api.gold-api.com/price/XAU`, `.../XAG` | JSON | ✅ | ✅ |
| USD/VND | — | `https://portal.vietcombank.com.vn/Usercontrols/TVPortal.TyGia/pXML.aspx` | XML | ✅ | ✅ |
| DOJI | vàng + bạc | `https://banggia.doji.vn/gold-price` | SPA → **Playwright** đọc DOM | ✅ | ✅ (13,5 s) |
| SBJ (Sacombank-SBJ) | bạc | `https://sacombank-sbj.com/blogs/bang-gia-bac` | ảnh PNG | ❌ không hỗ trợ | ❌ |

Header: không cần cookie/token. Mọi request HTTP dùng User-Agent tự giới thiệu `gia-vang-bac/0.1 (personal price tracker; low frequency)` — không giả trình duyệt; tất cả nguồn trả 200 với UA này. Vietcombank ghi chú trong XML: "Only one request every 5 minutes" → nhịp 30 phút là phù hợp.

---

## SJC
- **URL:** `GET https://sjc.com.vn/GoldPrice/Services/PriceService.ashx`
- **Kiểu:** JSON (`text/json`). `latestDate` = thời điểm công bố ("13:51 30/11/2026").
- **Đơn vị:** `BuyValue`/`SellValue` = **VND/lượng** cho mọi dòng (kể cả "5 chỉ", "0.5 chỉ" — đã quy về lượng). `Buy`/`Sell` là chuỗi nghìn đồng.
- **Chi nhánh:** 12 chi nhánh (Hồ Chí Minh, Miền Bắc, Hạ Long, …). Adapter giữ `TypeName | BranchName` trong product_raw.
- **Sản phẩm (HCM):** Vàng SJC 1L, 10L, 1KG · Vàng SJC 5 chỉ · Vàng SJC 0.5 chỉ, 1 chỉ, 2 chỉ · Vàng nhẫn SJC 99,99% 1 chỉ, 2 chỉ, 5 chỉ · Vàng nhẫn SJC 99,99% 0.5 chỉ, 0.3 chỉ · Nữ trang 99,99% / 99% / 75% / 68% / 61% / 58,3% / 41,7%
```json
{"success":true,"latestDate":"13:51 30/11/2026","data":[
 {"Id":1,"TypeName":"Vàng SJC 1L, 10L, 1KG","BranchName":"Hồ Chí Minh","Buy":"131,200","BuyValue":131200000.0000,"Sell":"135,700","SellValue":135700000.0000, ...}, ...]}
```

## PNJ
- **URL:** `GET https://edge-api.pnj.io/ecom-frontend/v1/get-gold-price?zone=00` (API mà trang pnj.com.vn/site/gia-vang gọi)
- **Kiểu:** JSON, khóa `data`, `chinhanh`, `updateDate`.
- **Đơn vị:** `giamua`/`giaban` = **nghìn đồng/chỉ** (13570 → 135.700.000 VND/lượng). Một số dòng không có `giaban` (vàng nguyên liệu).
- **Sản phẩm:** SJC (Vàng miếng SJC 999.9), N24K (Nhẫn Trơn PNJ 999.9), KB, TL, PNJ, 24K, 999, 9920, 99, 22K, 75, 68, 65, 61, 58.5, 41, 37.5, 33, RAW_9999, RAW_9900
```json
{"data":[{"masp":"SJC","tensp":"Vàng miếng SJC 999.9","giaban":13570,"giamua":13120},
         {"masp":"N24K","tensp":"Nhẫn Trơn PNJ 999.9","giaban":13370,"giamua":12750}, ...]}
```

## Bảo Tín Minh Châu (BTMC)
- **URL:** `GET https://btmc.vn/` — trang chủ render sẵn 2 bảng `table.bd_price_home` (vàng, bạc). Không tìm thấy JSON công khai.
- **Vàng:** cột Mua/Bán = **nghìn đồng/chỉ** (12950 → 129.500.000/lượng). Ngoại lệ: "ĐỒNG XU VRTL 0.1" là giá cho 0,1 chỉ. Một số dòng bán = "Liên hệ".
- **Bạc:** **nghìn đồng cho cả sản phẩm**, khối lượng trong tên ("1 LƯỢNG", "5 LƯỢNG", "0,5 KG (500 GRAM)", "1 KG"). Dấu `.` là **dấu thập phân** (`41305.634` nghìn).
- Ô thương hiệu dùng rowspan → số ô mỗi dòng không cố định; đọc từ cuối dòng.
- **Sản phẩm vàng:** VÀNG MIẾNG VRTL BTMC · NHẪN TRÒN TRƠN BTMC · ĐỒNG XU VRTL 0.1 · QUÀ MỪNG BẢN VỊ VÀNG · VÀNG HỆ THỐNG · VÀNG MIẾNG SJC · TRANG SỨC RỒNG THĂNG LONG 999.9 / 99.9 · VÀNG NGUYÊN LIỆU
- **Sản phẩm bạc:** Bạc Rồng Thăng Long, Phú Quý, Ancarat các loại 1/5/10 lượng, 0,5/1 kg
```html
<tr><td>VÀNG MIẾNG VRTL BẢO TÍN MINH CHÂU</td><td>999.9 (24k)</td><td>12950</td><td>13450</td></tr>
<tr><td>BẠC THỎI BẠC RỒNG THĂNG LONG Ag 999 1 KG (1000 GRAM)</td><td>41305.634</td><td>43438.914</td></tr>
```

## Phú Quý — vàng
- **12/2026:** trang đổi giao diện — tiêu đề "VNĐ/chỉ", mỗi ô có 2 số (`13,200,000` và `13,200` nghìn), giờ "Cập nhật lúc 10:26 · 14/12/2026". Adapter đọc được cả hai kiểu.
- **URL:** `GET https://phuquygroup.vn/` — bảng `#priceList` render sẵn; "Giá vàng cập nhật lần cuối lúc 16:31 30/11/2026".
- **Đơn vị:** header ghi **VNĐ/Chỉ** (13,570,000 → 135.700.000/lượng). Dòng "phi SJC" chỉ có giá mua. Bảng cũng có 2 dòng bạc (VNĐ/chỉ) — bỏ qua, dùng trang bạc riêng.
- **Sản phẩm:** Vàng miếng SJC · Nhẫn tròn Phú Quý 999.9 · Phú Quý 1 Lượng 999.9 / 99.9 · Vàng trang sức 999.9 / 999 / 99 / 98 · Vàng 999.9 / 999.0 phi SJC
```html
<tr><td>Vàng miếng SJC</td><td class="... buy-price">13,000,000</td><td class="... sell-price">13,570,000</td></tr>
```

## Phú Quý — bạc
- **URL:** `GET https://giabac.phuquygroup.vn/PhuQuyPrice/SilverPricePartial` (partial mà trang giabac.phuquygroup.vn nạp bằng AJAX). Thời điểm: `GET /PhuQuyPrice/GetDateTimeUpdate` → `{"lastTime":"16:44","lastDate":"30/11/2026"}`.
- **Đơn vị:** có **cột đơn vị** riêng: "VNĐ/ LƯỢNG" hoặc "VNĐ/KG". Tên sản phẩm mã hóa entity `&#x1EA0;`.
- **Sản phẩm:** Bạc miếng Phú Quý 999 1 lượng · Bạc thỏi Phú Quý 999 10/5 lượng · Đồng bạc mỹ nghệ · Bạc thỏi 1KILO (VNĐ/KG) · Bạc 999 thương hiệu khác (chỉ giá mua)
```html
<tr><td>B&#x1EA0;C MI&#x1EBE;NG PH&#xDA; QU&#xDD; 999 1 L&#x1AF;&#x1EE2;NG</td><td>VN&#x110;/ L&#x1AF;&#x1EE2;NG</td><td>1,542,000</td><td>1,590,000</td></tr>
<tr><td>B&#x1EA0;C TH&#x1ECE;I PH&#xDA; QU&#xDD; 999 1KILO</td><td>VN&#x110;/KG</td><td>41,119,897</td><td>42,399,894</td></tr>
```

## Ancarat
- **URL:** `GET https://giabac.ancarat.com/` — HTML render sẵn (giờ cập nhật trên trang do JS điền, HTML gốc là `--:--`, nên không có price_updated_at).
- **Thứ tự cột:** **BÁN RA trước, MUA VÀO sau.**
- **Đơn vị:** VND cho **cả sản phẩm**; khối lượng trong tên ("1 lượng", "5 lượng", "1 Kilo", "1000 gram", "5 chỉ", "1 oz", "(gram)").
- Bỏ qua: dòng set/combo có vàng hoặc hộp đựng, dòng không có khối lượng (vd "Ngân Bảo Tích Tài .999 Silver"), dòng giá 0.
- ~80 sản phẩm, chủ yếu bạc tích trữ/mỹ nghệ.
```html
<tr><td>Ngân Long Quảng Tiến 999 - 1 lượng</td><td>1,565,000</td><td>1,517,000</td></tr>
```

## Giá thế giới
- **URL:** `GET https://api.gold-api.com/price/XAU` và `/XAG` — miễn phí, không cần key.
- **Đơn vị:** USD/oz troy. VND/lượng = price × USDVND × 37,5 / 31,1034768.
```json
{"currency":"USD","name":"Gold","price":3683.370117,"symbol":"XAU","updatedAt":"2026-11-30T09:41:00Z"}
```

## Tỷ giá USD/VND
- **URL:** `GET https://portal.vietcombank.com.vn/Usercontrols/TVPortal.TyGia/pXML.aspx` — XML Vietcombank. Dùng giá **bán** (`Sell`).
```xml
<DateTime>11/30/2026 4:33:16 PM</DateTime>
<Exrate CurrencyCode="USD" CurrencyName="US DOLLAR" Buy="25,620.00" Transfer="25,650.00" Sell="26,030.00" />
```
(Dự phòng không cần key: `https://open.er-api.com/v6/latest/USD`, cập nhật 1 lần/ngày.)

---

## DOJI
- **URL:** `https://banggia.doji.vn/gold-price` (trang công khai, không cần đăng nhập). `giavang.doji.vn` chuyển hướng về đây.
- **Cách lấy:** Playwright (Chromium headless) mở trang như trình duyệt bình thường, chờ `table` render, đọc 3 bảng. Mất ~2 giây khi đã có trình duyệt.
- **Không dùng** endpoint ngầm `GET /api/TablePrice/GetTablePrice`: trả `{"status":true,"data":"m5D+bLgx...(~10 KB base64)"}` — `data` **đã mã hóa**, giải mã phải trích khóa từ JS của DOJI = vượt cơ chế chống cào. API XML cũ `giavang.doji.vn/api/giavang` đã "Site off-line".
- **Bảng 1 — thế giới:** VÀNG 3,651.773 · BẠC 43.747 — "Đơn vị: USD/oz" (chỉ để đối chiếu).
- **Bảng 2 — bạc:** "Đơn vị: Nghìn VND/lượng", nhưng dòng "5 LƯỢNG" là giá **cả thỏi** (8,155 = 5 × 1,631) → đọc khối lượng từ tên như BTMC.
- **Bảng 3 — vàng:** "Đơn vị: Nghìn VND/chỉ" (13,570 → 135.700.000/lượng). Dòng nguyên liệu 18K/14K/10K chỉ có giá mua.
- **Thời điểm:** "Cập nhật 16:58 ngày 30/11/2026" dưới mỗi bảng.
- **Sản phẩm vàng:** VÀNG MIẾNG SJC · KIM TT/AVPL · NHẪN TRÒN 9999 HƯNG THỊNH VƯỢNG · VÀNG NGUYÊN LIỆU 9999 / 999 · NỮ TRANG 9999 / 999 / 99 · GIÁ NGUYÊN LIỆU 18K / 14K / 10K
- **Sản phẩm bạc:** BẠC DOJI 99.9 - 1 LƯỢNG / 5 LƯỢNG · BẠC 999 (MIẾNG - THANH - THỎI)
- Nếu DOJI bật CAPTCHA/chặn headless → adapter báo lỗi, không lách.
```html
<tr><td>1</td><td>VÀNG MIẾNG SJC</td><td>13,120</td><td>13,570</td></tr>
<tr><td>2</td><td>BẠC DOJI 99.9 - 5 LƯỢNG</td><td>8,155</td><td>8,505</td></tr>
```
(Fixture: `fixtures/doji.html` = HTML sau khi render.)

## giavang.org (bên thứ ba) — SJC, BTMC, BTMH, Mi Hồng, Ngọc Thẩm
- **URL:** `GET https://giavang.org/trong-nuoc/{sjc|bao-tin-minh-chau|bao-tin-manh-hai|mi-hong|ngoc-tham}/` — HTML render sẵn, UA tự giới thiệu trả 200 (14/12/2026, IP VN).
- **Đơn vị:** "x1000đ/lượng", dấu `.` là phân cách nghìn (132.000 → 132.000.000). Ngoại lệ: vài dòng ghi giá/chỉ (đồng xu 0.1, Tiểu Kim Cát 0,3 chỉ ≈ 13.200) → adapter nhân 10 khi < 20.000. Giá bạc lệch đơn vị (×10) → bỏ.
- **Bảng:** `Khu vực | Loại vàng | Mua | Bán` (SJC, 12 khu vực, rowspan), `Thương phẩm | Loại vàng | Mua | Bán` (BTMC), hoặc 3 cột. product_raw = `Loại | Khu vực/Thương phẩm`.
- **Thời điểm:** "Cập nhật lúc 10:25:02 14/12/2026".
- **Lịch sử** `/trong-nuoc/sjc/lich-su/YYYY-MM-DD.html`: có dữ liệu cho ngày cũ (vd 2020) nhưng các ngày 2025–2026 đều trả "Không tìm thấy dữ liệu" → không dùng để backfill.

## SBJ (Sacombank-SBJ) — không hỗ trợ
- `sbj.vn` chuyển hướng sang `sacombank-sbj.com` (Haravan). Giá bạc được đăng thành **bài viết chứa ảnh PNG** ("Bảng Tỷ Giá Bạc - Ngày 30/11/2026 - Bảng 15"), không có bảng HTML hay JSON.
- Chỉ lấy được bằng OCR ảnh → không làm. Không khuyến nghị (dễ sai số, ảnh đổi mẫu).
