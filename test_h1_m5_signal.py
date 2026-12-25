from datetime import datetime, timezone
import MetaTrader5 as mt5
import pandas as pd
import numpy as np

# =========================================================
# XAUUSD LIVE SIGNAL TEST - H1 TREND + M5 ENTRY
# Reads closed MT5 candles only. DOES NOT PLACE ORDERS.
# Risk reference is fixed at $500, regardless of MT5 balance.
# =========================================================

SYMBOL = "XAUUSD"
RISK_REFERENCE_BALANCE = 500.0
RISK_PERCENT = 2.0
RISK_USD = RISK_REFERENCE_BALANCE * RISK_PERCENT / 100.0

PIP_SIZE = 0.10
SL_PIPS = 20
SL_DISTANCE = PIP_SIZE * SL_PIPS       # $2.00 price distance
TP_DISTANCE = SL_DISTANCE * 2          # $4.00 price distance (RR 1:2)

H1_BARS = 500
M5_BARS = 1000


def add_indicators(df):
    df = df.copy()

    df["EMA50"] = df["close"].ewm(span=50, adjust=False).mean()
    df["EMA200"] = df["close"].ewm(span=200, adjust=False).mean()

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
    df["RSI"] = 100 - (100 / (1 + rs))
    df["RSI"] = df["RSI"].mask(
        (avg_loss == 0) & (avg_gain > 0), 100
    )
    df["RSI"] = df["RSI"].mask(
        (avg_gain == 0) & (avg_loss > 0), 0
    )

    ema12 = df["close"].ewm(span=12, adjust=False).mean()
    ema26 = df["close"].ewm(span=26, adjust=False).mean()
    df["MACD"] = ema12 - ema26
    df["MACD_SIGNAL"] = df["MACD"].ewm(span=9, adjust=False).mean()

    return df


def rates_to_df(rates):
    df = pd.DataFrame(rates)
    if df.empty:
        return df

    df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
    df = df.rename(columns={
        "time": "datetime",
        "open": "open",
        "high": "high",
        "low": "low",
        "close": "close"
    })
    return df[["datetime", "open", "high", "low", "close"]].copy()


def get_signal(m5, trend):
    if len(m5) < 2:
        return None

    row = m5.iloc[-1]
    prev = m5.iloc[-2]

    buy = (
        trend == 1
        and row["close"] >= row["EMA50"] * 0.998
        and prev["RSI"] <= 40
        and row["RSI"] > prev["RSI"]
        and row["RSI"] < 65
        and prev["MACD"] <= prev["MACD_SIGNAL"]
        and row["MACD"] > row["MACD_SIGNAL"]
        and row["close"] > row["open"]
    )

    sell = (
        trend == -1
        and row["close"] <= row["EMA50"] * 1.002
        and prev["RSI"] >= 60
        and row["RSI"] < prev["RSI"]
        and row["RSI"] > 35
        and prev["MACD"] >= prev["MACD_SIGNAL"]
        and row["MACD"] < row["MACD_SIGNAL"]
        and row["close"] < row["open"]
    )

    if buy:
        return "BUY"
    if sell:
        return "SELL"
    return None


def estimate_lot(side, entry, sl_price, info):
    """Use MT5's own profit calculator; round volume DOWN to broker step."""
    order_type = (
        mt5.ORDER_TYPE_BUY if side == "BUY" else mt5.ORDER_TYPE_SELL
    )
    loss_at_min = mt5.order_calc_profit(
        order_type, SYMBOL, info.volume_min, entry, sl_price
    )

    if loss_at_min is None:
        raise RuntimeError(
            f"order_calc_profit failed: {mt5.last_error()}"
        )

    loss_at_min = abs(float(loss_at_min))
    if loss_at_min <= 0:
        raise RuntimeError("MT5 returned zero/invalid estimated SL loss.")

    raw_lot = info.volume_min * RISK_USD / loss_at_min
    steps = np.floor((raw_lot + 1e-12) / info.volume_step)
    lot = round(steps * info.volume_step, 8)

    if lot < info.volume_min:
        return 0.0, loss_at_min

    lot = min(lot, info.volume_max)
    return lot, loss_at_min


def main():
    print("=" * 58)
    print("XAUUSD H1 TREND + M5 ENTRY - SIGNAL TEST ONLY")
    print("=" * 58)
    print(f"Fixed risk reference: ${RISK_REFERENCE_BALANCE:.2f}")
    print(f"Risk per trade: {RISK_PERCENT:.2f}% = ${RISK_USD:.2f}")
    print(f"SL: {SL_PIPS} pips = {SL_DISTANCE:.2f} price distance")
    print(f"TP: {SL_PIPS * 2} pips = {TP_DISTANCE:.2f} price distance")
    print("Maximum open trades setting: No fixed limit (not used in this test)")
    print("ORDER EXECUTION: DISABLED")

    if not mt5.initialize():
        print("\nMT5 INITIALIZE FAILED:", mt5.last_error())
        return

    try:
        account = mt5.account_info()
        if account is None:
            print("ACCOUNT INFO FAILED:", mt5.last_error())
            return

        print("\nMT5 connection: OK")
        print("Server:", account.server)
        print("Account currency:", account.currency)
        print("Actual Demo balance (informational only):", account.balance)

        if account.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
            print("\nSAFETY STOP: Account is not identified as DEMO.")
            return

        if not mt5.symbol_select(SYMBOL, True):
            print("Could not select symbol:", mt5.last_error())
            return

        h1_rates = mt5.copy_rates_from_pos(
            SYMBOL, mt5.TIMEFRAME_H1, 0, H1_BARS
        )
        m5_rates = mt5.copy_rates_from_pos(
            SYMBOL, mt5.TIMEFRAME_M5, 0, M5_BARS
        )

        if h1_rates is None or m5_rates is None:
            print("Could not fetch candles:", mt5.last_error())
            return

        h1 = rates_to_df(h1_rates)
        m5 = rates_to_df(m5_rates)

        # Exclude currently forming candles.
        h1 = h1.iloc[:-1].copy().reset_index(drop=True)
        m5 = m5.iloc[:-1].copy().reset_index(drop=True)

        if len(h1) < 210 or len(m5) < 210:
            print("Not enough closed candles. H1:", len(h1), "M5:", len(m5))
            return

        h1 = add_indicators(h1)
        m5 = add_indicators(m5)

        hrow = h1.iloc[-1]
        h1_close_time = hrow["datetime"] + pd.Timedelta(hours=1)
        m5_row = m5.iloc[-1]

        # Ensure the H1 candle used is fully closed before the M5 signal candle.
        if h1_close_time > m5_row["datetime"]:
            eligible_h1 = h1[h1["datetime"] + pd.Timedelta(hours=1) <= m5_row["datetime"]]
            if eligible_h1.empty:
                print("No completed H1 candle available for latest M5 candle.")
                return
            hrow = eligible_h1.iloc[-1]
            h1_close_time = hrow["datetime"] + pd.Timedelta(hours=1)

        if hrow["close"] > hrow["EMA200"] and hrow["EMA50"] > hrow["EMA200"]:
            trend = 1
            trend_text = "UPTREND"
        elif hrow["close"] < hrow["EMA200"] and hrow["EMA50"] < hrow["EMA200"]:
            trend = -1
            trend_text = "DOWNTREND"
        else:
            trend = 0
            trend_text = "SIDEWAYS / NO TREND"

        signal = get_signal(m5, trend)

        print("\n--- CLOSED H1 TREND ---")
        print("H1 candle time (UTC):", hrow["datetime"])
        print("H1 close:", round(float(hrow["close"]), 2))
        print("H1 EMA50:", round(float(hrow["EMA50"]), 4))
        print("H1 EMA200:", round(float(hrow["EMA200"]), 4))
        print("H1 trend:", trend_text)

        print("\n--- LAST CLOSED M5 CANDLE ---")
        print("M5 candle time (UTC):", m5_row["datetime"])
        print("Open:", round(float(m5_row["open"]), 2))
        print("High:", round(float(m5_row["high"]), 2))
        print("Low:", round(float(m5_row["low"]), 2))
        print("Close:", round(float(m5_row["close"]), 2))
        print("M5 EMA50:", round(float(m5_row["EMA50"]), 4))
        print("RSI:", round(float(m5_row["RSI"]), 2))
        print("MACD:", round(float(m5_row["MACD"]), 5))
        print("MACD Signal:", round(float(m5_row["MACD_SIGNAL"]), 5))

        print("\n--- SIGNAL RESULT ---")
        print("Signal:", signal if signal else "NO SIGNAL")

        tick = mt5.symbol_info_tick(SYMBOL)
        info = mt5.symbol_info(SYMBOL)

        if signal and tick and info:
            entry = float(tick.ask if signal == "BUY" else tick.bid)
            if signal == "BUY":
                sl_price = round(entry - SL_DISTANCE, info.digits)
                tp_price = round(entry + TP_DISTANCE, info.digits)
            else:
                sl_price = round(entry + SL_DISTANCE, info.digits)
                tp_price = round(entry - TP_DISTANCE, info.digits)

            lot, min_lot_loss = estimate_lot(signal, entry, sl_price, info)

            print("\n--- PAPER ORDER CALCULATION ONLY ---")
            print("Reference risk amount: $", round(RISK_USD, 2))
            print("Indicative entry:", entry)
            print("Indicative lot:", lot)
            print("SL:", sl_price)
            print("TP:", tp_price)
            print("Estimated minimum-lot SL loss: $", round(min_lot_loss, 2))
            if lot > 0:
                estimated_loss = mt5.order_calc_profit(
                    mt5.ORDER_TYPE_BUY if signal == "BUY" else mt5.ORDER_TYPE_SELL,
                    SYMBOL, lot, entry, sl_price
                )
                print("Estimated selected-lot SL loss: $", round(abs(estimated_loss), 2))
            else:
                print("Lot is below broker minimum for the selected $10 risk.")
        else:
            print("\nNo paper order calculation because there is no valid signal.")

        print("\nNO ORDER WAS SENT. This is a signal verification test only.")
        print("Run again after the next M5 candle closes to check the next signal.")

    finally:
        mt5.shutdown()


if __name__ == "__main__":
    main()
