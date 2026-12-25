
import pandas as pd
import numpy as np


def generate_signals(df):
    df = df.copy()
    df.columns = [c.strip().lower() for c in df.columns]

    required = ["open", "high", "low", "close"]
    for col in required:
        if col not in df.columns:
            raise ValueError(f"Missing column: {col}")

    # RSI
    delta = df["close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(alpha=1/14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/14, adjust=False).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    df["rsi"] = 100 - (100 / (1 + rs))

    # MACD
    fast = df["close"].ewm(span=12, adjust=False).mean()
    slow = df["close"].ewm(span=26, adjust=False).mean()

    df["macd"] = fast - slow
    df["macd_signal"] = df["macd"].ewm(
        span=9, adjust=False
    ).mean()

    # Hammer
    body = (df["close"] - df["open"]).abs()
    candle_range = (df["high"] - df["low"]).replace(0, np.nan)

    lower_wick = df[["open", "close"]].min(axis=1) - df["low"]
    upper_wick = df["high"] - df[["open", "close"]].max(axis=1)

    df["hammer"] = (
        (lower_wick >= body * 2) &
        (upper_wick <= body) &
        (body <= candle_range * 0.40)
    )

    # Bullish breakout
    previous_high = df["high"].rolling(10).max().shift(1)

    df["bullish_breakout"] = (
        (df["close"] > previous_high) &
        (df["close"] > df["open"])
    )

    # Hammer breakout
    df["hammer_breakout"] = (
        df["hammer"].shift(1).fillna(False).astype(bool) &
        (df["close"] > df["high"].shift(1)) &
        (df["close"] > df["open"])
    )

    # MACD reversal
    df["macd_reversal"] = (
        (df["macd"] < 0) &
        (df["macd"] > df["macd"].shift(1)) &
        (df["macd"].shift(1) > df["macd"].shift(2))
    )

    # RSI rising
    df["rsi_rising"] = (
        (df["rsi"] > df["rsi"].shift(1)) &
        (df["rsi"].shift(1) > df["rsi"].shift(2))
    )

    # Final BUY signal
    df["buy_signal"] = (
        df["macd_reversal"] &
        df["rsi_rising"] &
        (
            df["bullish_breakout"] |
            df["hammer_breakout"]
        )
    )

    return df
