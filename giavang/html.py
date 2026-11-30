"""Đọc bảng HTML bằng regex — đủ cho các bảng giá render sẵn, không cần thêm dependency."""
import html
import re

_SCRIPT_RE = re.compile(r"<(script|style)\b[\s\S]*?</\1>", re.IGNORECASE)
_TR_RE = re.compile(r"<tr\b[\s\S]*?</tr>", re.IGNORECASE)
_CELL_RE = re.compile(r"<t[dh]\b[^>]*>([\s\S]*?)</t[dh]>", re.IGNORECASE)
_TAG_RE = re.compile(r"<[^>]+>")


def text(fragment):
    """Bỏ tag, giải mã entity (&#x1EA0; …), gộp khoảng trắng."""
    return re.sub(r"\s+", " ", html.unescape(_TAG_RE.sub(" ", fragment))).strip()


def table_rows(page):
    """Mọi <tr> trong trang → list ô (text). Bỏ dòng rỗng."""
    page = _SCRIPT_RE.sub("", page)
    rows = []
    for tr in _TR_RE.findall(page):
        cells = [text(c) for c in _CELL_RE.findall(tr)]
        if any(cells):
            rows.append(cells)
    return rows
