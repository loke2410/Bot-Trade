
import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime, timedelta, timezone
from pathlib import Path

SYMBOL = "XAUUSD"
OUTPUT = Path("data/xauusd_m5_12months.csv")

# UTC date range
END_DATE = datetime.now(timezone.utc)
START_DATE = END_DATE - timedelta(days=365)

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

if not mt5.initialize():
    print("MT5 initialization failed:", mt5.last_error())
    raise SystemExit

try:
    print("MT5 Connected:", mt5.terminal_info())

    info = mt5.symbol_info(SYMBOL)

    if info is None:
        print("Symbol not found:", SYMBOL)
        print("Available error:", mt5.last_error())
        raise SystemExit

    if not mt5.symbol_select(SYMBOL, True):
        print("Symbol selection failed:", mt5.last_error())
        raise SystemExit

    print("Symbol:", info.name)
    print("Downloading M5 data month by month...")

    all_data = []
    current = START_DATE

    while current < END_DATE:
        next_month = (current.replace(day=1) + timedelta(days=32)).replace(day=1)
        chunk_end = min(next_month, END_DATE)

        rates = mt5.copy_rates_range(
            SYMBOL,
            mt5.TIMEFRAME_M5,
            current,
            chunk_end
        )

        if rates is None:
            print("Download error:", current, mt5.last_error())
        elif len(rates) > 0:
            all_data.append(pd.DataFrame(rates))
            print(current.strftime("%Y-%m"), ":", len(rates), "candles")
        else:
            print(current.strftime("%Y-%m"), ": No candles")

        current = chunk_end

    if not all_data:
        print("\nNo historical data downloaded.")
        print("MT5 error:", mt5.last_error())
        raise SystemExit

    df = pd.concat(all_data, ignore_index=True)

    df["DateTime"] = pd.to_datetime(
        df["time"], unit="s", utc=True
    )

    df = df.drop_duplicates(subset=["time"])
    df = df.sort_values("time")

    df = df.rename(columns={
        "open": "Open",
        "high": "High",
        "low": "Low",
        "close": "Close",
        "tick_volume": "Volume",
        "spread": "Spread"
    })

    df = df[
        ["DateTime", "Open", "High", "Low", "Close",
         "Volume", "Spread"]
    ]

    df.to_csv(OUTPUT, index=False)

    print("\nDOWNLOAD COMPLETED")
    print("Total candles:", len(df))
    print("First candle:", df["DateTime"].min())
    print("Last candle:", df["DateTime"].max())
    print("Saved:", OUTPUT.resolve())

finally:
    mt5.shutdown()
