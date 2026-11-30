"""Schema bản ghi, giờ Việt Nam và HTTP có thử lại."""
import time
from datetime import datetime, timedelta, timezone

import requests

VN_TZ = timezone(timedelta(hours=7))
USER_AGENT = "gia-vang-bac/0.1 (personal price tracker; low frequency)"
TIMEOUT = 20  # giây cho mỗi request

FIELDS = ["fetched_at", "source", "product_raw", "product_code", "metal",
          "buy_price", "sell_price", "unit", "price_updated_at"]
UNIT = "VND/luong"


def now_vn():
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S")


def record(source, product_raw, metal, buy, sell, price_updated_at="", fetched_at=None):
    """Bản ghi chuẩn hóa. product_code được điền sau, từ sheet Mapping."""
    return {
        "fetched_at": fetched_at or now_vn(),
        "source": source,
        "product_raw": product_raw,
        "product_code": "",
        "metal": metal,
        "buy_price": round(buy) if buy else None,
        "sell_price": round(sell) if sell else None,
        "unit": UNIT,
        "price_updated_at": price_updated_at,
    }


def vn_datetime(day_month_year, hour_minute):
    """('30/11/2026', '16:58') → '2026-11-30 16:58'."""
    d, m, y = day_month_year.split("/")
    return f"{y}-{int(m):02d}-{int(d):02d} {hour_minute}"


def http_get(url):
    """GET với User-Agent tự giới thiệu; thử lại 1 lần khi lỗi mạng, 429 hoặc 5xx."""
    for attempt in (1, 2):
        try:
            r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
            if r.status_code == 429 or r.status_code >= 500:
                raise requests.HTTPError(f"HTTP {r.status_code}", response=r)
            r.raise_for_status()
            r.encoding = r.encoding if r.encoding and r.encoding.lower() != "iso-8859-1" else "utf-8"
            return r.text
        except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as e:
            retryable = not (isinstance(e, requests.HTTPError) and e.response is not None
                             and e.response.status_code < 500 and e.response.status_code != 429)
            if attempt == 2 or not retryable:
                raise
            time.sleep(3)
