"""PNJ — JSON, giá nghìn đồng/chỉ."""
import json
import re

from ..core import http_get, record, vn_datetime

SOURCE = "PNJ"
URL = "https://edge-api.pnj.io/ecom-frontend/v1/get-gold-price?zone=00"


def fetch():
    return http_get(URL)


def parse(raw, fetched_at=None):
    data = json.loads(raw)
    m = re.match(r"(\d{1,2}/\d{1,2}/\d{4}) (\d{1,2}:\d{2})", data.get("updateDate") or "")
    updated = vn_datetime(m.group(1), m.group(2)) if m else ""
    out = []
    for item in data["data"]:
        buy, sell = item.get("giamua"), item.get("giaban")
        out.append(record(SOURCE, item["tensp"], "gold",
                          buy * 10_000 if buy else None,
                          sell * 10_000 if sell else None,
                          updated, fetched_at))
    return out


def run():
    return parse(fetch())
