# Polymarket Up/Down backtest examples

Python examples for working with **historical order book data of Polymarket's crypto Up/Down markets** (BTC, ETH, SOL, XRP, DOGE, BNB and HYPE; 5-minute, 15-minute, hourly, 4-hour and daily markets): load the 100 ms top-10 grid, rebuild the full L2 book at any millisecond, check how markets settle on Chainlink, and run a small backtest with Polymarket's taker fee.

The data comes from [UpDown Archive](https://updownarchive.com) (our project), which records these markets around the clock since August 9, 2026 and publishes one Parquet file per dataset, asset, timeframe and UTC day. **The 1st day of every month is free** with an account, and every example here runs on the free day 2026-12-01.

## Quickstart

```bash
git clone https://github.com/camposmpinheiro/polymarket-updown-backtest-examples
cd polymarket-updown-backtest-examples
pip install -r requirements.txt

# free account at https://updownarchive.com, API key from the dashboard
export UDA_KEY=uda_...

python examples/01_quickstart.py
```

Files are downloaded once into `./data` (set `UDA_DATA_DIR` to use another folder, for example one you already downloaded) with the same layout as the API.

## Examples

| Script | What it shows |
|---|---|
| [`01_quickstart.py`](examples/01_quickstart.py) | One BTC 5-minute market: best bid/ask of Up and Down every 30 s, from the 100 ms grid |
| [`02_rebuild_book.py`](examples/02_rebuild_book.py) | Rebuild the full order book from every level change (`book_l2`) and check it against the grid |
| [`03_settlement.py`](examples/03_settlement.py) | Chainlink TWAP at the close versus the price to beat, for every BTC 5-minute market of the day |
| [`04_toy_backtest.py`](examples/04_toy_backtest.py) | Buy the favourite 60 s before the close, walk the asks, pay the taker fee, hold to settlement |

## What the output looks like

`01_quickstart.py`, the BTC 5-minute market of 12:00 UTC on 2026-12-01:

```
market   btc-updown-5m-1796126400
open     2026-12-01 12:00:00 UTC   close 2026-12-01 12:05:00 UTC
to beat  61,173.65   final 61,165.63   winner DOWN

          UP bid  UP ask  DOWN bid  DOWN ask
12:00:30    0.61    0.62      0.38      0.39
12:01:00    0.35    0.36      0.64      0.65
12:01:30    0.39    0.41      0.59      0.61
12:02:00    0.54    0.55      0.45      0.46
12:02:30    0.64    0.66      0.34      0.36
12:03:00    0.70    0.71      0.29      0.30
12:03:30    0.53    0.60      0.40      0.47
12:04:00    0.39    0.41      0.59      0.61
12:04:30    0.04    0.05      0.95      0.96

5,379 grid rows for this market (both outcomes)
```

`02_rebuild_book.py`, the full book one minute after the open, rebuilt from 85 thousand level changes and checked against the 100 ms grid:

```
btc-updown-5m-1796126400: book at 2026-12-01 12:01:00 UTC

applied 85,519 book_l2 rows

UP    rebuilt bid       grid bid          |  rebuilt ask       grid ask
      0.350 x   3527.4  0.350 x   3527.4  |  0.360 x     10.0  0.360 x     10.0
      0.340 x    605.1  0.340 x    605.1  |  0.370 x     95.0  0.370 x     95.0
      0.330 x    425.3  0.330 x    425.3  |  0.380 x    468.1  0.380 x    468.1
      0.320 x    533.5  0.320 x    533.5  |  0.390 x    765.6  0.390 x    765.6
      0.310 x    805.9  0.310 x    805.9  |  0.400 x    730.8  0.400 x    730.8
...
```

`03_settlement.py`:

```
288 BTC 5m markets
UP won 47.6% of them
recorded TWAP vs official final price: median |diff| $0.00, max $4.37
winner from the recorded stream = official winner in 100.0%
12 markets settled within $5 of the price to beat
```

`04_toy_backtest.py` (one day, an example of the mechanics, not a strategy):

```
288 markets, 48 trades (ask between 0.8 and 0.95, 60 s before the close, $10 each)

 open                     slug bought  avg_price  shares  spent winner   pnl
05:00 btc-updown-5m-1796101200     UP      0.950   10.50   10.0   DOWN -10.0
08:25 btc-updown-5m-1796113500     UP      0.800   12.40   10.0   DOWN -10.0
10:20 btc-updown-5m-1796120400     UP      0.925   10.77   10.0   DOWN -10.0
12:15 btc-updown-5m-1796127300     UP      0.800   12.40   10.0   DOWN -10.0
13:40 btc-updown-5m-1796132400     UP      0.820   12.11   10.0   DOWN -10.0
16:25 btc-updown-5m-1796142300     UP      0.870   11.43   10.0   DOWN -10.0
21:00 btc-updown-5m-1796158800     UP      0.800   12.40   10.0   DOWN -10.0

win rate 85.4%   spent $474.75   pnl $-25.78   return -5.43%
```

## The data

| Dataset | One row per | Size per day (all assets) |
|---|---|---|
| `book_l2` | order book level change of one outcome (plus full snapshots) | ~1.2 GB |
| `book_snapshot_10_100ms` | 100 ms bucket where the top 10 changed | ~0.8 GB |
| `trades` | taker fill, with tx hash and taker wallet | ~40 MB |
| `chainlink_prices` | Chainlink spot and 30 s / 60 s TWAP update | ~10 MB |
| `markets` | market: times, price to beat, final price, winner, token ids, fees | <1 MB |

Every event has the exchange timestamp and our receive timestamp (recorder in Helsinki), so a backtest can use what a bot would have seen and when. Full schema: [updownarchive.com/docs](https://updownarchive.com/docs). Other sources of Polymarket data and when they fit: [updownarchive.com/polymarket-historical-data](https://updownarchive.com/polymarket-historical-data).

## Licence

Code: MIT. Data: under the [UpDown Archive terms](https://updownarchive.com/terms). UpDown Archive is independent and not affiliated with or endorsed by Polymarket or Chainlink. Nothing here is financial advice.
