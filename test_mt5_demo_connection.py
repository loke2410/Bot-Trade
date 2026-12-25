import MetaTrader5 as mt5

SYMBOL = "XAUUSD"
TEST_LOT = 0.01
SL_DISTANCE = 2.00  # 20 pips, assuming 1 pip = 0.10 in XAUUSD

def main():
    if not mt5.initialize():
        print("MT5 INITIALIZE FAILED:", mt5.last_error())
        print("Open Octa MT5 Desktop and login to your DEMO account, then run again.")
        return

    try:
        account = mt5.account_info()
        if account is None:
            print("ACCOUNT INFO FAILED:", mt5.last_error())
            return

        print("MT5 CONNECTION: OK")
        print("Account login:", account.login)
        print("Server:", account.server)
        print("Balance:", account.balance)
        print("Currency:", account.currency)
        print("Trade allowed:", account.trade_allowed)
        print("Trade expert:", account.trade_expert)

        # MT5 ACCOUNT_TRADE_MODE_DEMO = 0
        if account.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
            print("\nSAFETY STOP: This is NOT identified as a DEMO account.")
            print("No order has been sent.")
            return

        if not mt5.symbol_select(SYMBOL, True):
            print("\nSYMBOL SELECT FAILED:", mt5.last_error())
            return

        info = mt5.symbol_info(SYMBOL)
        tick = mt5.symbol_info_tick(SYMBOL)

        if info is None or tick is None:
            print("\nCould not read symbol information:", mt5.last_error())
            return

        print("\nSYMBOL:", SYMBOL)
        print("Digits:", info.digits)
        print("Point:", info.point)
        print("Contract size:", info.trade_contract_size)
        print("Tick size:", info.trade_tick_size)
        print("Tick value:", info.trade_tick_value)
        print("Minimum volume:", info.volume_min)
        print("Maximum volume:", info.volume_max)
        print("Volume step:", info.volume_step)
        print("Bid:", tick.bid)
        print("Ask:", tick.ask)

        buy_sl = round(tick.ask - SL_DISTANCE, info.digits)
        sell_sl = round(tick.bid + SL_DISTANCE, info.digits)

        buy_loss = mt5.order_calc_profit(
            mt5.ORDER_TYPE_BUY, SYMBOL, TEST_LOT, tick.ask, buy_sl
        )
        sell_loss = mt5.order_calc_profit(
            mt5.ORDER_TYPE_SELL, SYMBOL, TEST_LOT, tick.bid, sell_sl
        )

        print("\nESTIMATED LOSS FOR 0.01 LOT WITH $2.00 PRICE SL")
        print("BUY:", buy_loss)
        print("SELL:", sell_loss)
        print("\nTEST ONLY: No trade/order was placed.")

    finally:
        mt5.shutdown()

if __name__ == "__main__":
    main()
