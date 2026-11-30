"""DOJI — trang SPA, đọc bảng đã render bằng Playwright (không dùng API trả dữ liệu mã hóa)."""
import re

from ..core import USER_AGENT, record, vn_datetime
from ..html import table_rows
from ..units import parse_vn_number, per_luong, qty_luong_from_name

SOURCE = "DOJI"
URL = "https://banggia.doji.vn/gold-price"


def fetch():
    from playwright.sync_api import sync_playwright  # import trễ: test parse không cần trình duyệt

    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page(user_agent=USER_AGENT)
            page.goto(URL, wait_until="networkidle", timeout=60_000)
            page.wait_for_selector("text=Nghìn VND/chỉ", timeout=30_000)
            return page.content()
        finally:
            browser.close()


def parse(page, fetched_at=None):
    for label in ("Nghìn VND/chỉ", "Nghìn VND/lượng"):
        if label not in page:
            raise ValueError(f"DOJI: không thấy đơn vị '{label}', trang đã đổi định dạng")
    m = re.search(r"Cập nhật (\d{1,2}:\d{2}) ngày (\d{1,2}/\d{1,2}/\d{4})", page)
    updated = vn_datetime(m.group(2), m.group(1)) if m else ""
    out = []
    for cells in table_rows(page):
        # Dòng giá: [STT, tên, mua, bán]. Bảng thế giới chỉ có 3 cột nên tự bị loại.
        if len(cells) != 4 or not cells[0].isdigit():
            continue
        name = cells[1]
        buy, sell = parse_vn_number(cells[2]), parse_vn_number(cells[3])
        if name.upper().startswith("BẠC"):
            # Ghi "Nghìn VND/lượng" nhưng dòng "5 LƯỢNG" là giá cả thỏi → chia theo khối lượng trong tên
            qty = qty_luong_from_name(name) or 1
            out.append(record(SOURCE, name, "silver",
                              per_luong(buy * 1000 if buy else None, qty),
                              per_luong(sell * 1000 if sell else None, qty), updated, fetched_at))
        else:
            out.append(record(SOURCE, name, "gold",
                              buy * 10_000 if buy else None, sell * 10_000 if sell else None,
                              updated, fetched_at))
    return out


def run():
    return parse(fetch())
