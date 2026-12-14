import json
from pathlib import Path

import pytest

from giavang.adapters import ancarat, doji, giavangorg, phuquy, pnj, world
from giavang.core import FIELDS

FIX = Path(__file__).parent.parent / "fixtures"


def read(name):
    return (FIX / name).read_text(encoding="utf-8")


def by_name(records):
    return {r["product_raw"]: r for r in records}


def check_schema(records, source):
    assert records, "adapter trả về rỗng"
    for r in records:
        assert list(r) == FIELDS
        assert r["source"] == source and r["unit"] == "VND/luong" and r["metal"] in ("gold", "silver")
        assert r["buy_price"] or r["sell_price"]
        for p in (r["buy_price"], r["sell_price"]):
            assert p is None or isinstance(p, int)


def test_pnj():
    recs = pnj.parse(read("pnj.json"), "2026-11-30 17:00:00")
    check_schema(recs, "PNJ")
    assert len(recs) == 20
    sjc = by_name(recs)["Vàng miếng SJC 999.9"]
    assert (sjc["buy_price"], sjc["sell_price"]) == (131_200_000, 135_700_000)  # 13120 nghìn/chỉ
    assert sjc["price_updated_at"] == "2026-11-30 13:20"
    assert by_name(recs)["Vàng nguyên liệu mua ngoài 99.99"]["sell_price"] is None


def test_phuquy():
    recs = phuquy.parse({"gold": read("phuquy_gold.html"), "silver": read("phuquy_silver.html"),
                         "silver_time": read("phuquy_silver_time.json")})
    check_schema(recs, "PHUQUY")
    m = by_name(recs)
    assert (m["Vàng miếng SJC"]["buy_price"], m["Vàng miếng SJC"]["sell_price"]) == (130_000_000, 135_700_000)
    assert m["Vàng miếng SJC"]["price_updated_at"] == "2026-11-30 16:44"
    assert m["Vàng 999.9 phi SJC"]["sell_price"] is None
    # bạc: tên đã giải mã entity, đơn vị lấy từ cột ĐƠN VỊ
    assert m["BẠC MIẾNG PHÚ QUÝ 999 1 LƯỢNG"]["sell_price"] == 1_590_000
    assert m["BẠC THỎI PHÚ QUÝ 999 1KILO"]["sell_price"] == round(42_399_894 * 37.5 / 1000)
    assert m["BẠC 999 (MIẾNG - THANH - THỎI)"]["sell_price"] is None
    # dòng bạc trên trang vàng (VNĐ/chỉ) bị bỏ qua
    assert not any("Bạc thỏi Phú Quý 999 (1Kilo" in n for n in m)
    assert sum(r["metal"] == "silver" for r in recs) == 5


def test_ancarat():
    recs = ancarat.parse(read("ancarat.html"))
    check_schema(recs, "ANCARAT")
    m = by_name(recs)
    one = m["NHÓM BẠC TÍCH TRỮ ĐANG PHÁT HÀNH | Ngân Long Quảng Tiến 999 - 1 lượng"]
    assert (one["buy_price"], one["sell_price"]) == (1_517_000, 1_565_000)  # BÁN RA đứng trước MUA VÀO
    five = m["NHÓM BẠC TÍCH TRỮ ĐANG PHÁT HÀNH | Ngân Long Quảng Tiến 999 - 5 lượng"]
    assert five["sell_price"] == 7_825_000 / 5
    assert not any("Ngân Bảo Tích Tài" in n for n in m)  # không có khối lượng
    assert not any("Set" in n or "combo" in n.lower() for n in m)
    assert len(m) == len(recs)  # tên đã kèm nhóm nên không trùng


def test_doji():
    recs = doji.parse(read("doji.html"))
    check_schema(recs, "DOJI")
    m = by_name(recs)
    assert (m["VÀNG MIẾNG SJC"]["buy_price"], m["VÀNG MIẾNG SJC"]["sell_price"]) == (131_200_000, 135_700_000)
    assert m["BẠC DOJI 99.9 - 5 LƯỢNG"]["sell_price"] == 1_701_000  # 8,505 nghìn / 5 lượng
    assert m["BẠC 999 (MIẾNG - THANH - THỎI)"]["buy_price"] == 1_591_000
    assert m["GIÁ NGUYÊN LIỆU 18K"]["sell_price"] is None
    assert "VÀNG" not in m  # bảng giá thế giới (USD/oz) bị loại
    assert len(recs) == 14 and m["VÀNG MIẾNG SJC"]["price_updated_at"] == "2026-11-30 16:58"


def test_doji_format_change_raises():
    with pytest.raises(ValueError):
        doji.parse("<table><tr><td>1</td><td>VÀNG</td><td>1</td><td>2</td></tr></table>")


def test_world():
    recs = world.parse({"xau": read("xau.json"), "xag": read("xag.json"), "vcb": read("vcb.xml")})
    check_schema(recs, "WORLD")
    rate = world.usd_vnd(read("vcb.xml"))
    assert rate == 26030
    xau = by_name(recs)["XAU spot × VCB USD sell"]
    usd_oz = json.loads(read("xau.json"))["price"]
    assert xau["sell_price"] == round(usd_oz * 26030 * 37.5 / 31.1034768)


def test_giavangorg_sjc_regions_rowspan():
    recs = giavangorg.parse(read("giavangorg_sjc.html"), "SJC", "2026-12-14 10:30:00")
    check_schema(recs, "SJC")
    m = by_name(recs)
    hcm = m["Vàng SJC 1L, 10L, 1KG | Hồ Chí Minh"]
    assert (hcm["buy_price"], hcm["sell_price"]) == (132_000_000, 136_000_000)  # 132.000 x1000đ/lượng
    assert hcm["price_updated_at"] == "2026-12-14 10:25"
    assert "Nữ trang 41,7% | Hồ Chí Minh" in m  # dòng rowspan giữ khu vực của dòng trên
    assert "Vàng SJC 1L, 10L, 1KG | Cà Mau" in m and len(recs) == 23


def test_giavangorg_group_column_and_per_chi_rows():
    m = by_name(giavangorg.parse(read("giavangorg_btmc.html"), "BTMC"))
    assert m["Vàng miếng 999.9 (24k) | Vàng SJC"]["sell_price"] == 136_000_000
    assert m["Đồng xu VRTL 0.1 999.9 (24k) | VRTL"]["sell_price"] == 135_800_000  # 13.580/chỉ → /lượng
    assert m["Vàng 999.9 (24k) | Vàng Thị Trường"]["sell_price"] is None


def test_giavangorg_three_columns_skips_silver():
    recs = giavangorg.parse(read("giavangorg_btmh.html"), "BTMH")
    check_schema(recs, "BTMH")
    m = by_name(recs)
    assert m["Vàng miếng SJC (Cty CP BTMH)"]["buy_price"] == 132_000_000
    assert not any("Bạc" in n for n in m)


def test_giavangorg_format_change_raises():
    with pytest.raises(ValueError):
        giavangorg.parse("<table><tr><td>A</td><td>1</td><td>2</td></tr></table>", "SJC")


def test_phuquy_gold_new_layout():
    m = by_name(phuquy.parse_gold(read("phuquy_gold_2026-12.html")))
    assert (m["Vàng miếng SJC"]["buy_price"], m["Vàng miếng SJC"]["sell_price"]) == (132_000_000, 136_000_000)
    assert m["Vàng miếng SJC"]["price_updated_at"] == "2026-12-14 10:26"
