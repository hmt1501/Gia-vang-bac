"""giavang.org (bên thứ ba) — giá các thương hiệu chưa có nguồn trực tiếp. Đơn vị x1000đ/lượng.

Ba kiểu bảng: [Khu vực | Loại vàng | Mua | Bán] (SJC, khu vực dùng rowspan),
[Thương phẩm | Loại vàng | Mua | Bán] (BTMC, rowspan) và [Loại vàng | Mua | Bán].
"""
import re
from types import SimpleNamespace

from ..core import http_get, record, vn_datetime
from ..html import table_rows
from ..units import parse_vn_number

URL = "https://giavang.org/trong-nuoc/{}/"
UNIT = "x1000đ/lượng"
BRANDS = {"SJC": "sjc", "BTMC": "bao-tin-minh-chau", "BTMH": "bao-tin-manh-hai",
          "MIHONG": "mi-hong", "NGOCTHAM": "ngoc-tham"}


def _price(cell):
    v = parse_vn_number(cell.replace(".", ""))  # dấu chấm là phân cách hàng nghìn
    if not v:
        return None
    # ponytail: vài dòng (đồng xu 0.1, Tiểu Kim Cát 0,3 chỉ) ghi giá theo chỉ dù trang ghi /lượng;
    # vàng rẻ nhất (10K) vẫn > 40.000 nghìn/lượng nên < 20.000 coi là giá/chỉ. Đổi nếu có dòng mới lệch.
    return v * 1000 * (10 if v < 20_000 else 1)


def parse(page, source, fetched_at=None):
    if UNIT not in page:
        raise ValueError(f"giavang.org {source}: không thấy đơn vị '{UNIT}', trang đã đổi định dạng")
    m = re.search(r"Cập nhật lúc (\d{1,2}:\d{2}):\d{2} (\d{1,2}/\d{1,2}/\d{4})", page)
    updated = vn_datetime(m.group(2), m.group(1)) if m else ""
    out, width, group = [], 0, ""
    for cells in table_rows(page):
        if cells[-2:] == ["Mua vào", "Bán ra"]:
            width = len(cells)  # dòng tiêu đề: 4 cột = có cột nhóm (khu vực/thương phẩm)
            continue
        if not width or len(cells) not in (3, width):
            continue
        if len(cells) == 4:
            group = cells[0]
        name, buy, sell = cells[-3:]
        if "bạc" in name.lower():
            continue  # ponytail: giá bạc trên giavang.org lệch đơn vị (×10); bạc đã có nguồn trực tiếp
        buy, sell = _price(buy), _price(sell)
        if buy is None and sell is None:
            continue
        raw = f"{name} | {group}" if width == 4 else name
        out.append(record(source, raw, "gold", buy, sell, updated, fetched_at))
    return out


def make(source, slug):
    fetch = lambda: http_get(URL.format(slug))  # noqa: E731
    return SimpleNamespace(SOURCE=source, fetch=fetch,
                           parse=lambda page, fetched_at=None: parse(page, source, fetched_at),
                           run=lambda: parse(fetch(), source))


ADAPTERS = [make(s, slug) for s, slug in BRANDS.items()]
