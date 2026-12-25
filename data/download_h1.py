
import MetaTrader5 as mt5
import pandas as pd
from pathlib import Path

if not mt5.initialize():
    print("MT5 connection failed:", mt5.last_error())
    raise SystemExit

symbol = "XAUUSD"

if not mt5.symbol_select(symbol, True):
    print("Symbol selection failed")
    mt5.shutdown()
    raise SystemExit

rates = mt5.copy_rates_from_pos(
    symbol,
    mt5.TIMEFRAME_H1,
    0,
    10000
)

if rates is None or len(rates) == 0:
    print("Download failed:", mt5.last_error())
else:
    df = pd.DataFrame(rates)

    df["datetime"] = pd.to_datetime(
        df["time"], unit="s", utc=True
    )

    df.drop(columns=["time"], inplace=True)

    output = Path(__file__).resolve().parent / "xauusd_h1.csv"
    df.to_csv(output, index=False)

    print("H1 Candles:", len(df))
    print("Saved:", output)

mt5.shutdown()
