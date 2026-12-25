
import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime, timedelta, timezone
from pathlib import Path

SYMBOL = "XAUUSD"

START = datetime(2025, 12, 15, tzinfo=timezone.utc)
END = datetime(2026, 12, 15, tzinfo=timezone.utc)

OUTPUT = Path("data/xauusd_m1_12months.csv")


def main():

    if not mt5.initialize():
        print("MT5 connection failed:", mt5.last_error())
        return

    print("MT5 Connected")

    info = mt5.terminal_info()
    if info:
        print("Terminal maxbars:", info.maxbars)

    if not mt5.symbol_select(SYMBOL, True):
        print("Symbol error:", mt5.last_error())
        mt5.shutdown()
        return

    all_data = []
    current = START

    while current < END:

        chunk_end = min(
            current + timedelta(days=7),
            END
        )

        rates = mt5.copy_rates_range(
            SYMBOL,
            mt5.TIMEFRAME_M1,
            current,
            chunk_end
        )

        if rates is None:
            print(
                "ERROR:",
                current.date(),
                mt5.last_error()
            )

        elif len(rates) > 0:
            chunk = pd.DataFrame(rates)
            all_data.append(chunk)

            print(
                current.date(),
                "to",
                chunk_end.date(),
                "Candles:",
                len(chunk)
            )

        else:
            print(
                "NO DATA:",
                current.date(),
                "to",
                chunk_end.date()
            )

        current = chunk_end

    mt5.shutdown()

    if not all_data:
        print("No historical data received.")
        return

    df = pd.concat(all_data, ignore_index=True)

    df["datetime"] = pd.to_datetime(
        df["time"], unit="s", utc=True
    )

    df = df.drop_duplicates("datetime")
    df = df.sort_values("datetime")

    df = df[[
        "open", "high", "low", "close",
        "tick_volume", "spread",
        "real_volume", "datetime"
    ]]

    OUTPUT.parent.mkdir(
        parents=True, exist_ok=True
    )

    df.to_csv(OUTPUT, index=False)

    print("\n========== DOWNLOAD REPORT ==========")
    print("Total candles:", len(df))
    print("First candle:", df["datetime"].min())
    print("Last candle:", df["datetime"].max())

    df["Month"] = df["datetime"].dt.strftime("%Y-%m")

    print("\nMonthly candle count:")
    print(df.groupby("Month").size().to_string())

    print("\nSaved:", OUTPUT)


if __name__ == "__main__":
    main()
