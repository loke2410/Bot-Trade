
import MetaTrader5 as mt5
import pandas as pd
from pathlib import Path

SYMBOL = "XAUUSD"
DATA_DIR = Path(__file__).resolve().parent

if not mt5.initialize():
    print("MT5 Connection Failed:", mt5.last_error())
    raise SystemExit

if not mt5.symbol_select(SYMBOL, True):
    print("Symbol not found:", SYMBOL)
    mt5.shutdown()
    raise SystemExit

timeframes = {
    "M1": (mt5.TIMEFRAME_M1, 30000),
    "M5": (mt5.TIMEFRAME_M5, 10000),
}

for name, (timeframe, count) in timeframes.items():
    rates = mt5.copy_rates_from_pos(
        SYMBOL, timeframe, 0, count
    )

    if rates is None or len(rates) == 0:
        print(name, "Download Failed:", mt5.last_error())
        continue

    df = pd.DataFrame(rates)
    df["datetime"] = pd.to_datetime(
        df["time"], unit="s", utc=True
    )

    df = df.drop(columns=["time"])
    output = DATA_DIR / f"xauusd_{name.lower()}.csv"
    df.to_csv(output, index=False)

    print(name, "Candles:", len(df))
    print("Saved:", output)

mt5.shutdown()
print("Historical Data Download Completed")
