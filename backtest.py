
import pandas as pd

START_BALANCE = 1000.0
SL_PERCENT = 0.30
TP_PERCENT = 0.60

df = pd.read_csv("data/xauusd_m15_signals.csv")

balance = START_BALANCE
trades = []
equity_curve = []

i = 0

while i < len(df) - 1:

    if not bool(df.loc[i, "buy_signal"]):
        i += 1
        continue

    entry = float(df.loc[i, "close"])

    sl = entry * (1 - SL_PERCENT / 100)
    tp = entry * (1 + TP_PERCENT / 100)

    exit_price = None
    result = None
    exit_index = None

    for j in range(i + 1, len(df)):
        candle_low = float(df.loc[j, "low"])
        candle_high = float(df.loc[j, "high"])

        # SL checked first if both are hit
        if candle_low <= sl:
            exit_price = sl
            result = "LOSS"
            exit_index = j
            break

        if candle_high >= tp:
            exit_price = tp
            result = "WIN"
            exit_index = j
            break

    if exit_price is None:
        break

    if result == "WIN":
        profit = balance * (TP_PERCENT / 100)
    else:
        profit = -balance * (SL_PERCENT / 100)

    balance += profit

    trades.append({
        "entry_time": df.loc[i, "datetime"],
        "exit_time": df.loc[exit_index, "datetime"],
        "entry_price": entry,
        "exit_price": exit_price,
        "result": result,
        "profit": round(profit, 2),
        "balance": round(balance, 2)
    })

    equity_curve.append(balance)

    # Only one trade at a time
    i = exit_index + 1

# Results
results = pd.DataFrame(trades)

total = len(results)
wins = (results["result"] == "WIN").sum() if total else 0
losses = (results["result"] == "LOSS").sum() if total else 0

win_rate = (wins / total * 100) if total else 0
net_profit = balance - START_BALANCE

# Maximum drawdown
if equity_curve:
    equity = pd.Series([START_BALANCE] + equity_curve)
    peak = equity.cummax()
    drawdown = (equity - peak) / peak * 100
    max_drawdown = abs(drawdown.min())
else:
    max_drawdown = 0

print("\n========== BACKTEST REPORT ==========")
print("Starting Balance : $", START_BALANCE)
print("Final Balance    : $", round(balance, 2))
print("Total Trades     :", total)
print("Winning Trades   :", wins)
print("Losing Trades    :", losses)
print("Win Rate         :", round(win_rate, 2), "%")
print("Net Profit/Loss  : $", round(net_profit, 2))
print("Max Drawdown     :", round(max_drawdown, 2), "%")
print("====================================")

results.to_csv("data/backtest_trades.csv", index=False)
print("Trade details saved: data/backtest_trades.csv")
