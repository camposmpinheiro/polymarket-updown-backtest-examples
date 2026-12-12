"""How the markets settle: Chainlink TWAP at the close versus the price to beat.

Each Up/Down market resolves UP when the settlement price at the close is at or
above the price to beat (the TWAP at the open). The markets table has the
official numbers; chainlink_prices has the stream we recorded. This compares
them for every BTC 5-minute market of the day.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pandas as pd

from updown import fetch

ASSET, TF = "btc", "5m"

markets = pd.read_parquet(fetch("markets"))
markets = markets[(markets.asset == ASSET) & (markets.timeframe == TF)].sort_values("close_ts")
cl = pd.read_parquet(fetch("chainlink_prices", asset=ASSET), columns=["price_ts", "spot", "twap30", "twap60"])
cl = cl.sort_values("price_ts").drop_duplicates("price_ts", keep="last")

# The recorded TWAP in force at each close (the lookback the market uses).
at_close = pd.merge_asof(markets, cl, left_on="close_ts", right_on="price_ts", direction="backward")
lookback = at_close.twap_lookback_s.fillna(60).astype(int)
at_close["recorded"] = at_close.twap30.where(lookback == 30, at_close.twap60)
at_close["diff"] = at_close.recorded - at_close.final_price
at_close["recorded_winner"] = (at_close.recorded >= at_close.price_to_beat).map({True: "UP", False: "DOWN"})

n = len(at_close)
print(f"{n} {ASSET.upper()} {TF} markets")
print(f"UP won {(at_close.winner == 'UP').mean():.1%} of them")
print(f"recorded TWAP vs official final price: median |diff| ${at_close['diff'].abs().median():.2f}, "
      f"max ${at_close['diff'].abs().max():.2f}")
print(f"winner from the recorded stream = official winner in {(at_close.recorded_winner == at_close.winner).mean():.1%}")
close_calls = at_close[(at_close.final_price - at_close.price_to_beat).abs() < 5]
print(f"{len(close_calls)} markets settled within $5 of the price to beat")
