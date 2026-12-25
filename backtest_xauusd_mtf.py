
import pandas as pd
import numpy as np
from pathlib import Path

# ==========================================
# SETTINGS
# ==========================================

DATA_FILE = Path("data/xauusd_m5_12months.csv")
OUTPUT_FILE = Path("data/xauusd_m5_mtf_backtest_trades.csv")

INITIAL_BALANCE = 500.0
RISK_PERCENT = 2.0

SL_PIPS = 20
PIP_SIZE = 0.10
RR_RATIO = 2.0

PIP_VALUE_PER_LOT = 10.0
MIN_LOT = 0.01
MAX_LOT = 1.00
LOT_STEP = 0.01

# Historical spread, commission and slippage
# are NOT included in this backtest.
# ==========================================


def calculate_rsi(series, period=14):
    delta = series.diff()

    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(
        alpha=1 / period,
        min_periods=period,
        adjust=False
    ).mean()

    avg_loss = loss.ewm(
        alpha=1 / period,
        min_periods=period,
        adjust=False
    ).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))

    rsi = rsi.mask((avg_loss == 0) & (avg_gain > 0), 100)
    rsi = rsi.mask((avg_gain == 0) & (avg_loss > 0), 0)

    return rsi


def add_indicators(df):
    df = df.copy()

    df["EMA50"] = df["Close"].ewm(
        span=50, adjust=False
    ).mean()

    df["EMA200"] = df["Close"].ewm(
        span=200, adjust=False
    ).mean()

    df["RSI"] = calculate_rsi(df["Close"], 14)

    ema12 = df["Close"].ewm(
        span=12, adjust=False
    ).mean()

    ema26 = df["Close"].ewm(
        span=26, adjust=False
    ).mean()

    df["MACD"] = ema12 - ema26

    df["MACD_SIGNAL"] = df["MACD"].ewm(
        span=9, adjust=False
    ).mean()

    return df


def load_data():
    if not DATA_FILE.exists():
        raise FileNotFoundError(
            f"CSV file not found: {DATA_FILE}"
        )

    df = pd.read_csv(DATA_FILE)

    required = [
        "DateTime", "Open", "High",
        "Low", "Close"
    ]

    missing = [c for c in required if c not in df.columns]

    if missing:
        raise ValueError(
            f"Missing CSV columns: {missing}"
        )

    df["DateTime"] = pd.to_datetime(
        df["DateTime"], utc=True, errors="coerce"
    )

    for col in ["Open", "High", "Low", "Close"]:
        df[col] = pd.to_numeric(
            df[col], errors="coerce"
        )

    df = df.dropna(
        subset=["DateTime", "Open", "High", "Low", "Close"]
    )

    df = df.sort_values("DateTime")
    df = df.drop_duplicates("DateTime")
    df = df.reset_index(drop=True)

    if len(df) < 300:
        raise ValueError("Not enough historical candles.")

    return df


def prepare_mtf_data(m5):
    m5 = add_indicators(m5)

    # M5 timestamps represent candle OPEN time.
    # H1 candle ending at 10:00 contains M5 candles
    # from 09:00 up to (but not including) 10:00.
    h1 = (
        m5.set_index("DateTime")
        .resample("1h", label="right", closed="left")
        .agg({
            "Open": "first",
            "High": "max",
            "Low": "min",
            "Close": "last"
        })
        .dropna()
        .reset_index()
    )

    h1 = add_indicators(h1)

    h1["TREND"] = 0

    h1.loc[
        (h1["Close"] > h1["EMA200"]) &
        (h1["EMA50"] > h1["EMA200"]),
        "TREND"
    ] = 1

    h1.loc[
        (h1["Close"] < h1["EMA200"]) &
        (h1["EMA50"] < h1["EMA200"]),
        "TREND"
    ] = -1

    h1 = h1[["DateTime", "TREND"]].dropna()

    # Only completed H1 candles are used.
    merged = pd.merge_asof(
        m5.sort_values("DateTime"),
        h1.sort_values("DateTime"),
        on="DateTime",
        direction="backward"
    )

    return merged.dropna(
        subset=["EMA50", "RSI", "MACD",
                "MACD_SIGNAL", "TREND"]
    ).reset_index(drop=True)


def get_signal(df, i):
    row = df.iloc[i]
    prev = df.iloc[i - 1]

    buy_signal = (
        row["TREND"] == 1
        and row["Close"] >= row["EMA50"] * 0.998
        and prev["RSI"] <= 40
        and row["RSI"] > prev["RSI"]
        and row["RSI"] < 65
        and prev["MACD"] <= prev["MACD_SIGNAL"]
        and row["MACD"] > row["MACD_SIGNAL"]
        and row["Close"] > row["Open"]
    )

    sell_signal = (
        row["TREND"] == -1
        and row["Close"] <= row["EMA50"] * 1.002
        and prev["RSI"] >= 60
        and row["RSI"] < prev["RSI"]
        and row["RSI"] > 35
        and prev["MACD"] >= prev["MACD_SIGNAL"]
        and row["MACD"] < row["MACD_SIGNAL"]
        and row["Close"] < row["Open"]
    )

    if buy_signal:
        return "BUY"

    if sell_signal:
        return "SELL"

    return None


def calculate_lot(balance):
    risk_amount = balance * RISK_PERCENT / 100

    risk_per_lot = SL_PIPS * PIP_VALUE_PER_LOT

    raw_lot = risk_amount / risk_per_lot

    # Round DOWN to broker lot step.
    lot = np.floor(raw_lot / LOT_STEP) * LOT_STEP
    lot = round(lot, 2)

    # Do not force minimum lot if it exceeds planned risk.
    if lot < MIN_LOT:
        return 0.0

    return min(lot, MAX_LOT)


def calculate_pnl(side, entry, exit_price, lot):
    if side == "BUY":
        price_difference = exit_price - entry
    else:
        price_difference = entry - exit_price

    pips = price_difference / PIP_SIZE

    return pips * PIP_VALUE_PER_LOT * lot


def check_exit(row, trade):
    """
    Checks the current candle after entry.

    If SL and TP are both touched in one candle,
    assume SL was hit first (conservative).
    """

    open_price = row["Open"]
    high = row["High"]
    low = row["Low"]

    sl = trade["SL"]
    tp = trade["TP"]
    side = trade["Side"]

    if side == "BUY":

        # Gap through SL
        if open_price <= sl:
            return open_price, "SL"

        # Gap through TP
        if open_price >= tp:
            return tp, "TP"

        sl_hit = low <= sl
        tp_hit = high >= tp

    else:

        # Gap through SL
        if open_price >= sl:
            return open_price, "SL"

        # Gap through TP
        if open_price <= tp:
            return tp, "TP"

        sl_hit = high >= sl
        tp_hit = low <= tp

    if sl_hit and tp_hit:
        return sl, "SL"

    if sl_hit:
        return sl, "SL"

    if tp_hit:
        return tp, "TP"

    return None, None


def run_backtest(df):
    balance = INITIAL_BALANCE
    trades = []
    position = None

    for i in range(1, len(df)):
        row = df.iloc[i]

        # 1. Manage existing position first.
        if position is not None:

            exit_price, reason = check_exit(row, position)

            if exit_price is not None:
                pnl = calculate_pnl(
                    position["Side"],
                    position["Entry"],
                    exit_price,
                    position["Lot"]
                )

                balance += pnl

                trades.append({
                    "Entry Time": position["Entry Time"],
                    "Exit Time": row["DateTime"],
                    "Side": position["Side"],
                    "Lot": position["Lot"],
                    "Entry": position["Entry"],
                    "Exit": exit_price,
                    "SL": position["SL"],
                    "TP": position["TP"],
                    "P&L": round(pnl, 2),
                    "Reason": reason,
                    "Balance": round(balance, 2)
                })

                position = None

        # 2. Signal is evaluated only after candle i closes.
        # Entry will occur at the NEXT candle open.
        if position is None and i < len(df) - 1:

            signal = get_signal(df, i)

            if signal:
                next_row = df.iloc[i + 1]
                entry = float(next_row["Open"])

                lot = calculate_lot(balance)

                if lot <= 0:
                    continue

                sl_distance = SL_PIPS * PIP_SIZE
                tp_distance = sl_distance * RR_RATIO

                if signal == "BUY":
                    sl = entry - sl_distance
                    tp = entry + tp_distance
                else:
                    sl = entry + sl_distance
                    tp = entry - tp_distance

                position = {
                    "Side": signal,
                    "Entry Time": next_row["DateTime"],
                    "Entry": entry,
                    "SL": sl,
                    "TP": tp,
                    "Lot": lot
                }

    # 3. Close any remaining position at final candle close.
    if position is not None:
        last_row = df.iloc[-1]
        exit_price = float(last_row["Close"])

        pnl = calculate_pnl(
            position["Side"],
            position["Entry"],
            exit_price,
            position["Lot"]
        )

        balance += pnl

        trades.append({
            "Entry Time": position["Entry Time"],
            "Exit Time": last_row["DateTime"],
            "Side": position["Side"],
            "Lot": position["Lot"],
            "Entry": position["Entry"],
            "Exit": exit_price,
            "SL": position["SL"],
            "TP": position["TP"],
            "P&L": round(pnl, 2),
            "Reason": "END_OF_DATA",
            "Balance": round(balance, 2)
        })

    return trades


def print_report(trades):
    if not trades:
        print("No trades generated.")
        return

    df = pd.DataFrame(trades)

    wins = df[df["P&L"] > 0]
    losses = df[df["P&L"] < 0]

    gross_profit = wins["P&L"].sum()
    gross_loss = abs(losses["P&L"].sum())

    profit_factor = (
        gross_profit / gross_loss
        if gross_loss > 0 else float("inf")
    )

    equity = [INITIAL_BALANCE] + df["Balance"].tolist()
    equity = pd.Series(equity)

    peak = equity.cummax()
    drawdown = (peak - equity) / peak * 100
    max_drawdown = drawdown.max()

    print("\n====== XAUUSD M5 BACKTEST ======")
    print("Initial Balance :", INITIAL_BALANCE)
    print("Final Balance   :", round(df["Balance"].iloc[-1], 2))
    print("Net P&L         :", round(df["P&L"].sum(), 2))
    print("Total Trades    :", len(df))
    print("BUY Trades      :", (df["Side"] == "BUY").sum())
    print("SELL Trades     :", (df["Side"] == "SELL").sum())
    print("Wins            :", len(wins))
    print("Losses          :", len(losses))
    print("Win Rate        :", round(len(wins) / len(df) * 100, 2), "%")
    print("Profit Factor   :", round(profit_factor, 2))
    print("Max Drawdown    :", round(max_drawdown, 2), "%")

    print("\nNote: Spread, commission and slippage excluded.")

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT_FILE, index=False)

    print("\nSaved:", OUTPUT_FILE)


def main():
    print("Loading historical data...")

    m5 = load_data()

    print("Total M5 candles:", len(m5))

    print("Preparing H1 and M5 indicators...")

    data = prepare_mtf_data(m5)

    print("Running backtest...")

    trades = run_backtest(data)

    print_report(trades)


if __name__ == "__main__":
    main()
