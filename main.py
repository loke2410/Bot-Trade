import pandas as pd
from strategies.macd_rsi import generate_signals

# Load MT5 historical data
df = pd.read_csv("data/xauusd_m15.csv")

print("Total candles:", len(df))

# Generate strategy signals
result = generate_signals(df)

# Count BUY signals
buy_count = result["buy_signal"].sum()

print("Total BUY Signals:", buy_count)

# Save signal data
result.to_csv("data/xauusd_m15_signals.csv", index=False)

print("Signal analysis completed!")
print("Saved: data/xauusd_m15_signals.csv")