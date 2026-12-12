"""A toy backtest: buy the favourite late, hold to settlement.

For every BTC 5-minute market of the day, look at the book SECONDS_BEFORE the
close. If one outcome's best ask is between MIN_ASK and MAX_ASK, buy it for
STAKE dollars by walking the best ask levels, pay the taker fee and hold
until the market settles.

This is an example of how to use the data, not a strategy: it ignores latency
and queue position, assumes our order does not move the book and tests one day.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pandas as pd
import pyarrow.parquet as pq

from updown import fetch, utc

ASSET, TF = "btc", "5m"
SECONDS_BEFORE = 60
MIN_ASK, MAX_ASK = 0.80, 0.95
STAKE = 10.0  # dollars per trade
LEVELS = 5  # ask levels to walk (the grid has 10)


def taker_fee_shares(shares: float, price: float, m) -> float:
    """Polymarket's taker fee, charged in shares on a buy: shares * rate * (p * (1 - p)) ** exponent."""
    if pd.isna(m.fee_rate) or not m.fee_rate:
        return 0.0
    return shares * m.fee_rate * (price * (1.0 - price)) ** m.fee_exponent


def buy(row, stake: float):
    """Walk the asks of a grid row; returns (shares, dollars spent, average price)."""
    shares = spent = 0.0
    for i in range(1, LEVELS + 1):
        p, s = row[f"ask_price_{i}"], row[f"ask_size_{i}"]
        if pd.isna(p) or p > MAX_ASK:
            break
        take = min(s, (stake - spent) / p)
        shares += take
        spent += take * p
        if spent >= stake - 1e-9:
            break
    return shares, spent, (spent / shares if shares else float("nan"))


markets = pd.read_parquet(fetch("markets"))
markets = markets[(markets.asset == ASSET) & (markets.timeframe == TF)].sort_values("open_ts")

# Read only the 2 minutes before each decision and the first LEVELS ask levels,
# instead of the whole day (the grid of a busy market is millions of rows).
decide = {m.slug: int(m.close_ts) * 1000 - SECONDS_BEFORE * 1000 for m in markets.itertuples(index=False)}
windows = [[("ts_ms", ">", t - 120_000), ("ts_ms", "<=", t)] for t in decide.values()]
cols = ["ts_ms", "slug", "outcome"] + [f"ask_{k}_{i}" for i in range(1, LEVELS + 1) for k in ("price", "size")]
grid = pq.read_table(fetch("book_snapshot_10_100ms", asset=ASSET, timeframe=TF), columns=cols, filters=windows).to_pandas()
grid = grid[grid.ts_ms <= grid.slug.map(decide)]  # each market only up to its own decision time
# the row in force at the decision time is the last one at or before it (rows are only written on changes)
last = grid.sort_values("ts_ms").groupby(["slug", "outcome"]).tail(1).set_index(["slug", "outcome"])

trades = []
for m in markets.itertuples(index=False):
    for outcome in ("UP", "DOWN"):
        if (m.slug, outcome) not in last.index:
            continue  # no change in the 2 minutes before: skip
        row = last.loc[(m.slug, outcome)]
        if MIN_ASK <= row.ask_price_1 <= MAX_ASK:
            shares, spent, avg = buy(row, STAKE)
            fee = taker_fee_shares(shares, avg, m)
            kept = shares - fee
            payout = kept if m.winner == outcome else 0.0
            trades.append(
                {"open": utc(m.open_ts)[11:16], "slug": m.slug, "bought": outcome, "avg_price": round(avg, 3),
                 "shares": round(kept, 2), "spent": round(spent, 2), "winner": m.winner, "pnl": round(payout - spent, 2)}
            )
            break  # at most one side per market

res = pd.DataFrame(trades)
print(f"{len(markets)} markets, {len(res)} trades "
      f"(ask between {MIN_ASK} and {MAX_ASK}, {SECONDS_BEFORE} s before the close, ${STAKE:.0f} each)\n")
if len(res):
    print(res[res.pnl < 0].to_string(index=False) if (res.pnl < 0).any() else "no losing trades")
    print(f"\nwin rate {(res.pnl > 0).mean():.1%}   spent ${res.spent.sum():,.2f}   pnl ${res.pnl.sum():+,.2f}"
          f"   return {res.pnl.sum() / res.spent.sum():+.2%}")
