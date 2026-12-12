"""Quickstart: one BTC 5-minute market, second by second.

Loads the market table and the 100 ms top-10 grid, picks the market that opened
at 12:00 UTC and prints the best bid/ask of both outcomes every 30 seconds.
"""

import calendar
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pandas as pd
import pyarrow.parquet as pq

from updown import SAMPLE_DAY, fetch, utc

ASSET, TF = "btc", "5m"

markets = pd.read_parquet(fetch("markets"))
noon = calendar.timegm(time.strptime(SAMPLE_DAY + " 12:00", "%Y-%m-%d %H:%M"))
m = markets[(markets.asset == ASSET) & (markets.timeframe == TF) & (markets.open_ts == noon)].iloc[0]
print(f"market   {m.slug}")
print(f"open     {utc(m.open_ts)} UTC   close {utc(m.close_ts)} UTC")
print(f"to beat  {m.price_to_beat:,.2f}   final {m.final_price:,.2f}   winner {m.winner}\n")

# Only the columns and the market we need: the file holds the whole day.
cols = ["ts_ms", "slug", "outcome", "bid_price_1", "bid_size_1", "ask_price_1", "ask_size_1"]
grid = pq.read_table(
    fetch("book_snapshot_10_100ms", asset=ASSET, timeframe=TF), columns=cols, filters=[("slug", "=", m.slug)]
).to_pandas()

# A grid row is written only when the top 10 changed: carry it forward.
every_30s = list(range(int(m.open_ts) * 1000 + 30_000, int(m.close_ts) * 1000, 30_000))
rows = []
for outcome in ("UP", "DOWN"):
    g = grid[grid.outcome == outcome].sort_values("ts_ms")
    at = pd.merge_asof(pd.DataFrame({"t": every_30s}), g, left_on="t", right_on="ts_ms", direction="backward")
    at["outcome"] = outcome
    rows.append(at)
view = pd.concat(rows).pivot(index="t", columns="outcome", values=["bid_price_1", "ask_price_1"])
view.index = [utc(t / 1000)[11:] for t in view.index]
view.columns = [f"{o} {c.split('_')[0]}" for c, o in view.columns]
print(view[["UP bid", "UP ask", "DOWN bid", "DOWN ask"]].to_string())
print(f"\n{len(grid):,} grid rows for this market (both outcomes)")
