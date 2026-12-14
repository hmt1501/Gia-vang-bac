from giavang import pipeline
from giavang.core import record


def rec(name, buy, sell, at="2026-11-30 09:00:00", src="PNJ", code=""):
    r = record(src, name, "gold", buy, sell, "", at)
    r["product_code"] = code
    return r


def test_mapping_matches_case_and_spaces():
    recs = pipeline.apply_mapping([rec("VÀNG  MIẾNG SJC", 1, 2), rec("Lạ", 1, 2)],
                                  [{"source": "PNJ", "product_raw": "vàng miếng sjc", "product_code": "SJC_BAR"}])
    assert [r["product_code"] for r in recs] == ["SJC_BAR", ""]


def test_dedupe_names():
    recs = pipeline.dedupe_names([rec("A", 1, 2), rec("A", 1, 3), rec("A", 1, 4, src="DOJI")])
    assert [r["product_raw"] for r in recs] == ["A", "A #2", "A"]


def test_merge_first_run_logs_everything():
    log, latest, dev = pipeline.merge([rec("A", 100, 110)], [], "2026-11-30")
    assert len(log) == 1 and dev == []
    assert latest[0]["spread"] == 10 and latest[0]["prev_day_sell"] is None


def test_merge_skips_unchanged_and_logs_changed():
    _, latest, _ = pipeline.merge([rec("A", 100, 110), rec("B", 200, 210)], [], "2026-11-30")
    log, latest2, _ = pipeline.merge([rec("A", 100, 110, "2026-11-30 09:30:00"),
                                      rec("B", 201, 210, "2026-11-30 09:30:00")], latest, "2026-11-30")
    assert [row["product_raw"] for row in log] == ["B"]
    assert len(latest2) == 2


def test_merge_values_read_back_from_db_as_floats():
    old = [{"source": "PNJ", "product_raw": "A", "buy_price": 100.0, "sell_price": 110.0,
            "fetched_at": "2026-11-30 09:00:00", "prev_day_buy": "", "prev_day_sell": ""}]
    log, _, _ = pipeline.merge([rec("A", 100, 110)], old, "2026-11-30")
    assert log == []


def test_prev_day_rolls_over_on_first_run_of_new_day():
    _, day1, _ = pipeline.merge([rec("A", 100, 110, "2026-11-30 17:30:00")], [], "2026-11-30")
    _, day2, _ = pipeline.merge([rec("A", 102, 113, "2026-12-01 08:00:00")], day1, "2026-12-01")
    assert (day2[0]["prev_day_buy"], day2[0]["prev_day_sell"]) == (100, 110)
    assert day2[0]["change_sell"] == 3 and day2[0]["change_sell_pct"] == round(3 / 110, 4)
    # lần chạy sau trong cùng ngày giữ nguyên giá tham chiếu hôm qua
    _, day2b, _ = pipeline.merge([rec("A", 104, 115, "2026-12-01 08:30:00")], day2, "2026-12-01")
    assert day2b[0]["prev_day_sell"] == 110 and day2b[0]["change_sell"] == 5


def test_latest_keeps_products_missing_from_this_run():
    _, latest, _ = pipeline.merge([rec("A", 1, 2), rec("X", 1, 2, src="DOJI")], [], "2026-11-30")
    _, latest2, _ = pipeline.merge([rec("A", 1, 2)], latest, "2026-11-30")
    assert {r["product_raw"] for r in latest2} == {"A", "X"}


def test_deviation_over_5_percent_reported_once():
    _, latest, _ = pipeline.merge([rec("A", 100_000, 110_000)], [], "2026-11-30")
    _, latest, dev = pipeline.merge([rec("A", 100_000, 120_000)], latest, "2026-11-30")
    assert len(dev) == 1 and "bán" in dev[0]
    _, _, dev2 = pipeline.merge([rec("A", 100_000, 120_000)], latest, "2026-11-30")
    assert dev2 == []  # giá mới đã thành mốc → không gửi lại
    _, _, small = pipeline.merge([rec("A", 104_000, 120_000)], latest, "2026-11-30")
    assert small == []


def test_failures_alert_once_after_three_and_reset_on_success():
    state = {}
    assert pipeline.update_failures(state, {"DOJI": (0, "Timeout")}) == []
    assert pipeline.update_failures(state, {"DOJI": (0, None)}) == []
    third = pipeline.update_failures(state, {"DOJI": (0, "Timeout")})
    assert len(third) == 1 and "3 lần" in third[0]
    assert pipeline.update_failures(state, {"DOJI": (0, "Timeout")}) == []  # không lặp lại
    assert pipeline.update_failures(state, {"DOJI": (14, None)}) == []
    assert state["fail:DOJI"] == 0 and state["alerted:DOJI"] == 0
    for _ in range(2):
        pipeline.update_failures(state, {"DOJI": (0, "x")})
    assert len(pipeline.update_failures(state, {"DOJI": (0, "x")})) == 1  # sự cố mới → email mới


def test_daily_row_uses_source_priority_and_gaps():
    at = {"fetched_at": "2026-11-30 17:00:00"}
    latest = [dict(r, **at) for r in [
        {"source": "PNJ", "product_code": "SJC_BAR", "sell_price": 135_700_000},
        {"source": "DOJI", "product_code": "SJC_BAR", "sell_price": 135_600_000},
        {"source": "PNJ", "product_code": "RING_9999", "sell_price": 133_700_000},
        {"source": "PHUQUY", "product_code": "SILVER_BAR_999", "sell_price": 1_590_000},
        {"source": "WORLD", "product_code": "XAU_VND", "sell_price": 115_000_000},
        {"source": "WORLD", "product_code": "XAG_VND", "sell_price": 1_385_000},
    ]]
    row = pipeline.daily_row(latest, "2026-11-30")
    assert row["sjc_bar"] == 135_600_000  # DOJI đứng trước PNJ
    assert row["ring_9999"] == 133_700_000  # DOJI không có → PNJ
    assert row["gap_gold"] == 20_600_000 and row["gap_silver"] == 205_000


def test_daily_row_blank_when_missing():
    row = pipeline.daily_row([], "2026-11-30")
    assert row["sjc_bar"] is None and row["gap_gold"] is None


def test_daily_row_prefers_sjc_then_phuquy():
    at = "2026-12-01 10:00:00"
    latest = [{"source": "DOJI", "product_code": "SJC_BAR", "sell_price": 135_600_000, "fetched_at": at},
              {"source": "PHUQUY", "product_code": "SJC_BAR", "sell_price": 135_700_000, "fetched_at": at}]
    assert pipeline.daily_row(latest, "2026-12-01")["sjc_bar"] == 135_700_000
    latest.append({"source": "SJC", "product_code": "SJC_BAR", "sell_price": 135_800_000, "fetched_at": at})
    assert pipeline.daily_row(latest, "2026-12-01")["sjc_bar"] == 135_800_000


def test_daily_row_skips_stale_source():
    latest = [{"source": "SJC", "product_code": "SJC_BAR", "sell_price": 130_000_000, "fetched_at": "2026-11-28 17:00:00"},
              {"source": "PHUQUY", "product_code": "SJC_BAR", "sell_price": 135_700_000, "fetched_at": "2026-12-01 10:00:00"}]
    assert pipeline.daily_row(latest, "2026-12-01")["sjc_bar"] == 135_700_000  # SJC lỗi từ 28/11 → không dùng giá cũ
