import sys
from pathlib import Path
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from database.supabase_client import supabase

st.set_page_config(page_title="XAU AUTO BOT", page_icon="📈", layout="wide")
st.title("Supabase Secrets Diagnostic")

try:
    st.write("Secrets available:", list(st.secrets.keys()))
    st.write("URL exists:", "SUPABASE_URL" in st.secrets)
    st.write(
        "Publishable key exists:",
        "SUPABASE_PUBLISHABLE_KEY" in st.secrets
    )
except Exception as e:
    st.error("Secrets loading error")
    st.code(repr(e))

st.stop()

from database.supabase_client import supabase
st.title("XAU AUTO BOT")
st.caption("Remote monitoring | OctaFX Demo | H1 Trend + M5 Entry")


@st.cache_data(ttl=10)
def get_status():
    result = (
        supabase.table("bot_live_status")
        .select("*")
        .eq("id", 1)
        .limit(1)
        .execute()
    )
    return result.data[0] if result.data else None


try:
    data = get_status()
except Exception as exc:
    st.error("Supabase read failed. Check URL, read-only API key, and table SELECT policy.")
    st.code(f"{type(exc).__name__}: {exc}")
    st.stop()

if not data:
    st.warning("No live status received yet. Start live_signal_monitor.py on the Windows PC.")
    st.stop()

st.caption("Last update (UTC): " + str(data.get("last_update_utc", "Not available")))
if data.get("error_message"):
    st.error("Monitor error: " + str(data["error_message"]))

c1, c2, c3, c4 = st.columns(4)
c1.metric("MT5 Connection", "CONNECTED" if data.get("mt5_connected") else "DISCONNECTED")
c2.metric("Account Mode", data.get("account_mode", "UNKNOWN"))
c3.metric("Symbol", data.get("symbol", "XAUUSD"))
c4.metric("Orders", "DISABLED" if data.get("orders_enabled") is False else "CHECK")

st.divider()
st.subheader("Live Market Status")
a, b, c = st.columns(3)
a.metric("H1 Trend", data.get("trend", "UNKNOWN"))
b.metric("M5 Signal", data.get("signal", "UNKNOWN"))
bid = data.get("price_bid")
c.metric("Bid", f"{bid:.2f}" if isinstance(bid, (int, float)) else "—")

d, e, f = st.columns(3)
ask = data.get("price_ask")
d.metric("Ask", f"{ask:.2f}" if isinstance(ask, (int, float)) else "—")
rsi = data.get("m5_rsi")
e.metric("M5 RSI", f"{rsi:.2f}" if isinstance(rsi, (int, float)) else "—")
macd = data.get("m5_macd")
f.metric("M5 MACD", f"{macd:.4f}" if isinstance(macd, (int, float)) else "—")

st.divider()
st.subheader("Risk Configuration")
x, y, z = st.columns(3)
x.metric("Reference Balance", f'${data.get("risk_reference_balance", 500):,.2f}')
y.metric("Risk per Trade", f'{data.get("risk_percent", 2):.2f}%')
z.metric("Risk Amount", f'${data.get("risk_amount_usd", 10):,.2f}')
p, q = st.columns(2)
p.metric("Stop Loss Distance", f'{data.get("sl_distance", 2):.2f}')
q.metric("Take Profit Distance", f'{data.get("tp_distance", 4):.2f}')

st.caption(
    "Monitoring only. This dashboard does not place, modify, or close trades. "
    "Order execution remains disabled."
)

if st.button("Refresh now"):
    st.cache_data.clear()
    st.rerun()

st.markdown('<meta http-equiv="refresh" content="15">', unsafe_allow_html=True)
