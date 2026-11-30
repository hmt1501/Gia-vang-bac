import pytest

from giavang.units import parse_vn_number, per_luong, qty_luong_from_name, usd_oz_to_vnd_luong


@pytest.mark.parametrize("text,expected", [
    ("13,570,000", 13570000), ("1,631", 1631), ("41305.634", 41305.634), (13570, 13570),
    ("", None), ("_", None), ("Liên hệ", None), (None, None),
])
def test_parse_vn_number(text, expected):
    assert parse_vn_number(text) == expected


@pytest.mark.parametrize("name,luong", [
    ("Ngân Long Quảng Tiến 999 - 1 lượng", 1),
    ("BẠC DOJI 99.9 - 5 LƯỢNG", 5),
    ("Thỏi bạc Ngân Bảo Tài Phú 999 - 1 Kilo", 1000 / 37.5),
    ("BẠC THỎI PHÚ QUÝ 999 1KILO", 1000 / 37.5),
    ("BẠC THỎI RỒNG THĂNG LONG Ag 999 0,5 KG (500 GRAM)", 500 / 37.5),
    ("Đông Sơn Tụ Bảo 999 - 1000 gram (20,000 bản)", 1000 / 37.5),
    ("12 con giáp 999 - xu 1 chỉ", 0.1),
    ("Father's Day 999 - miếng 5 chỉ (500 bản)", 0.5),
    ("Phật Quang Phổ Chiếu .999 antique silver coin - 1 oz (5,000 bản)", 31.1034768 / 37.5),
    ("Bạc trang sức 999 (gram)", 1 / 37.5),
    ("Bạc thương hiệu khác 999 (lượng)", 1),
])
def test_qty_from_name(name, luong):
    assert qty_luong_from_name(name) == pytest.approx(luong)


@pytest.mark.parametrize("name", ["Ngân Bảo Tích Tài .999 Silver", "BẠC 999 (MIẾNG - THANH - THỎI)",
                                  "Con Rồng Cháu Tiên (20,000 bản)"])
def test_qty_unknown(name):
    assert qty_luong_from_name(name) is None


def test_per_luong():
    assert per_luong(7_835_000, 5) == 1_567_000
    assert per_luong(41_733_000, 1000 / 37.5) == 1_564_988
    assert per_luong(None, 5) is None
    assert per_luong(100, None) is None


def test_usd_oz_to_vnd_luong():
    # 1 oz = 31.1034768 g, 1 lượng = 37.5 g
    assert usd_oz_to_vnd_luong(3683.37, 26030) == round(3683.37 * 26030 * 37.5 / 31.1034768)
    assert usd_oz_to_vnd_luong(1, 1) == 1  # 1.2057 → làm tròn
