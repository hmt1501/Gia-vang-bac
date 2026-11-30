"""Đọc/ghi Google Sheets qua gspread + service account."""
import json
import os

import gspread

from .core import FIELDS
from .pipeline import DAILY_FIELDS, LATEST_FIELDS

SHEETS = {
    "Dashboard": None,
    "Latest": LATEST_FIELDS,
    "PriceLog": FIELDS,
    "Daily": DAILY_FIELDS,
    "RunLog": ["run_at", "duration_s", "records", "per_source", "errors"],
    "Mapping": ["source", "product_raw", "product_code"],
    "State": ["key", "value"],
}
PRICE_COLS = {"buy_price", "sell_price", "spread", "prev_day_buy", "prev_day_sell", "change_buy",
              "change_sell", "sjc_bar", "ring_9999", "silver_999", "xau_vnd", "xag_vnd", "gap_gold", "gap_silver"}

# Ánh xạ ban đầu (chỉ ghi khi sheet Mapping còn trống). Sửa/thêm trực tiếp trên sheet.
MAPPING_SEED = [
    ("PNJ", "Vàng miếng SJC 999.9", "SJC_BAR"),
    ("PNJ", "Nhẫn Trơn PNJ 999.9", "RING_9999"),
    ("PNJ", "Vàng nữ trang 999.9", "JEWELRY_9999"),
    ("PHUQUY", "Vàng miếng SJC", "SJC_BAR"),
    ("PHUQUY", "Nhẫn tròn Phú Quý 999.9", "RING_9999"),
    ("PHUQUY", "Vàng trang sức 999.9", "JEWELRY_9999"),
    ("PHUQUY", "BẠC MIẾNG PHÚ QUÝ 999 1 LƯỢNG", "SILVER_BAR_999"),
    ("PHUQUY", "BẠC THỎI PHÚ QUÝ 999 1KILO", "SILVER_BAR_999_KG"),
    ("DOJI", "VÀNG MIẾNG SJC", "SJC_BAR"),
    ("DOJI", "NHẪN TRÒN 9999 HƯNG THỊNH VƯỢNG", "RING_9999"),
    ("DOJI", "NỮ TRANG 9999", "JEWELRY_9999"),
    ("DOJI", "BẠC DOJI 99.9 - 1 LƯỢNG", "SILVER_BAR_999"),
    ("ANCARAT", "NHÓM BẠC TÍCH TRỮ ĐANG PHÁT HÀNH | Ngân Long Quảng Tiến 999 - 1 lượng", "SILVER_BAR_999"),
    ("ANCARAT", "NHÓM BẠC TÍCH TRỮ ĐANG PHÁT HÀNH | Ngân Long Quảng Tiến 999 - 1 Kilo", "SILVER_BAR_999_KG"),
    ("WORLD", "XAU spot × VCB USD sell", "XAU_VND"),
    ("WORLD", "XAG spot × VCB USD sell", "XAG_VND"),
]

# Biểu đồ trên Dashboard: (tiêu đề, các cột của Daily)
CHARTS = [
    ("Vàng: SJC miếng, nhẫn 9999, thế giới quy đổi (VND/lượng)", ["sjc_bar", "ring_9999", "xau_vnd"]),
    ("Bạc 999 và thế giới quy đổi (VND/lượng)", ["silver_999", "xag_vnd"]),
    ("Chênh lệch vàng miếng SJC − thế giới (VND/lượng)", ["gap_gold"]),
    ("Chênh lệch bạc − thế giới (VND/lượng)", ["gap_silver"]),
]


def open_book():
    """Cần biến môi trường GOOGLE_SERVICE_ACCOUNT_JSON (nội dung file JSON) và SHEET_ID."""
    creds = json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"])
    return gspread.service_account_from_dict(creds).open_by_key(os.environ["SHEET_ID"])


def setup(book):
    """Tạo sheet/header/định dạng/biểu đồ còn thiếu. Chạy lại nhiều lần không ghi đè dữ liệu."""
    existing = {ws.title: ws for ws in book.worksheets()}
    for title, header in SHEETS.items():
        ws = existing.get(title) or book.add_worksheet(title, rows=1000, cols=max(len(header or []), 10))
        if header and not ws.row_values(1):
            ws.update([header], "A1", value_input_option="RAW")
            ws.freeze(rows=1)
            ws.format(f"A1:{gspread.utils.rowcol_to_a1(1, len(header))}", {"textFormat": {"bold": True}})
            for i, col in enumerate(header, start=1):
                letter = gspread.utils.rowcol_to_a1(1, i).rstrip("1")
                if col in PRICE_COLS:
                    ws.format(f"{letter}2:{letter}", {"numberFormat": {"type": "NUMBER", "pattern": "#,##0"}})
                elif col == "change_sell_pct":
                    ws.format(f"{letter}2:{letter}", {"numberFormat": {"type": "PERCENT", "pattern": "0.00%"}})
    mapping = book.worksheet("Mapping")
    if len(mapping.get_all_values()) <= 1:
        mapping.append_rows([list(r) for r in MAPPING_SEED], value_input_option="RAW")
    _ensure_charts(book)
    default = existing.get("Sheet1") or existing.get("Trang tính1")
    if default and len(default.get_all_values()) == 0:
        book.del_worksheet(default)


def _ensure_charts(book):
    dash, daily = book.worksheet("Dashboard"), book.worksheet("Daily")
    meta = book.fetch_sheet_metadata({"fields": "sheets(properties.sheetId,charts.chartId)"})
    if any(s.get("charts") for s in meta["sheets"] if s["properties"]["sheetId"] == dash.id):
        return

    def col_range(name):
        i = DAILY_FIELDS.index(name)
        return {"sourceRange": {"sources": [{"sheetId": daily.id, "startRowIndex": 0, "endRowIndex": 2000,
                                             "startColumnIndex": i, "endColumnIndex": i + 1}]}}

    requests = []
    for n, (title, cols) in enumerate(CHARTS):
        requests.append({"addChart": {"chart": {
            "spec": {"title": title, "basicChart": {
                "chartType": "LINE", "legendPosition": "BOTTOM_LEGEND", "headerCount": 1,
                "domains": [{"domain": col_range("date")}],
                "series": [{"series": col_range(c), "targetAxis": "LEFT_AXIS"} for c in cols]}},
            "position": {"overlayPosition": {
                "anchorCell": {"sheetId": dash.id, "rowIndex": (n // 2) * 22, "columnIndex": (n % 2) * 8},
                "widthPixels": 640, "heightPixels": 400}}}}})
    book.batch_update({"requests": requests})


def read_records(book, title):
    return book.worksheet(title).get_all_records(value_render_option="UNFORMATTED_VALUE")


def append(book, title, rows):
    if rows:
        book.worksheet(title).append_rows(rows, value_input_option="RAW")


def write_latest(book, rows):
    ws = book.worksheet("Latest")
    values = [LATEST_FIELDS] + [[r.get(f) if r.get(f) is not None else "" for f in LATEST_FIELDS] for r in rows]
    ws.batch_clear(["A2:Z"])
    ws.update(values, "A1", value_input_option="RAW")


def upsert_daily(book, row):
    ws = book.worksheet("Daily")
    dates = ws.col_values(1)
    if row[0] in dates:
        r = dates.index(row[0]) + 1
        ws.update([row], f"A{r}", value_input_option="RAW")
    else:
        ws.append_rows([row], value_input_option="RAW")


def read_state(book):
    return {r["key"]: r["value"] for r in read_records(book, "State")}


def write_state(book, state):
    ws = book.worksheet("State")
    ws.batch_clear(["A2:B"])
    if state:
        ws.update([[k, v] for k, v in sorted(state.items())], "A2", value_input_option="RAW")
