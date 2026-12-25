"""
XAU AUTO BOT - H1 trend + M5 signal monitor.
Reads completed MT5 candles and publishes status to Supabase.
NO ORDER EXECUTION in this file.
Run on the same Windows PC where Octa MT5 Desktop is logged in.
"""
import time
from datetime import datetime, timezone

import MetaTrader5 as mt5
import pandas as pd
import numpy as np

from database.supabase_client import supabase

SYMBOL = "XAUUSD"
RISK_REFERENCE_BALANCE = 500.0
RISK_PERCENT = 2.0
RISK_USD = RISK_REFERENCE_BALANCE * RISK_PERCENT / 100
PIP_SIZE = 0.10
SL_PIPS = 20
SL_DISTANCE = SL_PIPS * PIP_SIZE
TP_DISTANCE = SL_DISTANCE * 2
POLL_SECONDS = 30


def add_indicators(df):
    df = df.copy()
    df["ema50"] = df["close"].ewm(span=50, adjust=False).mean()
    df["ema200"] = df["close"].ewm(span=200, adjust=False).mean()
    delta = df["close"].diff()
    gain, loss = delta.clip(lower=0), -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    df["rsi"] = 100 - (100 / (1 + rs))
    df["rsi"] = df["rsi"].mask((avg_loss == 0) & (avg_gain > 0), 100)
    df["rsi"] = df["rsi"].mask((avg_gain == 0) & (avg_loss > 0), 0)
    e12 = df["close"].ewm(span=12, adjust=False).mean()
    e26 = df["close"].ewm(span=26, adjust=False).mean()
    df["macd"] = e12 - e26
    df["macd_signal"] = df["macd"].ewm(span=9, adjust=False).mean()
    return df


def rates_df(rates):
    df = pd.DataFrame(rates)
    if df.empty:
        return df
    df["datetime"] = pd.to_datetime(df["time"], unit="s", utc=True)
    return df[["datetime", "open", "high", "low", "close"]].copy()


def analyze():
    account = mt5.account_info()
    if account is None:
        raise RuntimeError(f"MT5 account_info failed: {mt5.last_error()}")
    if account.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
        raise RuntimeError("Safety stop: connected MT5 account is not DEMO.")

    if not mt5.symbol_select(SYMBOL, True):
        raise RuntimeError(f"Cannot select {SYMBOL}: {mt5.last_error()}")

    h1_rates = mt5.copy_rates_from_pos(SYMBOL, mt5.TIMEFRAME_H1, 0, 500)
    m5_rates = mt5.copy_rates_from_pos(SYMBOL, mt5.TIMEFRAME_M5, 0, 1000)
    if h1_rates is None or m5_rates is None:
        raise RuntimeError(f"MT5 candle fetch failed: {mt5.last_error()}")

    h1, m5 = rates_df(h1_rates), rates_df(m5_rates)
    # Exclude currently forming candles.
    h1, m5 = h1.iloc[:-1].copy(), m5.iloc[:-1].copy()
    if len(h1) < 210 or len(m5) < 210:
        raise RuntimeError("Not enough closed H1/M5 candles.")

    h1, m5 = add_indicators(h1), add_indicators(m5)
    hrow = h1.iloc[-1]
    mrow, prev = m5.iloc[-1], m5.iloc[-2]

    # Confirm the H1 candle is completed before the M5 candle.
    h1_close_time = hrow["datetime"] + pd.Timedelta(hours=1)
    while h1_close_time > mrow["datetime"]:
        eligible = h1[h1["datetime"] + pd.Timedelta(hours=1) <= mrow["datetime"]]
        if eligible.empty:
            raise RuntimeError("No completed H1 candle aligned to latest M5 candle.")
        hrow = eligible.iloc[-1]
        h1_close_time = hrow["datetime"] + pd.Timedelta(hours=1)

    if hrow["close"] > hrow["ema200"] and hrow["ema50"] > hrow["ema200"]:
        trend, trend_text = 1, "UPTREND"
    elif hrow["close"] < hrow["ema200"] and hrow["ema50"] < hrow["ema200"]:
        trend, trend_text = -1, "DOWNTREND"
    else:
        trend, trend_text = 0, "SIDEWAYS"

    buy = (
        trend == 1
        and mrow["close"] >= mrow["ema50"] * 0.998
        and prev["rsi"] <= 40
        and mrow["rsi"] > prev["rsi"]
        and mrow["rsi"] < 65
        and prev["macd"] <= prev["macd_signal"]
        and mrow["macd"] > mrow["macd_signal"]
        and mrow["close"] > mrow["open"]
    )
    sell = (
        trend == -1
        and mrow["close"] <= mrow["ema50"] * 1.002
        and prev["rsi"] >= 60
        and mrow["rsi"] < prev["rsi"]
        and mrow["rsi"] > 35
        and prev["macd"] >= prev["macd_signal"]
        and mrow["macd"] < mrow["macd_signal"]
        and mrow["close"] < mrow["open"]
    )
    signal = "BUY" if buy else "SELL" if sell else "NO SIGNAL"

    tick = mt5.symbol_info_tick(SYMBOL)
    if tick is None:
        raise RuntimeError(f"Cannot read current tick: {mt5.last_error()}")

    return {
        "id": 1,
        "symbol": SYMBOL,
        "account_mode": "DEMO",
        "mt5_connected": True,
        "account_balance": float(account.balance),
        "account_currency": account.currency,
        "trend": trend_text,
        "signal": signal,
        "price_bid": float(tick.bid),
        "price_ask": float(tick.ask),
        "h1_candle_utc": hrow["datetime"].isoformat(),
        "m5_candle_utc": mrow["datetime"].isoformat(),
        "m5_rsi": float(mrow["rsi"]),
        "m5_macd": float(mrow["macd"]),
        "m5_macd_signal": float(mrow["macd_signal"]),
        "risk_reference_balance": RISK_REFERENCE_BALANCE,
        "risk_percent": RISK_PERCENT,
        "risk_amount_usd": RISK_USD,
        "sl_distance": SL_DISTANCE,
        "tp_distance": TP_DISTANCE,
        "orders_enabled": False,
        "last_update_utc": datetime.now(timezone.utc).isoformat(),
        "error_message": None,
    }


def publish(payload):
    supabase.table("bot_live_status").upsert(payload, on_conflict="id").execute()


def main():
    print("XAU AUTO BOT live signal monitor started. ORDER EXECUTION DISABLED.")
    if not mt5.initialize():
        raise RuntimeError(f"MT5 initialize failed: {mt5.last_error()}")
    try:
        while True:
            try:
                data = analyze()
                publish(data)
                print(
                    f'{data["last_update_utc"]} | {data["trend"]} | '
                    f'{data["signal"]} | Bid {data["price_bid"]} / Ask {data["price_ask"]}'
                )
            except Exception as exc:
                err = {
                    "id": 1, "symbol": SYMBOL, "account_mode": "DEMO",
                    "mt5_connected": False, "trend": "UNKNOWN",
                    "signal": "UNKNOWN", "orders_enabled": False,
                    "last_update_utc": datetime.now(timezone.utc).isoformat(),
                    "error_message": str(exc)[:1000],
                }
                try:
                    publish(err)
                except Exception as db_exc:
                    print("Supabase publish failed:", db_exc)
                print("MONITOR ERROR:", exc)
            time.sleep(POLL_SECONDS)
    finally:
        mt5.shutdown()


if __name__ == "__main__":
    main()
