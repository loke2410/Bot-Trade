
import pandas as pd

def check_signals(df):
    df = df.copy()

    # EMA
    df["EMA50"] = df["close"].ewm(
        span=50, adjust=False
    ).mean()

    df["EMA200"] = df["close"].ewm(
        span=200, adjust=False
    ).mean()

    # MACD 12,26,9
    ema12 = df["close"].ewm(
        span=12, adjust=False
    ).mean()

    ema26 = df["close"].ewm(
        span=26, adjust=False
    ).mean()

    df["MACD"] = ema12 - ema26

    df["SIGNAL"] = df["MACD"].ewm(
        span=9, adjust=False
    ).mean()

    df["HIST"] = df["MACD"] - df["SIGNAL"]

    # RSI 14
    delta = df["close"].diff()

    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(
        alpha=1/14, adjust=False
    ).mean()

    avg_loss = loss.ewm(
        alpha=1/14, adjust=False
    ).mean()

    rs = avg_gain / avg_loss
    df["RSI"] = 100 - (100 / (1 + rs))

    if len(df) < 3:
        return "NO SIGNAL"

    # Use last two completed candles.
    prev = df.iloc[-2]
    curr = df.iloc[-1]

    # EMA gap percentage
    gap = (
        abs(curr["EMA50"] - curr["EMA200"])
        / curr["close"] * 100
    )

    # BUY EMA conditions
    buy_cross = (
        prev["EMA50"] <= prev["EMA200"]
        and curr["EMA50"] > curr["EMA200"]
    )

    buy_small_gap = (
        curr["EMA50"] < curr["EMA200"]
        and gap <= 0.10
    )

    # SELL EMA conditions
    sell_cross = (
        prev["EMA50"] >= prev["EMA200"]
        and curr["EMA50"] < curr["EMA200"]
    )

    sell_small_gap = (
        curr["EMA50"] > curr["EMA200"]
        and gap <= 0.10
    )

    # BUY conditions
    buy_macd = (
        curr["HIST"] < 0
        and curr["HIST"] > prev["HIST"]
    )

    buy_rsi = 30 <= curr["RSI"] <= 35

    buy_signal = (
        buy_macd
        and buy_rsi
        and (buy_cross or buy_small_gap)
    )

    # SELL conditions
    sell_macd = (
        curr["HIST"] > 0
        and curr["HIST"] < prev["HIST"]
    )

    sell_rsi = 65 <= curr["RSI"] <= 70

    sell_signal = (
        sell_macd
        and sell_rsi
        and (sell_cross or sell_small_gap)
    )

    if buy_signal:
        return "BUY"

    if sell_signal:
        return "SELL"

    return "NO SIGNAL"
