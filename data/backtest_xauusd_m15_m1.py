import pandas as pd
import numpy as np
from pathlib import Path


# =========================================================
# XAUUSD M15 TREND + M1 ENTRY BACKTEST
# Same strategy logic as M30 + M5 version.
# Only timeframes are changed:
#   Trend: M15
#   Entry: M1
# =========================================================

DATA_FILE = Path("data/xauusd_m1_12months.csv")
OUTPUT_FILE = Path("data/xauusd_m15_m1_backtest_trades.csv")

INITIAL_BALANCE = 500.0
RISK_PCT = 0.02
SL_PIPS = 20.0
RR_RATIO = 2.0
PIP_SIZE = 0.10
PIP_VALUE_PER_LOT = 10.0
MIN_LOT = 0.01
MAX_LOT = 1.00
LOT_STEP = 0.01


def load_m1_csv(filepath: Path) -> pd.DataFrame:
    if not filepath.exists():
        raise FileNotFoundError(f"CSV file not found: {filepath}")

    df = pd.read_csv(filepath)
    df.columns = [
        str(c).strip().lower().replace("<", "").replace(">", "")
        for c in df.columns
    ]

    if "datetime" not in df.columns:
        if "date" in df.columns and "time" in df.columns:
            df["datetime"] = (
                df["date"].astype(str) + " " + df["time"].astype(str)
            )
        else:
            raise ValueError(
                "M1 CSV must contain datetime, or separate date and time columns."
            )

    required = ["open", "high", "low", "close"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    df["datetime"] = pd.to_datetime(
        df["datetime"], errors="coerce", utc=True
    )

    for col in required:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["datetime"] + required)
    df = df.sort_values("datetime")
    df = df.drop_duplicates(subset=["datetime"])
    df = df.reset_index(drop=True)

    if len(df) < 1000:
        raise ValueError("Not enough M1 candles in the CSV.")

    return df[["datetime", "open", "high", "low", "close"]]


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    df["ema_50"] = df["close"].ewm(
        span=50, adjust=False
    ).mean()

    df["ema_200"] = df["close"].ewm(
        span=200, adjust=False
    ).mean()

    delta = df["close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(
        alpha=1 / 14, min_periods=14, adjust=False
    ).mean()

    avg_loss = loss.ewm(
        alpha=1 / 14, min_periods=14, adjust=False
    ).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    df["rsi"] = 100 - (100 / (1 + rs))
    df["rsi"] = df["rsi"].fillna(50)

    ema_12 = df["close"].ewm(
        span=12, adjust=False
    ).mean()

    ema_26 = df["close"].ewm(
        span=26, adjust=False
    ).mean()

    df["macd"] = ema_12 - ema_26
    df["macd_signal"] = df["macd"].ewm(
        span=9, adjust=False
    ).mean()

    return df


def build_m15_from_m1(m1_df: pd.DataFrame) -> pd.DataFrame:
    """
    Build M15 candles from M1 data.
    M15 timestamp is the candle close time.
    """
    m15 = (
        m1_df.set_index("datetime")
        .resample("15min", label="right", closed="left")
        .agg({
            "open": "first",
            "high": "max",
            "low": "min",
            "close": "last"
        })
        .dropna()
        .reset_index()
    )

    return m15


def prepare_mtf_data(m1_df: pd.DataFrame) -> pd.DataFrame:
    m1 = compute_indicators(m1_df)
    m15 = compute_indicators(build_m15_from_m1(m1_df))

    # Same EMA trend conditions as the previous M30 + M5 code.
    m15["m15_uptrend"] = (
        (m15["close"] > m15["ema_200"]) &
        (m15["ema_50"] > m15["ema_200"])
    )

    m15["m15_downtrend"] = (
        (m15["close"] < m15["ema_200"]) &
        (m15["ema_50"] < m15["ema_200"])
    )

    trend = m15[
        ["datetime", "m15_uptrend", "m15_downtrend"]
    ].copy()

    trend = trend.rename(columns={"datetime": "m15_time"})

    # M1 candles can only use the last completed M15 trend candle.
    merged = pd.merge_asof(
        m1.sort_values("datetime"),
        trend.sort_values("m15_time"),
        left_on="datetime",
        right_on="m15_time",
        direction="backward"
    )

    merged["m15_uptrend"] = (
        merged["m15_uptrend"].fillna(False).astype(bool)
    )
    merged["m15_downtrend"] = (
        merged["m15_downtrend"].fillna(False).astype(bool)
    )

    return merged.reset_index(drop=True)


def calculate_lot(balance: float) -> float:
    risk_usd = balance * RISK_PCT
    risk_per_lot = SL_PIPS * PIP_VALUE_PER_LOT

    raw_lot = risk_usd / risk_per_lot
    lot = np.floor(raw_lot / LOT_STEP) * LOT_STEP
    lot = round(lot, 2)

    if lot < MIN_LOT:
        return 0.0

    return min(lot, MAX_LOT)


def backtest_xauusd(df: pd.DataFrame):
    balance = INITIAL_BALANCE
    equity_curve = [balance]
    trades = []
    open_trade = None

    for i in range(205, len(df)):
        row = df.iloc[i]
        prev = df.iloc[i - 1]

        # 1. Manage the open trade using this M1 candle.
        if open_trade is not None:
            if open_trade["side"] == "BUY":
                hit_sl = row["low"] <= open_trade["sl"]
                hit_tp = row["high"] >= open_trade["tp"]
            else:
                hit_sl = row["high"] >= open_trade["sl"]
                hit_tp = row["low"] <= open_trade["tp"]

            if hit_sl or hit_tp:
                # Conservative: if SL and TP are both touched
                # in the same M1 candle, count SL first.
                if hit_sl:
                    pnl = -open_trade["risk_usd"]
                    exit_price = open_trade["sl"]
                    reason = "SL"
                else:
                    pnl = open_trade["risk_usd"] * RR_RATIO
                    exit_price = open_trade["tp"]
                    reason = "TP"

                balance += pnl
                equity_curve.append(balance)

                trades.append({
                    "Entry Time": open_trade["entry_time"],
                    "Exit Time": row["datetime"],
                    "Side": open_trade["side"],
                    "Lot": open_trade["lot"],
                    "Entry": open_trade["entry"],
                    "Exit": exit_price,
                    "SL": open_trade["sl"],
                    "TP": open_trade["tp"],
                    "P&L": round(pnl, 2),
                    "Reason": reason,
                    "Balance": round(balance, 2)
                })

                open_trade = None

        # 2. Evaluate the M1 signal at candle close.
        # Entry is at the next M1 candle open.
        if open_trade is None and balance > 0 and i < len(df) - 1:
            buy_signal = (
                row["m15_uptrend"]
                and row["close"] >= row["ema_50"] * 0.998
                and prev["rsi"] <= 40
                and row["rsi"] > prev["rsi"]
                and row["rsi"] < 65
                and prev["macd"] <= prev["macd_signal"]
                and row["macd"] > row["macd_signal"]
                and row["close"] > row["open"]
            )

            sell_signal = (
                row["m15_downtrend"]
                and row["close"] <= row["ema_50"] * 1.002
                and prev["rsi"] >= 60
                and row["rsi"] < prev["rsi"]
                and row["rsi"] > 35
                and prev["macd"] >= prev["macd_signal"]
                and row["macd"] < row["macd_signal"]
                and row["close"] < row["open"]
            )

            if buy_signal or sell_signal:
                next_row = df.iloc[i + 1]
                entry_price = float(next_row["open"])

                lot = calculate_lot(balance)
                if lot <= 0:
                    continue

                actual_risk_usd = lot * SL_PIPS * PIP_VALUE_PER_LOT
                sl_dist = SL_PIPS * PIP_SIZE
                tp_dist = sl_dist * RR_RATIO

                if buy_signal:
                    open_trade = {
                        "side": "BUY",
                        "entry_time": next_row["datetime"],
                        "entry": entry_price,
                        "sl": entry_price - sl_dist,
                        "tp": entry_price + tp_dist,
                        "lot": lot,
                        "risk_usd": actual_risk_usd
                    }
                else:
                    open_trade = {
                        "side": "SELL",
                        "entry_time": next_row["datetime"],
                        "entry": entry_price,
                        "sl": entry_price + sl_dist,
                        "tp": entry_price - tp_dist,
                        "lot": lot,
                        "risk_usd": actual_risk_usd
                    }

    # Close any remaining position at the final M1 close.
    if open_trade is not None:
        last_row = df.iloc[-1]
        exit_price = float(last_row["close"])

        if open_trade["side"] == "BUY":
            price_diff = exit_price - open_trade["entry"]
        else:
            price_diff = open_trade["entry"] - exit_price

        pnl = (
            price_diff / PIP_SIZE
        ) * PIP_VALUE_PER_LOT * open_trade["lot"]

        balance += pnl
        equity_curve.append(balance)

        trades.append({
            "Entry Time": open_trade["entry_time"],
            "Exit Time": last_row["datetime"],
            "Side": open_trade["side"],
            "Lot": open_trade["lot"],
            "Entry": open_trade["entry"],
            "Exit": exit_price,
            "SL": open_trade["sl"],
            "TP": open_trade["tp"],
            "P&L": round(pnl, 2),
            "Reason": "END_OF_DATA",
            "Balance": round(balance, 2)
        })

    trades_df = pd.DataFrame(trades)

    if trades_df.empty:
        summary = {
            "Initial Balance ($)": INITIAL_BALANCE,
            "Final Balance ($)": round(balance, 2),
            "Net Profit ($)": 0.0,
            "Total Trades": 0,
            "Win Rate (%)": 0.0,
            "Profit Factor": 0.0,
            "Max Drawdown (%)": 0.0
        }
        return summary, trades_df

    wins = trades_df[trades_df["P&L"] > 0]
    losses = trades_df[trades_df["P&L"] < 0]

    gross_profit = wins["P&L"].sum()
    gross_loss = abs(losses["P&L"].sum())

    profit_factor = (
        gross_profit / gross_loss if gross_loss > 0 else float("inf")
    )

    equity = pd.Series(equity_curve)
    rolling_max = equity.cummax()
    drawdown = (equity - rolling_max) / rolling_max
    max_dd_pct = abs(drawdown.min()) * 100

    summary = {
        "Initial Balance ($)": INITIAL_BALANCE,
        "Final Balance ($)": round(balance, 2),
        "Net Profit ($)": round(balance - INITIAL_BALANCE, 2),
        "Return (%)": round(
            ((balance - INITIAL_BALANCE) / INITIAL_BALANCE) * 100, 2
        ),
        "Total Trades": len(trades_df),
        "BUY Trades": int((trades_df["Side"] == "BUY").sum()),
        "SELL Trades": int((trades_df["Side"] == "SELL").sum()),
        "Wins": len(wins),
        "Losses": len(losses),
        "Win Rate (%)": round(len(wins) / len(trades_df) * 100, 2),
        "Profit Factor": (
            round(profit_factor, 2)
            if profit_factor != float("inf") else "INF"
        ),
        "Max Drawdown (%)": round(max_dd_pct, 2)
    }

    return summary, trades_df


def main():
    print("Loading M1 historical data...")
    m1_df = load_m1_csv(DATA_FILE)

    print("Total M1 candles:", len(m1_df))
    print("First candle:", m1_df["datetime"].min())
    print("Last candle:", m1_df["datetime"].max())

    print("\nBuilding M15 candles from M1 data...")
    m15_df = build_m15_from_m1(m1_df)
    print("Total M15 candles:", len(m15_df))

    print("\nPreparing M15 trend + M1 entry...")
    mtf_df = prepare_mtf_data(m1_df)

    print("Running M15 + M1 backtest...")
    summary, trades_df = backtest_xauusd(mtf_df)

    print("\n====== XAUUSD M15 + M1 BACKTEST ======")
    for key, value in summary.items():
        print(f"{key}: {value}")

    print("\nNote: Spread, commission and slippage are excluded.")

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    trades_df.to_csv(OUTPUT_FILE, index=False)
    print("\nSaved:", OUTPUT_FILE)


if __name__ == "__main__":
    main()
