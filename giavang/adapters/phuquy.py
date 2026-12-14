"""Phú Quý — vàng (HTML trang chủ, VNĐ/chỉ) và bạc (HTML partial, có cột đơn vị)."""
import json
import re

from ..core import http_get, record, vn_datetime
from ..html import table_rows
from ..units import LUONG_PER_KG, parse_vn_number

SOURCE = "PHUQUY"
GOLD_URL = "https://phuquygroup.vn/"
SILVER_URL = "https://giabac.phuquygroup.vn/PhuQuyPrice/SilverPricePartial"
SILVER_TIME_URL = "https://giabac.phuquygroup.vn/PhuQuyPrice/GetDateTimeUpdate"


def fetch():
    return {"gold": http_get(GOLD_URL), "silver": http_get(SILVER_URL),
            "silver_time": http_get(SILVER_TIME_URL)}


def parse_gold(page, fetched_at=None, silver=False):
    """silver=True: giữ cả dòng bạc (VNĐ/chỉ) — dùng cho trang lịch sử /XemLai, nơi không có trang bạc riêng."""
    if "vnđ/chỉ" not in page.lower():
        raise ValueError("Phú Quý vàng: không thấy đơn vị 'VNĐ/Chỉ', trang đã đổi định dạng")
    # Trang cũ: "cập nhật lần cuối lúc 16:31 30/11/2026"; trang mới (12/2026): "Cập nhật lúc 10:26 · 14/12/2026"
    m = re.search(r"(?:cập nhật lần cuối lúc|Cập nhật lúc) (\d{1,2}:\d{2})(?: ·)? (\d{1,2}/\d{1,2}/\d{4})", page)
    updated = vn_datetime(m.group(2), m.group(1)) if m else ""
    out = []
    for cells in table_rows(page):
        is_silver = "bạc" in cells[0].lower()
        if len(cells) != 3 or (is_silver and not silver):  # bạc hằng ngày lấy ở trang riêng, có cột đơn vị
            continue
        # Trang mới in 2 số mỗi ô ("13,200,000 13,200" = VNĐ và nghìn đ) → lấy số đầu
        buy, sell = (parse_vn_number((c.split() or [""])[0]) for c in cells[1:])
        if buy is None and sell is None:
            continue
        out.append(record(SOURCE, cells[0], "silver" if is_silver else "gold",
                          buy * 10 if buy else None, sell * 10 if sell else None,
                          updated, fetched_at))
    return out


def parse_silver(page, time_json, fetched_at=None):
    t = json.loads(time_json)
    updated = vn_datetime(t["lastDate"], t["lastTime"]) if t.get("lastDate") else ""
    out = []
    for cells in table_rows(page):
        if len(cells) != 4:
            continue
        unit = cells[1].upper().replace(" ", "")
        if unit == "VNĐ/LƯỢNG":
            factor = 1
        elif unit == "VNĐ/KG":
            factor = 1 / LUONG_PER_KG
        else:
            continue  # dòng tiêu đề
        buy, sell = parse_vn_number(cells[2]), parse_vn_number(cells[3])
        out.append(record(SOURCE, cells[0], "silver",
                          round(buy * factor) if buy else None,
                          round(sell * factor) if sell else None, updated, fetched_at))
    return out


def parse(raw, fetched_at=None):
    return (parse_gold(raw["gold"], fetched_at)
            + parse_silver(raw["silver"], raw["silver_time"], fetched_at))


def run():
    return parse(fetch())
