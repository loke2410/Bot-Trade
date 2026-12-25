
import MetaTrader5 as mt5

if not mt5.initialize():
    print("MT5 connection failed:", mt5.last_error())
    raise SystemExit

symbol = "XAUUSD"

info = mt5.symbol_info(symbol)

if info is None:
    print("Symbol not found:", symbol)
else:
    print("========== XAUUSD DETAILS ==========")
    print("Symbol:", info.name)
    print("Spread (points):", info.spread)
    print("Point:", info.point)
    print("Digits:", info.digits)
    print("Contract Size:", info.trade_contract_size)
    print("Tick Size:", info.trade_tick_size)
    print("Tick Value:", info.trade_tick_value)
    print("Minimum Lot:", info.volume_min)
    print("Lot Step:", info.volume_step)
    print("Filling Mode:", info.filling_mode)
    print("====================================")

mt5.shutdown()
