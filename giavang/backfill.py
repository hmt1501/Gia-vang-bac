"""Nạp lịch sử một lần (tối đa 364 ngày): Phú Quý /XemLai theo ngày + thế giới theo ngày.

Thế giới lịch sử = giá đóng cửa hợp đồng tương lai COMEX (Yahoo GC=F, SI=F) × tỷ giá bán USD Vietcombank
theo ngày — khác chút so với giá spot dùng hằng ngày, nên product_raw ghi rõ để phân biệt.
Chỉ nạp những ngày trước ngày sớm nhất đã có trong price_log → chạy lại không bị trùng.
"""
import json
import re
from datetime import date, datetime, timedelta, timezone

from . import pipeline
from .adapters import phuquy
from .core import http_get, now_vn, record, vn_datetime
from .units import usd_oz_to_vnd_luong

DAYS = 364
PQ_URL = "https://phuquygroup.vn/XemLai?date={}"
VCB_URL = "https://www.vietcombank.com.vn/api/exchangerates?date={}"
YAHOO_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{}?range=2y&interval=1d"
XAU_NAME = "XAU COMEX futures (GC=F) × VCB USD sell, lịch sử"
XAG_NAME = "XAG COMEX futures (SI=F) × VCB USD sell, lịch sử"
# Tên chỉ xuất hiện trong dữ liệu lịch sử → thêm vào bảng mapping
EXTRA_MAPPING = [
    ("PHUQUY", "Bạc thỏi Phú Quý 999 (1Kilo, 10 lượng, 5 lượng, 1 lượng)", "SILVER_BAR_999"),
    ("WORLD", XAU_NAME, "XAU_VND"),
    ("WORLD", XAG_NAME, "XAG_VND"),
]


def parse_pq_day(page, day):
    """Trang /XemLai của một ngày → bản ghi. Ngày chưa có dữ liệu thì trang trả về ngày khác → bỏ."""
    m = re.search(r"Giá vàng ngày (\d{2}/\d{2}/\d{4})", page)
    if not m or vn_datetime(m.group(1), "")[:10] != day:
        return []
    return phuquy.parse_gold(page, f"{day} 23:59:00", silver=True)


def parse_vcb_usd_sell(raw):
    for item in json.loads(raw)["Data"]:
        if item["currencyCode"] == "USD":
            return float(item["sell"])
    raise ValueError("Vietcombank: không thấy USD")


def parse_yahoo_closes(raw):
    """{'YYYY-MM-DD': giá đóng cửa} theo ngày giao dịch ở sàn (giờ New York)."""
    r = json.loads(raw)["chart"]["result"][0]
    off = r["meta"]["gmtoffset"]
    closes = r["indicators"]["quote"][0]["close"]
    return {datetime.fromtimestamp(t + off, timezone.utc).strftime("%Y-%m-%d"): c
            for t, c in zip(r["timestamp"], closes) if c is not None}


def last_on_or_before(series, day):
    """Ngày nghỉ của sàn (cuối tuần, lễ) → dùng giá đóng cửa gần nhất trước đó."""
    keys = [k for k in series if k <= day]
    return series[max(keys)] if keys else None


def world_records(day, xau_usd, xag_usd, usd_vnd):
    at = f"{day} 23:59:00"
    out = []
    for name, metal, usd in ((XAU_NAME, "gold", xau_usd), (XAG_NAME, "silver", xag_usd)):
        if usd is not None and usd_vnd:
            vnd = usd_oz_to_vnd_luong(usd, usd_vnd)
            out.append(record("WORLD", name, metal, vnd, vnd, day, at))
    return out


def build(days_records, mapping_rows):
    """days_records: [(day, [bản ghi của ngày đó])] tăng dần theo ngày.

    Trả về (dòng price_log chỉ khi giá đổi so với ngày trước, dòng daily cho từng ngày).
    """
    log_rows, daily_rows, last = [], [], {}
    for day, recs in days_records:
        recs = pipeline.apply_mapping(recs, mapping_rows)
        for r in recs:
            key = (r["source"], r["product_raw"])
            if last.get(key) != (r["buy_price"], r["sell_price"]):
                last[key] = (r["buy_price"], r["sell_price"])
                log_rows.append({f: r[f] for f in r})
        if recs:
            daily_rows.append(pipeline.daily_row(recs, day))
    return log_rows, daily_rows


def run(dry=False):
    from . import db

    today = date.fromisoformat(now_vn()[:10])  # ngày theo giờ VN, không theo giờ máy chạy (UTC)
    first = today - timedelta(days=DAYS)
    if not dry:
        earliest = db.select("price_log", select="fetched_at", order="fetched_at.asc", limit=1)
        if earliest:
            today = date.fromisoformat(str(earliest[0]["fetched_at"])[:10])
    days = [(first + timedelta(n)).isoformat() for n in range((today - first).days)]
    if not days:
        print("Không còn ngày nào cần nạp.")
        return
    print(f"Nạp {days[0]} → {days[-1]} ({len(days)} ngày)")

    xau = parse_yahoo_closes(http_get(YAHOO_URL.format("GC%3DF")))
    xag = parse_yahoo_closes(http_get(YAHOO_URL.format("SI%3DF")))
    days_records, missing = [], []
    for day in days:  # tuần tự, mỗi ngày 2 request — nhẹ nhàng với nguồn
        try:
            recs = parse_pq_day(http_get(PQ_URL.format(day)), day)
            usd = parse_vcb_usd_sell(http_get(VCB_URL.format(day)))
        except Exception as e:  # noqa: BLE001 — một ngày lỗi không dừng cả lần nạp
            missing.append(f"{day}: {type(e).__name__}: {e}"[:200])
            continue
        recs += world_records(day, last_on_or_before(xau, day), last_on_or_before(xag, day), usd)
        days_records.append((day, recs))

    mapping = [] if dry else db.select("mapping")
    mapping += [{"source": s, "product_raw": n, "product_code": c} for s, n, c in EXTRA_MAPPING]
    log_rows, daily_rows = build(days_records, mapping)
    print(f"{len(days_records)} ngày có dữ liệu, {len(log_rows)} dòng price_log, {len(daily_rows)} dòng daily")
    if missing:
        print(f"{len(missing)} ngày lỗi:\n  " + "\n  ".join(missing[:20]))
    if dry:
        for row in daily_rows[:3] + daily_rows[-3:]:
            print(row)
        return

    db.insert("mapping", [{"source": s, "product_raw": n, "product_code": c} for s, n, c in EXTRA_MAPPING],
              upsert=True)
    db.insert("daily", daily_rows, upsert=True)
    # Ghi mới nhất trước: nếu đứt giữa chừng, lần chạy lại sẽ nạp tiếp phần cũ hơn ngày sớm nhất đã có
    log_rows.sort(key=lambda r: r["fetched_at"], reverse=True)
    for i in range(0, len(log_rows), 500):
        db.insert("price_log", log_rows[i:i + 500])
    print("Xong.")
