"""Rebuild the full order book at any millisecond from book_l2.

Applies the level changes of one BTC 5-minute market up to one minute after the
open and prints the best five levels of each outcome next to the 100 ms grid at
the same instant (both use our receive clock, so they should agree).
"""

import calendar
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pandas as pd
import pyarrow.parquet as pq

from updown import SAMPLE_DAY, fetch, utc

ASSET, TF, LEVELS = "btc", "5m", 5

markets = pd.read_parquet(fetch("markets"))
noon = calendar.timegm(time.strptime(SAMPLE_DAY + " 12:00", "%Y-%m-%d %H:%M"))
m = markets[(markets.asset == ASSET) & (markets.timeframe == TF) & (markets.open_ts == noon)].iloc[0]
t = int(m.open_ts) * 1000 + 60_000  # one minute after the open (a multiple of 100 ms)
print(f"{m.slug}: book at {utc(t / 1000)} UTC\n")

# book_l2: apply rows in order. reset=True starts a full book (clear first),
# size=0 removes a level, any other size sets it.
l2 = pq.read_table(
    fetch("book_l2", asset=ASSET, timeframe=TF),
    columns=["recv_ms", "slug", "outcome", "reset", "side", "price", "size"],
    filters=[("slug", "=", m.slug), ("recv_ms", "<=", t)],
).to_pandas()
book = {"UP": {"bid": {}, "ask": {}}, "DOWN": {"bid": {}, "ask": {}}}
for r in l2.itertuples(index=False):
    b = book[r.outcome]
    if r.reset:
        b["bid"].clear()
        b["ask"].clear()
    if r.side is None:
        continue
    if r.size == 0:
        b[r.side].pop(r.price, None)
    else:
        b[r.side][r.price] = r.size
print(f"applied {len(l2):,} book_l2 rows\n")

# The grid row in force at t is the last one at or before t.
grid = pq.read_table(
    fetch("book_snapshot_10_100ms", asset=ASSET, timeframe=TF),
    filters=[("slug", "=", m.slug), ("ts_ms", "<=", t)],
).to_pandas()


def _eq(a, b):
    """same level (price and size), treating missing levels as equal"""
    if a[0] is None or pd.isna(a[0]):
        return b[0] is None or pd.isna(b[0])
    return a[0] == b[0] and abs(a[1] - b[1]) < 1e-9


for outcome in ("UP", "DOWN"):
    g = grid[grid.outcome == outcome].sort_values("ts_ms").iloc[-1]
    bids = sorted(book[outcome]["bid"].items(), reverse=True)[:LEVELS]
    asks = sorted(book[outcome]["ask"].items())[:LEVELS]
    print(f"{outcome:<6}{'rebuilt bid':<18}{'grid bid':<18}|  {'rebuilt ask':<18}grid ask")
    same = True
    for i in range(LEVELS):
        rb = bids[i] if i < len(bids) else (None, None)
        ra = asks[i] if i < len(asks) else (None, None)
        gb = (g[f"bid_price_{i + 1}"], g[f"bid_size_{i + 1}"])
        ga = (g[f"ask_price_{i + 1}"], g[f"ask_size_{i + 1}"])
        same = same and _eq(rb, gb) and _eq(ra, ga)

        def fmt(p, s):
            return "      -       " if p is None or pd.isna(p) else f"{p:.3f} x {s:>8.1f}"

        print(f"      {fmt(*rb)}  {fmt(*gb)}  |  {fmt(*ra)}  {fmt(*ga)}")
    print(f"  rebuilt book matches the grid: {same}\n")
