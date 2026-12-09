"""Step 2 - the live feed. Inserts new orders into fact_sales every few seconds.

    python src/live_stream.py                    # a batch every 5s, demand x120 so you can see movement
    python src/live_stream.py --interval 2 --speed 300
    python src/live_stream.py --speed 1          # true-to-life volume (slow!)
    python src/live_stream.py --flash-sale       # 2.5x demand + deep discounts -> triggers alerts
    python src/live_stream.py --max-batches 20   # stop after 20 batches (handy for tests)

Leave this running in one terminal while Power BI auto-refreshes against the database.
Timestamps are real wall-clock time (converted to head-office Sydney time); only the VOLUME is sped up.
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config  # noqa: E402
import db  # noqa: E402
import reference_data as ref  # noqa: E402
from simulator import SYD, Simulator, load_benchmarks  # noqa: E402
from sqlalchemy import text  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--interval", type=float, default=5.0, help="seconds between batches")
    ap.add_argument("--speed", type=float, default=120.0, help="demand multiplier (1 = realistic volume)")
    ap.add_argument("--max-batches", type=int, default=0, help="0 = run until Ctrl+C")
    ap.add_argument("--flash-sale", action="store_true")
    ap.add_argument("--seed", type=int, default=None)
    args = ap.parse_args()

    engine = db.get_engine()
    started = datetime.now()
    with engine.connect() as conn:
        n_prod = conn.execute(text("SELECT COUNT(*) FROM dim_product")).scalar()
        max_id = conn.execute(text("SELECT COALESCE(MAX(order_id), 0) FROM fact_sales")).scalar()
    if not n_prod:
        sys.exit("Database is empty - run  python src/build_database.py  first.")

    sim = Simulator(ref.build_products(), ref.build_stores(), ref.build_states(),
                    load_benchmarks(engine), seed=args.seed, daily_orders=config.DAILY_NETWORK_ORDERS)
    sim.next_order_id = int(max_id) + 1
    sim.flash_sale = args.flash_sale
    events = ref.trading_events(datetime.now().year - 1, datetime.now().year + 1)

    print(f"Streaming to {engine.url.render_as_string(hide_password=True)}  "
          f"(batch every {args.interval:g}s, demand x{args.speed:g}{', FLASH SALE' if args.flash_sale else ''}). Ctrl+C to stop.")
    tot_orders = tot_lines = tot_sales = alerts = batches = 0
    try:
        while True:
            t_start = time.time()
            lines = sim.generate_batch(datetime.now(timezone.utc), args.interval, args.speed, events)
            if lines:
                with engine.begin() as conn:
                    conn.execute(db.fact_sales.insert(), lines)
            orders = len({ln["order_id"] for ln in lines})
            sales = sum(ln["line_total_inc_gst"] for ln in lines)
            a = sum(1 for ln in lines if ln["discount_pct"] >= 40)
            tot_orders += orders
            tot_lines += len(lines)
            tot_sales += sales
            alerts += a
            batches += 1
            print(f"[{datetime.now(SYD):%H:%M:%S} Sydney] +{orders:>3} orders  +${sales:>9,.0f}   "
                  f"session: {tot_orders:,} orders  ${tot_sales:,.0f}  deep-discount lines: {alerts}")
            if args.max_batches and batches >= args.max_batches:
                break
            time.sleep(max(0.0, args.interval - (time.time() - t_start)))
    except KeyboardInterrupt:
        print("\nStopped.")
    db.log_run(engine, "live_stream", started, "ok", tot_lines, 0,
               f"batches={batches} speed={args.speed} flash={args.flash_sale}")


if __name__ == "__main__":
    main()