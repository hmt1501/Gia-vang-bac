"""python -m giavang run | setup | dry-run"""
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from . import alerts, pipeline
from .adapters import ADAPTERS
from .core import now_vn


def collect(fetched_at):
    """Gọi mọi adapter song song. Adapter lỗi không làm hỏng các adapter khác."""
    def one(adapter):
        try:
            return adapter.SOURCE, adapter.parse(adapter.fetch(), fetched_at), None
        except Exception as e:  # noqa: BLE001 — ghi lỗi của từng nguồn vào RunLog
            return adapter.SOURCE, [], f"{type(e).__name__}: {e}"[:300]

    with ThreadPoolExecutor(max_workers=len(ADAPTERS)) as ex:
        return list(ex.map(one, ADAPTERS))


def run(dry=False):
    t0 = time.time()
    fetched_at = now_vn()
    today = fetched_at[:10]
    results = collect(fetched_at)
    records = pipeline.dedupe_names([r for _, recs, _ in results for r in recs])
    per_source = {src: (len(recs), err) for src, recs, err in results}

    if dry:
        for src, (n, err) in per_source.items():
            print(f"{src}: {n} bản ghi" + (f" — {err}" if err else ""))
        return

    from . import sheets  # import trễ để dry-run không cần gspread/credential

    book = sheets.open_book()
    records = pipeline.apply_mapping(records, sheets.read_records(book, "Mapping"))
    log_rows, latest, deviations = pipeline.merge(records, sheets.read_records(book, "Latest"), today)
    state = sheets.read_state(book)
    failures = pipeline.update_failures(state, per_source)

    sheets.append(book, "PriceLog", log_rows)
    sheets.write_latest(book, latest)
    sheets.upsert_daily(book, pipeline.daily_row(latest, today))
    errors = "; ".join(f"{s}: {e}" for s, (_, e) in per_source.items() if e)
    sheets.append(book, "RunLog", [[fetched_at, round(time.time() - t0, 1), len(records),
                                    ", ".join(f"{s}={n}" for s, (n, _) in per_source.items()), errors]])
    sheets.write_state(book, state)

    if failures:
        alerts.send("Nguồn lỗi hoặc rỗng liên tiếp", failures)
    if deviations:
        alerts.send("Giá lệch bất thường (nghi parse sai)", deviations)
    print(f"{fetched_at}: {len(records)} bản ghi, {len(log_rows)} dòng mới vào PriceLog"
          + (f"; lỗi: {errors}" if errors else ""))


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    if cmd == "setup":
        from . import sheets
        sheets.setup(sheets.open_book())
        print("setup xong")
    elif cmd == "dry-run":
        run(dry=True)
    elif cmd == "run":
        run()
    else:
        sys.exit(f"Lệnh không hợp lệ: {cmd}. Dùng: run | setup | dry-run")


if __name__ == "__main__":
    main()
