"""python -m giavang run | dry-run | backfill | backfill-dry"""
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

    from . import db  # import trễ để dry-run không cần credential

    records = pipeline.apply_mapping(records, db.select("mapping"))
    log_rows, latest, deviations = pipeline.merge(records, db.select("latest"), today)
    state = {r["key"]: r["value"] for r in db.select("state")}
    failures = pipeline.update_failures(state, per_source)

    db.insert("price_log", log_rows)
    db.insert("latest", latest, upsert=True)
    db.insert("daily", [pipeline.daily_row(latest, today)], upsert=True)
    errors = "; ".join(f"{s}: {e}" for s, (_, e) in per_source.items() if e)
    db.insert("run_log", [{"run_at": fetched_at, "duration_s": round(time.time() - t0, 1),
                           "records": len(records),
                           "per_source": ", ".join(f"{s}={n}" for s, (n, _) in per_source.items()),
                           "errors": errors or None}])
    db.insert("state", [{"key": k, "value": v} for k, v in state.items()], upsert=True)

    if failures:
        alerts.send("Nguồn lỗi hoặc rỗng liên tiếp", failures)
    if deviations:
        alerts.send("Giá lệch bất thường (nghi parse sai)", deviations)
    print(f"{fetched_at}: {len(records)} bản ghi, {len(log_rows)} dòng mới vào price_log"
          + (f"; lỗi: {errors}" if errors else ""))


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    if cmd == "dry-run":
        run(dry=True)
    elif cmd in ("backfill", "backfill-dry"):
        from . import backfill
        backfill.run(dry=cmd == "backfill-dry")
    elif cmd == "run":
        run()
    else:
        sys.exit(f"Lệnh không hợp lệ: {cmd}. Dùng: run | dry-run | backfill | backfill-dry")


if __name__ == "__main__":
    main()
