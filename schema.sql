-- Dán toàn bộ file vào Supabase → SQL Editor → Run. Chạy lại nhiều lần không mất dữ liệu.
-- Thời gian (fetched_at, run_at) là giờ Việt Nam, kiểu timestamp không múi giờ.

create table if not exists price_log (
  id bigint generated always as identity primary key,
  fetched_at timestamp not null,
  source text not null,
  product_raw text not null,
  product_code text,
  metal text not null,
  buy_price bigint,
  sell_price bigint,
  unit text not null,
  price_updated_at text
);
create index if not exists price_log_product_idx on price_log (source, product_raw, fetched_at);
create index if not exists price_log_code_idx on price_log (product_code, fetched_at);

create table if not exists latest (
  source text not null,
  product_raw text not null,
  product_code text,
  metal text not null,
  buy_price bigint,
  sell_price bigint,
  spread bigint,
  prev_day_buy bigint,
  prev_day_sell bigint,
  change_buy bigint,
  change_sell bigint,
  change_sell_pct numeric,
  price_updated_at text,
  fetched_at timestamp,
  primary key (source, product_raw)
);

create table if not exists daily (
  date date primary key,
  sjc_bar bigint,
  ring_9999 bigint,
  silver_999 bigint,
  xau_vnd bigint,
  xag_vnd bigint,
  gap_gold bigint,
  gap_silver bigint
);

create table if not exists run_log (
  id bigint generated always as identity primary key,
  run_at timestamp not null,
  duration_s numeric,
  records int,
  per_source text,
  errors text
);

-- Sửa trực tiếp trong Table Editor để gán product_code cho sản phẩm.
create table if not exists mapping (
  source text not null,
  product_raw text not null,
  product_code text not null,
  primary key (source, product_raw)
);

-- Bộ đếm lỗi liên tiếp cho cảnh báo. Không cần sửa.
create table if not exists state (
  key text primary key,
  value bigint
);

-- Bật RLS cho mọi bảng. Secret key (dùng trong GitHub Actions) bỏ qua RLS.
-- Publishable key (dùng trong dashboard) chỉ được ĐỌC 3 bảng giá công khai.
alter table price_log enable row level security;
alter table latest enable row level security;
alter table daily enable row level security;
alter table run_log enable row level security;
alter table mapping enable row level security;
alter table state enable row level security;

drop policy if exists "public read" on price_log;
drop policy if exists "public read" on latest;
drop policy if exists "public read" on daily;
create policy "public read" on price_log for select to anon using (true);
create policy "public read" on latest for select to anon using (true);
create policy "public read" on daily for select to anon using (true);

insert into mapping (source, product_raw, product_code) values
  ('PNJ', 'Vàng miếng SJC 999.9', 'SJC_BAR'),
  ('PNJ', 'Nhẫn Trơn PNJ 999.9', 'RING_9999'),
  ('PNJ', 'Vàng nữ trang 999.9', 'JEWELRY_9999'),
  ('PHUQUY', 'Vàng miếng SJC', 'SJC_BAR'),
  ('PHUQUY', 'Nhẫn tròn Phú Quý 999.9', 'RING_9999'),
  ('PHUQUY', 'Vàng trang sức 999.9', 'JEWELRY_9999'),
  ('PHUQUY', 'BẠC MIẾNG PHÚ QUÝ 999 1 LƯỢNG', 'SILVER_BAR_999'),
  ('PHUQUY', 'BẠC THỎI PHÚ QUÝ 999 1KILO', 'SILVER_BAR_999_KG'),
  ('DOJI', 'VÀNG MIẾNG SJC', 'SJC_BAR'),
  ('DOJI', 'NHẪN TRÒN 9999 HƯNG THỊNH VƯỢNG', 'RING_9999'),
  ('DOJI', 'NỮ TRANG 9999', 'JEWELRY_9999'),
  ('DOJI', 'BẠC DOJI 99.9 - 1 LƯỢNG', 'SILVER_BAR_999'),
  ('ANCARAT', 'NHÓM BẠC TÍCH TRỮ ĐANG PHÁT HÀNH | Ngân Long Quảng Tiến 999 - 1 lượng', 'SILVER_BAR_999'),
  ('ANCARAT', 'NHÓM BẠC TÍCH TRỮ ĐANG PHÁT HÀNH | Ngân Long Quảng Tiến 999 - 1 Kilo', 'SILVER_BAR_999_KG'),
  ('WORLD', 'XAU spot × VCB USD sell', 'XAU_VND'),
  ('WORLD', 'XAG spot × VCB USD sell', 'XAG_VND'),
  ('PHUQUY', 'Bạc thỏi Phú Quý 999 (1Kilo, 10 lượng, 5 lượng, 1 lượng)', 'SILVER_BAR_999'),
  ('WORLD', 'XAU COMEX futures (GC=F) × VCB USD sell, lịch sử', 'XAU_VND'),
  ('WORLD', 'XAG COMEX futures (SI=F) × VCB USD sell, lịch sử', 'XAG_VND'),
  -- giavang.org
  ('SJC', 'Vàng SJC 1L, 10L, 1KG | Hồ Chí Minh', 'SJC_BAR'),
  ('SJC', 'Vàng nhẫn SJC 99,99% 1 chỉ, 2 chỉ, 5 chỉ | Hồ Chí Minh', 'RING_9999'),
  ('SJC', 'Nữ trang 99,99% | Hồ Chí Minh', 'JEWELRY_9999'),
  ('BTMC', 'Vàng miếng 999.9 (24k) | Vàng SJC', 'SJC_BAR'),
  ('BTMC', 'Nhẫn tròn trơn 999.9 (24k) | VRTL', 'RING_9999'),
  ('BTMC', 'Trang sức bằng Vàng Rồng Thăng Long 999.9 (24k) | Vàng BTMC', 'JEWELRY_9999'),
  ('BTMH', 'Vàng miếng SJC (Cty CP BTMH)', 'SJC_BAR'),
  ('BTMH', 'Nhẫn tròn 999.9 BTMH', 'RING_9999'),
  ('BTMH', 'Vàng trang sức 24K (999.9)', 'JEWELRY_9999'),
  ('MIHONG', 'Vàng miếng SJC', 'SJC_BAR'),
  ('NGOCTHAM', 'Vàng miếng SJC', 'SJC_BAR'),
  ('NGOCTHAM', 'Nhẫn 999.9', 'RING_9999')
on conflict do nothing;
