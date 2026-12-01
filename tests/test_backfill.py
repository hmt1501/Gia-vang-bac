from pathlib import Path

from giavang import backfill

FIX = Path(__file__).parent.parent / "fixtures"


def read(name):
    return (FIX / name).read_text(encoding="utf-8")


def test_pq_day_includes_silver_and_converts_per_chi():
    recs = backfill.parse_pq_day(read("phuquy_xemlai_2026-01-02.html"), "2026-01-02")
    m = {r["product_raw"]: r for r in recs}
    assert (m["Vàng miếng SJC"]["buy_price"], m["Vàng miếng SJC"]["sell_price"]) == (150_800_000, 152_800_000)
    silver = m["Bạc thỏi Phú Quý 999 (1Kilo, 10 lượng, 5 lượng, 1 lượng)"]
    assert silver["metal"] == "silver" and silver["sell_price"] == 2_893_000  # 289,300 VNĐ/chỉ
    assert all(r["fetched_at"] == "2026-01-02 23:59:00" for r in recs)


def test_pq_day_rejects_page_for_other_date():
    # Ngày chưa có dữ liệu → trang trả về giá của ngày khác
    assert backfill.parse_pq_day(read("phuquy_xemlai_2026-01-02.html"), "2026-01-03") == []


def test_vcb_and_yahoo():
    assert backfill.parse_vcb_usd_sell(read("vcb_2026-01-02.json")) == 26377.0
    gc = backfill.parse_yahoo_closes(read("yahoo_gc.json"))
    assert gc["2025-12-02"] > 1000
    # Thứ Bảy không có phiên → lấy phiên gần nhất trước đó
    sat = "2026-01-03"
    assert sat not in gc and backfill.last_on_or_before(gc, sat) == gc[max(k for k in gc if k < sat)]
    assert backfill.last_on_or_before(gc, "2000-01-01") is None


def test_build_dedupes_unchanged_days_and_makes_daily_rows():
    pq = backfill.parse_pq_day(read("phuquy_xemlai_2026-01-02.html"), "2026-01-02")
    world = backfill.world_records("2026-01-02", 4300.0, 70.0, 26377.0)
    day2 = [dict(r, fetched_at="2026-01-03 23:59:00") for r in pq + world]
    mapping = [{"source": "PHUQUY", "product_raw": "Vàng miếng SJC", "product_code": "SJC_BAR"},
               {"source": "PHUQUY", "product_raw": "Nhẫn tròn Phú Quý 999.9", "product_code": "RING_9999"}]
    mapping += [{"source": s, "product_raw": n, "product_code": c} for s, n, c in backfill.EXTRA_MAPPING]
    log, daily = backfill.build([("2026-01-02", pq + world), ("2026-01-03", day2)], mapping)
    assert len(log) == len(pq) + 2  # ngày 2 giá không đổi → không ghi thêm
    assert [d["date"] for d in daily] == ["2026-01-02", "2026-01-03"]
    d = daily[0]
    assert d["sjc_bar"] == 152_800_000 and d["silver_999"] == 2_893_000
    assert d["xau_vnd"] == round(4300 * 26377 * 37.5 / 31.1034768)
    assert d["gap_gold"] == d["sjc_bar"] - d["xau_vnd"]


def test_world_records_skip_missing():
    assert backfill.world_records("2026-01-02", None, 70.0, 26377.0)[0]["product_raw"] == backfill.XAG_NAME
    assert backfill.world_records("2026-01-02", 4300.0, 70.0, None) == []
