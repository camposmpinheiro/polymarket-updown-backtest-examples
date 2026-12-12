"""Tiny client for UpDown Archive files (https://updownarchive.com).

Files are cached in UDA_DATA_DIR (default ./data) with the same layout as the
API, so a folder you downloaded yourself works too:

    book_l2/<asset>/<timeframe>/<day>.parquet
    book_snapshot_10_100ms/<asset>/<timeframe>/<day>.parquet
    trades/<asset>/<timeframe>/<day>.parquet
    chainlink_prices/<asset>/<day>.parquet
    markets/<day>.parquet

A free account includes the 1st day of every month (all datasets). Put your API
key in the UDA_KEY environment variable to download missing files.
"""

import os
import pathlib
import sys
from datetime import datetime, timezone
from typing import Optional

import requests

BASE = os.environ.get("UDA_BASE", "https://updownarchive.com/api/v1")
DATA_DIR = pathlib.Path(os.environ.get("UDA_DATA_DIR", "data"))
SAMPLE_DAY = os.environ.get("UDA_DAY", "2026-12-01")  # a free day


def relpath(dataset: str, day: str, asset: Optional[str] = None, timeframe: Optional[str] = None) -> str:
    if dataset == "markets":
        return f"markets/{day}.parquet"
    if dataset == "chainlink_prices":
        return f"chainlink_prices/{asset}/{day}.parquet"
    return f"{dataset}/{asset}/{timeframe}/{day}.parquet"


def fetch(dataset: str, day: str = SAMPLE_DAY, asset: Optional[str] = None, timeframe: Optional[str] = None) -> pathlib.Path:
    """Local path of a file, downloading it first if it is not cached yet."""
    rel = relpath(dataset, day, asset, timeframe)
    local = DATA_DIR / rel
    if local.exists():
        return local
    key = os.environ.get("UDA_KEY")
    if not key:
        sys.exit(
            f"{local} is missing. Create a free account at https://updownarchive.com, "
            "copy your API key from the dashboard and run: export UDA_KEY=uda_..."
        )
    local.parent.mkdir(parents=True, exist_ok=True)
    part = local.with_suffix(".part")
    print(f"downloading {rel} ...", file=sys.stderr)
    with requests.get(f"{BASE}/download/{rel}", headers={"Authorization": f"Bearer {key}"}, stream=True, timeout=60) as r:
        if r.status_code != 200:
            sys.exit(f"download failed ({r.status_code}): {r.text[:200]}")
        with open(part, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    part.rename(local)
    return local


def utc(ts_s: float) -> str:
    """Unix seconds as a readable UTC time."""
    return datetime.fromtimestamp(ts_s, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
