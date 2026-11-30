"""Ancarat — HTML; giá cho cả sản phẩm, cột BÁN RA đứng trước MUA VÀO."""
import re

from ..core import http_get, record
from ..html import table_rows
from ..units import parse_vn_number, per_luong, qty_luong_from_name

SOURCE = "ANCARAT"
URL = "https://giabac.ancarat.com/"
# Set quà, combo có vàng, hộp đựng: không phải giá bạc thuần
_SKIP_RE = re.compile(r"\bset\b|combo|vàng|hộp đựng", re.IGNORECASE)


def fetch():
    return http_get(URL)


def parse(page, fetched_at=None):
    out, section = [], ""
    for cells in table_rows(page):
        if len(cells) == 1:
            section = cells[0]  # tiêu đề nhóm, vd "BẠC MỸ NGHỆ CÓ THỂ ĐẶT MUA"
            continue
        if len(cells) != 3 or cells[1] == "BÁN RA":
            continue
        name = cells[0]
        qty = qty_luong_from_name(name)
        if qty is None or _SKIP_RE.search(name):
            continue
        sell, buy = parse_vn_number(cells[1]), parse_vn_number(cells[2])
        if not buy and not sell:
            continue
        # Cùng tên có thể xuất hiện ở hai nhóm với giá khác nhau → giữ tên nhóm trong product_raw
        out.append(record(SOURCE, f"{section} | {name}" if section else name, "silver",
                          per_luong(buy or None, qty), per_luong(sell or None, qty), "", fetched_at))
    return out


def run():
    return parse(fetch())
