"""Quy đổi đơn vị. Mọi giá được quy về VND/lượng (1 lượng = 10 chỉ = 37,5 g)."""
import re

GRAM_PER_LUONG = 37.5
GRAM_PER_OZ = 31.1034768
LUONG_PER_KG = 1000 / GRAM_PER_LUONG

# Số lượng (lượng) của mỗi đơn vị khối lượng
_LUONG_PER_UNIT = {
    "lượng": 1.0,
    "chỉ": 0.1,
    "kg": LUONG_PER_KG,
    "kilo": LUONG_PER_KG,
    "gram": 1 / GRAM_PER_LUONG,
    "gr": 1 / GRAM_PER_LUONG,
    "oz": GRAM_PER_OZ / GRAM_PER_LUONG,
}
_UNIT_RE = r"(lượng|chỉ|kilo|kg|gram|gr|oz)"
_QTY_RE = re.compile(r"(?<![\d.,])(\d+(?:[.,]\d+)?)\s*" + _UNIT_RE + r"(?!\w)", re.IGNORECASE)
_BARE_UNIT_RE = re.compile(r"\(\s*" + _UNIT_RE + r"\s*\)", re.IGNORECASE)


def parse_vn_number(text):
    """'13,570,000' → 13570000; '1,631' → 1631; '' / '_' / 'Liên hệ' → None.

    Dấu phẩy là phân cách hàng nghìn (cách các nguồn còn dùng). Dấu chấm giữ là thập phân.
    """
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return float(text)
    s = text.strip().replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


def qty_luong_from_name(name):
    """Khối lượng sản phẩm (đơn vị lượng) đọc từ tên, hoặc None nếu không có.

    '... - 5 lượng' → 5; '1 KG (1000 GRAM)' → 26.67; '0,5 KG' → 13.33; 'xu 1 chỉ' → 0.1;
    '(gram)' → 1 gram; '(lượng)' → 1 lượng.
    """
    m = _QTY_RE.search(name)
    if m:
        return float(m.group(1).replace(",", ".")) * _LUONG_PER_UNIT[m.group(2).lower()]
    m = _BARE_UNIT_RE.search(name)
    if m:
        return _LUONG_PER_UNIT[m.group(1).lower()]
    return None


def per_luong(total_vnd, qty_luong):
    """Giá cho cả sản phẩm → VND/lượng."""
    if total_vnd is None or not qty_luong:
        return None
    return round(total_vnd / qty_luong)


def usd_oz_to_vnd_luong(usd_per_oz, vnd_per_usd):
    return round(usd_per_oz * vnd_per_usd * GRAM_PER_LUONG / GRAM_PER_OZ)
