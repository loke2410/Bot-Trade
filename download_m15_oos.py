
import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime, timezone

SYMBOL = "XAUUSD"

START = datetime(2026, 1, 1, tzinfo=timezone.utc)
END = datetime(2026, 7, 13, tzinfo=timezone.utc)

if not mt5.initialize():
    print("MT5 connection failed:", mt5.last_error())
    raise SystemExit

if not mt5.symbol_select(SYMBOL, True):
    print("Symbol selection failed")
    mt5.shutdown()
    raise SystemExit

rates = mt5.copy_rates_range(
    SYMBOL,
    mt5.TIMEFRAME_M15,
    START,
    END
)

mt5.shutdown()

if rates is None or len(rates) == 0:
    print("No historical data received.")
    raise SystemExit

df = pd.DataFrame(rates)

df["datetime"] = pd.to_datetime(
    df["time"], unit="s", utc=True
)

df.drop(columns=["time"], inplace=True)

df.to_csv(
    "data/xauusd_m15_oos.csv",
    index=False
)

print("========== M15 OOS DATA ==========")
print("Total Candles:", len(df))
print("First Candle:", df["datetime"].min())
print("Last Candle:", df["datetime"].max())
print("Saved: data/xauusd_m15_oos.csv")
print("==================================")
