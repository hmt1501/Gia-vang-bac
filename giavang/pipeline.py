"""Logic xử lý thuần (không mạng, không DB) để test được bằng pytest."""
import re

from .core import FIELDS


# Cột daily ← product_code, lấy từ nguồn đầu tiên có dữ liệu trong danh sách
DAILY_SERIES = {
    # SJC chính hãng trước; Phú Quý kế tiếp (cũng là nguồn dữ liệu lịch sử của backfill)
    "sjc_bar": ("SJC_BAR", ["SJC", "PHUQUY", "DOJI", "PNJ"]),
    "ring_9999": ("RING_9999", ["PHUQUY", "DOJI", "PNJ"]),
    "silver_999": ("SILVER_BAR_999", ["PHUQUY", "DOJI", "ANCARAT"]),
    "xau_vnd": ("XAU_VND", ["WORLD"]),
    "xag_vnd": ("XAG_VND", ["WORLD"]),
}

FAIL_LIMIT = 3          # số lần lỗi/rỗng liên tiếp trước khi gửi email
DEVIATION_LIMIT = 0.05  # lệch quá 5% so với lần ghi trước → nghi parse sai


def norm(name):
    return re.sub(r"\s+", " ", str(name)).strip().casefold()


def num(v):
    """Giá trị đọc từ DB ('' / None / 131200000.0) → int hoặc None."""
    if v in ("", None):
        return None
    return round(float(v))


def apply_mapping(records, mapping_rows):
    """Điền product_code từ bảng mapping (khớp source + tên đã chuẩn hóa). Không khớp → để trống."""
    table = {(r["source"], norm(r["product_raw"])): r["product_code"] for r in mapping_rows if r.get("product_code")}
    for r in records:
        r["product_code"] = table.get((r["source"], norm(r["product_raw"])), "")
    return records


def dedupe_names(records):
    """Hai dòng trùng tên trong cùng nguồn → thêm hậu tố ' #2' để khóa (source, product_raw) là duy nhất."""
    seen = {}
    for r in records:
        key = (r["source"], r["product_raw"])
        seen[key] = seen.get(key, 0) + 1
        if seen[key] > 1:
            r["product_raw"] = f"{r['product_raw']} #{seen[key]}"
    return records


def _pct(new, old):
    return (new - old) / old if new is not None and old else None


def merge(records, latest_rows, today):
    """Trả về (bản ghi cần thêm vào price_log, latest mới, danh sách nghi parse sai).

    Chỉ ghi price_log khi giá mua hoặc bán khác lần ghi gần nhất (lấy từ latest).
    prev_day_* = giá cuối cùng của ngày trước, chuyển sang ở lần chạy đầu tiên trong ngày.
    """
    latest = {(r["source"], r["product_raw"]): dict(r) for r in latest_rows}
    log_rows, deviations = [], []
    for r in records:
        key = (r["source"], r["product_raw"])
        old = latest.get(key)
        buy, sell = r["buy_price"], r["sell_price"]
        if old:
            old_buy, old_sell = num(old.get("buy_price")), num(old.get("sell_price"))
            if (buy, sell) != (old_buy, old_sell):
                log_rows.append({f: r[f] for f in FIELDS})
            for label, new, prev in (("mua", buy, old_buy), ("bán", sell, old_sell)):
                p = _pct(new, prev)
                if p is not None and abs(p) > DEVIATION_LIMIT:
                    deviations.append(f"{r['source']} · {r['product_raw']} · giá {label}: "
                                      f"{prev:,} → {new:,} ({p:+.1%})")
            if str(old.get("fetched_at", ""))[:10] < today:
                prev_buy, prev_sell = old_buy, old_sell
            else:
                prev_buy, prev_sell = num(old.get("prev_day_buy")), num(old.get("prev_day_sell"))
        else:
            log_rows.append({f: r[f] for f in FIELDS})
            prev_buy = prev_sell = None

        change_sell = sell - prev_sell if sell is not None and prev_sell is not None else None
        pct = _pct(sell, prev_sell)
        latest[key] = {
            "source": r["source"], "product_raw": r["product_raw"], "product_code": r["product_code"],
            "metal": r["metal"], "buy_price": buy, "sell_price": sell,
            "spread": sell - buy if buy is not None and sell is not None else None,
            "prev_day_buy": prev_buy, "prev_day_sell": prev_sell,
            "change_buy": buy - prev_buy if buy is not None and prev_buy is not None else None,
            "change_sell": change_sell,
            "change_sell_pct": round(pct, 4) if pct is not None else None,
            "price_updated_at": r["price_updated_at"], "fetched_at": r["fetched_at"],
        }
    rows = sorted(latest.values(), key=lambda x: (x["metal"], x["source"], x["product_raw"]))
    return log_rows, rows, deviations


def update_failures(state, results):
    """results: {source: (số bản ghi, lỗi hoặc None)}. Trả về danh sách nguồn cần gửi email lần này."""
    to_alert = []
    for src, (count, error) in results.items():
        fk, ak = f"fail:{src}", f"alerted:{src}"
        if error or count == 0:
            state[fk] = int(state.get(fk) or 0) + 1
            if state[fk] >= FAIL_LIMIT and not state.get(ak):
                state[ak] = 1
                to_alert.append(f"{src}: {state[fk]} lần liên tiếp {'lỗi: ' + error if error else 'trả về rỗng'}")
        else:
            state[fk] = 0
            state[ak] = 0
    return to_alert


def daily_row(latest_rows, today):
    # Chỉ dòng lấy được hôm nay: nguồn đang lỗi không giữ giá cũ, nhường nguồn kế tiếp
    by = {(r["source"], r.get("product_code")): num(r.get("sell_price"))
          for r in latest_rows if str(r.get("fetched_at", ""))[:10] == today}
    row = {"date": today}
    for col, (code, sources) in DAILY_SERIES.items():
        row[col] = next((by[(s, code)] for s in sources if by.get((s, code)) is not None), None)
    row["gap_gold"] = row["sjc_bar"] - row["xau_vnd"] if row["sjc_bar"] and row["xau_vnd"] else None
    row["gap_silver"] = row["silver_999"] - row["xag_vnd"] if row["silver_999"] and row["xag_vnd"] else None
    return row
